"""Paired multi-seed experiment: conventional vs SMARTBUS FLOW over one simulated hour.
Run: python -m backend.ml.experiment"""
import json
import statistics as st
import tempfile
from pathlib import Path

from backend import config as C
from backend.ml.registry import Models
from backend.services import state
from backend.services.sustainability import compare
from backend.simulation.world import World


def run(seeds=range(100, 112), ticks=180):
    models = Models()
    rows = []
    for seed in seeds:
        with tempfile.TemporaryDirectory() as tmp:
            svc = state.SimulationService(db_path=Path(tmp) / "e.db", warmup=0, models=models)
            svc.conventional, svc.smart = World(seed=seed), World(seed=seed, policy=svc.policy)
            grants = 0
            for _ in range(ticks):
                svc.tick()
            grants = sum(d["granted"] for d in svc.repo.decisions(100000))
            r = compare(svc.conventional, svc.smart)
            rows.append({"seed": seed, "grants": grants,
                         "signal_idle_conventional_min": r["conventional"]["signal_idle_min"],
                         "signal_idle_smartbus_min": r["smartbus"]["signal_idle_min"],
                         "passenger_wait_min_avoided": r["passenger_wait_min_avoided"],
                         "cross_vehicle_delay_min": r["cross_street_penalty"]["vehicle_delay_min"],
                         "bus_co2_avoided_kg": r["bus_co2_kg_avoided"], "net_co2_avoided_kg": r["net_co2_kg_avoided"]})
            if hasattr(svc.repo, "db"):
                svc.repo.db.close()
            else:
                svc.repo.engine.dispose()
        print(rows[-1], flush=True)
    summary = {k: {"mean": round(st.mean(r[k] for r in rows), 3), "min": min(r[k] for r in rows),
                   "max": max(r[k] for r in rows)} for k in rows[0] if k != "seed"}
    result = {"label": "SIMULATED paired experiment", "runs": len(rows), "simulated_minutes": ticks * C.TICK_SIM_S // 60,
              "runs_with_positive_bus_co2_avoided": sum(r["bus_co2_avoided_kg"] > 0 for r in rows),
              "runs_with_positive_net_co2_avoided": sum(r["net_co2_avoided_kg"] > 0 for r in rows),
              "summary": summary,
              "sensitivity": [{"cross_arrival_veh_per_s": q, "mean_net_co2_avoided_kg": round(st.mean(
                  r["bus_co2_avoided_kg"] - (r["bus_co2_avoided_kg"] - r["net_co2_avoided_kg"]) * q / C.CROSS_ARRIVAL_VEH_PER_S
                  for r in rows), 3)} for q in (0.03, 0.05, 0.1, 0.15, 0.2)],
              "rows": rows}
    (C.DATA_DIR / "experiment_results.json").write_text(json.dumps(result, indent=2))
    print(json.dumps({"summary": summary, "sensitivity": result["sensitivity"], "bus+": result["runs_with_positive_bus_co2_avoided"], "net+": result["runs_with_positive_net_co2_avoided"]}, indent=1))


if __name__ == "__main__":
    run()
