"""App-side engine: trains and caches detectors, analyses scenes, learns from user corrections."""
import pickle
from pathlib import Path

import numpy as np

from . import data as D
from .detect import probability_map, clean_mask, installations, object_scores, object_fill
from .features import feature_maps, sample_training, N_FEATURES
from .ml import tree, models  # noqa: F401
from .ml.base import make_model
from .ml.evaluation import binary_scores, pr_curve
from .ml.unsupervised import KMeans

from .paths import BASE
CACHE = BASE / "models"
APP_MODELS = ["Random Forest", "Decision Tree", "KNN", "Logistic Regression", "Naive Bayes", "AdaBoost", "Bagging"]
PARAMS = {"Random Forest": {"n_trees": 30, "max_depth": 14, "min_samples_leaf": 3},
          "Bagging": {"n_trees": 20, "max_depth": 14, "min_samples_leaf": 3},
          "Decision Tree": {"max_depth": 10, "min_samples_leaf": 10},
          "KNN": {"k": 15}, "AdaBoost": {"n_estimators": 40, "max_depth": 3},
          "Logistic Regression": {"epochs": 300}}
CORRECTION_WEIGHT = 25


class Detector:
    """A trained brain + its decision threshold + the training sample (for explanations)."""

    def __init__(self, name, model, threshold, X, y, gsd, source):
        self.name, self.model, self.threshold = name, model, threshold
        self.X, self.y, self.gsd, self.source = X, y, gsd, source
        self.corrections = []          # list of (features (n,F), label)

    def percentiles(self, f):
        """Where each feature value sits among the training pixels (0..1)."""
        return np.array([(self.X[:, i] < f[i]).mean() for i in range(len(f))])

    def retrain(self):
        Xs, ys = [self.X], [self.y]
        for F, lab in self.corrections:
            Xs.append(np.repeat(F, CORRECTION_WEIGHT, 0))
            ys.append(np.full(len(F) * CORRECTION_WEIGHT, lab))
        X, y = np.vstack(Xs), np.concatenate(ys)
        if self.name == "KNN" and len(y) > 30000:
            keep = np.random.default_rng(0).choice(len(y), 30000, replace=False)
            X, y = X[keep], y[keep]
        from . import experiments as E
        self.model = E.fit(self.name, X, y)


# object-based fill for sources whose arrays fill whole roofs; threshold chosen on that source's validation chips
OBJECT_FILL = {"rvce": 0.25}


def train_detector(source, name, gsd, report=None):
    key = f"{source}_{name.replace(' ', '')}_{gsd:.2f}.pkl"
    CACHE.mkdir(exist_ok=True)
    p = CACHE / key
    if p.exists():
        with open(p, "rb") as f:
            det = pickle.load(f)
        if source in OBJECT_FILL:
            det.obj_threshold = OBJECT_FILL[source]
        return det
    # same data, training and threshold selection as the experiments (shares their feature cache)
    from . import experiments as E
    if report:
        report(0, 3)
    d = E.prepared(source, gsd)
    X, y = E.xy(d)
    if report:
        report(1, 3)
    model = E.fit(name, X, y)
    if report:
        report(2, 3)
    th = E.tune_threshold(model, d)
    keep = np.random.default_rng(0).choice(len(y), min(len(y), 60_000), replace=False)
    det = Detector(name, model, th, X[keep], y[keep], gsd, source)
    if source in OBJECT_FILL:
        det.obj_threshold = OBJECT_FILL[source]
    with open(p, "wb") as f:
        pickle.dump(det, f)
    return det


class Analysis:
    """Everything the UI shows for one scene at one resolution."""

    def __init__(self, image, mask, gsd, det):
        self.image, self.truth, self.gsd, self.det = image, mask, gsd, det
        self.feats = feature_maps(image, gsd)
        self.update()
        self.segments = None

    def update(self):
        self.prob = probability_map(self.det.model, self.image, self.gsd, feats=self.feats)
        self.pred = clean_mask(self.prob, self.gsd, self.det.threshold)
        if getattr(self.det, "obj_threshold", None) is not None:      # object-based fill (Bengaluru detector)
            self.pred = object_fill(self.pred, self.prob, self.image, self.gsd, self.det.obj_threshold)
        self.installs = installations(self.pred, self.gsd, self.prob)
        self.scores = None
        if self.truth is not None and self.truth.any():
            s = binary_scores(self.truth, self.pred)
            s.update(object_scores(self.pred, self.truth, gsd=self.gsd))
            self.scores = s

    def kmeans(self, k=6):
        if self.segments is None:
            F = self.feats
            h, w = F.shape[:2]
            step = max(1, int(np.sqrt(h * w / 150_000)))
            sub = F[::step, ::step]
            Z = sub.reshape(-1, N_FEATURES)
            mu, sd = Z.mean(0), Z.std(0) + 1e-6
            Z = (Z - mu) / sd
            rng = np.random.default_rng(0)
            km = KMeans(k, seed=1).fit(Z[rng.choice(len(Z), min(15000, len(Z)), replace=False)])
            lab = km.predict(Z).reshape(sub.shape[:2])
            self.segments = np.kron(lab, np.ones((step, step), int))[:h, :w] if step > 1 else lab
            # which cluster looks most like the detected panels?
            self.panel_cluster = int(np.argmax([self.pred[self.segments == c].mean() if (self.segments == c).any() else 0
                                                for c in range(k)]))
        return self.segments

    def explain(self, x, y):
        f = self.feats[y, x]
        out = {"prob": float(self.prob[y, x]), "features": f, "pct": self.det.percentiles(f)}
        m = self.det.model
        if hasattr(m, "decision_path"):
            out["path"] = m.decision_path(f)
        return out

    def correct(self, x, y, label, radius_m=1.2):
        r = max(1, int(round(radius_m / self.gsd)))
        F = self.feats[max(0, y - r):y + r + 1, max(0, x - r):x + r + 1].reshape(-1, N_FEATURES)
        self.det.corrections.append((F, int(label)))
