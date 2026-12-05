"""Turns the current simulated state into model inputs and runs the three ML models."""
from backend import config as C
from backend.simulation import physics as P
from backend.simulation.network import ROUTES, STOPS

REFERENCE_KMH = 19.0

BUNCH_ADVICE = {
    2: "Hold the following bus up to 2 min at its next stop (simulated departure adjustment) and monitor headway.",
    1: "Monitor headway; consider a short (about 1 min) departure interval adjustment for the following bus.",
    0: "Headway acceptable; no action needed.",
}


def congestion(models, world):
    keys = list(world.segments)
    rows = [[world.segments[k]["density"], world.segments[k]["speed"], world.hour, world.segments[k]["historical"]]
            for k in keys]
    out = {}
    for key, (cls, probs) in zip(keys, models.congestion(rows)):
        rid, i = key
        r, seg = ROUTES[rid], world.segments[key]
        out[key] = {"route_id": rid, "segment": i,
                    "name": f"{STOPS[r.stop_ids[i]][0]} - {STOPS[r.stop_ids[i + 1]][0]}",
                    "coordinates": [list(r.coords[i]), list(r.coords[i + 1])],
                    "predicted_level": P.LEVELS[cls], "predicted_index": cls,
                    "confidence": round(probs[cls], 3), "observed_level": P.LEVELS[seg["level"]],
                    "vehicle_density": round(seg["density"], 1), "avg_speed_kmh": round(seg["speed"], 1),
                    "historical_index": round(seg["historical"], 2)}
    return out


def _level_over(bus, seg_pred, distance_km):
    """Mean predicted congestion class over the next `distance_km` of the bus's current direction."""
    r, d = bus.route, bus.route.distance_along(bus.s)
    sign = 1 if r.direction(bus.s) == 0 else -1
    samples = [r.segment_index(min(r.length, max(0.0, d + sign * distance_km * f))) for f in (0.1, 0.3, 0.5, 0.7, 0.9)]
    return int(round(sum(seg_pred[(r.id, i)]["predicted_index"] for i in samples) / len(samples)))


def _next_stop(bus):
    s, total = bus.s, 0.0
    while True:
        dist, kind, ref, pos = bus.route.next_event(s)
        total += dist
        if kind == "stop":
            return total, ref
        s = pos


def eta(models, world, seg_pred):
    rows, info = [], []
    for bus in world.buses:
        term = max(bus.route.terminus_distance(bus.s), 0.05)
        nd, nref = _next_stop(bus)
        stops = max(1, bus.route.stops_remaining(bus.s))
        for dist, n_stops in ((term, stops), (max(nd, 0.05), 1)):
            rows.append([dist, bus.speed, _level_over(bus, seg_pred, dist), world.hour, n_stops, bus.passengers])
        info.append((bus, term, nd, nref, stops))
    preds = models.eta(rows)
    out = {}
    for i, (bus, term, nd, nref, stops) in enumerate(info):
        wait = bus.hold / 60
        t_min, n_min = preds[2 * i] + wait, preds[2 * i + 1] + wait
        outlook = (bus.leg_elapsed + t_min * 60 - bus.route.length / C.SCHEDULE_SPEED_KMH * 3600) / 60
        out[bus.id] = {"bus_id": bus.id, "route_id": bus.route.id, "next_stop": STOPS[nref][0],
                       "eta_next_stop_min": round(n_min, 1), "destination": bus.route.destination(bus.s),
                       "eta_destination_min": round(t_min, 1),
                       "baseline_destination_min": round(term / max(bus.speed, 5) * 60 + wait, 1),
                       "distance_remaining_km": round(term, 2), "stops_remaining": stops,
                       "congestion_ahead": P.LEVELS[rows[2 * i][2]], "outlook_late_min": round(outlook, 1)}
    return out


def bunching(models, world, etas):
    rows, info = [], []
    for r in ROUTES.values():
        buses = sorted((b for b in world.buses if b.route.id == r.id), key=lambda b: b.s)
        if len(buses) < 2:
            continue
        headway = (r.cycle / REFERENCE_KMH * 60 + 3) / len(buses)
        for i, follower in enumerate(buses):
            leader = buses[(i + 1) % len(buses)]
            gap_km = (leader.s - follower.s) % r.cycle
            gap_min = gap_km / REFERENCE_KMH * 60
            e = etas[follower.id]
            pace = e["eta_destination_min"] / max(e["distance_remaining_km"], 0.5)
            eta_gap = gap_km * min(max(pace, 1.5), 7.0)
            rows.append([gap_min, headway, eta_gap, leader.speed, follower.speed, r.code,
                         leader.passengers, follower.passengers])
            info.append((r.id, leader.id, follower.id, gap_km, gap_min, headway, eta_gap, leader.speed, follower.speed))
    out = []
    for (rid, lead, foll, km, gap, head, eg, vl, vf), (cls, probs) in zip(info, models.bunching(rows)):
        out.append({"route_id": rid, "leader": lead, "follower": foll, "gap_km": round(km, 2),
                    "time_gap_min": round(gap, 1), "scheduled_headway_min": round(head, 1),
                    "predicted_gap_min": round(eg, 1), "leader_speed_kmh": round(vl, 1),
                    "follower_speed_kmh": round(vf, 1), "risk": ["Low", "Medium", "High"][cls],
                    "risk_index": cls, "confidence": round(probs[cls], 3), "recommendation": BUNCH_ADVICE[cls]})
    return sorted(out, key=lambda x: (-x["risk_index"], x["time_gap_min"]))
