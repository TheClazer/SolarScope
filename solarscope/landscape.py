"""f(x) for the hill-climbing screen: x is the vote threshold of the pixel forest, f(x) is the detector's score on the
Bengaluru validation chips (average of pixel F1 and installation F1).   python -m solarscope.landscape"""
import json

import numpy as np

from . import experiments as E
from .detect import clean_mask, object_scores, prob_from_grid
from .engine import train_detector
from .ml.evaluation import binary_scores
from .ml.search import hill_climb, random_restart, simulated_annealing

FILE = E.OUT / "threshold_rvce.json"


def build():
    m, d = train_detector("rvce", "Random Forest", 0.30).model, E.prepared("rvce", 0.30)
    P = [(prob_from_grid(m, r["grid"], r["shape"]), r["mask"]) for r in d["val"]]
    xs, fs = np.round(np.arange(0.02, 0.985, 0.01), 2), []
    for t in xs:
        a = np.zeros(7)
        for p, mask in P:
            q = clean_mask(p, 0.30, t)
            s, o = binary_scores(mask, q), object_scores(q, mask, gsd=0.30)
            a += [s["tp"], s["fp"], s["fn"], o["obj_recall"] * o["n_true"], o["n_true"],
                  o["obj_precision"] * o["n_pred"], o["n_pred"]]
        fs.append(float(E.balanced_score(*a)[0]))
    FILE.write_text(json.dumps({"x": xs.tolist(), "f": fs, "photos": len(P)}, indent=1))


def run(method="hill", start=0.1, step=1, seed=0):
    d = json.loads(FILE.read_text())
    x, n, f = d["x"], len(d["x"]), d["f"].__getitem__
    s, step, seed = int(np.argmin(np.abs(np.array(x) - float(start)))), int(np.clip(step, 1, 10)), int(seed) % 10000
    if method == "hill":
        paths = [hill_climb(f, s, n, step)]
    elif method == "restart":
        paths = random_restart(f, n, 6, step, seed)
    elif method == "anneal":
        paths = [simulated_annealing(f, s, n, step, seed=seed)]
    else:
        raise ValueError(f"Unknown search method: {method}")
    top = max((p[-1] if method != "anneal" else max(p, key=f) for p in paths), key=f)
    return {**d, "paths": paths, "found": top, "best": int(np.argmax(d["f"])), "looked": len({k for p in paths for k in p})}


if __name__ == "__main__":
    build()
    d = json.loads(FILE.read_text())
    print([round(v, 3) for v in d["f"]])
