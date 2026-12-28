"""Second stage of the detector: does a detected blob LOOK like a solar array?

The pixel forest judges colour and texture one pixel at a time, so grey roofs, shadows and water tanks fool it. This
stage lets it over-detect, measures each blob as a whole (outline, how it differs from the roof around it, how tidy its
rows are, what is next to it) and asks a second random forest which blobs to keep. Written from scratch like the first.

Training is out-of-fold: a blob is always proposed by a pixel forest that never saw its image, otherwise the second
stage would learn from unrealistically confident proposals.
"""
import numpy as np
from scipy import ndimage as ndi

from .detect import clean_mask, object_fill
from .ml.base import make_model

SHAPE_FEATURES = [
    "Area", "Fills its rectangle", "Length to width", "Ragged outline", "Solid (no holes)", "Long side", "Short side",
    "Average pixel vote", "Strongest pixel vote", "Share of sure pixels",
    "Brightness", "Blueness", "Evenness", "Darker than surroundings", "Bluer than surroundings", "Edge contrast",
    "Tidy rows", "Greenery nearby", "Neighbours", "Neighbours in line",
]
FOREST = {"n_trees": 80, "max_depth": 10, "min_samples_leaf": 3}
MIN_OVERLAP = 0.3            # a training blob is a real panel if at least this share of it is labelled panel


def propose(image, prob, gsd, threshold, fill=None):
    """Panel-like pixels, optionally grown to whole objects (`fill` = object threshold, used for Bengaluru)."""
    m = clean_mask(prob, gsd, threshold)
    return m if fill is None else object_fill(m, prob, image, gsd, fill)


def blobs(image, prob, gsd, mask):
    """Every connected region of the proposal -> (label image, feature table)."""
    lab, n = ndi.label(mask)
    if not n:
        return lab, np.zeros((0, len(SHAPE_FEATURES)))
    x = image.astype(np.float32) / 255
    lum = x @ np.array([.299, .587, .114], np.float32)
    blue = x[..., 2] - .5 * (x[..., 0] + x[..., 1])
    green = x[..., 1] - .5 * (x[..., 0] + x[..., 2])
    gx, gy = ndi.sobel(lum, 1), ndi.sobel(lum, 0)
    gmag = np.hypot(gx, gy)
    ring = max(2, int(round(1.8 / gsd)))
    rows, centres, angles = [], [], []
    H, W = lab.shape
    for i, sl in enumerate(ndi.find_objects(lab)):
        a, b = max(0, sl[0].start - ring), min(H, sl[0].stop + ring)
        c, d = max(0, sl[1].start - ring), min(W, sl[1].stop + ring)
        s = (slice(a, b), slice(c, d))
        m = lab[s] == i + 1
        yy, xx = np.nonzero(m)
        area = len(yy)
        w, V = np.linalg.eigh(np.cov(np.vstack([yy, xx])) + np.eye(2) * .1)
        q = np.column_stack([yy - yy.mean(), xx - xx.mean()]) @ V
        ext = np.ptp(q, axis=0) + 1
        long, short = ext.max(), ext.min()
        inner = ndi.binary_erosion(m)
        rim = m & ~inner
        out = ndi.binary_dilation(m, iterations=ring) & (lab[s] == 0)
        if not out.any():
            out = ~m if (~m).any() else m
        P, L, B = prob[s][m], lum[s], blue[s]
        jx, jy, jxy = (gx[s][m] ** 2).sum(), (gy[s][m] ** 2).sum(), (gx[s][m] * gy[s][m]).sum()
        rows.append([
            np.log(area * gsd * gsd), area / (long * short), long / short, rim.sum() ** 2 / area,
            area / ndi.binary_fill_holes(m).sum(), long * gsd, short * gsd,
            P.mean(), P.max(), (P > .8).mean(),
            L[m].mean(), B[m].mean(), L[m].std(), L[out].mean() - L[m].mean(), B[m].mean() - B[out].mean(),
            gmag[s][rim].mean(), np.sqrt((jx - jy) ** 2 + 4 * jxy ** 2) / max(jx + jy, 1e-6),
            (green[s][out] > .02).mean(), 0, 0])
        centres.append((yy.mean() + a, xx.mean() + c))
        angles.append(np.arctan2(V[0, 1], V[1, 1]))
    F, C, A = np.array(rows), np.array(centres) * gsd, np.array(angles)
    for i in range(n):                                     # panels come in groups that share a direction
        near = np.hypot(*(C - C[i]).T) < 15
        near[i] = False
        F[i, -2] = near.sum()
        F[i, -1] = (np.abs(np.cos(A[near] - A[i])) > .95).sum()
    return lab, F


def truth(lab, n, mask):
    return (np.asarray(ndi.mean(mask, lab, np.arange(1, n + 1))) >= MIN_OVERLAP).astype(int) if n else np.zeros(0, int)


def fit(X, y, seed=0):
    return make_model("Random Forest", {**FOREST, "seed": seed}).fit(X, y)


def keep(lab, scores, cut):
    return np.concatenate([[False], scores >= cut])[lab] if len(scores) else np.zeros(lab.shape, bool)


