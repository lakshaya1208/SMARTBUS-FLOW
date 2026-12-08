"""SimulationService: runs the two paired worlds, calls the models, stores history and
publishes an immutable snapshot that the API reads."""
import threading

from backend import config as C
from backend.database import get_repository
from backend.ml.registry import Models
from backend.services import eco, predictions, sustainability
from backend.services.live import LiveTracker
from backend.services.priority import PriorityPolicy
from backend.simulation import physics as P
from backend.simulation.network import ROUTES, SIGNALS
from backend.simulation.world import World
from backend.utils.geo import hhmm


class SimulationService:
    def __init__(self, db_path=C.DB_PATH, warmup=C.WARMUP_TICKS, models=None):
        self.models = models or Models()
        self.repo = get_repository(db_path)
        self.policy = PriorityPolicy()
        self.live = LiveTracker(self.models)
        self.conventional = World(seed=C.SEED)
        self.smart = World(seed=C.SEED, policy=self.policy)
        self.ticks = 0
        self.running = False
        self.last_error = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._eta_pending = {}      # (bus, leg) -> prediction made at first sight of that leg
        self.eta_log = []           # predicted vs simulated-actual arrivals
        self._seg = predictions.congestion(self.models, self.smart)
        self._etas = predictions.eta(self.models, self.smart, self._seg)
        self._set_context()
        self.snapshot = None
        self._publish()
        for _ in range(warmup):
            self.tick()

    # ---- simulation ----
    def _set_context(self):
        for bus in self.smart.buses:
            e = self._etas[bus.id]
            i = bus.route.segment_index(bus.route.distance_along(bus.s))
            self.policy.context[bus.id] = {"outlook_late_min": e["outlook_late_min"],
                                           "segment_level": self._seg[(bus.route.id, i)]["predicted_index"]}

    def tick(self):
        with self._lock:
            self.conventional.advance(C.TICK_SIM_S)
            self.smart.advance(C.TICK_SIM_S)
            self.ticks += 1
            self._seg = predictions.congestion(self.models, self.smart)
            self._etas = predictions.eta(self.models, self.smart, self._seg)
            self._set_context()
            self._track_eta()
            for rec in self.policy.log:
                self.repo.add_decision({k: rec[k] for k in (
                    "time", "bus_id", "signal_id", "signal_name", "score", "level", "granted", "action",
                    "action_seconds", "explanation", "passengers", "delay_min", "congestion")})
            self.policy.log.clear()
            self._publish()
            s = self.snapshot
            self.repo.add_metric({"time": s["time"][:5], **s["metric"]})

    def _track_eta(self):
        for bid, leg, t in self.smart.arrivals:
            p = self._eta_pending.pop((bid, leg), None)
            if p:
                actual = (t - p["made_at"]) / 60
                self.eta_log.append({"bus_id": bid, "predicted_at": hhmm(p["made_at"]), "arrived_at": hhmm(t),
                                     "predicted_min": p["predicted"], "baseline_min": p["baseline"],
                                     "actual_min": round(actual, 1), "error_min": round(p["predicted"] - actual, 1)})
        self.smart.arrivals.clear()
        self.conventional.arrivals.clear()
        self.eta_log = self.eta_log[-60:]
        for bus in self.smart.buses:
            key = (bus.id, bus.legs)
            if bus.status != "layover" and key not in self._eta_pending:
                e = self._etas[bus.id]
                self._eta_pending[key] = {"made_at": self.smart.t, "predicted": e["eta_destination_min"],
                                          "baseline": e["baseline_destination_min"]}

    def _publish(self):
        w = self.smart
        pairs = predictions.bunching(self.models, w, self._etas)
        evals = {b.id: self.policy.evaluate(w, b) for b in w.buses}
        risk = {p["follower"]: p["risk"] for p in pairs}
        buses = []
        for b in w.buses:
            lat, lon = b.route.position(b.s)
            e, ev = self._etas[b.id], evals[b.id]
            seg = self._seg[(b.route.id, b.route.segment_index(b.route.distance_along(b.s)))]
            buses.append({"id": b.id, "route_id": b.route.id, "route_name": b.route.name,
                          "lat": round(lat, 6), "lon": round(lon, 6), "speed_kmh": round(b.speed, 1),
                          "passengers": b.passengers, "capacity": C.BUS_CAPACITY, "status": b.status,
                          "delay_min": round(b.delay_min, 1), "destination": e["destination"],
                          "next_stop": e["next_stop"], "eta_next_stop_min": e["eta_next_stop_min"],
                          "eta_destination_min": e["eta_destination_min"],
                          "congestion": seg["predicted_level"], "segment_name": seg["name"],
                          "bunching_risk": risk.get(b.id, "Low"), "priority_level": ev["level"],
                          "priority_score": ev["score"], "signal_idle_min": round(b.signal_idle_s / 60, 1),
                          "eco": eco.suggestions(b, ev, seg["predicted_level"])})
        segs = list(self._seg.values())
        counts = {l: sum(s["predicted_level"] == l for s in segs) for l in P.LEVELS}
        mean_idx = sum(s["predicted_index"] for s in segs) / len(segs)
        sus = sustainability.compare(self.conventional, self.smart)
        avg_eta = round(sum(b["eta_next_stop_min"] for b in buses) / len(buses), 1)
        alerts = sum(p["risk"] != "Low" for p in pairs)
        summary = {"active_buses": len(buses), "avg_eta_next_stop_min": avg_eta,
                   "congestion_status": P.LEVELS[int(round(mean_idx))], "congestion_counts": counts,
                   "bunching_alerts": alerts, "net_co2_kg_avoided": sus["net_co2_kg_avoided"],
                   "bus_co2_kg_avoided": sus["bus_co2_kg_avoided"]}
        metric = {"avg_eta_min": avg_eta, "high_segments": counts["High"], "bunching_alerts": alerts,
                  "avg_traffic_speed": round(sum(s["avg_speed_kmh"] for s in segs) / len(segs), 1),
                  "co2_conventional": sus["conventional"]["co2_kg"], "co2_smartbus": sus["smartbus"]["co2_kg"],
                  "net_co2_avoided": sus["net_co2_kg_avoided"]}
        signals = [{"id": sid, "name": SIGNALS[sid]["name"], "route_id": SIGNALS[sid]["route_id"],
                    "phase": sg.name, "remaining_s": round(sg.remaining),
                    "emergency": w.emergency_active(sid), "cooldown": w.t < sg.cooldown_until}
                   for sid, sg in w.signals.items()]
        self.snapshot = {"time": hhmm(w.t), "buses": buses, "summary": summary, "metric": metric,
                         "segments": segs, "etas": list(self._etas.values()), "bunching": pairs,
                         "evaluations": sorted(evals.values(), key=lambda x: -x["score"]),
                         "signals": signals, "sustainability": sus, "eta_log": list(self.eta_log[::-1])}

    def recommendations(self, limit=12):
        s = self.snapshot
        items = []
        for d in self.repo.decisions(limit)[::-1]:
            if d["granted"]:
                items.append({"time": d["time"], "type": "priority", "bus_id": d["bus_id"],
                              "message": f"{d['signal_name']}: {d['explanation']} (score {d['score']})"})
        for p in s["bunching"]:
            if p["risk_index"] > 0:
                items.append({"time": s["time"], "type": "bunching", "bus_id": p["follower"],
                              "message": f"{p['risk']} bunching risk behind {p['leader']}. {p['recommendation']}"})
        for b in sorted(s["buses"], key=lambda b: -b["delay_min"])[:3]:
            items.append({"time": s["time"], "type": "eco", "bus_id": b["id"], "message": b["eco"][0]})
        order = {"bunching": 0, "priority": 1, "eco": 2}
        picked = []
        for kind in order:   # keep a mix of recommendation types
            picked += [i for i in items if i["type"] == kind][:max(3, limit // 3)]
        return sorted(picked, key=lambda i: (i["time"], -order[i["type"]]), reverse=True)[:limit]

    # ---- control ----
    def start(self):
        if self.running:
            return False
        self.running, self.last_error = True, None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, args=(self._stop,), daemon=True)
        self._thread.start()
        return True

    def _loop(self, stop):
        while not stop.wait(C.TICK_REAL_S):
            try:
                self.tick()
            except Exception as exc:  # surface the failure through /api/simulation/status
                self.last_error, self.running = repr(exc), False
                raise

    def stop(self):
        if not self.running:
            return False
        self._stop.set()
        self._thread.join(timeout=10)
        self.running = False
        return True

    def status(self):
        return {"running": self.running, "sim_time": self.snapshot["time"], "ticks": self.ticks,
                "tick_sim_seconds": C.TICK_SIM_S, "tick_real_seconds": C.TICK_REAL_S,
                "buses": len(self.smart.buses), "routes": len(ROUTES), "last_error": self.last_error,
                "data_label": "SIMULATED"}
