"""Central configuration. Every assumption used by the engines is documented here."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "datasets"
MODEL_DIR = ROOT / "backend" / "ml" / "artifacts"
DB_PATH = ROOT / "backend" / "database" / "smartbus.db"
FRONTEND_DIST = ROOT / "frontend" / "dist"

SEED = 42
SIM_START_S = 8 * 3600 + 30 * 60   # simulated clock starts 08:30
TICK_SIM_S = 20                    # simulated seconds advanced per tick
TICK_REAL_S = 1.5                  # wall-clock seconds between ticks
WARMUP_TICKS = 20                  # 30 simulated minutes before the dashboard opens

BUS_CAPACITY = 60
SCHEDULE_SPEED_KMH = 19.0          # timetable pace including stops and signals

# Signal plan (seconds). Order matters: truncating cross green leads to clearance, then bus green.
SIGNAL_PHASES = [("BUS_GREEN", 45), ("CLEARANCE", 5), ("PEDESTRIAN", 20),
                 ("CLEARANCE", 5), ("CROSS_GREEN", 40), ("CLEARANCE", 5)]
MIN_CROSS_GREEN_S = 20
PRIORITY_COOLDOWN_S = 240
PRIORITY_RANGE_KM = 0.35
MAX_EXTENSION_S = {"High": 15, "Moderate": 8}
MAX_TRUNCATION_S = {"High": 20, "Moderate": 10}

# Green Priority Score weights (sum = 100) and normalisation limits
WEIGHTS = {"delay": 30, "passengers": 25, "congestion": 15, "arrival_outlook": 15, "idling": 15}
NORM = {"delay_min": 8.0, "passengers": 50.0, "outlook_min": 10.0, "idle_s": 60.0}
HIGH_THRESHOLD = 65
MODERATE_THRESHOLD = 45
MIN_DELAY_MIN = 1.5
MIN_PASSENGERS = 5

# Emissions assumptions
BUS_IDLE_L_PER_H = 3.67     # 0.97 US gal/h, US DOE table of idling fuel use (transit bus, no load)
DIESEL_KG_CO2_PER_L = 2.689  # 10.180 kg per US gallon, US EPA
CAR_IDLE_L_PER_H = 0.6      # assumption for an average cross-street vehicle
PETROL_KG_CO2_PER_L = 2.348  # 8.887 kg per US gallon, US EPA
CROSS_ARRIVAL_VEH_PER_S = 0.1  # assumption: minor cross street, about 360 vehicles/hour
CROSS_RED_S = 80             # time a cross-street queue accumulates over
