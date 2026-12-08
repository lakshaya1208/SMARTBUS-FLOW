"""Starlette adapter (FastAPI is built on Starlette). Used when FastAPI is not installed."""
import contextlib

from pydantic import BaseModel, ValidationError
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from backend import config as C
from backend.api import handlers as h
from backend.models import schemas as S

ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:8000", "http://127.0.0.1:8000"]


def dump(result):
    if isinstance(result, BaseModel):
        return result.model_dump(mode="json")
    return [dump(x) for x in result]


def create_app(service, autostart=True):
    def endpoint(fn):
        def view(request):
            try:
                return JSONResponse(dump(fn(request)))
            except h.NotFound as exc:
                return JSONResponse({"detail": str(exc)}, status_code=404)
        return view

    def guarded(fn):
        try:
            return JSONResponse(dump(fn()))
        except h.Forbidden as exc:
            return JSONResponse({"detail": str(exc)}, status_code=403)
        except h.Invalid as exc:
            return JSONResponse({"detail": str(exc)}, status_code=422)

    def post_body(model, fn):
        async def view(request):
            try:
                body = model(**(await request.json()))
            except ValidationError as exc:
                return JSONResponse({"detail": [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]}, status_code=422)
            except Exception:
                return JSONResponse({"detail": "Request body must be a JSON object"}, status_code=422)
            return guarded(lambda: fn(body, request.headers.get("x-live-token")))
        return view

    def live_reset(request):
        return guarded(lambda: h.live_reset(service, request.headers.get("x-live-token")))

    def live_csv(request):
        return PlainTextResponse(h.live_csv(service), media_type="text/csv",
                                 headers={"Content-Disposition": "attachment; filename=live_log.csv"})

    def priority(request):
        raw = request.query_params.get("limit", "30")
        if not raw.isdigit() or not 1 <= int(raw) <= 200:
            raise HTTPException(422, "limit must be an integer from 1 to 200")
        return h.priority(service, int(raw))

    table = [
        ("/api/health", lambda r: h.health(service, "Starlette")),
        ("/api/buses", lambda r: h.buses(service)),
        ("/api/buses/{bus_id}", lambda r: h.bus(service, r.path_params["bus_id"])),
        ("/api/routes", lambda r: h.routes(service)),
        ("/api/stops", lambda r: h.stops(service)),
        ("/api/predictions/eta", lambda r: h.eta(service)),
        ("/api/predictions/congestion", lambda r: h.congestion(service)),
        ("/api/predictions/bunching", lambda r: h.bunching(service)),
        ("/api/priority", priority),
        ("/api/sustainability", lambda r: h.sustainability_report(service)),
        ("/api/simulation/status", lambda r: h.sim_status(service)),
        ("/api/recommendations", lambda r: h.recommendations(service)),
    ]
    routes = [Route(p, endpoint(f), methods=["GET"]) for p, f in table]
    routes += [Route("/api/live", endpoint(lambda r: h.live_state(service)), methods=["GET"]),
               Route("/api/live/export.csv", live_csv, methods=["GET"]),
               Route("/api/live/position", post_body(S.LivePositionIn, lambda b, t: h.live_position(service, b, t)), methods=["POST"]),
               Route("/api/live/destination", post_body(S.LiveDestinationIn, lambda b, t: h.live_destination(service, b, t)), methods=["POST"]),
               Route("/api/live/reset", live_reset, methods=["POST"])]
    routes += [Route("/api/simulation/start", endpoint(lambda r: h.sim_start(service)), methods=["POST"]),
               Route("/api/simulation/stop", endpoint(lambda r: h.sim_stop(service)), methods=["POST"])]

    def api_missing(request):
        return JSONResponse({"detail": "Not found"}, status_code=404)

    routes.append(Route("/api/{rest:path}", api_missing))
    if C.FRONTEND_DIST.exists():
        routes.append(Mount("/", StaticFiles(directory=C.FRONTEND_DIST, html=True)))

    @contextlib.asynccontextmanager
    async def lifespan(app):
        if autostart:
            service.start()
        yield
        service.stop()

    async def http_error(request, exc):
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)

    return Starlette(routes=routes, lifespan=lifespan, exception_handlers={HTTPException: http_error},
                     middleware=[Middleware(CORSMiddleware, allow_origins=ORIGINS,
                                            allow_methods=["GET", "POST"], allow_headers=["*"])])
