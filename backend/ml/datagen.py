"""Synthetic training data generators. ALL DATA HERE IS SIMULATED."""
import numpy as np
import pandas as pd

from backend.simulation import physics as P
from backend.utils.geo import clip

ETA_FEATURES = ["distance_km", "speed_kmh", "congestion_level", "hour", "stops_remaining", "passengers"]
CONGESTION_FEATURES = ["density", "avg_speed", "hour", "historical_index"]
BUNCHING_FEATURES = ["time_gap_min", "scheduled_headway_min", "eta_gap_min", "leader_speed",
                     "follower_speed", "route_code", "leader_passengers", "follower_passengers"]


def eta_dataset(n=9000, seed=1):
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(n):
        distance = rng.uniform(0.2, 13.5)
        hour = rng.uniform(6, 22)
        base = clip(P.historical_index(rng.uniform(0.25, 0.65), hour) + rng.normal(0, 0.12), 0, 1)
        stops = int(clip(round(distance / 2.6 + rng.normal(0, 0.8)), 1, 6))
        passengers = int(rng.integers(0, 61))
        minutes, remaining = 0.0, distance
        while remaining > 0:                      # drive in 0.5 km pieces with local variation
            piece = min(0.5, remaining)
            c = clip(base + rng.normal(0, 0.08), 0, 1)
            _, v = P.observe_traffic(c, 0, rng.normal(0, 3))
            minutes += piece / P.cruise_speed(v) * 60
            remaining -= piece
        for _s in range(stops - 1):
            minutes += P.dwell_seconds(passengers + rng.normal(0, 8), rng.normal(0, 5)) / 60
        for _s in range(rng.poisson(distance / 3.0)):
            if rng.random() < 0.6:
                minutes += rng.uniform(0, 75) / 60
        _, v_now = P.observe_traffic(base, 0, rng.normal(0, 4))
        speed = 0.0 if rng.random() < 0.15 else clip(P.cruise_speed(v_now) + rng.normal(0, 3), 6, 42)
        rows.append((distance, speed, P.level_of(base), hour, stops, passengers, minutes))
    return pd.DataFrame(rows, columns=ETA_FEATURES + ["eta_min"])


def congestion_dataset(n=7000, seed=2):
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(n):
        hour = rng.uniform(5, 23)
        hist = P.historical_index(rng.uniform(0.2, 0.7), hour)
        c = clip(hist + rng.normal(0, 0.12), 0, 1)
        density, speed = P.observe_traffic(c, rng.normal(0, 5), rng.normal(0, 3))
        rows.append((density, speed, hour, hist, P.level_of(c)))
    return pd.DataFrame(rows, columns=CONGESTION_FEATURES + ["level"])


def bunching_dataset(n=9000, seed=3):
    """Label = risk implied by the headway ~10 minutes LATER (with noise), not the current one."""
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(n):
        headway = rng.uniform(10, 40)
        gap = headway * rng.uniform(0.02, 1.7)
        vl = 0.0 if rng.random() < 0.15 else rng.uniform(7, 38)
        vf = 0.0 if rng.random() < 0.15 else rng.uniform(7, 38)
        pl, pf = int(rng.integers(0, 61)), int(rng.integers(0, 61))
        eta_gap = max(0.0, gap * rng.normal(1.0, 0.15) + rng.normal(0, 0.5))
        drift = 10 * (vf - vl) / 60 + (pl - pf) / 60 * 3.0 + rng.normal(0, 1.0)
        ratio = max(0.0, gap - drift) / headway
        label = 2 if ratio < 0.25 else (1 if ratio < 0.5 else 0)
        rows.append((gap, headway, eta_gap, vl, vf, int(rng.integers(0, 3)), pl, pf, label))
    return pd.DataFrame(rows, columns=BUNCHING_FEATURES + ["risk"])
