"""Hand-designed per-pixel features, computed at fixed GROUND scales (metres), so the same
feature means the same physical thing at 0.3 m and at 0.8 m resolution.

Groups (used in the ablation study):
  colour    what the surface looks like            panels: dark, low saturation, slightly blue
  texture   how much it varies locally             panels: fine regular grid of cells
  geometry  straight edges in one direction        panels: rectangular, aligned
  context   compared with the surroundings         panels: darker / bluer than the roof they sit on
"""
import os
import zlib
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor

import numpy as np
from scipy import ndimage as ndi

FINE_M = 1.2        # ground size of the fine window (about one panel module wide)
COARSE_M = 4.8      # ground size of the context window (a small roof section)

WIDE_M = 12.0       # ground size of the wide window (a whole roof / a block of panel rows)

FEATURES = [
    ("Red", "colour"), ("Green", "colour"), ("Blue", "colour"),
    ("Brightness", "colour"), ("Saturation", "colour"), ("Blueness", "colour"), ("Greenness", "colour"),
    ("Blue share", "colour"), ("Red share", "colour"),
    ("Local contrast", "texture"), ("Context contrast", "texture"), ("Fine detail", "texture"),
    ("Edge strength", "texture"), ("Colour variation", "texture"),
    ("Line alignment", "geometry"), ("Edge density", "geometry"),
    ("Darker than roof", "context"), ("Bluer than roof", "context"),
    ("Blue area nearby", "context"), ("Darker than block", "context"),
]
NAMES = [f[0] for f in FEATURES]
GROUPS = [f[1] for f in FEATURES]
N_FEATURES = len(FEATURES)
IDX_BRIGHT = NAMES.index("Brightness")
IDX_BLUE = NAMES.index("Blueness")


def _px(metres, gsd):
    return max(3, int(round(metres / gsd)) | 1)


