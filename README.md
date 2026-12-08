# SMARTBUS FLOW - Intelligent & Sustainable Urban Mobility System

A simulation-based, passenger-aware and carbon-conscious bus priority platform.

> **All data is SIMULATED.** No real GPS hardware, no real traffic-signal control, no real-world deployment.
> Routes and coordinates around VIT Chennai are approximate samples, not official bus services.

## Run on Windows

1. Install Python 3.11 or newer (tick "Add Python to PATH").
2. Double-click `start_windows.bat`, or in PowerShell from this folder:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q backend/tests
.venv\Scripts\python run.py
```

3. Open http://127.0.0.1:8000. The first start trains the models (a few seconds) and simulates 30 minutes.

Node.js is **not** needed to run: the built dashboard is in `frontend/dist`.

## What was tested, and what was not

Built and tested on Linux, Python 3.13, with package installs unavailable.

| Part | Tested here | Included but not run |
|---|---|---|
| Web server | Starlette + Uvicorn | FastAPI adapter (`backend/api/fastapi_app.py`) |
| Storage | SQLite via `sqlite3` | SQLAlchemy repository (`backend/database/sqlalchemy_repo.py`) |
| Map | Built-in SVG schematic | Leaflet + OpenStreetMap, loaded from cdnjs when online |
| Front-end build | React 19, esbuild, Tailwind CSS 4 | Vite is not used |
| Charts / icons | Custom SVG charts, Lucide icons (via react-icons) | Recharts / Chart.js are not used |
| OS | Linux | Windows and `start_windows.bat` |

`requirements.txt` installs FastAPI and SQLAlchemy, which are then used automatically.
Run the tests first. If either adapter fails, fall back to the tested stack:

```powershell
$env:SMARTBUS_SERVER="starlette"; $env:SMARTBUS_DB="sqlite3"
```

(or install only `requirements-core.txt`). The System Information page shows which is active.
With FastAPI, interactive API docs are at `/docs`.

## Architecture

```
backend/
  main.py          app factory (FastAPI or Starlette)
  config.py        every weight, limit and emissions assumption
  api/             shared handlers + two thin adapters
  models/          Pydantic response models
  database/        SQLite storage (metrics, priority decisions)
  simulation/      network, traffic physics, buses and signals
  ml/              synthetic data, training, evaluation, paired experiment
  services/        predictions, Green Priority, sustainability, eco-driving
  tests/           engine and end-to-end API tests
