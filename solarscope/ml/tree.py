"""CART decision tree written from scratch (Gini / entropy / classification error, sample weights)."""
import numpy as np

from .base import Classifier, register


class Node:
    __slots__ = ("feature", "threshold", "left", "right", "value", "samples", "impurity", "depth", "id")

    def __init__(self, value, samples, impurity, depth):
        self.feature = -1
        self.threshold = 0.0
        self.left = self.right = None
        self.value = value          # class probability vector
        self.samples = samples
        self.impurity = impurity
        self.depth = depth
        self.id = 0

    @property
    def is_leaf(self):
        return self.left is None


def _impurity(counts, criterion):
    tot = counts.sum(-1, keepdims=True)
    p = counts / np.maximum(tot, 1e-12)
    if criterion == "entropy":
        with np.errstate(divide="ignore", invalid="ignore"):
            return -(np.where(p > 0, p * np.log2(p), 0)).sum(-1)
    if criterion == "error":
        return 1.0 - p.max(-1)
    return 1.0 - (p * p).sum(-1)


@register("Decision Tree", {
    "max_depth": ("int", 1, 30, 8),
    "min_samples_leaf": ("int", 1, 200, 5),
    "criterion": ("choice", ["gini", "entropy", "error"], "gini"),
})
class DecisionTree(Classifier):
    def __init__(self, max_depth=8, min_samples_leaf=5, criterion="gini", max_features=None, seed=0,
                 min_samples_split=2):
        self.max_depth = int(max_depth)
        self.min_samples_leaf = int(min_samples_leaf)
        self.min_samples_split = int(min_samples_split)
        self.criterion = criterion
        self.max_features = max_features
        self.rng = np.random.default_rng(seed)
        self.root = None

    def fit(self, X, y, sample_weight=None):
        X = np.asarray(X, float)
        y = np.asarray(y, int)
        self.n_features = X.shape[1]
        self.n_classes = int(max(y.max() + 1, 2))
        w = np.ones(len(y)) if sample_weight is None else np.asarray(sample_weight, float)
        Y = np.zeros((len(y), self.n_classes))
        Y[np.arange(len(y)), y] = 1.0
        self.importances_ = np.zeros(self.n_features)
        self._count = 0
        self.root = self._build(X, Y * w[:, None], w, 0)
        tot = self.importances_.sum()
        if tot > 0:
            self.importances_ /= tot
        return self

    def _leaf(self, Yw, depth):
        counts = Yw.sum(0)
        val = counts / max(counts.sum(), 1e-12)
        n = Node(val, len(Yw), float(_impurity(counts, self.criterion)), depth)
        n.id = self._count
        self._count += 1
        return n

    def _build(self, X, Yw, w, depth):
        node = self._leaf(Yw, depth)
        n = len(X)
        if depth >= self.max_depth or n < max(self.min_samples_split, 2 * self.min_samples_leaf) or node.impurity <= 1e-9:
            return node
        feats = np.arange(self.n_features)
        if self.max_features:
            k = self.max_features if isinstance(self.max_features, int) else max(1, int(np.sqrt(self.n_features)))
            feats = self.rng.choice(self.n_features, min(k, self.n_features), replace=False)
        total = Yw.sum(0)
        W = total.sum()
        best = (node.impurity - 1e-7, None, None)
        msl = self.min_samples_leaf
        for f in feats:
            order = np.argsort(X[:, f], kind="mergesort")
            xs = X[order, f]
            cum = np.cumsum(Yw[order], 0)[:-1]          # left counts for split after i
            pos = np.arange(1, n)                       # number of samples on the left
            valid = (xs[:-1] < xs[1:]) & (pos >= msl) & (n - pos >= msl)
            if not valid.any():
                continue
            cl = cum[valid]
            cr = total - cl
            wl = cl.sum(1)
            wr = cr.sum(1)
            imp = (wl * _impurity(cl, self.criterion) + wr * _impurity(cr, self.criterion)) / W
            j = int(np.argmin(imp))
            if imp[j] < best[0]:
                i = np.nonzero(valid)[0][j]
                best = (imp[j], f, 0.5 * (xs[i] + xs[i + 1]))
        if best[1] is None:
            return node
        _, f, thr = best
        self.importances_[f] += W * node.impurity - W * best[0]
        mask = X[:, f] <= thr
        node.feature, node.threshold = int(f), float(thr)
        node.left = self._build(X[mask], Yw[mask], w[mask], depth + 1)
        node.right = self._build(X[~mask], Yw[~mask], w[~mask], depth + 1)
        return node

    # ---- prediction
    def predict_proba(self, X):
        X = np.asarray(X, float)
        if len(X) == 1:                      # fast path used every frame while driving
            x, node = X[0], self.root
            while node.left is not None:
                node = node.left if x[node.feature] <= node.threshold else node.right
            return node.value[None].copy()
        out = np.zeros((len(X), self.n_classes))
        self._fill(self.root, X, np.arange(len(X)), out)
        return out

    def _fill(self, node, X, idx, out):
        if node.is_leaf or len(idx) == 0:
            out[idx] = node.value
            return
        m = X[idx, node.feature] <= node.threshold
        self._fill(node.left, X, idx[m], out)
        self._fill(node.right, X, idx[~m], out)

    def decision_path(self, x):
        path, node = [], self.root
        while True:
            path.append(node)
            if node.is_leaf:
                return path
            node = node.left if x[node.feature] <= node.threshold else node.right

    def depth(self):
        def d(n):
            return 0 if n.is_leaf else 1 + max(d(n.left), d(n.right))
        return d(self.root)

    def n_leaves(self):
        def c(n):
            return 1 if n.is_leaf else c(n.left) + c(n.right)
        return c(self.root)

    def explain(self, x):
        return {"kind": "tree", "path": self.decision_path(np.asarray(x, float))}

    def summary(self):
        return f"depth {self.depth()}, {self.n_leaves()} leaves"
