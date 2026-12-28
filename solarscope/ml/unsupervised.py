"""K-means (with per-iteration history), silhouette score and PCA for 2-D views."""
import numpy as np


class KMeans:
    def __init__(self, k=4, max_iter=50, seed=0):
        self.k, self.max_iter, self.seed = int(k), int(max_iter), seed

    def fit(self, X):
        X = np.asarray(X, float)
        rng = np.random.default_rng(self.seed)
        # k-means++ initialisation
        cents = [X[rng.integers(len(X))]]
        for _ in range(1, self.k):
            d2 = np.min(((X[:, None] - np.array(cents)[None]) ** 2).sum(2), 1)
            p = d2 / d2.sum() if d2.sum() > 0 else None
            cents.append(X[rng.choice(len(X), p=p)])
        C = np.array(cents)
        self.history = []
        for _ in range(self.max_iter):
            d2 = ((X[:, None] - C[None]) ** 2).sum(2)
            lab = d2.argmin(1)
            self.history.append((C.copy(), lab.copy(), float(d2[np.arange(len(X)), lab].sum())))
            newC = np.array([X[lab == j].mean(0) if (lab == j).any() else C[j] for j in range(self.k)])
            if np.allclose(newC, C):
                break
            C = newC
        d2 = ((X[:, None] - C[None]) ** 2).sum(2)
        self.labels_ = d2.argmin(1)
        self.centroids = C
        self.inertia_ = float(d2[np.arange(len(X)), self.labels_].sum())
        self.history.append((C.copy(), self.labels_.copy(), self.inertia_))
        return self

    def predict(self, X):
        return ((np.asarray(X, float)[:, None] - self.centroids[None]) ** 2).sum(2).argmin(1)


def silhouette(X, labels, max_n=1500, seed=0):
    X = np.asarray(X, float)
    labels = np.asarray(labels)
    if len(np.unique(labels)) < 2:
        return 0.0
    if len(X) > max_n:
        idx = np.random.default_rng(seed).choice(len(X), max_n, replace=False)
        X, labels = X[idx], labels[idx]
    D = np.sqrt(np.maximum(((X[:, None] - X[None]) ** 2).sum(2), 0))
    s = np.zeros(len(X))
    ks = np.unique(labels)
    for i in range(len(X)):
        same = labels == labels[i]
        n_same = same.sum() - 1
        a = D[i, same].sum() / n_same if n_same > 0 else 0.0
        b = min(D[i, labels == k].mean() for k in ks if k != labels[i])
        s[i] = 0.0 if n_same == 0 else (b - a) / max(a, b, 1e-12)
    return float(s.mean())


class PCA:
    def __init__(self, n=2):
        self.n = n

    def fit(self, X):
        X = np.asarray(X, float)
        self.mu = X.mean(0)
        _, S, Vt = np.linalg.svd(X - self.mu, full_matrices=False)
        self.components = Vt[:self.n]
        var = S ** 2
        self.explained = var[:self.n] / var.sum()
        return self

    def transform(self, X):
        return (np.asarray(X, float) - self.mu) @ self.components.T

    def inverse(self, Z):
        return np.asarray(Z, float) @ self.components + self.mu


class BisectingKMeans(KMeans):
    """Start with one cluster and keep splitting the one with the largest SSE in two (ordinary 2-means)."""

    def __init__(self, k=4, trials=4, seed=0):
        super().__init__(k, seed=seed)
        self.trials = trials

    def fit(self, X):
        X = np.asarray(X, float)
        lab, C = np.zeros(len(X), int), X.mean(0)[None]
        sse = lambda: np.array([((X[lab == j] - C[j]) ** 2).sum() for j in range(len(C))])
        self.history = [(C.copy(), lab.copy(), float(sse().sum()))]
        while len(C) < self.k:
            j = int(sse().argmax())
            idx = np.flatnonzero(lab == j)
            if len(idx) < 2:
                break
            two = min((KMeans(2, seed=self.seed + t).fit(X[idx]) for t in range(self.trials)), key=lambda m: m.inertia_)
            lab[idx[two.labels_ == 1]] = len(C)
            C = np.vstack([C, two.centroids[1]])
            C[j] = two.centroids[0]
            self.history.append((C.copy(), lab.copy(), float(sse().sum())))
        self.centroids, self.labels_, self.inertia_ = C, lab, self.history[-1][2]
        return self


def validity(X, labels):
    """Unsupervised measures: cohesion (SSE inside clusters) and separation (SSB between them). They add up to TSS."""
    X, mu = np.asarray(X, float), np.mean(X, 0)
    sse = ssb = 0.0
    for j in np.unique(labels):
        G = X[labels == j]
        c = G.mean(0)
        sse += ((G - c) ** 2).sum()
        ssb += len(G) * ((c - mu) ** 2).sum()
    return {"cohesion": float(sse), "separation": float(ssb)}


def supervised_validity(labels, truth, k):
    """Supervised measures against known classes, per cluster: precision, recall, F1, entropy, and overall purity."""
    rows, n = [], len(labels)
    for j in range(k):
        m = labels == j
        size, pos = int(m.sum()), int((m & truth).sum())
        p, r = pos / max(size, 1), pos / max(int(truth.sum()), 1)
        q = np.array([p, 1 - p])
        rows.append({"cluster": j, "share": size / n, "precision": p, "recall": r,
                     "f1": 2 * p * r / (p + r) if p + r else 0.0,
                     "entropy": float(-(q[q > 0] * np.log2(q[q > 0])).sum()), "purity": max(p, 1 - p)})
    return rows
