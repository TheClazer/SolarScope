"""Train the from-scratch classifiers live, in seconds, on a small sample of real pixels (Connecticut, CC BY 4.0).

Training, validation and test pixels come from different photos, so the gap between the curves is real overfitting.
"""
import time
from functools import lru_cache

import numpy as np

from .features import NAMES
from .ml import models, tree  # noqa: F401
from .ml.base import make_model
from .paths import BASE

FILE = BASE / "assets" / "lab_pixels.npz"
MODELS = ["Decision Tree", "Random Forest", "AdaBoost", "KNN", "Logistic Regression", "Naive Bayes"]


def build(n_fit=16000, n_check=8000, seed=0):
    """Samples lab_pixels.npz from the experiments' feature cache:  python -m solarscope.livelab"""
    from . import experiments as E
    rng, d = np.random.default_rng(seed), E.prepared("connecticut", 0.30)

    def take(X, y, n):                              # one panel pixel for every three others, in every part
        a, b = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
        k = min(n // 4, len(a))
        i = rng.permutation(np.concatenate([rng.choice(a, k, False), rng.choice(b, 3 * k, False)]))
        return X[i].astype(np.float16), y[i].astype(np.uint8)

    def grids(rows):
        return (np.vstack([r["grid"].reshape(-1, len(NAMES)) for r in rows]),
                np.concatenate([r["mask"][::r["step"], ::r["step"]].ravel() for r in rows]).astype(int))
    # the 11 held-out photos, shared out so that validation and test never see the same photo
    rows = sorted(d["val"], key=lambda r: -int(r["mask"][::r["step"], ::r["step"]].sum()))
    (Xf, yf), (Xv, yv), (Xc, yc) = (take(*E.xy(d), n_fit), take(*grids(rows[1::2]), n_check), take(*grids(rows[::2]), n_check))
    np.savez_compressed(FILE, Xf=Xf, yf=yf, Xv=Xv, yv=yv, Xc=Xc, yc=yc)
    print(FILE, len(yf), len(yv), len(yc), FILE.stat().st_size // 1024, "KB")


@lru_cache(None)
def pixels():
    """Training, validation and test pixels, each from different photos: (X, y) three times."""
    z = np.load(FILE)
    return tuple((z["X" + k].astype(float), z["y" + k].astype(int)) for k in "fvc")


def scores(p, y):
    q = p >= 0.5
    tp, fp, fn = int((q & (y == 1)).sum()), int((q & (y == 0)).sum()), int((~q & (y == 1)).sum())
    P, R = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
    return {"tp": tp, "fp": fp, "fn": fn, "tn": int(len(y) - tp - fp - fn), "precision": P, "recall": R,
            "f1": 2 * tp / max(2 * tp + fp + fn, 1)}


def by_depth(trees, X, deepest):
    """Votes of the same trees stopped at every depth: every node keeps its class shares, so one fit gives the curve."""
    out = np.zeros((deepest + 1, len(X)))

    def walk(node, idx, d):
        out[d, idx] += node.value[1]
        if node.is_leaf or d == deepest:
            out[d + 1:, idx] += node.value[1]
            return
        left = X[idx, node.feature] <= node.threshold
        walk(node.left, idx[left], d + 1)
        walk(node.right, idx[~left], d + 1)
    for t in trees:
        walk(t.root, np.arange(len(X)), 0)
    return out / len(trees)


def leaves_by_depth(root, deepest):
    """(pixels, mistakes) of every leaf when the tree is cut off at each depth."""
    out = [[] for _ in range(deepest + 1)]

    def walk(n, d):
        leaf = (n.samples, n.samples * (1 - n.value.max()))
        out[d].append(leaf)
        if n.is_leaf:
            for k in range(d + 1, deepest + 1):
                out[k].append(leaf)
        elif d < deepest:
            walk(n.left, d + 1)
            walk(n.right, d + 1)
    walk(root, 0)
    return [np.array(v) for v in out]


def model_selection(tree_, F, V, C, yf, yv, yc):
    """How deep should the tree be? Four ways to decide, and the test error each choice leads to."""
    err = lambda p, y: float(((p >= .5) != y).mean())
    L = leaves_by_depth(tree_.root, 20)[1:]
    n, z = len(yf), 1.15                             # z for a 25% confidence level, as in C4.5
    e = [l[:, 1] / l[:, 0] for l in L]
    upper = [(q + z * z / (2 * l[:, 0]) + z * np.sqrt(q * (1 - q) / l[:, 0] + z * z / (4 * l[:, 0] ** 2)))
             / (1 + z * z / l[:, 0]) for q, l in zip(e, L)]
    ways = {"Training error only": [err(F[d], yf) for d in range(1, 21)],
            "Training error + leaf penalty": [err(F[d], yf) + 0.5 * len(L[d - 1]) / n for d in range(1, 21)],
            "Statistical upper bound": [float((u * l[:, 0]).sum() / n) for u, l in zip(upper, L)],
            "Validation set": [err(V[d], yv) for d in range(1, 21)]}
    out = []
    for name, v in ways.items():
        d = int(np.argmin(np.round(v, 6))) + 1
        out.append({"name": name, "depth": d, "leaves": len(L[d - 1]), "estimate": v[d - 1], "test": err(C[d], yc)})
    return out


def root_gains(X, y, criterion):
    """Impurity drop of the best single test on each attribute: what the root of the tree compares."""
    out = []
    for j in range(X.shape[1]):
        r = make_model("Decision Tree", {"max_depth": 1, "min_samples_leaf": 1, "criterion": criterion}).fit(X[:, [j]], y).root
        after = 0 if r.is_leaf else (r.left.samples * r.left.impurity + r.right.samples * r.right.impurity) / r.samples
        out.append(0.0 if r.is_leaf else float(r.impurity - after))
    return out


def drawing(root, names, deepest=4):
    """The top of a tree as nested dictionaries, for drawing it."""
    def node(n, d):
        out = {"n": int(n.samples), "p": float(n.value[1])}
        if not n.is_leaf and d < deepest:
            out |= {"test": names[n.feature], "cut": float(n.threshold), "yes": node(n.left, d + 1), "no": node(n.right, d + 1)}
        return out
    return node(root, 0)


def train(model="Decision Tree", depth=8, trees=30, examples=8000, clues=None, criterion="gini"):
    depth, trees = int(np.clip(depth, 1, 20)), int(np.clip(trees, 1, 60))
    examples = int(np.clip(examples, 200, 16000))
    if model not in MODELS:
        raise ValueError(f"Unknown classifier: {model}")
    if criterion not in ("gini", "entropy", "error"):
        raise ValueError(f"Unknown impurity measure: {criterion}")
    (Xf, yf), (Xv, yv), (Xc, yc) = pixels()
    cols = [NAMES.index(c) for c in clues] if clues else list(range(len(NAMES)))
    Xf, yf, Xv, Xc = Xf[:examples][:, cols], yf[:examples], Xv[:, cols], Xc[:, cols]
    params = {"Decision Tree": {"max_depth": 20, "min_samples_leaf": 1, "criterion": criterion},
              "Random Forest": {"n_trees": trees, "max_depth": 20, "min_samples_leaf": 1},
              "AdaBoost": {"n_estimators": trees, "max_depth": min(depth, 4)},
              "KNN": {"k": 15}}.get(model, {})
    t0 = time.time()
    m = make_model(model, params).fit(Xf, yf)
    out = {"model": model, "seconds": time.time() - t0, "examples": len(yf), "checked": len(yc), "curve": None}
    if model in ("Decision Tree", "Random Forest"):
        T = getattr(m, "trees", None) or [m]
        F, V, C = (by_depth(T, X, 20) for X in (Xf, Xv, Xc))
        out["curve"] = [{"depth": d, "train": scores(F[d], yf)["f1"], "check": scores(V[d], yv)["f1"],
                         "test": scores(C[d], yc)["f1"]} for d in range(1, 21)]
        pf, pc = F[depth], C[depth]
        out["tree"] = drawing(T[0].root, [NAMES[c] for c in cols], min(depth, 4))
        if model == "Decision Tree":
            out["selection"] = model_selection(m, F, V, C, yf, yv, yc)
            g = root_gains(Xf, yf, criterion)
            out["root"] = sorted(({"name": NAMES[c], "gain": v} for c, v in zip(cols, g)), key=lambda r: -r["gain"])[:6]
    else:
        pf, pc = m.predict_proba(Xf[:4000])[:, 1], m.predict_proba(Xc)[:, 1]
        yf = yf[:4000]
    out["train"], out["check"] = scores(pf, yf), scores(pc, yc)
    if len(cols) == 2:                              # two attributes: the whole decision can be drawn as a map
        lo, hi = np.percentile(np.vstack([Xf, Xc]), [1, 99], axis=0)
        n = 72
        gx, gy = np.meshgrid(np.linspace(lo[0], hi[0], n), np.linspace(hi[1], lo[1], n))
        Z = np.column_stack([gx.ravel(), gy.ravel()])
        p = by_depth(getattr(m, "trees", None) or [m], Z, 20)[depth] if out["curve"] else m.predict_proba(Z)[:, 1]
        s = np.random.default_rng(0).choice(len(yc), 500, replace=False)
        out["map"] = {"n": n, "p": p.round(2).tolist(), "points": [
            [float((Xc[i, 0] - lo[0]) / (hi[0] - lo[0])), float((Xc[i, 1] - lo[1]) / (hi[1] - lo[1])), int(yc[i])] for i in s]}
    return out


if __name__ == "__main__":
    build()
