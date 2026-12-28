"""One scan of a satellite photo with the two-stage detector, plus everything needed to explain it."""
import pickle
from functools import lru_cache

import numpy as np
from scipy import ndimage as ndi

from . import explore as X
from . import shape as S
from .detect import KW_PER_M2, group_labels, probability_map
from .engine import CACHE, train_detector
from .features import GROUPS, NAMES, feature_maps

GSD = X.GSD
COMPASS = {"N": "north", "NE": "north-east", "E": "east", "SE": "south-east", "S": "south", "SW": "south-west",
           "W": "west", "NW": "north-west"}
UNITS_PER_KW_DAY = 4.0          # rule of thumb for India: 1 kW of rooftop solar makes about 4 units (kWh) a day


@lru_cache(None)
def shape_stage(source="rvce"):
    p = CACHE / f"{source}_shape_{GSD:.2f}.pkl"
    if not p.exists():
        raise FileNotFoundError(f"The shape model is missing. Run: python -m solarscope.train_shape {source}")
    with open(p, "rb") as f:
        return pickle.load(f)


def outline(mask, tol=1.2):
    """Boundary of one blob as a closed list of (x, y) pixel corners, simplified (Douglas-Peucker)."""
    m = np.pad(mask, 1)
    # walk the pixel edges with the blob on the right-hand side
    edges = {}
    for y, x in np.argwhere(m & ~np.roll(m, 1, 0)):
        edges.setdefault((x, y), []).append((x + 1, y))
    for y, x in np.argwhere(m & ~np.roll(m, -1, 1)):
        edges.setdefault((x + 1, y), []).append((x + 1, y + 1))
    for y, x in np.argwhere(m & ~np.roll(m, -1, 0)):
        edges.setdefault((x + 1, y + 1), []).append((x, y + 1))
    for y, x in np.argwhere(m & ~np.roll(m, 1, 1)):
        edges.setdefault((x, y + 1), []).append((x, y))
    best = []
    while edges:
        start = at = next(iter(edges))
        ring = [start]
        while True:
            nxt = edges[at].pop()
            if not edges[at]:
                del edges[at]
            at = nxt
            ring.append(at)
            if at == start:
                break
        if len(ring) > len(best):
            best = ring
    P = np.array(best, float) - 1

    def simplify(a, b):
        if b - a < 2:
            return []
        d, seg = P[b] - P[a], P[a + 1:b] - P[a]
        L = np.hypot(*d)
        dist = np.abs(d[0] * seg[:, 1] - d[1] * seg[:, 0]) / L if L else np.hypot(*seg.T)
        i = int(dist.argmax())
        return [] if dist[i] <= tol else simplify(a, a + 1 + i) + [a + 1 + i] + simplify(a + 1 + i, b)

    mid = len(P) // 2
    idx = [0] + simplify(0, mid) + [mid] + simplify(mid, len(P) - 1) + [len(P) - 1]
    return (P[idx] if len(idx) > 3 else P).round(1).tolist()      # a tiny blob keeps every corner


def reasons(f, stage, kept, k=3):
    """The shape measurements that most separate this blob from the other class, in plain numbers."""
    Xt, y = stage["X"], stage["y"]
    imp = np.mean([t.importances_ for t in stage["model"].trees], 0)
    real, not_real = np.median(Xt[y == 1], 0), np.median(Xt[y == 0], 0)
    spread = Xt.std(0) + 1e-9
    toward = (np.abs(f - not_real) - np.abs(f - real)) / spread * (1 if kept else -1) * imp
    show = lambda i, v: float(np.exp(v)) if S.SHAPE_FEATURES[i] == "Area" else float(v)       # stored as a logarithm
    return [{"name": S.SHAPE_FEATURES[i] + (" (m²)" if i == 0 else " (m)" if "side" in S.SHAPE_FEATURES[i] else ""),
             "value": show(i, f[i]), "panels": show(i, real[i]), "others": show(i, not_real[i])}
            for i in np.argsort(-toward)[:k] if toward[i] > 0]


