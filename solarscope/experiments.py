"""Research experiments. Each one writes results/<name>.json; figures.py turns them into plots.

  E1  model comparison at native resolution                    (Units III-IV)
  E2  resolution study: how sharp must satellite imagery be?   (main research question)
  E3  real satellite imagery + transfer between sources
  E4  which features matter, and do they survive coarser pixels? (importance + ablation)
  E5  unsupervised K-means segmentation                        (Unit V)
  E6  few-click adaptation to a new source                     (human-in-the-loop)

Features for every (scene, resolution) are computed once, in parallel, and cached in cache/.
Run:  python -m solarscope.experiments [e1 e2 ...]
"""
import json
import pickle
import sys
import time

import numpy as np
from scipy import ndimage as ndi

from . import data as D
from .detect import prob_from_grid, clean_mask, object_scores, group_labels
from .features import prepare_many, NAMES, GROUPS, N_FEATURES
from .ml import tree, models  # noqa: F401  (registers the brains)
from .ml.base import make_model
from .ml.evaluation import binary_scores, pr_curve, bootstrap_ci
from .ml.unsupervised import KMeans, silhouette
from .paths import BASE

OUT = BASE / "results"
CACHE = BASE / "cache"
MODELS = ["Decision Tree", "KNN", "Naive Bayes", "Logistic Regression", "Bagging", "Random Forest", "AdaBoost"]
FAST = {"Random Forest": {"n_trees": 30, "max_depth": 14, "min_samples_leaf": 3},
        "Bagging": {"n_trees": 20, "max_depth": 14, "min_samples_leaf": 3},
        "Decision Tree": {"max_depth": 12, "min_samples_leaf": 10},
        "KNN": {"k": 15},
        "AdaBoost": {"n_estimators": 40, "max_depth": 3},
        "Logistic Regression": {"epochs": 300}}
GSDS = [0.30, 0.40, 0.50, 0.65, 0.80, 1.00, 1.20]
SIZE_BINS = [(0, 15, "small (<15 m²)"), (15, 60, "medium (15–60 m²)"), (60, 1e9, "large (>60 m²)")]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def save(name, obj):
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(obj, indent=1))
    log("saved", name)


# ------------------------------------------------------------------ data preparation (cached)
def splits(source, seed=0):
    scenes = {**D.DEMOS, **D.DATASETS}[source]()
    train = [s for s in scenes if s.split == "train"]
    test = [s for s in scenes if s.split == "test"]
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(train))
    k = max(1, len(train) // 5)
    return [train[i] for i in idx[k:]], [train[i] for i in idx[:k]], test, scenes[0].gsd


def prepared(source, gsd):
    """{'fit': [samples], 'val': [grids], 'test': [grids], 'native': gsd}  for one source at one resolution."""
    CACHE.mkdir(exist_ok=True)
    p = CACHE / f"{source}_{gsd:.2f}.pkl"
    if p.exists():
        with open(p, "rb") as f:
            return pickle.load(f)
    fit, val, test, native = splits(source)
    g = max(gsd, native)
    t0 = time.time()
    d = {"fit": prepare_many(fit, g, True), "val": prepare_many(val, g, False, max_points=80_000),
         "test": prepare_many(test, g, False, max_points=150_000), "native": native, "gsd": g}
    for part in ("val", "test"):
        for r in d[part]:
            r["grid"] = r["grid"].astype(np.float16)
    log(f"prepared {source} @ {g:.2f} m in {time.time()-t0:.0f}s")
    with open(p, "wb") as f:
        pickle.dump(d, f, protocol=4)
    return d


def xy(d, cols=None):
    X = np.vstack([r["X"] for r in d["fit"]])
    y = np.concatenate([r["y"] for r in d["fit"]])
    return (X if cols is None else X[:, cols]), y


KNN_STORE = 8000        # KNN compares every query with every stored example: keep both sides small


MAX_TRAIN = 200_000     # from-scratch trees are pure NumPy/Python: cap the training pixels (ratio preserved)


def fit(name, X, y, seed=0):
    if len(y) > MAX_TRAIN:
        idx = np.random.default_rng(seed).choice(len(y), MAX_TRAIN, replace=False)
        X, y = X[idx], y[idx]
    if name == "KNN" and len(y) > KNN_STORE:
        idx = np.random.default_rng(seed).choice(len(y), KNN_STORE, replace=False)
        X, y = X[idx], y[idx]
    return make_model(name, FAST.get(name)).fit(X, y)


def _thin(model):
    return 3 if getattr(model, "display_name", "") == "KNN" else 1


def grid_of(r, cols=None, thin=1):
    g = r["grid"][::thin, ::thin].astype(np.float32)
    return g if cols is None else g[..., cols]


THRESHOLDS = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.94, 0.97]


