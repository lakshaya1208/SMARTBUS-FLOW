"""Loads saved models, (re)training them if missing or built with another scikit-learn version."""
import json

import joblib
import pandas as pd
import sklearn

from backend import config as C
from backend.ml import datagen as D
from backend.ml.train import train_all


class Models:
    def __init__(self):
        path = C.MODEL_DIR / "metrics.json"
        names = ["eta", "congestion", "bunching"]
        stale = (not path.exists() or any(not (C.MODEL_DIR / f"{n}.joblib").exists() for n in names)
                 or json.loads(path.read_text()).get("sklearn_version") != sklearn.__version__)
        if stale:
            print("Training models on simulated data (first run only)...", flush=True)
            train_all()
        self.metrics = json.loads(path.read_text())
        self.eta_m, self.con_m, self.bun_m = (joblib.load(C.MODEL_DIR / f"{n}.joblib") for n in names)

    def eta(self, rows):
        return [float(v) for v in self.eta_m.predict(pd.DataFrame(rows, columns=D.ETA_FEATURES))]

    def _classify(self, model, rows, features):
        probs = model.predict_proba(pd.DataFrame(rows, columns=features))
        classes = list(model.classes_)
        out = []
        for p in probs:
            full = [float(p[classes.index(k)]) if k in classes else 0.0 for k in (0, 1, 2)]
            out.append((max(range(3), key=full.__getitem__), full))
        return out

    def congestion(self, rows):
        return self._classify(self.con_m, rows, D.CONGESTION_FEATURES)

    def bunching(self, rows):
        return self._classify(self.bun_m, rows, D.BUNCHING_FEATURES)
