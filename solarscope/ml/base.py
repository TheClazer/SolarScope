"""Common classifier interface + registry.

Every brain implements fit / predict_proba / explain. To add a new brain next semester
(e.g. a PyTorch MLP or CNN) subclass Classifier and decorate it with @register.
"""
import numpy as np

REGISTRY = {}      # display name -> (class, param schema)


def register(name, schema):
    def deco(cls):
        cls.display_name = name
        cls.schema = schema
        REGISTRY[name] = (cls, schema)
        return cls
    return deco


def default_params(name):
    return {k: v[-1] for k, v in REGISTRY[name][1].items()}


def make_model(name, params=None):
    cls, schema = REGISTRY[name]
    p = default_params(name)
    p.update(params or {})
    return cls(**p)


class Classifier:
    display_name = "Base"
    schema = {}
    n_classes = 2

    def fit(self, X, y, sample_weight=None):
        raise NotImplementedError

    def predict_proba(self, X):
        raise NotImplementedError

    def predict(self, X):
        return np.argmax(self.predict_proba(X), 1)

    def explain(self, x):
        return {"kind": "none"}

    def summary(self):
        return ""


class Standardizer:
    def fit(self, X):
        self.mu = X.mean(0)
        self.sd = X.std(0)
        self.sd[self.sd < 1e-6] = 1.0
        return self

    def __call__(self, X):
        return (X - self.mu) / self.sd


def softmax(z):
    z = z - z.max(-1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(-1, keepdims=True)
