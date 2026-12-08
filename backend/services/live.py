"""REAL-data mode: receives GPS fixes from a real device (phone page or ESP32), keeps them separate
from the simulation, predicts arrival at a chosen destination with the ETA model, and validates
those predictions against what really happened."""
import csv
import threading
import time
from datetime import datetime, timedelta, timezone

from backend import config as C
from backend.simulation import physics as P
from backend.utils.geo import haversine_km

IST = timezone(timedelta(hours=5, minutes=30))
ROAD_FACTOR = 1.3        # assumption: road distance is about 1.3 x straight-line distance
ARRIVE_M = 50            # destination counts as reached within this distance
MAX_ACCURACY_M = 100     # fixes less accurate than this are rejected
MAX_SPEED_KMH = 150
PREDICT_EVERY_S = 20
STALE_S = 15
LABEL = "REAL (device GPS fixes)"


class LiveError(ValueError):
    pass


class LiveTracker:
    def __init__(self, models, log_path=None):
        self.models = models
        self.log_path = log_path if log_path is not None else C.DATA_DIR / "live_log.csv"
        self.lock = threading.Lock()
        self._clear()

    def _clear(self):
        self.points, self.dest, self.preds = [], None, []
        self.arrival_t, self.validation, self.distance_km = None, None, 0.0

    def reset(self):
        with self.lock:
            self._clear()

    # ---- input ----
    def set_destination(self, lat, lon, name):
        with self.lock:
            self.dest = {"lat": lat, "lon": lon, "name": name or "Destination"}
            self.preds, self.arrival_t, self.validation = [], None, None
        return self.snapshot()

    def ingest(self, p):
        now = time.time()
        t = p.timestamp if p.timestamp is not None else now
        if abs(t - now) > 3600:
            raise LiveError("Timestamp is more than 1 hour away from the server clock")
        if p.accuracy_m is not None and p.accuracy_m > MAX_ACCURACY_M:
            raise LiveError(f"GPS accuracy {p.accuracy_m:.0f} m is worse than {MAX_ACCURACY_M} m; fix ignored")
        with self.lock:
            prev = self.points[-1] if self.points else None
            if prev and t <= prev["t"]:
                raise LiveError("Fix is older than the previous one")
            step = 0.0
            speed = p.speed_kmh
            if prev:
                step = haversine_km((prev["lat"], prev["lon"]), (p.lat, p.lon))
                implied = step / (t - prev["t"]) * 3600
                if implied > MAX_SPEED_KMH:
                    raise LiveError("Implausible jump between fixes; fix ignored")
                if speed is None:
                    speed = implied
                speed = 0.5 * speed + 0.5 * prev["speed"]      # light smoothing
            speed = 0.0 if speed is None else speed
            rec = {"t": t, "lat": p.lat, "lon": p.lon, "speed": round(speed, 2), "acc": p.accuracy_m,
                   "passengers": p.passengers or 0, "device": p.device_id}
            self.points.append(rec)
            self.points = self.points[-2000:]
            self.distance_km += step
            self._log(rec)
            self._predict(rec)
        return self.snapshot()

    def _log(self, r):
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            new = not self.log_path.exists()
            with open(self.log_path, "a", newline="") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(["timestamp", "device", "lat", "lon", "speed_kmh", "accuracy_m", "passengers"])
                w.writerow([round(r["t"], 2), r["device"], r["lat"], r["lon"], r["speed"], r["acc"], r["passengers"]])
        except OSError:
            pass   # logging is best effort

    def _features(self, r):
        d = haversine_km((r["lat"], r["lon"]), (self.dest["lat"], self.dest["lon"]))
        hour = datetime.fromtimestamp(r["t"], IST)
        h = hour.hour + hour.minute / 60
        level = P.level_of(P.historical_index(0.45, h))   # assumption: typical congestion for the hour
        return d, [max(d * ROAD_FACTOR, 0.05), r["speed"], level, h, 1, r["passengers"]]

    def _predict(self, r):
        if not self.dest or self.arrival_t:
            return
        d, row = self._features(r)
        if d * 1000 <= ARRIVE_M:
            self.arrival_t = r["t"]
            self._validate()
            return
        if self.preds and r["t"] - self.preds[-1]["t"] < PREDICT_EVERY_S:
            return
        self.preds.append({"t": r["t"], "dist_km": round(row[0], 3), "speed": r["speed"],
                           "pred_min": round(self.models.eta([row])[0], 1),
                           "naive_min": round(row[0] / max(r["speed"], 5) * 60, 1)})

    def _validate(self):
        rows = []
        for p in self.preds:
            actual = (self.arrival_t - p["t"]) / 60
            rows.append({**p, "actual_min": round(actual, 1), "model_error": round(p["pred_min"] - actual, 1),
                         "naive_error": round(p["naive_min"] - actual, 1)})
        if rows:
            n = len(rows)
            self.validation = {"n": n, "model_mae_min": round(sum(abs(r["model_error"]) for r in rows) / n, 2),
                               "naive_mae_min": round(sum(abs(r["naive_error"]) for r in rows) / n, 2),
                               "rows": rows[-12:]}

    # ---- output ----
    def snapshot(self):
        with self.lock:
            last = self.points[-1] if self.points else None
            age = None if not last else max(0.0, time.time() - last["t"])
            status = "no data" if not last else ("live" if age <= STALE_S else "stale")
            out = {"label": LABEL, "status": status, "points": len(self.points), "age_s": None if age is None else round(age, 1),
                   "distance_km": round(self.distance_km, 3), "last": last,
                   "trail": [[p["lat"], p["lon"]] for p in self.points[-400:]],
                   "destination": self.dest, "arrived": self.arrival_t is not None,
                   "latest_prediction": self.preds[-1] if self.preds else None,
                   "distance_to_destination_m": None, "validation": self.validation,
                   "assumptions": [f"Road distance = {ROAD_FACTOR} x straight-line distance",
                                   "Congestion level taken from the typical pattern for the time of day, not measured",
                                   "ETA model was trained on SIMULATED data, so real error may be large",
                                   f"Destination reached when within {ARRIVE_M} m"]}
            if last and self.dest:
                out["distance_to_destination_m"] = round(haversine_km((last["lat"], last["lon"]), (self.dest["lat"], self.dest["lon"])) * 1000)
            return out

    def csv_text(self):
        try:
            return self.log_path.read_text()
        except OSError:
            return "timestamp,device,lat,lon,speed_kmh,accuracy_m,passengers\n"
