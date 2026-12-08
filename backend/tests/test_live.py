import time

import pytest

from backend.ml.registry import Models
from backend.models.schemas import LivePositionIn
from backend.services.live import LiveError, LiveTracker


@pytest.fixture(scope="module")
def models():
    return Models()


def fix(lat, lon, t, **kw):
    return LivePositionIn(lat=lat, lon=lon, timestamp=t, **kw)


def test_ingest_speed_and_rejections(models, tmp_path):
    lt = LiveTracker(models, tmp_path / "log.csv")
    t0 = time.time() - 100
    lt.ingest(fix(12.84, 80.15, t0))
    s = lt.ingest(fix(12.8409, 80.15, t0 + 10))          # about 100 m in 10 s = about 36 km/h implied
    assert 10 < s["last"]["speed"] < 36 and s["status"] in ("stale", "live")
    with pytest.raises(LiveError):
        lt.ingest(fix(12.84, 80.15, t0 + 5))               # older fix
    with pytest.raises(LiveError):
        lt.ingest(fix(13.5, 80.15, t0 + 20))               # teleport
    with pytest.raises(LiveError):
        lt.ingest(fix(12.8409, 80.15, t0 + 30, accuracy_m=500))
    assert (tmp_path / "log.csv").read_text().count("\n") == 3   # header + 2 accepted


def test_prediction_and_validation(models, tmp_path):
    lt = LiveTracker(models, tmp_path / "log.csv")
    dest = (12.8500, 80.1500)
    lt.set_destination(*dest, "Test")
    t0 = time.time() - 600
    lat = 12.8400
    t = t0
    while lat < dest[0] - 0.0003:                          # drive north at about 10 m/s
        lt.ingest(fix(lat, 80.15, t, speed_kmh=36))
        lat += 0.0002 * 1.0
        t += 2
    s = lt.snapshot()
    assert s["latest_prediction"] and not s["arrived"] or s["arrived"]
    lt.ingest(fix(dest[0], dest[1], t + 2, speed_kmh=36))
    s = lt.snapshot()
    assert s["arrived"] and s["validation"] and s["validation"]["n"] >= 2
    assert all(r["actual_min"] >= 0 for r in s["validation"]["rows"])


def test_reset(models, tmp_path):
    lt = LiveTracker(models, tmp_path / "log.csv")
    lt.ingest(fix(12.84, 80.15, time.time()))
    lt.reset()
    assert lt.snapshot()["status"] == "no data"