def balanced_score(tp, fp, fn, found, n_true, correct, n_pred):
    """Average of pixel F1 and installation F1 (pooled over tiles). Pixel F1 alone is dominated by a few
    huge solar farms; installation F1 alone ignores how well panel outlines are traced."""
    pf = 2 * tp / max(2 * tp + fp + fn, 1)
    r, p = found / max(n_true, 1), correct / max(n_pred, 1)
    of = 2 * p * r / (p + r) if p + r else 0.0
    return 0.5 * (pf + of), pf, of


def on_truth(r, pred, gsd):
    """The prediction and labels to score. For simulated coarse sensors the prediction is mapped back
    onto the original grid and scored against the ORIGINAL labels, so every resolution is judged on the
    same set of real installations."""
    if "mask_native" in r:
        m = r["mask_native"]
        iy = (np.arange(m.shape[0]) * pred.shape[0] / m.shape[0]).astype(int)
        ix = (np.arange(m.shape[1]) * pred.shape[1] / m.shape[1]).astype(int)
        return pred[iy][:, ix], m, r["native_gsd"]
    return pred, r["mask"], gsd


def tune_threshold(model, d, cols=None):
    """Model selection on the validation tiles: the threshold with the best balanced score."""
    gsd = d["gsd"]
    probs = [(prob_from_grid(model, grid_of(r, cols, _thin(model)), r["shape"]), r) for r in d["val"]]
    best, best_t = -1, 0.5
    for t in THRESHOLDS:
        acc = np.zeros(7)
        for prob, r in probs:
            pred, msk, g = on_truth(r, clean_mask(prob, gsd, t), gsd)
            s = binary_scores(msk, pred)
            o = object_scores(pred, msk, gsd=g)
            acc += [s["tp"], s["fp"], s["fn"], o["obj_recall"] * o["n_true"], o["n_true"],
                    o["obj_precision"] * o["n_pred"], o["n_pred"]]
        sc = balanced_score(*acc)[0]
        if sc > best:
            best, best_t = sc, t
    return best_t


