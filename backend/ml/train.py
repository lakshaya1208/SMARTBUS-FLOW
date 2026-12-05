"""Train, evaluate and save the three Random Forest models.  Run: python -m backend.ml.train"""
import json

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, mean_absolute_error, mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from backend import config as C
from backend.ml import datagen as D

NOTE = "Evaluated on a held-out split of SIMULATED data. Not evidence of real-world accuracy."


def _pipe(model):
    return Pipeline([("impute", SimpleImputer(strategy="median")), ("model", model)])


def _clean(df):
    return df.drop_duplicates().replace([np.inf, -np.inf], np.nan).dropna()


def _importance(pipe, names):
    return {n: round(float(v), 4) for n, v in zip(names, pipe.named_steps["model"].feature_importances_)}


def _reg_scores(y, p):
    return {"mae": round(float(mean_absolute_error(y, p)), 3), "rmse": round(float(mean_squared_error(y, p) ** 0.5), 3)}


def _cls_scores(y, p):
    return {"accuracy": round(float(accuracy_score(y, p)), 4),
            "macro_f1": round(float(f1_score(y, p, average="macro")), 4)}


def train_eta():
    df = _clean(D.eta_dataset())
    df.to_csv(C.DATA_DIR / "eta_simulated.csv", index=False)
    X, y = df[D.ETA_FEATURES], df["eta_min"]
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=C.SEED)
    m = _pipe(RandomForestRegressor(n_estimators=80, min_samples_leaf=3, random_state=C.SEED, n_jobs=1)).fit(Xtr, ytr)
    naive = Xte["distance_km"] / Xte["speed_kmh"].clip(lower=5) * 60
    pace = float((ytr / Xtr["distance_km"]).median())
    metrics = {"train_rows": len(Xtr), "test_rows": len(Xte), "model": _reg_scores(yte, m.predict(Xte)),
               "baselines": {"distance / current speed": _reg_scores(yte, naive),
                             f"distance x median pace ({pace:.2f} min/km)": _reg_scores(yte, Xte["distance_km"] * pace)},
               "feature_importance": _importance(m, D.ETA_FEATURES), "note": NOTE}
    return m, metrics


def _train_classifier(df, features, target, filename, baseline_name, baseline_fn):
    df = _clean(df)
    df.to_csv(C.DATA_DIR / filename, index=False)
    Xtr, Xte, ytr, yte = train_test_split(df[features], df[target], test_size=0.2, random_state=C.SEED,
                                          stratify=df[target])
    m = _pipe(RandomForestClassifier(n_estimators=80, min_samples_leaf=4, random_state=C.SEED, n_jobs=1)).fit(Xtr, ytr)
    pred = m.predict(Xte)
    metrics = {"train_rows": len(Xtr), "test_rows": len(Xte), "model": _cls_scores(yte, pred),
               "baselines": {baseline_name: _cls_scores(yte, baseline_fn(Xte))},
               "confusion_matrix": confusion_matrix(yte, pred, labels=[0, 1, 2]).tolist(),
               "feature_importance": _importance(m, features), "note": NOTE}
    return m, metrics


def train_all(verbose=False):
    C.DATA_DIR.mkdir(exist_ok=True)
    C.MODEL_DIR.mkdir(parents=True, exist_ok=True)
    jobs = {
        "eta": train_eta,
        "congestion": lambda: _train_classifier(
            D.congestion_dataset(), D.CONGESTION_FEATURES, "level", "congestion_simulated.csv",
            "speed thresholds", lambda X: np.where(X["avg_speed"] > 29, 0, np.where(X["avg_speed"] > 19, 1, 2))),
        "bunching": lambda: _train_classifier(
            D.bunching_dataset(), D.BUNCHING_FEATURES, "risk", "bunching_simulated.csv",
            "current headway thresholds",
            lambda X: np.where(X["time_gap_min"] / X["scheduled_headway_min"] < 0.25, 2,
                               np.where(X["time_gap_min"] / X["scheduled_headway_min"] < 0.5, 1, 0))),
    }
    report = {"data_type": "SIMULATED", "sklearn_version": sklearn.__version__}
    for name, job in jobs.items():
        model, metrics = job()
        joblib.dump(model, C.MODEL_DIR / f"{name}.joblib", compress=3)
        report[name] = metrics
        if verbose:
            print(name, json.dumps({k: metrics[k] for k in ("model", "baselines")}, indent=1))
    (C.MODEL_DIR / "metrics.json").write_text(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    train_all(verbose=True)