# --- whole arrays, not pieces -------------------------------------------------------------------------------------
# One array often comes out of the first forest in pieces. Settings chosen on the Bengaluru validation photos.
NEAR_M, NEAR_VOTE, NEAR_LIGHT, NEAR_BLUE = 6, 0.10, 0.12, 0.08      # when a kept blob may vouch for the blob beside it
EDGE_M, FILL_LIGHT, FILL_BLUE, FILL_VOTE, FULL = 1, 0.14, 0.05, 0.10, 0.80        # completing an array's rectangle


def _axes(y, x):
    return np.linalg.eigh(np.cov(np.vstack([y, x])) + np.eye(2) * .1)[1]


def _box(y, x):
    """Centre and axes of the smallest rectangle around the pixels (a square blob has no clear longest direction)."""
    c = np.array([y.mean(), x.mean()])
    P, best = np.column_stack([y, x]) - c, None
    P = P[::max(1, len(P) // 2000)]
    for t in np.radians(np.arange(0, 90, 3)):
        V = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
        a = np.prod(np.ptp(np.percentile(P @ V, [1, 99], 0), axis=0) + 1)
        if best is None or a < best[0]:
            best = a, V
    return c, best[1]


def with_neighbours(lab, F, scores, cut, gsd, fixed=None):
    """Blobs to keep: those above the cut, plus weaker blobs close to a kept one with its colour and direction."""
    fixed = fixed or {}
    n = len(scores)
    keep_ = np.asarray(scores) >= cut
    for i, v in fixed.items():
        keep_[i] = v
    where, r = ndi.find_objects(lab), int(np.ceil(NEAR_M / gsd))
    angle = np.zeros(n)
    for i, sl in enumerate(where):
        V = _axes(*np.nonzero(lab[sl] == i + 1))
        angle[i] = np.arctan2(V[0, 1], V[1, 1])
    light, blue = SHAPE_FEATURES.index("Brightness"), SHAPE_FEATURES.index("Blueness")
    todo = list(np.flatnonzero(keep_))
    while todo:                                            # a newly kept blob can vouch for the next one
        i = todo.pop()
        a, b = where[i]
        s = (slice(max(0, a.start - r), a.stop + r), slice(max(0, b.start - r), b.stop + r))
        near = ndi.distance_transform_edt(lab[s] != i + 1) * gsd <= NEAR_M
        for j in np.unique(lab[s][near]):
            j = int(j) - 1
            if j < 0 or keep_[j] or j in fixed or scores[j] < min(NEAR_VOTE, cut):
                continue
            if (abs(F[j, light] - F[i, light]) <= NEAR_LIGHT and abs(F[j, blue] - F[i, blue]) <= NEAR_BLUE
                    and abs(np.cos(2 * (angle[j] - angle[i]))) > .85):          # same direction, or at right angles
                keep_[j] = True
                todo.append(j)
    return keep_


def complete(image, prob, mask, gsd):
    """Panels are rectangles: grow each kept piece to pixels of its own colour inside its rectangle."""
    x = ndi.uniform_filter(image.astype(np.float32) / 255, (3, 3, 0))
    L, B = x @ np.array([.299, .587, .114], np.float32), x[..., 2] - .5 * (x[..., 0] + x[..., 1])
    lab, _ = ndi.label(mask)
    out, (H, W) = mask.copy(), mask.shape
    for i, sl in enumerate(ndi.find_objects(lab)):
        y, x_ = np.nonzero(lab[sl] == i + 1)
        if len(y) * gsd * gsd < 8:
            continue
        y, x_ = y + sl[0].start, x_ + sl[1].start
        c, V = _box(y, x_)
        q = (np.column_stack([y, x_]) - c) @ V
        lo, hi = np.percentile(q, 1, 0) - EDGE_M / gsd, np.percentile(q, 99, 0) + EDGE_M / gsd
        p = int(np.hypot(*(hi - lo))) + 2
        s = (slice(max(0, int(c[0]) - p), min(H, int(c[0]) + p)), slice(max(0, int(c[1]) - p), min(W, int(c[1]) + p)))
        g = (np.stack(np.mgrid[s], -1) - c) @ V
        box, own = ((g >= lo) & (g <= hi)).all(-1), lab[s] == i + 1
        like = (box & (np.abs(L[s] - np.median(L[y, x_])) <= FILL_LIGHT) & (np.abs(B[s] - np.median(B[y, x_])) <= FILL_BLUE)
                & (prob[s] >= FILL_VOTE))
        like = ndi.binary_opening(like) | own
        parts, _ = ndi.label(like)
        like = np.isin(parts, np.unique(parts[own]))
        like |= ndi.binary_closing(like, iterations=2) & box
        if like.sum() >= FULL * box.sum():                 # nearly a full rectangle: close the last gaps
            like |= box
        out[s] |= like
    return out


def finish(image, prob, lab, F, scores, cut, gsd, fixed=None):
    """Shape votes -> (kept blobs, final mask). `fixed` holds the person's own decisions, which always win."""
    if not len(scores):
        return np.zeros(0, bool), np.zeros(lab.shape, bool)
    k = with_neighbours(lab, F, scores, cut, gsd, fixed)
    mask = complete(image, prob, keep(lab, k.astype(float), .5), gsd)
    for i, v in (fixed or {}).items():
        if not v:
            mask &= lab != i + 1
    return k, mask