def evaluate(model, d, threshold, cols=None, size_bins=False, keep_pr=False, part="test"):
    gsd = d["gsd"]
    per, tot = [], np.zeros(3)
    sizes = {b[2]: [0, 0] for b in SIZE_BINS}
    pr_y, pr_s = [], []
    for r in d[part]:
        prob = prob_from_grid(model, grid_of(r, cols, _thin(model)), r["shape"])
        pred, msk, g = on_truth(r, clean_mask(prob, gsd, threshold), gsd)
        s = binary_scores(msk, pred)
        s.update(object_scores(pred, msk, gsd=g))
        s["scene"] = r["name"]
        per.append(s)
        tot += [s["tp"], s["fp"], s["fn"]]
        if size_bins:
            lab, n = group_labels(msk, g)
            if n:
                idx = range(1, n + 1)
                areas = np.asarray(ndi.sum(msk, lab, idx)) * g * g
                hit = np.asarray(ndi.mean(pred, lab, idx)) >= 0.1
                for lo, hi, nm in SIZE_BINS:
                    sel = (areas >= lo) & (areas < hi)
                    sizes[nm][0] += int(hit[sel].sum())
                    sizes[nm][1] += int(sel.sum())
        if keep_pr:
            st = max(1, int(np.sqrt(r["mask"].size / 60_000)))
            pr_y.append(r["mask"][::st, ::st].ravel())
            pr_s.append(prob[::st, ::st].ravel())
    tp, fp, fn = tot
    P = tp / (tp + fp) if tp + fp else 0.0
    R = tp / (tp + fn) if tp + fn else 0.0
    pooled = {"precision": P, "recall": R, "f1": 2 * P * R / (P + R) if P + R else 0.0,
              "iou": tp / (tp + fp + fn) if tp + fp + fn else 0.0}
    wp = [s for s in per if s["n_true"] > 0]
    m, lo, hi = bootstrap_ci([s["f1"] for s in wp])
    found = sum(s["obj_recall"] * s["n_true"] for s in per)
    correct = sum(s["obj_precision"] * s["n_pred"] for s in per)
    n_true, n_pred = sum(s["n_true"] for s in per), sum(s["n_pred"] for s in per)
    bal, _, obj_f1 = balanced_score(tp, fp, fn, found, n_true, correct, n_pred)
    pooled["obj_recall"] = found / max(n_true, 1)
    pooled["obj_precision"] = correct / max(n_pred, 1)
    pooled["obj_f1"] = obj_f1
    pooled["balanced"] = bal
    res = {"pooled": pooled, "scene_f1_mean": m, "scene_f1_ci": [lo, hi],
           "obj_recall": float(np.mean([s["obj_recall"] for s in wp])) if wp else 0.0,
           "obj_precision": float(np.mean([s["obj_precision"] for s in per if s["n_pred"] > 0] or [0.0])),
           "threshold": threshold, "per_scene": per}
    if size_bins:
        res["size_recall"] = {k: (v[0] / v[1] if v[1] else None, v[1]) for k, v in sizes.items()}
    if keep_pr:
        res["pr_curve"], _ = pr_curve(np.concatenate(pr_y), np.concatenate(pr_s))
    return res


def slim(r):
    r = dict(r)
    r.pop("per_scene", None)
    return r


# ================================================================== E1 model comparison
def e1(source="connecticut"):
    d = prepared(source, D.DATASETS[source]()[0].gsd)
    X, y = xy(d)
    out = {"source": source, "gsd": d["gsd"], "n_train_pixels": int(len(y)), "n_fit_tiles": len(d["fit"]),
           "n_val_tiles": len(d["val"]), "n_test_tiles": len(d["test"]), "models": {}}
    for name in MODELS:
        t0 = time.time()
        m = fit(name, X, y)
        t_fit = time.time() - t0
        th = tune_threshold(m, d)
        r = evaluate(m, d, th, keep_pr=True)
        r["fit_seconds"] = t_fit
        r["train_acc"] = float((m.predict(X) == y).mean())
        out["models"][name] = r
        log(f"E1 {name:20s} F1={r['pooled']['f1']:.3f} instF1={r['pooled']['obj_f1']:.3f} IoU={r['pooled']['iou']:.3f} "
            f"objR={r['obj_recall']:.2f} objP={r['obj_precision']:.2f} th={th:.2f} fit={t_fit:.1f}s")
    save(f"e1_{source}", out)
    return out


