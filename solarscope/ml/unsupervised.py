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