def _maps(img, gsd):
    x = img.astype(np.float32) * np.float32(1 / 255)
    r, g, b = x[..., 0], x[..., 1], x[..., 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    sat = (mx - mn) / np.maximum(mx, 1e-3)
    blueness = b - 0.5 * (r + g)
    greenness = g - 0.5 * (r + b)
    wf, wc = _px(FINE_M, gsd), _px(COARSE_M, gsd)
    mean = lambda a, w: ndi.uniform_filter(a, w, mode="reflect")
    lum2 = lum * lum
    lum_f, lum_c = mean(lum, wf), mean(lum, wc)
    std_f = np.sqrt(np.maximum(mean(lum2, wf) - lum_f * lum_f, 0))
    std_c = np.sqrt(np.maximum(mean(lum2, wc) - lum_c * lum_c, 0))
    gx = ndi.sobel(lum, 1)
    gy = ndi.sobel(lum, 0)
    gmag = np.hypot(gx, gy)
    jxx, jyy, jxy = mean(gx * gx, wc), mean(gy * gy, wc), mean(gx * gy, wc)
    coherence = np.sqrt((jxx - jyy) ** 2 + 4 * jxy ** 2) / np.maximum(jxx + jyy, 1e-6)
    blue_f, blue_c = mean(blueness, wf), mean(blueness, wc)
    ww = _px(WIDE_M, gsd)
    tot = r + g + b + 0.03
    bshare, rshare = mean(b / tot, wf), mean(r / tot, wf)
    bvar = np.sqrt(np.maximum(mean(blueness * blueness, wf) - blue_f * blue_f, 0))
    feats = [
        mean(r, wf), mean(g, wf), mean(b, wf), lum_f, mean(sat, wf), blue_f, mean(greenness, wf),
        bshare, rshare,
        std_f, std_c, mean(np.abs(ndi.laplace(lum)), wf), mean(gmag, wf), bvar,
        coherence, mean((gmag > 0.25).astype(np.float32), wc),
        lum_c - lum_f, blue_f - blue_c,
        mean((blueness > 0.0).astype(np.float32), ww), mean(lum, ww) - lum_f,
    ]
    return np.stack(feats, -1).astype(np.float32)


def feature_maps(img, gsd, threads=None):
    """img (H,W,3) uint8 -> (H,W,F) float32. Large images are processed in overlapping bands in parallel."""
    h = img.shape[0]
    threads = threads or min(8, os.cpu_count() or 1)
    if h * img.shape[1] < 1_500_000 or threads < 2:
        return _maps(img, gsd)
    pad = 2 * _px(COARSE_M, gsd) + 4
    edges = np.linspace(0, h, threads + 1).astype(int)

    def band(i):
        a, b = edges[i], edges[i + 1]
        lo, hi = max(0, a - pad), min(h, b + pad)
        return _maps(img[lo:hi], gsd)[a - lo:a - lo + (b - a)]

    with ThreadPoolExecutor(threads) as ex:
        parts = list(ex.map(band, range(threads)))
    return np.concatenate(parts, 0)


def grid_step(h, w, max_points):
    return max(1, int(np.ceil(np.sqrt(h * w / max(max_points, 1)))))


def prepare_scene(scene, gsd, train, per_scene_pos=2500, neg_ratio=8, max_points=200_000, seed=0):
    """Everything later steps need from one scene at one resolution, computed once:
    a balanced training sample (train scenes) or a prediction grid + mask (test scenes)."""
    img, msk = scene.resampled(gsd)
    F = feature_maps(img, gsd, threads=2)
    out = {"name": scene.name, "split": scene.split, "gsd": gsd, "shape": msk.shape}
    if train:
        rng = np.random.default_rng(seed + zlib.crc32(scene.name.encode()) % 1000)
        flat = F.reshape(-1, F.shape[-1])
        pos = np.flatnonzero(msk)
        neg = np.flatnonzero(~msk)
        if len(pos):
            pos = rng.choice(pos, min(per_scene_pos, len(pos)), replace=False)
        n_neg = max(300, neg_ratio * max(len(pos), 100))
        # hard negatives: the darkest and the bluest non-panel pixels (roads, shadows, roofs, water, cars)
        dark = neg[flat[neg, IDX_BRIGHT] < np.quantile(flat[neg, IDX_BRIGHT], 0.15)]
        blue = neg[flat[neg, IDX_BLUE] > np.quantile(flat[neg, IDX_BLUE], 0.85)]
        hard = np.unique(np.concatenate([dark, blue]))
        # Bengaluru labels are AI-drafted and miss some panels, so its darkest unlabelled pixels are often panels
        k_hard = 0 if scene.source == "rvce" else min(len(hard), int(n_neg * 0.6))
        negs = np.concatenate([rng.choice(hard, k_hard, replace=False) if k_hard else np.array([], int),
                               rng.choice(neg, min(len(neg), n_neg - k_hard), replace=False)])
        idx = np.concatenate([pos, negs])
        out["X"] = flat[idx]
        out["y"] = np.concatenate([np.ones(len(pos), np.int64), np.zeros(len(negs), np.int64)])
    else:
        step = grid_step(*msk.shape, max_points)
        out["step"] = step
        out["grid"] = F[::step, ::step].copy()
        out["mask"] = msk
        if gsd > scene.gsd * 1.01:
            # always score against the ORIGINAL labels: coarsening the labels would silently drop the
            # smallest installations from the ground truth and flatter coarse imagery
            out["mask_native"] = scene.mask.copy()
            out["native_gsd"] = scene.gsd
    scene.unload()
    return out


def _prep(args):
    scene, gsd, train, kw = args
    return prepare_scene(scene, gsd, train, **kw)


def prepare_many(scenes, gsd, train, workers=None, report=None, **kw):
    workers = workers or int(os.environ.get("SOLAR_WORKERS", 0)) or max(1, min(5, (os.cpu_count() or 2) // 4))  # ~1.5 GB RAM each
    jobs = [(s, gsd, train, kw) for s in scenes]
    out = []
    if workers == 1 or len(jobs) < 3:
        for i, j in enumerate(jobs):
            out.append(_prep(j))
            if report:
                report(i + 1, len(jobs))
        return out
    with ProcessPoolExecutor(workers) as ex:
        for i, r in enumerate(ex.map(_prep, jobs)):
            out.append(r)
            if report:
                report(i + 1, len(jobs))
    return out


def sample_training(scenes, gsd, per_scene_pos=1500, neg_ratio=3, seed=0, report=None, workers=None):
    preps = prepare_many(scenes, gsd, True, workers=workers, report=report, per_scene_pos=per_scene_pos,
                         neg_ratio=neg_ratio, seed=seed)
    return np.vstack([p["X"] for p in preps]), np.concatenate([p["y"] for p in preps])