# ================================================================== E2 resolution study
def e2(source="connecticut", models_=("Bagging", "Random Forest", "Decision Tree")):
    native = D.DATASETS[source]()[0].gsd
    gsds = [g for g in GSDS if g >= native - 0.011]
    out = {"source": source, "gsds": gsds, "matched": {}, "trained_fine": {}}
    fine = {}
    for gsd in gsds:
        d = prepared(source, gsd)
        X, y = xy(d)
        for name in models_:
            m = fit(name, X, y)
            th = tune_threshold(m, d)
            r = evaluate(m, d, th, size_bins=True)
            out["matched"].setdefault(name, []).append(slim(r))
            if gsd == gsds[0]:
                fine[name] = (m, th)
            log(f"E2 gsd={gsd:.2f} {name:20s} F1={r['pooled']['f1']:.3f} objR={r['obj_recall']:.2f} "
                f"sizes={ {k: (round(v[0], 2) if v[0] is not None else None) for k, v in r['size_recall'].items()} }")
        for name, (m, th) in fine.items():         # sensor mismatch: trained sharp, applied coarse
            r = evaluate(m, d, th)
            out["trained_fine"].setdefault(name, []).append(slim(r))
            log(f"E2 trained@{gsds[0]:.2f} tested@{gsd:.2f} {name:20s} F1={r['pooled']['f1']:.3f}")
        save(f"e2_{source}", out)
    return out


# ================================================================== E3 real satellite + transfer
def e3(model_name="Random Forest", reuse=True):
    """All source -> target pairs. With reuse=True, pairs already in results/e3_transfer.json are kept, so adding a
    new dataset only runs the new pairs."""
    avail = list(D.available())
    out = {"model": model_name, "within": {}, "transfer": {}}
    old = OUT / "e3_transfer.json"
    if reuse and old.exists():
        prev = json.loads(old.read_text())
        if prev.get("model") == model_name:
            out["within"].update(prev["within"])
            out["transfer"].update(prev["transfer"])
    for a in avail:
        ga = D.DATASETS[a]()[0].gsd
        for b in avail:
            if (a == b and a in out["within"]) or f"{a} → {b}" in out["transfer"]:
                continue
            gb = D.DATASETS[b]()[0].gsd
            g = max(ga, gb)                         # compare at the coarser of the two resolutions
            da, db = prepared(a, g), prepared(b, g)
            X, y = xy(da)
            m = fit(model_name, X, y)
            th = tune_threshold(m, da)
            r = slim(evaluate(m, db, th))
            r["gsd"] = g
            (out["within"] if a == b else out["transfer"])[a if a == b else f"{a} → {b}"] = r
            log(f"E3 {a} -> {b} @ {g:.2f} F1={r['pooled']['f1']:.3f}")
            save("e3_transfer", out)
    save("e3_transfer", out)
    return out


# ================================================================== E4 feature importance + ablation
def e4(source="connecticut", gsds=(0.30, 0.80)):
    out = {"features": NAMES, "groups": GROUPS, "by_gsd": {}}
    for gsd in gsds:
        d = prepared(source, gsd)
        X, y = xy(d)
        m = fit("Random Forest", X, y)
        th = tune_threshold(m, d)
        base = evaluate(m, d, th)["pooled"]["f1"]
        res = {"importance": m.importances().tolist(), "all_features_f1": base, "drop_group": {}, "only_group": {}}
        for g in sorted(set(GROUPS)):
            keep = [i for i, gg in enumerate(GROUPS) if gg != g]
            mm = fit("Random Forest", X[:, keep], y)
            res["drop_group"][g] = evaluate(mm, d, tune_threshold(mm, d, keep), cols=keep)["pooled"]["f1"]
            only = [i for i, gg in enumerate(GROUPS) if gg == g]
            mo = fit("Random Forest", X[:, only], y)
            res["only_group"][g] = evaluate(mo, d, tune_threshold(mo, d, only), cols=only)["pooled"]["f1"]
            log(f"E4 gsd={gsd} without {g}: {res['drop_group'][g]:.3f}  only {g}: {res['only_group'][g]:.3f}  all: {base:.3f}")
        out["by_gsd"][str(gsd)] = res
    save(f"e4_{source}", out)
    return out


