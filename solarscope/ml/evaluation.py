"""Metrics, splits, class balancing, confidence intervals, learning / validation curves."""
import time

import numpy as np


C = 2

# two-sided 95% Student-t critical values for df = 1..30
_T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145,
        2.131, 2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048,
        2.045, 2.042]


def t_crit(df):
    return _T95[df - 1] if 1 <= df <= 30 else 1.96


def mean_ci(values):
    v = np.asarray(values, float)
    if len(v) < 2:
        return float(v.mean()) if len(v) else 0.0, 0.0
    return float(v.mean()), float(t_crit(len(v) - 1) * v.std(ddof=1) / np.sqrt(len(v)))


def accuracy_ci(acc, n):
    """95% normal-approximation interval for an accuracy measured on n samples."""
    return 1.96 * np.sqrt(max(acc * (1 - acc), 1e-12) / max(n, 1))


def confusion(y, p):
    M = np.zeros((C, C), int)
    np.add.at(M, (y, p), 1)
    return M


def prf(M):
    tp = np.diag(M).astype(float)
    prec = tp / np.maximum(M.sum(0), 1)
    rec = tp / np.maximum(M.sum(1), 1)
    f1 = 2 * prec * rec / np.maximum(prec + rec, 1e-12)
    return prec, rec, f1


def split(n, val_frac=0.2, seed=0, y=None):
    """Stratified train / validation split."""
    rng = np.random.default_rng(seed)
    if y is None:
        idx = rng.permutation(n)
        k = int(n * val_frac)
        return idx[k:], idx[:k]
    tr, va = [], []
    for c in np.unique(y):
        ic = rng.permutation(np.nonzero(y == c)[0])
        k = int(round(len(ic) * val_frac))
        va.append(ic[:k])
        tr.append(ic[k:])
    return rng.permutation(np.concatenate(tr)), rng.permutation(np.concatenate(va))


def oversample(X, y, seed=0, cap=4.0):
    """Random oversampling of minority actions (up to `cap` times their size)."""
    rng = np.random.default_rng(seed)
    counts = np.bincount(y, minlength=C)
    target = counts.max()
    idx = [np.arange(len(y))]
    for c in range(C):
        if 0 < counts[c] < target:
            extra = min(target - counts[c], int(counts[c] * (cap - 1)))
            idx.append(rng.choice(np.nonzero(y == c)[0], extra))
    idx = np.concatenate(idx)
    return X[idx], y[idx]


def evaluate(model, X, y):
    p = model.predict(X)
    M = confusion(y, p)
    pr, rc, f1 = prf(M)
    acc = float((p == y).mean()) if len(y) else 0.0
    return {"acc": acc, "acc_ci": float(accuracy_ci(acc, len(y))), "confusion": M.tolist(),
            "precision": pr.tolist(), "recall": rc.tolist(), "f1": f1.tolist(),
            "macro_f1": float(f1[np.bincount(y, minlength=C) > 0].mean()) if len(y) else 0.0}


def train_eval(make, Xtr, ytr, Xva, yva):
    t0 = time.perf_counter()
    m = make().fit(Xtr, ytr)
    dt = time.perf_counter() - t0
    return m, float((m.predict(Xtr) == ytr).mean()), float((m.predict(Xva) == yva).mean()), dt


# ---------------------------------------------------------------- binary detection metrics
def binary_scores(y_true, y_pred):
    """Precision, recall, F1 and IoU for the positive (panel) class."""
    y_true = np.asarray(y_true).astype(bool).ravel()
    y_pred = np.asarray(y_pred).astype(bool).ravel()
    tp = float((y_true & y_pred).sum())
    fp = float((~y_true & y_pred).sum())
    fn = float((y_true & ~y_pred).sum())
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    iou = tp / (tp + fp + fn) if tp + fp + fn else 0.0
    return {"precision": p, "recall": r, "f1": f1, "iou": iou, "tp": tp, "fp": fp, "fn": fn}


def pr_curve(y_true, score, n=60):
    """Precision-recall pairs over thresholds; also returns the F1-best threshold."""
    y_true = np.asarray(y_true).astype(bool).ravel()
    score = np.asarray(score, float).ravel()
    ths = np.unique(np.quantile(score, np.linspace(0, 0.999, n)))
    out = []
    for t in ths:
        s = binary_scores(y_true, score >= t)
        out.append((float(t), s["precision"], s["recall"], s["f1"]))
    best = max(out, key=lambda r: r[3]) if out else (0.5, 0, 0, 0)
    return out, best[0]


def bootstrap_ci(values, n=1000, seed=0):
    """95% bootstrap interval of the mean (used across test scenes)."""
    v = np.asarray(values, float)
    if len(v) < 2:
        return (float(v.mean()) if len(v) else 0.0), 0.0, 0.0
    rng = np.random.default_rng(seed)
    means = rng.choice(v, (n, len(v))).mean(1)
    return float(v.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))
