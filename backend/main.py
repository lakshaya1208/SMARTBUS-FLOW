"""Application factory. Uses FastAPI when installed, otherwise the equivalent Starlette app."""
import importlib.util
import os

from backend.services.state import SimulationService


def create_app(service=None, autostart=True):
    service = service or SimulationService()
    use_fastapi = importlib.util.find_spec("fastapi") is not None and os.getenv("SMARTBUS_SERVER") != "starlette"
    if use_fastapi:
        from backend.api.fastapi_app import create_app as build
    else:
        from backend.api.starlette_app import create_app as build
    return build(service, autostart)
