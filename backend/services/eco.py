"""Advisory eco-driving suggestions. Drivers must always follow road rules and judge safety."""


def suggestions(bus, evaluation, level_name):
    out = []
    near = evaluation["distance_m"] <= 400
    if bus.status == "at_signal" and bus.current_wait_s > 30:
        out.append("Waiting at a red signal: avoid revving; use engine idle-off only where safe and permitted by operator policy.")
    elif near and evaluation["expected_wait_s"] > 10:
        out.append(f"Red likely at {evaluation['signal_name']}: ease off early and approach smoothly rather than braking late.")
    elif near:
        out.append(f"Approaching {evaluation['signal_name']}: hold a steady, legal speed and stay ready to stop.")
    if level_name == "High":
        out.append("Congested stretch ahead: avoid unnecessary acceleration and keep a comfortable following distance.")
    if bus.status == "at_stop" and bus.hold > 40:
        out.append("Long boarding stop: avoid unnecessary idling where it is safe to do so.")
    if bus.delay_min > 3:
        out.append("Running late: do not make up time by speeding; report the delay to control.")
    if not out:
        out.append("Conditions are steady: gentle acceleration and anticipation keep fuel use down.")
    return out
