"""Framework-independent endpoint logic shared by the FastAPI and Starlette adapters."""
import json

from backend import config as C
from backend.models import schemas as S
from backend.services import sustainability
from backend.simulation.network import ROUTES, STOPS


class NotFound(Exception):
    pass


def health(svc, framework):
    return S.Health(status="ok" if not svc.last_error else "degraded", framework=framework,
                    database=svc.repo.backend, data_label="SIMULATED")


def buses(svc):
    s = svc.snapshot
    return S.BusList(sim_time=s["time"], summary=s["summary"], buses=s["buses"])


def bus(svc, bus_id):
    for b in svc.snapshot["buses"]:
        if b["id"] == bus_id.upper():
            return S.Bus(**b)
    raise NotFound(f"Bus '{bus_id}' not found")


def routes(svc):
    return [S.Route(id=r.id, name=r.name, color=r.color, length_km=round(r.length, 2), stop_ids=r.stop_ids,
                    coordinates=[list(c) for c in r.coords],
                    signals=[{"id": g["id"], "name": g["name"], "lat": r.position(g["d"])[0],
                              "lon": r.position(g["d"])[1]} for g in r.signals]) for r in ROUTES.values()]


def stops(svc):
    return [S.Stop(id=k, name=n, lat=a, lon=o, routes=[r.id for r in ROUTES.values() if k in r.stop_ids])
            for k, (n, a, o) in STOPS.items()]


def eta(svc):
    s = svc.snapshot
    log = s["eta_log"]
    live = None
    if log:
        live = {"arrivals": len(log),
                "model_mae_min": round(sum(abs(x["error_min"]) for x in log) / len(log), 2),
                "baseline_mae_min": round(sum(abs(x["baseline_min"] - x["actual_min"]) for x in log) / len(log), 2)}
    return S.EtaResponse(sim_time=s["time"], predictions=s["etas"], observed_arrivals=log[:12], live_error=live,
                         evaluation=svc.models.metrics["eta"])


def congestion(svc):
    s = svc.snapshot
    return S.CongestionResponse(sim_time=s["time"], segments=s["segments"], history=svc.repo.metrics(90),
                                evaluation=svc.models.metrics["congestion"])


def bunching(svc):
    s = svc.snapshot
    return S.BunchingResponse(sim_time=s["time"], pairs=s["bunching"], evaluation=svc.models.metrics["bunching"])


def priority(svc, limit=30):
    s = svc.snapshot
    return S.PriorityResponse(
        sim_time=s["time"], notice="Simulated recommendations only. No real traffic signal is controlled.",
        evaluations=s["evaluations"], decisions=svc.repo.decisions(limit)[::-1], signals=s["signals"],
        rules={"weights": C.WEIGHTS, "high_threshold": C.HIGH_THRESHOLD, "moderate_threshold": C.MODERATE_THRESHOLD,
               "range_m": int(C.PRIORITY_RANGE_KM * 1000), "max_extension_s": C.MAX_EXTENSION_S,
               "max_truncation_s": C.MAX_TRUNCATION_S,
               "constraints": [
                   "Pedestrian phase is never shortened.",
                   "Yellow and all-red clearance intervals are never shortened.",
                   f"Cross street always receives at least {C.MIN_CROSS_GREEN_S} s of green.",
                   "No change while a simulated emergency request is active at the junction.",
                   f"A junction cannot grant priority again for {C.PRIORITY_COOLDOWN_S} s.",
                   f"No priority for a bus less than {C.MIN_DELAY_MIN} min late (now and predicted) "
                   f"or with fewer than {C.MIN_PASSENGERS} passengers."]})


def sustainability_report(svc):
    s = svc.snapshot
    path = C.DATA_DIR / "experiment_results.json"
    return S.SustainabilityResponse(
        sim_time=s["time"], label="ESTIMATES from simulation - not measured real-world savings",
        comparison=s["sustainability"], history=svc.repo.metrics(180),
        experiment=json.loads(path.read_text()) if path.exists() else None,
        assumptions=sustainability.ASSUMPTIONS, formulas=sustainability.FORMULAS, limitations=sustainability.LIMITS)


def sim_status(svc):
    return S.SimStatus(**svc.status())


def sim_start(svc):
    changed = svc.start()
    return S.SimAction(changed=changed, status=sim_status(svc))


def sim_stop(svc):
    changed = svc.stop()
    return S.SimAction(changed=changed, status=sim_status(svc))


def recommendations(svc):
    return S.Recommendations(sim_time=svc.snapshot["time"], items=svc.recommendations())


# ---- real-data mode ----
class Forbidden(Exception):
    pass


class Invalid(Exception):
    pass


def _check_token(token):
    import os
    required = os.getenv("SMARTBUS_LIVE_TOKEN")
    if required and token != required:
        raise Forbidden("Missing or wrong live token")


def live_state(svc):
    return S.LiveState(**svc.live.snapshot())


def live_position(svc, body, token):
    from backend.services.live import LiveError
    _check_token(token)
    try:
        return S.LiveState(**svc.live.ingest(body))
    except LiveError as exc:
        raise Invalid(str(exc))


def live_destination(svc, body, token):
    _check_token(token)
    return S.LiveState(**svc.live.set_destination(body.lat, body.lon, body.name))


def live_reset(svc, token):
    _check_token(token)
    svc.live.reset()
    return S.LiveState(**svc.live.snapshot())


def live_csv(svc):
    return svc.live.csv_text()
