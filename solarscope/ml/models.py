"""KNN, Gaussian Naive Bayes, softmax Logistic Regression, Bagging, Random Forest, AdaBoost
and the GA linear policy. All from scratch with NumPy."""
import numpy as np

from .base import Classifier, register, Standardizer, softmax
from .tree import DecisionTree

C = 2  # panel / not panel


@register("KNN", {
    "k": ("int", 1, 50, 7),
    "weights": ("choice", ["uniform", "distance"], "distance"),
})
class KNN(Classifier):
    def __init__(self, k=7, weights="distance"):
        self.k, self.weights = int(k), weights

    def fit(self, X, y, sample_weight=None):
        self.std = Standardizer().fit(X)
        self.X = self.std(np.asarray(X, float))
        self.y = np.asarray(y, int)
        return self

    def _neighbours(self, Xq):
        Z = self.std(np.asarray(Xq, float))
        k = min(self.k, len(self.X))
        out_i, out_d = [], []
        for s in range(0, len(Z), 256):
            q = Z[s:s + 256]
            d2 = (q * q).sum(1)[:, None] - 2 * q @ self.X.T + (self.X * self.X).sum(1)[None]
            idx = np.argpartition(d2, k - 1, axis=1)[:, :k]
            dd = np.take_along_axis(d2, idx, 1)
            o = np.argsort(dd, 1)
            out_i.append(np.take_along_axis(idx, o, 1))
            out_d.append(np.sqrt(np.maximum(np.take_along_axis(dd, o, 1), 0)))
        return np.vstack(out_i), np.vstack(out_d)

    def predict_proba(self, X):
        idx, d = self._neighbours(X)
        w = 1.0 / (d + 1e-3) if self.weights == "distance" else np.ones_like(d)
        P = np.zeros((len(idx), C))
        lab = self.y[idx]
        for c in range(C):
            P[:, c] = (w * (lab == c)).sum(1)
        return P / P.sum(1, keepdims=True)

    def explain(self, x):
        idx, d = self._neighbours(np.asarray(x, float)[None])
        lab = self.y[idx[0]]
        return {"kind": "knn", "idx": idx[0], "dist": d[0], "labels": lab,
                "votes": np.bincount(lab, minlength=C)}

    def summary(self):
        return f"k={self.k}, {len(self.X)} stored examples"


@register("Naive Bayes", {
    "var_smoothing": ("float", 1e-4, 0.5, 0.01),
})
class GaussianNB(Classifier):
    def __init__(self, var_smoothing=0.01):
        self.var_smoothing = float(var_smoothing)

    def fit(self, X, y, sample_weight=None):
        X = np.asarray(X, float)
        y = np.asarray(y, int)
        eps = self.var_smoothing * X.var(0).max()
        self.mu = np.zeros((C, X.shape[1]))
        self.var = np.ones((C, X.shape[1]))
        self.prior = np.full(C, 1e-9)
        for c in range(C):
            Xc = X[y == c]
            if len(Xc):
                self.mu[c] = Xc.mean(0)
                self.var[c] = Xc.var(0) + eps
                self.prior[c] = len(Xc) / len(X)
        self.var = np.maximum(self.var, eps + 1e-9)
        self.log_prior = np.log(self.prior)
        return self

    def feature_loglik(self, X):
        X = np.asarray(X, float)
        return -0.5 * (np.log(2 * np.pi * self.var)[None] + (X[:, None, :] - self.mu[None]) ** 2 / self.var[None])

    def predict_proba(self, X):
        ll = self.feature_loglik(X).sum(2) + self.log_prior[None]
        return softmax(ll)

    def explain(self, x):
        ll = self.feature_loglik(np.asarray(x, float)[None])[0]   # C x F
        return {"kind": "nb", "loglik": ll, "log_prior": self.log_prior}


@register("Logistic Regression", {
    "lr": ("float", 0.001, 2.0, 0.3),
    "epochs": ("int", 10, 3000, 400),
    "l2": ("float", 0.0, 1.0, 0.001),
})
class LogisticRegression(Classifier):
    """Multinomial (softmax) logistic regression = a generalised linear model."""

    def __init__(self, lr=0.3, epochs=400, l2=0.001):
        self.lr, self.epochs, self.l2 = float(lr), int(epochs), float(l2)

    def fit(self, X, y, sample_weight=None):
        X = np.asarray(X, float)
        y = np.asarray(y, int)
        self.std = Standardizer().fit(X)
        Z = self.std(X)
        n, F = Z.shape
        Y = np.zeros((n, C))
        Y[np.arange(n), y] = 1
        w = np.ones(n) if sample_weight is None else np.asarray(sample_weight, float)
        w = w / w.mean()
        self.W = np.zeros((F, C))
        self.b = np.zeros(C)
        self.loss_history = []
        for _ in range(self.epochs):
            P = softmax(Z @ self.W + self.b)
            G = (P - Y) * w[:, None] / n
            self.W -= self.lr * (Z.T @ G + self.l2 * self.W)
            self.b -= self.lr * G.sum(0)
            loss = -(w * np.log(P[np.arange(n), y] + 1e-12)).mean() + 0.5 * self.l2 * (self.W ** 2).sum()
            self.loss_history.append(float(loss))
        return self

    def predict_proba(self, X):
        return softmax(self.std(np.asarray(X, float)) @ self.W + self.b)

    def explain(self, x):
        z = self.std(np.asarray(x, float)[None])[0]
        return {"kind": "linear", "contrib": (z[:, None] * self.W).T, "bias": self.b}