class Scan:
    def __init__(self, image, lat, lon, name="", meta=None, say=lambda t: None):
        self.image, self.lat, self.lon, self.name, self.meta = image, lat, lon, name, meta or {}
        det, st = train_detector("rvce", "Random Forest", GSD), shape_stage()
        self.det, self.stage = det, st
        say("Measuring 20 clues at every pixel")
        self.feats = feature_maps(image, GSD, threads=4)
        say("30 trees are voting on every pixel")
        self.prob = probability_map(det.model, image, GSD, feats=self.feats)
        say("Checking the shape of every blob")
        self.lab, self.F = S.blobs(image, self.prob, GSD, S.propose(image, self.prob, GSD, st["propose"], st["fill"]))
        self.votes = st["model"].predict_proba(self.F)[:, 1] if len(self.F) else np.zeros(0)
        self.cut = st["cut"]
        self.fixed = {}                                     # blob number -> True / False, set by the person
        self.build()

    def build(self):
        """Settle which blobs are panels, complete their outlines, and group rows within 3 m into arrays."""
        self.keep, mask = S.finish(self.image, self.prob, self.lab, self.F, self.votes, self.cut, GSD, self.fixed)
        grp, n = group_labels(mask, GSD)
        gray = self.image.astype(np.float32).mean(2)
        calm = ndi.uniform_filter(self.prob, 5)
        self.arrays, self.rejected = [], []
        where = ndi.find_objects(self.lab)
        for g in range(1, n + 1):
            m = grp == g
            ids = [int(i) - 1 for i in np.unique(self.lab[m]) if i and self.keep[i - 1]]
            if not ids:
                continue
            area = float(m.sum() * GSD * GSD)
            yy, xx = np.nonzero(m)
            face = X.facing(gray, m, self.lat) if area >= 20 else None
            main = max(ids, key=lambda i: self.F[i, 0])
            kw = area * KW_PER_M2
            top = int(np.where(m, calm, -1).argmax())
            self.arrays.append({
                "id": g, "blobs": ids, "area": area, "kw": kw, "units": kw * UNITS_PER_KW_DAY * 365,
                "vote": float(np.average(self.votes[ids], weights=np.exp(self.F[ids, 0]))),
                "facing": None if face is None else {"bearing": float(face[0]), "name": COMPASS.get(face[1], face[1])},
                "peak": [top % m.shape[1], top // m.shape[1]], "centre": [float(xx.mean()), float(yy.mean())],
                "bbox": [int(xx.min()), int(yy.min()), int(xx.max()) + 1, int(yy.max()) + 1],
                "rings": self._rings(m, xx.min(), yy.min(), xx.max(), yy.max()),
                "why": reasons(self.F[main], self.stage, True), "fixed": any(i in self.fixed for i in ids)})
        self.arrays.sort(key=lambda a: -a["area"])
        for i in np.flatnonzero(~self.keep):
            if mask[where[i]][self.lab[where[i]] == i + 1].mean() > .5:
                continue                                    # now part of a completed array
            self.rejected.append({"blob": int(i), "area": float(np.exp(self.F[i, 0])), "vote": float(self.votes[i]),
                                  "rings": [self._ring(where, i)], "why": reasons(self.F[i], self.stage, False)})
        self.mask = mask

    def _ring(self, where, i):
        sl = where[i]
        return [[x + sl[1].start, y + sl[0].start] for x, y in outline(self.lab[sl] == i + 1)]

    @staticmethod
    def _rings(m, x0, y0, x1, y1):
        part, _ = ndi.label(m[y0:y1 + 1, x0:x1 + 1])
        return [[[x + sl[1].start + int(x0), y + sl[0].start + int(y0)] for x, y in outline(part[sl] == i + 1)]
                for i, sl in enumerate(ndi.find_objects(part))]

    def corners(self):
        """[lon, lat] of the photo's corners: top left, top right, bottom right, bottom left."""
        cx, cy = X.lonlat_to_xy(self.lat, self.lon)
        h = X.SIZE_M / 2 / X.tile_gsd(self.lat) / 256
        n = 2 ** X.Z

        def geo(x, y):
            return [x / n * 360 - 180, float(np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * y / n)))))]
        return [geo(cx - h, cy - h), geo(cx + h, cy - h), geo(cx + h, cy + h), geo(cx - h, cy + h)]

    def summary(self):
        return {"name": self.name, "lat": self.lat, "lon": self.lon, "size": self.image.shape[1], "corners": self.corners(),
                "captured": self.meta.get("captured"), "arrays": self.arrays, "rejected": self.rejected, "cut": self.cut,
                "proposed": len(self.votes), "votes": self.votes.round(3), "pixels": int(self.prob.size)}

    def pixel(self, x, y):
        """Everything the first forest did at one pixel: 20 clues, 30 votes, and one tree's questions."""
        f = self.feats[y, x]
        m, Xt, yt = self.det.model, self.det.X, self.det.y
        votes = [float(t.predict_proba(f[None])[0, 1]) for t in m.trees]
        p = float(np.mean(votes))
        t = int(np.argmin(np.abs(np.array(votes) - p)))      # the most typical tree
        path = []
        nodes = m.trees[t].decision_path(np.asarray(f, float))
        for a, b in zip(nodes, nodes[1:]):
            path.append({"clue": NAMES[a.feature], "yes": b is a.left, "value": float(f[a.feature]),
                         "cut": float(a.threshold), "panel": float(b.value[1])})
        b = int(self.lab[y, x]) - 1
        clues = [{"name": NAMES[i], "group": GROUPS[i], "pct": float((Xt[:, i] < f[i]).mean()),
                  "panel": float((Xt[:, i] < np.median(Xt[yt == 1, i])).mean()),
                  "other": float((Xt[:, i] < np.median(Xt[yt == 0, i])).mean())} for i in range(len(NAMES))]
        out = {"x": x, "y": y, "vote": p, "threshold": self.stage["propose"], "trees": votes, "tree": t, "path": path,
               "leaf": float(nodes[-1].value[1]), "clues": clues, "blob": None, "added": bool(b < 0 and self.mask[y, x])}
        if b >= 0:
            kept = bool(self.keep[b])
            out["blob"] = {"id": b, "vote": float(self.votes[b]), "kept": kept, "cut": self.cut,
                           "neighbour": kept and b not in self.fixed and self.votes[b] < self.cut,
                           "trees": [float(q.predict_proba(self.F[b][None])[0, 1]) for q in self.stage["model"].trees],
                           "why": reasons(self.F[b], self.stage, kept, 4)}
        return out

    def layer(self, name):
        """What the forest sees: one clue, or its votes, as a picture (H, W, 4)."""
        a = self.prob if name == "votes" else self.feats[..., NAMES.index(name)]
        lo, hi = (0, 1) if name == "votes" else np.percentile(a, [2, 98])
        v = np.clip((a - lo) / max(hi - lo, 1e-6), 0, 1)[..., None]
        stops = np.array([[18, 38, 63], [52, 104, 145], [150, 190, 205], [252, 211, 110], [255, 176, 0]], float)
        i = np.minimum((v[..., 0] * 4).astype(int), 3)
        c = stops[i] + (stops[i + 1] - stops[i]) * (v * 4 - i[..., None])
        return np.concatenate([c, np.full(v.shape, 255)], -1).astype(np.uint8)


def open_place(lat, lon, name="", say=lambda t: None):
    """Scan a place. Places opened before use the photo saved on this computer, so they work without internet."""
    if (X.place_dir(lat, lon) / "history.npz").exists():
        say("Opening the saved satellite photo")
        f = X.history(lat, lon)[-1]
        return Scan(f["image"], lat, lon, name, f, say)
    say("Fetching the newest satellite photo")
    img, meta = X.newest(lat, lon)
    return Scan(img, lat, lon, name, meta, say)
