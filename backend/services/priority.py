"""Green Priority Engine: transparent rule-based multi-factor scoring with hard safety constraints.
SIMULATION AND RECOMMENDATION ONLY - it does not control any real traffic signal."""
from backend import config as C
from backend.simulation.network import SIGNALS
from backend.utils.geo import clip, hhmm


def score(delay_min, passengers, congestion_level, outlook_late_min, idle_s):
    raw = {
        "delay": ("Bus delay", f"{delay_min:+.1f} min", delay_min / C.NORM["delay_min"]),
        "passengers": ("Passenger count", f"{passengers} on board", passengers / C.NORM["passengers"]),
        "congestion": ("Traffic congestion", ["Low", "Moderate", "High"][congestion_level], congestion_level / 2),
        "arrival_outlook": ("Predicted arrival", f"{outlook_late_min:+.1f} min vs timetable at terminus",
                            outlook_late_min / C.NORM["outlook_min"]),
        "idling": ("Idling impact", f"{idle_s:.0f} s expected red wait", idle_s / C.NORM["idle_s"]),
    }
    factors = []
    for key, (label, value, norm) in raw.items():
        n = clip(norm, 0, 1)
        factors.append({"key": key, "label": label, "value": value, "normalised": round(n, 3),
                        "weight": C.WEIGHTS[key], "points": round(n * C.WEIGHTS[key], 1)})
    total = round(sum(f["points"] for f in factors), 1)
    level = "High" if total >= C.HIGH_THRESHOLD else "Moderate" if total >= C.MODERATE_THRESHOLD else "Normal"
    return total, level, factors


def decide(level, delay_min, outlook_late_min, passengers, phase, phase_elapsed, phase_remaining,
           arrive_s, expected_wait_s, emergency, cooldown_active, already_extended):
    """Returns (action code, seconds, explanation). Constraints are checked before any benefit."""
    if emergency:
        return "DENY_EMERGENCY", 0, "Simulated emergency request at this junction: its handling is never overridden."
    if delay_min < C.MIN_DELAY_MIN and outlook_late_min < C.MIN_DELAY_MIN:
        return "NO_PRIORITY", 0, "Bus is on schedule, so priority is not justified."
    if passengers < C.MIN_PASSENGERS:
        return "NO_PRIORITY", 0, "Too few passengers on board to justify delaying other road users."
    if level == "Normal":
        return "NO_PRIORITY", 0, f"Score is below the {C.MODERATE_THRESHOLD}-point threshold; normal signal timing."
    if cooldown_active:
        return "DENY_COOLDOWN", 0, "This junction granted priority recently; cooldown protects cross traffic."
    if expected_wait_s <= 0:
        return "NOT_NEEDED", 0, "Bus is expected to arrive during green; no change required."
    if phase == "BUS_GREEN":
        need = arrive_s - phase_remaining + 3
        if already_extended:
            return "NOT_NEEDED", 0, "This green has already been extended once."
        if 0 < need <= C.MAX_EXTENSION_S[level]:
            return "EXTEND_GREEN", round(need), f"Recommend extending bus green by {round(need)} s (limit {C.MAX_EXTENSION_S[level]} s)."
        return "WAIT", 0, "Required extension exceeds the permitted maximum; timing unchanged."
    if phase == "PEDESTRIAN":
        return "HOLD_PEDESTRIAN", 0, "Pedestrian crossing phase is active and is never shortened."
    if phase == "CLEARANCE":
        return "HOLD_CLEARANCE", 0, "Yellow / all-red clearance interval is never shortened."
    # CROSS_GREEN
    if phase_elapsed < C.MIN_CROSS_GREEN_S:
        return "HOLD_MIN_GREEN", 0, f"Cross street has not yet received its {C.MIN_CROSS_GREEN_S} s minimum green."
    cut = min(phase_remaining, C.MAX_TRUNCATION_S[level])
    if cut >= 3 and arrive_s <= phase_remaining + 15:
        return "EARLY_GREEN", round(cut), f"Recommend ending cross green {round(cut)} s early (minimum green already served)."
    return "WAIT", 0, "Bus is still too far for an early green to help."