class _Ensemble(Classifier):
    def predict_proba(self, X):
        X = np.asarray(X, float)
        if self.boost:
            S = np.zeros((len(X), C))
            for a, t in zip(self.alphas, self.trees):
                S[np.arange(len(X)), t.predict(X)] += a
            return S / np.maximum(S.sum(1, keepdims=True), 1e-12)
        return np.mean([t.predict_proba(X) for t in self.trees], 0)

    def explain(self, x):
        x = np.asarray(x, float)[None]
        votes = np.zeros(C)
        for i, t in enumerate(self.trees):
            votes[t.predict(x)[0]] += self.alphas[i] if self.boost else 1
        return {"kind": "votes", "votes": votes, "n": len(self.trees), "boost": self.boost}

    def importances(self):
        return np.mean([t.importances_ for t in self.trees], 0)


@register("Random Forest", {
    "n_trees": ("int", 2, 200, 40),
    "max_depth": ("int", 1, 30, 10),
    "min_samples_leaf": ("int", 1, 100, 3),
})
class RandomForest(_Ensemble):
    boost = False
    feature_bagging = True

    def __init__(self, n_trees=40, max_depth=10, min_samples_leaf=3, seed=0):
        self.n_trees, self.max_depth, self.msl, self.seed = int(n_trees), int(max_depth), int(min_samples_leaf), seed

    def fit(self, X, y, sample_weight=None):
        X = np.asarray(X, float)
        y = np.asarray(y, int)
        rng = np.random.default_rng(self.seed)
        self.trees = []
        for i in range(self.n_trees):
            b = rng.integers(0, len(X), len(X))           # bootstrap sample
            t = DecisionTree(self.max_depth, self.msl, "gini",
                             max_features="sqrt" if self.feature_bagging else None, seed=i + self.seed)
            self.trees.append(t.fit(X[b], y[b]))
        return self

    def summary(self):
        return f"{len(self.trees)} trees"


@register("Bagging", {
    "n_trees": ("int", 2, 200, 25),
    "max_depth": ("int", 1, 30, 10),
    "min_samples_leaf": ("int", 1, 100, 3),
})
class Bagging(RandomForest):
    feature_bagging = False

    def __init__(self, n_trees=25, max_depth=10, min_samples_leaf=3, seed=0):
        super().__init__(n_trees, max_depth, min_samples_leaf, seed)


@register("AdaBoost", {
    "n_estimators": ("int", 2, 300, 60),
    "max_depth": ("int", 1, 6, 2),
    "learning_rate": ("float", 0.05, 2.0, 0.8),
})
class AdaBoost(_Ensemble):
    """Multi-class AdaBoost (SAMME) with shallow trees."""
    boost = True

    def __init__(self, n_estimators=60, max_depth=2, learning_rate=0.8):
        self.n_estimators, self.max_depth, self.lr = int(n_estimators), int(max_depth), float(learning_rate)

    def fit(self, X, y, sample_weight=None):
        X = np.asarray(X, float)
        y = np.asarray(y, int)
        n = len(X)
        w = np.full(n, 1.0 / n)
        self.trees, self.alphas, self.errors = [], [], []
        for i in range(self.n_estimators):
            t = DecisionTree(self.max_depth, 1, "gini").fit(X, y, sample_weight=w * n)
            pred = t.predict(X)
            miss = pred != y
            err = float(np.clip((w * miss).sum() / w.sum(), 1e-10, 1 - 1e-10))
            if err >= 1 - 1.0 / C:
                break
            alpha = self.lr * (np.log((1 - err) / err) + np.log(C - 1))
            w = w * np.exp(alpha * miss)
            w /= w.sum()
            self.trees.append(t)
            self.alphas.append(alpha)
            self.errors.append(err)
        if not self.trees:
            self.trees, self.alphas = [t], [1.0]
        return self

    def summary(self):
        return f"{len(self.trees)} weighted stumps"
