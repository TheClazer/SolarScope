"""From a trained classifier to panel maps, installations, area and capacity."""
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from .features import feature_maps, grid_step
from .ml.evaluation import binary_scores

KW_PER_M2 = 0.20          # typical crystalline module: ~200 W per square metre of panel
MIN_AREA_M2 = 2.0         # smaller blobs are noise (a single module is ~1.7 m²)


def prob_from_grid(model, grid, shape):
    """Classify a sub-sampled feature grid and upsample the probabilities to the full image size."""
    p = model.predict_proba(grid.reshape(-1, grid.shape[-1]))[:, 1].reshape(grid.shape[:2]).astype(np.float32)
    h, w = shape
    if p.shape != (h, w):
        p = np.array(Image.fromarray(p).resize((w, h), Image.BILINEAR))
    return p


def probability_map(model, img, gsd, max_points=350_000, feats=None):
    """Classify a grid of pixels and upsample to full resolution."""
    F = feature_maps(img, gsd) if feats is None else feats
    h, w = F.shape[:2]
    step = grid_step(h, w, max_points)
    return prob_from_grid(model, F[::step, ::step], (h, w))


def clean_mask(prob, gsd, threshold=0.5):
    m = prob >= threshold
    r = max(1, int(round(0.6 / gsd)))
    st = np.ones((2 * r + 1, 2 * r + 1), bool) if r > 1 else None
    m = ndi.binary_opening(m, structure=st) if st is not None else ndi.binary_opening(m)
    m = ndi.binary_closing(m, iterations=1)
    lab, n = ndi.label(m)
    if n:
        sizes = ndi.sum(m, lab, range(1, n + 1)) * gsd * gsd
        keep = np.concatenate([[False], sizes >= MIN_AREA_M2])
        m = keep[lab]
    return m


GROUP_GAP_M = 3.0         # panel rows closer than this belong to the same installation


def group_labels(mask, gsd, gap_m=GROUP_GAP_M):
    """Label installations: panel pixels within `gap_m` metres of each other form one installation
    (a solar farm is many separate rows, but one installation)."""
    if not mask.any():
        return np.zeros(mask.shape, np.int32), 0
    r = max(1, int(round(gap_m / 2 / gsd)))
    small = mask
    f = 1
    if r > 4:                                   # group on a coarser grid: same result, much faster
        f = max(1, r // 3)
        h, w = mask.shape
        small = mask[:h // f * f, :w // f * f].reshape(h // f, f, w // f, f).any(axis=(1, 3))
        r = max(1, r // f)
    grown = ndi.binary_dilation(small, iterations=r)
    lab_s, n = ndi.label(grown)
    if f > 1:
        lab = np.zeros(mask.shape, np.int32)
        up = np.repeat(np.repeat(lab_s, f, 0), f, 1)
        lab[:up.shape[0], :up.shape[1]] = up
        edge = mask & (lab == 0)                # pixels in the cropped border strip
        if edge.any():
            lab2, n2 = ndi.label(edge)
            lab[edge] = lab2[edge] + n
            n += n2
    else:
        lab = lab_s
    lab = np.where(mask, lab, 0)
    ids = np.unique(lab[lab > 0])
    remap = np.zeros(lab.max() + 1, np.int32)
    remap[ids] = np.arange(1, len(ids) + 1)
    return remap[lab], len(ids)


def installations(mask, gsd, prob=None):
    """Grouped panel regions -> list of dicts (centre, area, kW, confidence)."""
    lab, n = group_labels(mask, gsd)
    out = []
    if not n:
        return out
    objs = ndi.find_objects(lab)
    areas = ndi.sum(mask, lab, range(1, n + 1)) * gsd * gsd
    for i, sl in enumerate(objs):
        cy = (sl[0].start + sl[0].stop) / 2
        cx = (sl[1].start + sl[1].stop) / 2
        conf = float(prob[sl][lab[sl] == i + 1].mean()) if prob is not None else 1.0
        out.append({"id": i + 1, "x": cx, "y": cy, "bbox": (sl[1].start, sl[0].start, sl[1].stop, sl[0].stop),
                    "area_m2": float(areas[i]), "kw": float(areas[i] * KW_PER_M2), "confidence": conf})
    return out


def object_scores(pred_mask, true_mask, min_overlap=0.1, gsd=0.3):
    """Installation-level detection (both sides grouped the same way): a true installation counts as
    found if predicted panels cover at least `min_overlap` of it; a predicted one is correct if it
    touches any true panel."""
    tl, tn = group_labels(true_mask, gsd)
    pl, pn = group_labels(pred_mask, gsd)
    found = int((np.asarray(ndi.mean(pred_mask, tl, range(1, tn + 1))) >= min_overlap).sum()) if tn else 0
    correct = int(np.asarray(ndi.maximum(true_mask, pl, range(1, pn + 1))).astype(bool).sum()) if pn else 0
    rec = found / tn if tn else 0.0
    prec = correct / pn if pn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"obj_precision": prec, "obj_recall": rec, "obj_f1": f1, "n_true": tn, "n_pred": pn}


def evaluate_scene(model, img, mask, gsd, threshold=0.5, with_objects=True):
    prob = probability_map(model, img, gsd)
    pred = clean_mask(prob, gsd, threshold)
    s = binary_scores(mask, pred)
    if with_objects:
        s.update(object_scores(pred, mask, gsd=gsd))
    return s, prob, pred


# ------------------------------------------------------------------ object-based fill (OBIA)
MAX_OBJECT_M2 = 4000      # bigger uniform regions are roofs, roads or fields, not one panel array


def colour_segments(image, gsd, k=10, seed=0):
    """Split the image into objects: K-means on smoothed colour, then connected regions of each colour class."""
    from .ml.unsupervised import KMeans
    sm = ndi.median_filter(image.astype(np.float32), size=(3, 3, 1))
    Z = sm.reshape(-1, 3) / 255.0
    rng = np.random.default_rng(seed)
    km = KMeans(k, seed=seed).fit(Z[rng.choice(len(Z), min(20000, len(Z)), replace=False)])
    cls = km.predict(Z).reshape(image.shape[:2])
    seg = np.zeros(image.shape[:2], np.int32)
    nxt = 0
    for c in range(k):
        lab, n = ndi.label(cls == c)
        seg[lab > 0] = lab[lab > 0] + nxt
        nxt += n
    return seg


def object_fill(pred, prob, image, gsd, obj_threshold):
    """Grow pixel detections to whole objects: an object whose mean panel probability reaches obj_threshold is
    marked panel in full. Fixes per-pixel classifiers that only fire on the edges of large uniform arrays."""
    seg = colour_segments(image, gsd)
    n = seg.max()
    idx = np.arange(1, n + 1)
    area = ndi.sum(np.ones_like(prob), seg, idx) * gsd * gsd
    mean_p = ndi.mean(prob, seg, idx)
    keep = (mean_p >= obj_threshold) & (area >= MIN_AREA_M2) & (area <= MAX_OBJECT_M2)
    filled = np.concatenate([[False], keep])[seg]
    return clean_mask(np.where(pred | filled, 1.0, 0.0), gsd, 0.5)
