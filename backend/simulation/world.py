"""Deterministic bus / traffic / signal simulation.

Two World instances with the same seed receive identical traffic, emergencies, passenger
demand and noise. The only difference is whether a priority policy may alter signal timing,
which makes the conventional-vs-priority comparison a paired experiment."""
import random

from backend import config as C
from backend.simulation import physics as P
from backend.simulation.network import ROUTES, SIGNALS, BUS_DEFS
from backend.utils.geo import clip


class Signal:
    def __init__(self, sid, offset):
        self.id = sid
        self.phase = 0
        self.elapsed = 0.0
        self.duration = C.SIGNAL_PHASES[0][1]
        self.cooldown_until = 0
        self.extended = False
        for _ in range(offset):
            self.step()

    @property
    def name(self):
        return C.SIGNAL_PHASES[self.phase][0]

    @property
    def remaining(self):
        return self.duration - self.elapsed

    def step(self):
        self.elapsed += 1
        if self.elapsed >= self.duration:
            self.phase = (self.phase + 1) % len(C.SIGNAL_PHASES)
            self.elapsed = 0.0
            self.duration = C.SIGNAL_PHASES[self.phase][1]
            self.extended = False

    def wait_for_bus(self, arrive_in):
        """Seconds a bus arriving in `arrive_in` s would wait for bus green, if timing is unchanged."""
        t, phase, rem = 0.0, self.phase, self.remaining
        while True:
            if arrive_in < t + rem:
                if C.SIGNAL_PHASES[phase][0] == "BUS_GREEN":
                    return 0.0
                end, p = t + rem, (phase + 1) % len(C.SIGNAL_PHASES)
                while C.SIGNAL_PHASES[p][0] != "BUS_GREEN":
                    end += C.SIGNAL_PHASES[p][1]
                    p = (p + 1) % len(C.SIGNAL_PHASES)
                return end - arrive_in
            t += rem
            phase = (phase + 1) % len(C.SIGNAL_PHASES)
            rem = C.SIGNAL_PHASES[phase][1]


class Bus:
    def __init__(self, bid, route_id, frac, passengers, delay_min):
        self.id, self.route = bid, ROUTES[route_id]
        self.s = frac * self.route.cycle
        self.passengers = passengers
        self.status = "moving"
        self.speed = 20.0
        self.hold = 0.0            # remaining dwell / layover seconds
        self.waiting_signal = None
        self.passed_event = None
        d_leg = self.leg_travelled()
        self.leg_elapsed = d_leg / C.SCHEDULE_SPEED_KMH * 3600 + delay_min * 60
        self.visits = 0
        self.legs = 0
        self.signal_idle_s = 0.0
        self.passenger_signal_wait_s = 0.0
        self.stop_idle_s = 0.0
        self.current_wait_s = 0.0

    def leg_travelled(self):
        return self.route.length - self.route.terminus_distance(self.s)

    @property
    def delay_min(self):
        return (self.leg_elapsed - self.leg_travelled() / C.SCHEDULE_SPEED_KMH * 3600) / 60