# ================================================================== E5 K-means
def e5(source="connecticut", ks=(2, 3, 4, 5, 6, 7, 8, 10), k_best=6):
    d = prepared(source, D.DATASETS[source]()[0].gsd)
    tests = [r for r in d["test"] if r["mask"].any()][:15]
    rng = np.random.default_rng(0)
    pool = np.vstack([grid_of(r).reshape(-1, N_FEATURES)[rng.choice(r["grid"].shape[0] * r["grid"].shape[1], 1500,
                                                                     replace=False)] for r in tests])
    mu, sd = pool.mean(0), pool.std(0) + 1e-6
    Z = (pool - mu) / sd
    elbow, sil = [], []
    for k in (1,) + tuple(ks):
        km = KMeans(k, seed=1).fit(Z)
        elbow.append((k, km.inertia_))
        if k >= 2:
            sil.append((k, silhouette(Z, km.labels_, 1500)))
        log(f"E5 k={k} inertia={km.inertia_:.0f}")
    f1s = []
    for r in tests:
        G = (grid_of(r).reshape(-1, N_FEATURES) - mu) / sd
        km = KMeans(k_best, seed=1).fit(G[rng.choice(len(G), min(20000, len(G)), replace=False)])
        lab = km.predict(G).reshape(r["grid"].shape[:2])
        msk = r["mask"][::r["step"], ::r["step"]][:lab.shape[0], :lab.shape[1]]
        f1s.append(max(binary_scores(msk, lab == c)["f1"] for c in range(k_best)))
    out = {"elbow": elbow, "silhouette": sil, "k": k_best, "best_cluster_f1": f1s,
           "best_cluster_f1_mean": float(np.mean(f1s))}
    log(f"E5 best-cluster F1 mean={np.mean(f1s):.3f}")
    save(f"e5_{source}", out)
    return out


# ================================================================== E6 few-click adaptation
def e6(src="connecticut", dst=None, clicks=(0, 5, 10, 25, 50, 100, 200), model_name="Random Forest", repeats=3):
    avail = list(D.available())
    dst = dst or next((k for k in avail if k != src), None)
    if dst is None:
        log("E6 needs a second dataset; skipped")
        return None
    g = max(D.DATASETS[src]()[0].gsd, D.DATASETS[dst]()[0].gsd)
    ds, dd = prepared(src, g), prepared(dst, g)
    Xs, ys = xy(ds)
    Xd, yd = xy(dd)                  # the target's own labelled pixels = the pool of possible 'clicks'
    pos, neg = np.flatnonzero(yd == 1), np.flatnonzero(yd == 0)
    out = {"src": src, "dst": dst, "gsd": g, "clicks": list(clicks), "f1": [], "target_only_f1": None}
    for k in clicks:
        vals = []
        for rep in range(repeats if k else 1):
            rng = np.random.default_rng(rep)
            # each click labels a ~9-pixel patch; half the clicks on missed panels, half on false alarms
            kp, kn = min(k // 2, len(pos) // 9), min(k - k // 2, len(neg) // 9)
            sel = np.concatenate([rng.choice(pos, kp * 9, replace=False) if kp else np.array([], int),
                                  rng.choice(neg, kn * 9, replace=False) if kn else np.array([], int)])
            Xa = np.vstack([Xs, np.repeat(Xd[sel], 20, 0)]) if len(sel) else Xs
            ya = np.concatenate([ys, np.repeat(yd[sel], 20)]) if len(sel) else ys
            m = fit(model_name, Xa, ya)
            vals.append(evaluate(m, dd, 0.5)["pooled"]["f1"])
        out["f1"].append(float(np.mean(vals)))
        log(f"E6 {src}->{dst} clicks={k} F1={np.mean(vals):.3f}")
    m = fit(model_name, Xd, yd)
    out["target_only_f1"] = evaluate(m, dd, tune_threshold(m, dd))["pooled"]["f1"]
    save("e6_adaptation", out)
    return out


ALL = {"e1": e1, "e2": e2, "e3": e3, "e4": e4, "e5": e5, "e6": e6}

if __name__ == "__main__":
    for k in (sys.argv[1:] or list(ALL)):
        ALL[k]()
