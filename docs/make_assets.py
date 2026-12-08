"""Pre-renders the Resolution-study screen: one Connecticut test tile at every simulated satellite resolution,
with the detections of a detector retrained for that resolution and of the 30 cm detector applied unchanged.
Numbers shown on the screen come from results/e2_connecticut.json (all test tiles), not from this tile."""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from solarscope import data as D
from solarscope.engine import train_detector, Analysis
from solarscope.experiments import GSDS
from solarscope.ui.image_view import outline

OUT = Path(__file__).resolve().parent.parent / "assets" / "resolution"
TILE, CROP, MODEL = "180695_ne", 900, "Random Forest"


def best_crop(msk, size):
    from scipy import ndimage as ndi
    lab, n = ndi.label(msk)
    cy, cx = np.array(ndi.center_of_mass(msk, lab, range(1, n + 1))).T
    best, pos = -1, (0, 0)
    for y in range(0, msk.shape[0] - size, 60):
        for x in range(0, msk.shape[1] - size, 60):
            k = ((cy >= y) & (cy < y + size) & (cx >= x) & (cx < x + size)).sum()
            if k > best:
                best, pos = k, (y, x)
    return pos, best


def overlay(pred, truth=None):
    h, w = pred.shape
    o = np.zeros((h, w, 4), np.uint8)
    o[pred] = (245, 158, 11, 120)
    o[outline(pred, 2)] = (217, 119, 6, 255)
    return o


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    sc = next(s for s in D.connecticut() if s.name == TILE)
    img0, msk0 = sc.load()
    (y, x), n = best_crop(msk0, CROP)
    print("crop", y, x, "installations in crop", n, flush=True)
    sc._image, sc._mask = img0[y:y + CROP, x:x + CROP].copy(), msk0[y:y + CROP, x:x + CROP].copy()
    fine = train_detector("connecticut", MODEL, 0.30)
    Image.fromarray(np.where(outline(sc._mask, 2)[..., None], np.array([22, 163, 74, 255], np.uint8),
                             np.zeros(4, np.uint8))).save(OUT / "truth.png")
    for g in GSDS:
        det = train_detector("connecticut", MODEL, g)          # cached after the first run
        img, _ = sc.resampled(g)
        up = lambda a, mode=Image.NEAREST: Image.fromarray(a).resize((CROP, CROP), mode)
        up(img).save(OUT / f"img_{int(g * 100)}.jpg", quality=88)
        a = Analysis(img, None, g, det)
        b = Analysis(img, None, g, fine) if g > 0.30 else a
        up(overlay(a.pred)).save(OUT / f"retrained_{int(g * 100)}.png")
        up(overlay(b.pred)).save(OUT / f"fine_{int(g * 100)}.png")
        print("done", g, "retrained", len(a.installs), "fine", len(b.installs), flush=True)
    e2 = json.load(open(Path(__file__).resolve().parent.parent / "results" / "e2_connecticut.json"))
    pick = lambda rows: [{"f1": r["pooled"]["f1"], "obj_recall": r["obj_recall"], "obj_precision": r["obj_precision"],
                          "size_recall": r.get("size_recall")} for r in rows]
    json.dump({"tile": TILE, "crop": [y, x, CROP], "model": MODEL, "gsds": e2["gsds"],
               "retrained": pick(e2["matched"][MODEL]), "fine": pick(e2["trained_fine"][MODEL]),
               "attribution": "Connecticut imagery and labels: SolarMapper / CT ECO, CC BY 4.0"},
              open(OUT / "study.json", "w"), indent=1)
    print("saved", OUT)