class World:
    def __init__(self, seed=C.SEED, policy=None, start_s=C.SIM_START_S):
        self.seed, self.policy = seed, policy
        self.t = start_s
        self.step_count = 0
        self.traffic_rng = random.Random(f"{seed}:traffic")
        self.segments = {}
        for r in ROUTES.values():
            for i, bias in enumerate(r.bias):
                self.segments[(r.id, i)] = {"bias": bias, "dev": self.traffic_rng.gauss(0, 0.08)}
        self.signals = {sid: Signal(sid, random.Random(f"{seed}:{sid}").randrange(120)) for sid in SIGNALS}
        self.emergency_until = {sid: 0 for sid in SIGNALS}
        self.buses = [Bus(*d) for d in BUS_DEFS]
        self.cross_green_lost_s = 0.0
        self.arrivals = []   # (bus id, completed leg number, sim time)
        self._update_traffic()

    @property
    def hour(self):
        return (self.t % 86400) / 3600

    def _update_traffic(self):
        for seg in self.segments.values():
            seg["dev"] = 0.92 * seg["dev"] + self.traffic_rng.gauss(0, 0.045)
            hist = P.historical_index(seg["bias"], self.hour)
            c = clip(hist + seg["dev"], 0, 1)
            density, speed = P.observe_traffic(c, self.traffic_rng.gauss(0, 5), self.traffic_rng.gauss(0, 3))
            seg.update(congestion=c, level=P.level_of(c), density=density, speed=speed, historical=hist)
        for sid in self.emergency_until:   # rare simulated emergency-vehicle requests
            if self.traffic_rng.random() < 0.002:
                self.emergency_until[sid] = self.t + 90

    def emergency_active(self, sid):
        return self.t < self.emergency_until[sid]

    def segment_of(self, bus):
        return self.segments[(bus.route.id, bus.route.segment_index(bus.route.distance_along(bus.s)))]

    def advance(self, seconds):
        for _ in range(int(seconds)):
            self._second()

    def _second(self):
        self.t += 1
        self.step_count += 1
        if self.step_count % C.TICK_SIM_S == 0:
            self._update_traffic()
        for sg in self.signals.values():
            sg.step()
        if self.policy and self.step_count % 2 == 0:
            self.policy.apply(self)
        for bus in self.buses:
            self._move(bus)

    def _move(self, bus):
        bus.leg_elapsed += 1
        if bus.hold > 0:
            bus.hold -= 1
            bus.speed = 0.0
            if bus.status == "at_stop":
                bus.stop_idle_s += 1
            if bus.hold <= 0:
                bus.status = "moving"
            return
        if bus.waiting_signal:
            if self.signals[bus.waiting_signal].name != "BUS_GREEN":
                bus.speed = 0.0
                bus.signal_idle_s += 1
                bus.passenger_signal_wait_s += bus.passengers
                bus.current_wait_s += 1
                return
            bus.waiting_signal, bus.status, bus.current_wait_s = None, "moving", 0.0
        seg = self.segment_of(bus)
        jitter = random.Random(f"{self.seed}:{bus.id}:{self.step_count // 10}").gauss(0, 2)
        bus.speed = clip(P.cruise_speed(seg["speed"]) + jitter, 6, 42)
        step_km = bus.speed / 3600
        dist, kind, ref, pos = bus.route.next_event(bus.s)
        if dist > step_km:
            bus.s = (bus.s + step_km) % bus.route.cycle
            return
        # reached a stop or signal
        arrival_delay_min = (bus.leg_elapsed - bus.route.length / C.SCHEDULE_SPEED_KMH * 3600) / 60  # used at a terminus
        bus.s = pos % bus.route.cycle
        if kind == "signal":
            if self.signals[ref].name != "BUS_GREEN":
                bus.waiting_signal, bus.status, bus.speed = ref, "at_signal", 0.0
            if self.policy:
                self.policy.passed(self, bus, ref)
            return
        bus.visits += 1
        rng = random.Random(f"{self.seed}:{bus.id}:visit:{bus.visits}")
        terminus = min(abs(bus.s), abs(bus.s - bus.route.length), abs(bus.s - bus.route.cycle)) < 1e-6
        alight = bus.passengers if terminus else int(bus.passengers * rng.uniform(0.05, 0.30))
        demand = rng.randint(8, 34) if terminus else int(rng.randint(0, 14) * (0.5 + P.hour_demand(self.hour)))
        bus.passengers = min(C.BUS_CAPACITY, bus.passengers - alight + demand)
        if terminus:
            self.arrivals.append((bus.id, bus.legs, self.t))
            bus.legs += 1
            bus.status, bus.hold = "layover", 90.0
            bus.leg_elapsed = -90.0 + max(0.0, arrival_delay_min - 3) * 60 + rng.uniform(0, 90)
        else:
            bus.status = "at_stop"
            bus.hold = round(P.dwell_seconds(bus.passengers, rng.gauss(0, 5)))
