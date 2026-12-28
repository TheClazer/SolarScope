"""K-means on a real satellite photo, live: the steps, how to choose K, and how good the clusters are."""
from functools import lru_cache

import numpy as np
from scipy import ndimage as ndi

from .ml.unsupervised import BisectingKMeans, KMeans, silhouette, supervised_validity, validity

COLOURS = np.array([[44, 101, 145], [255, 176, 0], [184, 64, 42], [111, 160, 110], [150, 120, 175], [120, 205, 215],
                    [235, 225, 200], [90, 75, 60]], np.uint8)
SIZE = 1000                                                  # 300 m at 0.30 m a pixel


@lru_cache(None)
def photo():
    from . import data as D
    s = [s for s in D.bengaluru() if s.split == "test"]
    if not s:
        raise ValueError("The RVCE photo is not on this computer, so clustering has nothing to work on.")
    img, mask = s[0].resampled(0.30)
    n = SIZE // 8                                            # the square with the most labelled panel
    small = ndi.uniform_filter(mask[::8, ::8].astype(np.float32), n)
    h, w = small.shape
    y, x = np.unravel_index(small[n // 2:h - n // 2, n // 2:w - n // 2].argmax(), (h - 2 * (n // 2), w - 2 * (n // 2)))
    img, mask = img[y * 8:y * 8 + SIZE, x * 8:x * 8 + SIZE], mask[y * 8:y * 8 + SIZE, x * 8:x * 8 + SIZE]
    A = np.stack([ndi.uniform_filter(img[..., c].astype(np.float32), 5) for c in range(3)], -1)
    idx = np.random.default_rng(0).choice(mask.size, 6000, replace=False)
    return img, mask, A, idx


@lru_cache(32)
def model(k, method, seed):
    A, idx = photo()[2:]
    return (BisectingKMeans if method == "bisecting" else KMeans)(k, seed=seed).fit(A.reshape(-1, 3)[idx])


@lru_cache(4)
def assign(k, method, seed, step):
    A = photo()[2]
    C = model(k, method, seed).history[step][0].astype(np.float32)
    return np.stack([((A - c) ** 2).sum(-1) for c in C]).argmin(0)


def picture(k, method, seed, step):
    lab = assign(k, method, seed, step)
    shade = photo()[0].mean(2, keepdims=True) / 255
    return (COLOURS[lab] * (.55 + .45 * shade)).astype(np.uint8)


@lru_cache(4)
def choose_k(method, seed):
    X = photo()[2].reshape(-1, 3)[photo()[3]]
    out = []
    for k in range(2, 9):
        m = model(k, method, seed)
        out.append({"k": k, "sse": m.inertia_, "silhouette": silhouette(X, m.labels_, 700)})
    return out


def run(k=4, method="kmeans", seed=0):
    k, seed = int(np.clip(k, 2, 8)), int(seed) % 1000
    if method not in ("kmeans", "bisecting"):
        raise ValueError(f"Unknown clustering method: {method}")
    img, mask, A, idx = photo()
    X, m = A.reshape(-1, 3)[idx], model(k, method, seed)
    order = np.argsort(m.labels_[:150], kind="stable")
    S = X[:150][order]
    D = np.sqrt(((S[:, None] - S[None]) ** 2).sum(2))
    last = len(m.history) - 1
    return {"k": k, "method": method, "seed": seed, "colours": COLOURS[:k], "panel_share": float(mask.mean()),
            "steps": [{"sse": h[2], "centroids": h[0]} for h in m.history],
            "points": np.round(X[:450]).astype(int), "labels": [h[1][:450] for h in m.history],
            "choose": choose_k(method, seed), "validity": validity(X, m.labels_),
            "clusters": supervised_validity(assign(k, method, seed, last).ravel(), mask.ravel(), k),
            "proximity": {"n": len(S), "s": np.round(1 - D / D.max(), 2).ravel()}}
