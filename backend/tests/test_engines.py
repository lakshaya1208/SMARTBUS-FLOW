from backend import config as C
from backend.services import sustainability
from backend.services.priority import PriorityPolicy, decide, score
from backend.simulation.world import World


def args(**kw):
    base = dict(level="High", delay_min=6, outlook_late_min=6, passengers=40, phase="CROSS_GREEN", phase_elapsed=30,
                phase_remaining=10, arrive_s=10, expected_wait_s=15, emergency=False, cooldown_active=False,
                already_extended=False)
    base.update(kw)
    return base


def test_score_bounds_and_sum():
    low, level, _ = score(-5, 0, 0, -5, 0)
    assert (low, level) == (0, "Normal")
    high, level, factors = score(99, 99, 2, 99, 999)
    assert (high, level) == (100, "High")
    assert sum(f["points"] for f in factors) == 100


def test_safety_constraints():
    assert decide(**args())[0] == "EARLY_GREEN"
    assert decide(**args(phase="PEDESTRIAN"))[0] == "HOLD_PEDESTRIAN"
    assert decide(**args(phase="CLEARANCE"))[0] == "HOLD_CLEARANCE"
    assert decide(**args(phase_elapsed=5))[0] == "HOLD_MIN_GREEN"
    assert decide(**args(emergency=True))[0] == "DENY_EMERGENCY"
    assert decide(**args(cooldown_active=True))[0] == "DENY_COOLDOWN"


def test_priority_not_automatic():
    assert decide(**args(delay_min=0, outlook_late_min=0))[0] == "NO_PRIORITY"
    assert decide(**args(passengers=2))[0] == "NO_PRIORITY"
    assert decide(**args(level="Normal"))[0] == "NO_PRIORITY"


def test_extension_limit():
    a = args(phase="BUS_GREEN", phase_remaining=5, arrive_s=12)
    assert decide(**a)[:2] == ("EXTEND_GREEN", 10)
    assert decide(**{**a, "arrive_s": 60})[0] == "WAIT"


def test_signal_timing_never_unsafe_over_long_run():
    """Watch every signal for 3 simulated hours with priority enabled."""
    world = World(seed=7, policy=PriorityPolicy())
    run, last = {s: 0 for s in world.signals}, {s: g.name for s, g in world.signals.items()}
    seen_first, durations = set(), []
    for _ in range(3 * 3600):
        world.advance(1)
        for sid, g in world.signals.items():
            if g.name != last[sid]:
                if sid in seen_first:
                    durations.append((last[sid], run[sid]))
                seen_first.add(sid)
                run[sid], last[sid] = 0, g.name
            run[sid] += 1
    assert world.cross_green_lost_s > 0, "priority never acted, test would be vacuous"
    assert all(d >= 20 for n, d in durations if n == "PEDESTRIAN")
    assert all(d >= 5 for n, d in durations if n == "CLEARANCE")
    assert all(d >= C.MIN_CROSS_GREEN_S for n, d in durations if n == "CROSS_GREEN")
    assert all(45 <= d <= 45 + C.MAX_EXTENSION_S["High"] for n, d in durations if n == "BUS_GREEN")


def test_paired_worlds_identical_without_policy():
    a, b = World(seed=5), World(seed=5)
    a.advance(1800)
    b.advance(1800)
    assert sustainability.compare(a, b)["bus_co2_kg_avoided"] == 0
    assert [x.s for x in a.buses] == [x.s for x in b.buses]


def test_traffic_identical_with_policy():
    a, b = World(seed=5), World(seed=5, policy=PriorityPolicy())
    a.advance(1800)
    b.advance(1800)
    assert a.segments == b.segments and a.emergency_until == b.emergency_until


def test_buses_stay_valid():
    w = World(seed=9)
    for _ in range(100):
        w.advance(60)
        for bus in w.buses:
            assert 0 <= bus.passengers <= C.BUS_CAPACITY
            assert 0 <= bus.s < bus.route.cycle
    assert w.arrivals


def test_delay_resets_sensibly_at_terminus():
    """Regression: a full trip's elapsed time must not be carried over as delay."""
    w = World(seed=42)
    for _ in range(120):
        before = {b.id: (b.legs, b.delay_min) for b in w.buses}
        w.advance(30)
        for b in w.buses:
            if b.legs > before[b.id][0]:
                assert b.delay_min <= max(0, before[b.id][1]) + 2
