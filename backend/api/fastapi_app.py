"""FastAPI adapter. Used automatically when FastAPI is installed. Interactive docs at /docs."""
import contextlib

from fastapi import FastAPI, Header, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend import config as C
from backend.api import handlers as h
from backend.api.starlette_app import ORIGINS
from backend.models import schemas as S


def create_app(service, autostart=True):
    @contextlib.asynccontextmanager
    async def lifespan(app):
        if autostart:
            service.start()
        yield
        service.stop()

    app = FastAPI(title="SMARTBUS FLOW API (simulated data)", version="1.0", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["GET", "POST"], allow_headers=["*"])

    @app.get("/api/health", response_model=S.Health)
    def health():
        return h.health(service, "FastAPI")

    @app.get("/api/buses", response_model=S.BusList)
    def buses():
        return h.buses(service)

    @app.get("/api/buses/{bus_id}", response_model=S.Bus)
    def bus(bus_id: str):
        try:
            return h.bus(service, bus_id)
        except h.NotFound as exc:
            raise HTTPException(404, str(exc))

    @app.get("/api/routes", response_model=list[S.Route])
    def routes():
        return h.routes(service)

    @app.get("/api/stops", response_model=list[S.Stop])
    def stops():
        return h.stops(service)

    @app.get("/api/predictions/eta", response_model=S.EtaResponse)
    def eta():
        return h.eta(service)

    @app.get("/api/predictions/congestion", response_model=S.CongestionResponse)
    def congestion():
        return h.congestion(service)

    @app.get("/api/predictions/bunching", response_model=S.BunchingResponse)
    def bunching():
        return h.bunching(service)

    @app.get("/api/priority", response_model=S.PriorityResponse)
    def priority(limit: int = Query(30, ge=1, le=200)):
        return h.priority(service, limit)

    @app.get("/api/sustainability", response_model=S.SustainabilityResponse)
    def sustainability():
        return h.sustainability_report(service)

    @app.get("/api/simulation/status", response_model=S.SimStatus)
    def status():
        return h.sim_status(service)

    @app.post("/api/simulation/start", response_model=S.SimAction)
    def start():
        return h.sim_start(service)

    @app.post("/api/simulation/stop", response_model=S.SimAction)
    def stop():
        return h.sim_stop(service)

    @app.get("/api/recommendations", response_model=S.Recommendations)
    def recommendations():
        return h.recommendations(service)

    def _guard(fn):
        try:
            return fn()
        except h.Forbidden as exc:
            raise HTTPException(403, str(exc))
        except h.Invalid as exc:
            raise HTTPException(422, str(exc))

    @app.get("/api/live", response_model=S.LiveState)
    def live():
        return h.live_state(service)

    @app.get("/api/live/export.csv")
    def live_export():
        return Response(h.live_csv(service), media_type="text/csv",
                        headers={"Content-Disposition": "attachment; filename=live_log.csv"})

    @app.post("/api/live/position", response_model=S.LiveState)
    def live_position(body: S.LivePositionIn, x_live_token: str | None = Header(default=None)):
        return _guard(lambda: h.live_position(service, body, x_live_token))

    @app.post("/api/live/destination", response_model=S.LiveState)
    def live_destination(body: S.LiveDestinationIn, x_live_token: str | None = Header(default=None)):
        return _guard(lambda: h.live_destination(service, body, x_live_token))

    @app.post("/api/live/reset", response_model=S.LiveState)
    def live_reset(x_live_token: str | None = Header(default=None)):
        return _guard(lambda: h.live_reset(service, x_live_token))

    if C.FRONTEND_DIST.exists():
        app.mount("/", StaticFiles(directory=C.FRONTEND_DIST, html=True), name="frontend")
    return app