frontend/src/      components, pages, layouts, services, hooks, assets
datasets/          simulated training CSVs and experiment results
```

Data flow: simulation -> ML models -> Green Priority Engine -> simulated signals -> API -> dashboard.
Two copies of the world run side by side with the same random seed. Only one applies priority.

## API

`GET /api/health`, `/api/buses`, `/api/buses/{bus_id}`, `/api/routes`, `/api/stops`,
`/api/predictions/eta`, `/api/predictions/congestion`, `/api/predictions/bunching`,
`/api/priority?limit=30`, `/api/sustainability`, `/api/simulation/status`, `/api/recommendations`;
`POST /api/simulation/start`, `/api/simulation/stop`.

## AIML modules (held-out split of SIMULATED data)

| Model | Random Forest | Baseline |
|---|---|---|
| ETA regression | MAE 2.51 min, RMSE 4.07 | distance x median pace: MAE 5.41, RMSE 8.78; distance / current speed: MAE 13.76, RMSE 28.51 |
| Congestion classification | accuracy 88.6 %, macro F1 0.889 | speed thresholds: 81.1 %, 0.816 |
| Bunching classification | accuracy 93.7 %, macro F1 0.879 | current-headway thresholds: 87.4 %, 0.756 |

* Preprocessing: duplicate/invalid row removal, median imputation, 80/20 split (stratified for classifiers).
* Retrain: `python -m backend.ml.train`. Exact figures may differ slightly with other library versions.
* Quote the median-pace baseline for ETA: dividing by instantaneous speed is a weak comparison.
* The data comes from formulas written for this project, so these scores show the models learned
  that synthetic world. They say nothing about real Chennai traffic.
* Bunching labels are the headway about 10 simulated minutes later, from a noisy generator.
  This generator is simpler than the live simulation and has not been validated against it.

## Green Priority Engine

Score (0-100) = delay 30 + passengers 25 + congestion 15 + predicted arrival lateness (from the ETA model) 15
+ expected red-light idling 15. Each factor is scaled to 0-1 and capped.
**High** >= 65, **Moderate** >= 45, otherwise **Normal**. Weights are design choices, not fitted values.

Actions: extend bus green (max 15 s High, 8 s Moderate) or end cross green early (max 20 s / 10 s),
decided within 350 m of a junction.

Constraints: pedestrian and clearance phases are never shortened; cross green keeps at least 20 s;
no change during a simulated emergency; 240 s cooldown per junction; no priority for buses that are
on time or nearly empty. A test watches every simulated signal for 3 hours to check the timing limits.

## Sustainability method

* Fuel = idle seconds / 3600 x rate; CO2 = fuel x factor.
* Bus idle rate 3.67 L/h (0.97 US gal/h, [US DOE](https://www.energy.gov/node/1017831)).
* Diesel 2.689 and petrol 2.348 kg CO2/L ([US EPA](https://www.epa.gov/energy/ghg-equivalencies-calculator-calculations-and-references)).
* Assumed: cross-street car idle 0.6 L/h, 0.1 vehicles/s, 80 s queue window.

### Paired experiment: 12 seeds x 60 simulated minutes

| Per run (mean) | Result |
|---|---|
| Bus idling at signals | 12.2 -> 7.2 bus-minutes (about 41 % lower) |
| Passenger waiting at red avoided | 190 passenger-minutes |
| Cross-street delay added | 30.5 vehicle-minutes |
| Bus CO2 avoided | 0.80 kg (positive in 12/12 runs) |
| **Net CO2 avoided after cross-street penalty** | **0.08 kg (positive in 6/12; range -0.65 to +1.15)** |

**Honest conclusion:** in this simulation priority clearly helps buses and passengers, but a net
emissions benefit is *not* established. Mean net CO2 is about +0.58 kg at 0.03 cross vehicles/s
and -0.63 kg at 0.2. Re-run with `python -m backend.ml.experiment`.

## Real Data mode (new)

The **Real Data** page shows a real device on the map, separate from the simulated fleet.

* Phone: open `/track.html` on the site's **https** address, allow location, press Start.
  Browsers block GPS on plain `http://` pages (except `localhost` on the same device), so for a phone use the deployed https site.
* Hardware: an ESP32 + GPS module can `POST` JSON to `/api/live/position`:
  `{"lat":12.84,"lon":80.15,"speed_kmh":20,"passengers":12,"timestamp":1765000000}`.
* Click the map to set a destination. The ETA model predicts the time to reach it, and after arrival the page
  compares each prediction with the real remaining time, next to a naive distance/speed baseline.
* Every accepted fix is logged to `datasets/live_log.csv` (download from the page). It contains location data: keep it private.
* Set the environment variable `SMARTBUS_LIVE_TOKEN` to require a token (header `X-Live-Token`) for writes.
* The ETA model was trained on simulated data, so expect large errors on real trips. Report that honestly.
* Not included: real passenger counting, real traffic data, retraining on real data, snapping to real roads.

## Eco-driving

Rule-based advisory messages only. They never ask a driver to speed or ignore signals.

## Changing the front end (needs Node.js 20+)

```powershell
cd frontend
npm install
npm run build      # or: npm run dev   (rebuilds on save; refresh the page)
```

## Limitations and next steps

* Straight-line route geometry, simplified two-direction signals, no road network or queue model.
* Bunching advice (holding a bus) is displayed but not applied inside the simulation.
* Possible extensions: choose priority by net person-delay or net CO2; validate on real open data;
  road-following geometry; Vite and Recharts if you prefer the original front-end toolchain.
