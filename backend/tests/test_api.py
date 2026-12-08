"""End-to-end API tests against a real uvicorn server (works with FastAPI or Starlette)."""
import socket
import threading
import time

import pytest
import requests
import uvicorn

from backend.main import create_app
from backend.services.state import SimulationService


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    service = SimulationService(db_path=tmp_path_factory.mktemp("db") / "t.db", warmup=45)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(service, autostart=False), port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    yield f"http://127.0.0.1:{port}/api"
    server.should_exit = True
    thread.join(timeout=10)


@pytest.mark.parametrize("path", [
    "health", "buses", "buses/BUS-101", "routes", "stops", "predictions/eta", "predictions/congestion",
    "predictions/bunching", "priority", "sustainability", "simulation/status", "recommendations"])
def test_get(api, path):
    r = requests.get(f"{api}/{path}", timeout=10)
    assert r.status_code == 200, r.text
    assert r.json()


def test_content(api):
    buses = requests.get(f"{api}/buses", timeout=10).json()
    assert len(buses["buses"]) >= 5 and buses["data_label"] == "SIMULATED"
    assert len(requests.get(f"{api}/routes", timeout=10).json()) >= 3
    pr = requests.get(f"{api}/priority", timeout=10).json()
    for e in pr["evaluations"]:
        assert abs(sum(f["points"] for f in e["factors"]) - e["score"]) < 0.5


def test_errors(api):
    assert requests.get(f"{api}/buses/NOPE", timeout=10).status_code == 404
    assert requests.get(f"{api}/nothing", timeout=10).status_code == 404
    assert requests.get(f"{api}/priority?limit=0", timeout=10).status_code == 422
    assert requests.get(f"{api}/priority?limit=abc", timeout=10).status_code == 422
    assert requests.get(f"{api}/simulation/start", timeout=10).status_code in (404, 405)


def test_cors(api):
    r = requests.get(f"{api}/health", headers={"Origin": "http://localhost:5173"}, timeout=10)
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_start_stop(api):
    before = requests.get(f"{api}/simulation/status", timeout=10).json()
    assert requests.post(f"{api}/simulation/start", timeout=10).json()["changed"] is True
    assert requests.post(f"{api}/simulation/start", timeout=10).json()["changed"] is False
    time.sleep(3.5)
    after = requests.post(f"{api}/simulation/stop", timeout=10).json()
    assert after["status"]["running"] is False and after["status"]["ticks"] > before["ticks"]
    assert after["status"]["last_error"] is None
    time.sleep(2)
    assert requests.get(f"{api}/simulation/status", timeout=10).json()["ticks"] == after["status"]["ticks"]


def test_live_endpoints(api):
    import time as _t
    assert requests.get(f"{api}/live", timeout=10).json()["status"] == "no data"
    bad = requests.post(f"{api}/live/position", json={"lat": 999, "lon": 80}, timeout=10)
    assert bad.status_code == 422
    assert requests.post(f"{api}/live/position", data="nope", timeout=10).status_code == 422
    ok = requests.post(f"{api}/live/position", json={"lat": 12.84, "lon": 80.15, "timestamp": _t.time()}, timeout=10)
    assert ok.status_code == 200 and ok.json()["status"] == "live"
    d = requests.post(f"{api}/live/destination", json={"lat": 12.85, "lon": 80.15, "name": "X"}, timeout=10)
    assert d.json()["destination"]["name"] == "X"
    assert "timestamp,device" in requests.get(f"{api}/live/export.csv", timeout=10).text
    assert requests.post(f"{api}/live/reset", timeout=10).json()["status"] == "no data"
