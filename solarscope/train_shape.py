"""Trains and tests the shape stage:  python -m solarscope.train_shape connecticut|rvce

training images   3-fold: each image's blobs are proposed by a pixel forest that never saw that image
validation images choose the proposal threshold and the keep cut-off (nothing else)
test images       scored once, with the settings chosen above
"""
import json
import os
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from . import experiments as E
from . import shape as S
from .detect import clean_mask, object_scores, prob_from_grid
from .engine import CACHE, OBJECT_FILL, train_detector
from .features import feature_maps, grid_step
from .ml.evaluation import binary_scores

PROPOSE = {"connecticut": (0.4, 0.5, 0.6), "rvce": (0.3, 0.4, 0.5)}
CUTS = np.round(np.arange(0.1, 0.75, 0.05), 2)
GSD = 0.30


def votes(model, scene, gsd=GSD, max_points=150_000):
    img, mask = scene.resampled(gsd)
    F = feature_maps(img, gsd, threads=1)
    k = grid_step(*mask.shape, max_points)
    return img, mask, prob_from_grid(model, F[::k, ::k], mask.shape)


def _fold(args):
    """Blobs of one held-out fold, for every proposal threshold."""
    source, k, folds = args
    d = E.prepared(source, GSD)
    fit_scenes = {s.name: s for s in E.splits(source)[0]}
    names = [r["name"] for r in d["fit"]]
    train = [r for i, r in enumerate(d["fit"]) if i % folds != k]
    X, y = np.vstack([r["X"] for r in train]), np.concatenate([r["y"] for r in train])
    del d
    model = E.fit("Random Forest", X, y)
    out = {t: ([], []) for t in PROPOSE[source]}
    for i, n in enumerate(names):
        if i % folds == k:
            img, mask, p = votes(model, fit_scenes[n])
            for t in out:
                lab, F = S.blobs(img, p, GSD, S.propose(img, p, GSD, t, OBJECT_FILL.get(source)))
                out[t][0].append(F)
                out[t][1].append(S.truth(lab, len(F), mask))
            fit_scenes[n].unload()
    return out


def score(pairs):
    A = np.zeros(7)
    for pred, mask in pairs:
        s, o = binary_scores(mask, pred), object_scores(pred, mask, gsd=GSD)
        A += [s["tp"], s["fp"], s["fn"], o["obj_recall"] * o["n_true"], o["n_true"],
              o["obj_precision"] * o["n_pred"], o["n_pred"]]
    _, pf, of = E.balanced_score(*A)
    return {"pixel_f1": pf, "found": A[3] / max(A[4], 1), "correct": A[5] / max(A[6], 1), "installation_f1": of,
            "n_true": int(A[4]), "n_pred": int(A[6])}


def main(source):
    folds = 3
    det = train_detector(source, "Random Forest", GSD)
    fill = OBJECT_FILL.get(source)
    with ProcessPoolExecutor(int(os.environ.get("SOLAR_WORKERS", folds))) as ex:
        parts = list(ex.map(_fold, [(source, k, folds) for k in range(folds)]))
    _, val, test, _ = E.splits(source)
    V = [votes(det.model, s) for s in val]
    best = None
    for t in PROPOSE[source]:
        X = np.vstack([F for p in parts for F in p[t][0] if len(F)])
        y = np.concatenate([q for p in parts for q in p[t][1]])
        m = S.fit(X, y)
        B = []
        for img, mask, p in V:
            lab, F = S.blobs(img, p, GSD, S.propose(img, p, GSD, t, fill))
            B.append((lab, m.predict_proba(F)[:, 1] if len(F) else np.zeros(0), mask))
        for c in CUTS:
            r = score([(S.keep(lab, q, c), mask) for lab, q, mask in B])
            v = (r["pixel_f1"] + r["installation_f1"]) / 2
            if best is None or v > best["v"]:
                best = {"v": v, "propose": t, "cut": float(c), "model": m, "val": r, "blobs": len(y), "real": int(y.sum()), "X": X, "y": y}
        E.log(source, "propose", t, "blobs", len(y), "real", int(y.sum()), "best so far", best["propose"], best["cut"], best["val"])
    one, two, whole = [], [], []
    val_whole = score([(S.finish(img, p, lab, F, best['model'].predict_proba(F)[:, 1] if len(F) else np.zeros(0), best['cut'], GSD)[1], mask)
                       for img, mask, p in V for lab, F in [S.blobs(img, p, GSD, S.propose(img, p, GSD, best['propose'], fill))]])
    for s in test:
        img, mask, p = votes(det.model, s)
        base = S.propose(img, p, GSD, det.threshold, fill)
        lab, F = S.blobs(img, p, GSD, S.propose(img, p, GSD, best["propose"], fill))
        q = best["model"].predict_proba(F)[:, 1] if len(F) else np.zeros(0)
        one.append((base, mask))
        two.append((S.keep(lab, q, best["cut"]), mask))
        whole.append((S.finish(img, p, lab, F, q, best["cut"], GSD)[1], mask))
        s.unload()
    imp = np.mean([t.importances_ for t in best["model"].trees], 0)
    res = {"source": source, "folds": folds, "proposal_threshold": best["propose"], "cut": best["cut"],
           "training_blobs": best["blobs"], "training_blobs_real": best["real"], "validation": best["val"],
           "test_images": len(test), "test_one_stage": score(one), "test_two_stage": score(two), "validation_whole": val_whole, "test_whole": score(whole),
           "importance": dict(sorted(zip(S.SHAPE_FEATURES, imp.round(4).tolist()), key=lambda z: -z[1]))}
    (E.OUT / f"shape_{source}.json").write_text(json.dumps(res, indent=1))
    with open(CACHE / f"{source}_shape_{GSD:.2f}.pkl", "wb") as f:
        pickle.dump({"model": best["model"], "propose": best["propose"], "cut": best["cut"], "fill": fill,
                     "X": best["X"], "y": best["y"]}, f)
    E.log("TEST one stage", res["test_one_stage"])
    E.log("TEST two stage", res["test_two_stage"])
    E.log("TEST whole arrays", res["test_whole"])


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "2")
    main(sys.argv[1])
