"""Idling fuel and CO2 ESTIMATES from simulated idle time, using the assumptions in config.py."""
from backend import config as C


def fuel_l(idle_s, rate=C.BUS_IDLE_L_PER_H):
    return idle_s / 3600 * rate


def scenario(world):
    sig = sum(b.signal_idle_s for b in world.buses)
    stop = sum(b.stop_idle_s for b in world.buses)
    fuel = fuel_l(sig + stop)
    pax = sum(b.passenger_signal_wait_s for b in world.buses)
    return {"passenger_signal_wait_min": round(pax / 60, 1), "signal_idle_min": round(sig / 60, 2), "stop_idle_min": round(stop / 60, 2),
            "total_idle_min": round((sig + stop) / 60, 2), "fuel_l": round(fuel, 3),
            "co2_kg": round(fuel * C.DIESEL_KG_CO2_PER_L, 3)}


def cross_penalty(lost_s):
    veh_s = lost_s * C.CROSS_ARRIVAL_VEH_PER_S * C.CROSS_RED_S
    fuel = fuel_l(veh_s, C.CAR_IDLE_L_PER_H)
    return {"green_time_taken_s": round(lost_s), "vehicle_delay_min": round(veh_s / 60, 2),
            "fuel_l": round(fuel, 3), "co2_kg": round(fuel * C.PETROL_KG_CO2_PER_L, 3)}


def compare(conventional, smart):
    a, b = scenario(conventional), scenario(smart)
    pen = cross_penalty(smart.cross_green_lost_s)
    avoided = round(a["co2_kg"] - b["co2_kg"], 3)
    return {
        "conventional": a, "smartbus": b, "cross_street_penalty": pen,
        "bus_idle_min_avoided": round(a["total_idle_min"] - b["total_idle_min"], 2),
        "bus_fuel_l_avoided": round(a["fuel_l"] - b["fuel_l"], 3),
        "bus_co2_kg_avoided": avoided,
        "passenger_wait_min_avoided": round(a["passenger_signal_wait_min"] - b["passenger_signal_wait_min"], 1),
        "net_co2_kg_avoided": round(avoided - pen["co2_kg"], 3),
        "signal_idle_change_pct": round((b["signal_idle_min"] - a["signal_idle_min"]) / a["signal_idle_min"] * 100, 1)
        if a["signal_idle_min"] else 0.0,
    }


ASSUMPTIONS = [
    {"name": "Bus idle fuel rate", "value": f"{C.BUS_IDLE_L_PER_H} L/h", "source": "US DOE idling table: transit bus, 0.97 gal/h, no load"},
    {"name": "Diesel CO2 factor", "value": f"{C.DIESEL_KG_CO2_PER_L} kg/L", "source": "US EPA: 10.180 kg CO2 per gallon"},
    {"name": "Cross-street vehicle idle rate", "value": f"{C.CAR_IDLE_L_PER_H} L/h", "source": "Project assumption"},
    {"name": "Petrol CO2 factor", "value": f"{C.PETROL_KG_CO2_PER_L} kg/L", "source": "US EPA: 8.887 kg CO2 per gallon"},
    {"name": "Cross-street arrivals", "value": f"{C.CROSS_ARRIVAL_VEH_PER_S} vehicles/s", "source": "Project assumption"},
    {"name": "Cross queue build-up window", "value": f"{C.CROSS_RED_S} s", "source": "Project assumption"},
]
FORMULAS = [
    "Fuel (L) = idle seconds / 3600 x idle rate (L/h)",
    "CO2 (kg) = fuel (L) x CO2 factor (kg/L)",
    "Cross-street delay (vehicle-s) = green seconds taken x arrival rate x queue window",
    "Bus CO2 avoided = CO2 (conventional) - CO2 (SMARTBUS FLOW)",
    "Net CO2 avoided = bus CO2 avoided - cross-street penalty CO2",
]
LIMITS = [
    "Estimates from a simulation, not measured real-world savings.",
    "Only idling is modelled: acceleration, air-conditioning load and queue discharge are ignored.",
    "Both scenarios share traffic, demand and noise; results can be negative when priority shifts a bus into a later red.",
    "The cross-street penalty is a coarse queue approximation and is sensitive to its assumptions.",
]