class PriorityPolicy:
    """Applies the engine inside the 'SMARTBUS FLOW' simulated world."""

    def __init__(self):
        self.context = {}      # bus id -> {"outlook_late_min", "segment_level"} from the ML models
        self.approaches = {}   # (bus id, signal id) -> latest record for the current approach
        self.log = []

    def evaluate(self, world, bus):
        """Pure evaluation of a bus against its next signal. Never mutates the world."""
        s, sid = bus.s, None
        travelled = 0.0
        for _ in range(len(bus.route.events)):
            dist, kind, ref, pos = bus.route.next_event(s)
            travelled += dist
            if kind == "signal":
                sid = ref
                break
            s = pos
        if bus.waiting_signal:
            sid, travelled = bus.waiting_signal, 0.0
        sg = world.signals[sid]
        ctx = self.context.get(bus.id, {})
        level_now = ctx.get("segment_level", world.segment_of(bus)["level"])
        outlook = ctx.get("outlook_late_min", bus.delay_min)
        v = bus.speed if bus.speed > 5 else 20.0
        arrive = travelled / v * 3600 + (bus.hold if bus.hold > 0 else 0)
        wait = sg.wait_for_bus(arrive)
        total, level, factors = score(bus.delay_min, bus.passengers, level_now, outlook, wait)
        action, secs, why = decide(level, bus.delay_min, outlook, bus.passengers, sg.name, sg.elapsed,
                                   sg.remaining, arrive, wait, world.emergency_active(sid),
                                   world.t < sg.cooldown_until, sg.extended)
        in_range = travelled <= C.PRIORITY_RANGE_KM
        if not in_range and action not in ("NO_PRIORITY", "DENY_EMERGENCY"):
            action, secs = "MONITOR", 0
            why = f"Monitoring: a signal action is decided only within {int(C.PRIORITY_RANGE_KM * 1000)} m of the junction."
        return {"bus_id": bus.id, "route_id": bus.route.id, "signal_id": sid, "signal_name": SIGNALS[sid]["name"],
                "distance_m": round(travelled * 1000), "arrival_s": round(arrive), "signal_phase": sg.name,
                "phase_remaining_s": round(sg.remaining), "in_range": in_range, "score": total, "level": level,
                "passengers": bus.passengers, "delay_min": round(bus.delay_min, 1),
                "congestion": ["Low", "Moderate", "High"][level_now], "expected_wait_s": round(wait),
                "factors": factors, "action": action, "action_seconds": secs, "explanation": why}

    def apply(self, world):
        near = []
        for bus in world.buses:
            if bus.status == "layover":
                continue
            dist = 0.0 if bus.waiting_signal else None
            if dist is None:
                d, kind, _, _ = bus.route.next_event(bus.s)
                if kind != "signal" or d > C.PRIORITY_RANGE_KM:
                    continue
            near.append((self.evaluate(world, bus), bus))
        # highest score is served first when two buses compete for one junction
        for ev, bus in sorted(near, key=lambda x: -x[0]["score"]):
            key = (bus.id, ev["signal_id"])
            if self.approaches.get(key, {}).get("granted"):
                continue
            sg = world.signals[ev["signal_id"]]
            action, secs = ev["action"], ev["action_seconds"]
            granted = action in ("EXTEND_GREEN", "EARLY_GREEN")
            if granted:
                if action == "EXTEND_GREEN":
                    sg.duration += secs
                    sg.extended = True
                else:
                    sg.duration -= secs
                sg.cooldown_until = world.t + C.PRIORITY_COOLDOWN_S
                world.cross_green_lost_s += secs
            record = {**ev, "granted": granted, "time": hhmm(world.t)}
            if granted:
                self.log.append(record)
            # a bus already waiting at the line has been "passed": never keep a pending record for it
            if not bus.waiting_signal:
                self.approaches[key] = record

    def passed(self, world, bus, sid):
        rec = self.approaches.pop((bus.id, sid), None)
        if rec and not rec["granted"]:
            self.log.append(rec)
