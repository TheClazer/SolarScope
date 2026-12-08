"""Bengaluru case study: score detectors on the RVCE campus (never used for training) and save results/rvce_case.json.
Compares detectors trained abroad (Connecticut, Germany WorldView-3) with the Bengaluru detector (+ object fill)."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from solarscope import data as D
from solarscope.engine import train_detector, Analysis

if __name__ == "__main__":
    sc = D.DEMOS["rvce"]()[0]
    img, msk = sc.resampled(0.30)
    out = {"scene": "RVCE campus, Bengaluru", "gsd_m": 0.30, "native_zoom_gsd_m": sc.gsd,
           "imagery": "Esri World Imagery (zoom 19), sensor and date not stated by the provider",
           "labels": "panel outlines drawn by the authors (AI-assisted), to be verified",
           "train_areas": ["Peenya Industrial Area", "Electronic City Phase 1", "Whitefield EPIP"], "detectors": {}}
    for name, src in (("Trained in Connecticut, USA", "connecticut"), ("Trained in Germany (WorldView-3)", "clark"),
                      ("Trained in Bengaluru + object fill", "rvce")):
        det = train_detector(src, "Random Forest", 0.30)
        s = Analysis(img, msk, 0.30, det).scores
        out["detectors"][name] = {k: float(s[k]) for k in ("precision", "recall", "f1", "obj_recall", "obj_precision", "obj_f1")}
        out["n_true"] = int(s["n_true"])
        out["detectors"][name]["n_pred"] = int(s["n_pred"])
        print(name, {k: round(v, 2) for k, v in out["detectors"][name].items()}, flush=True)

    # object-based fill, measured on the Bengaluru VALIDATION chips (this is how its threshold was chosen)
    from solarscope import experiments as E
    from solarscope.detect import probability_map, clean_mask, object_fill
    from solarscope.engine import OBJECT_FILL
    from solarscope.features import feature_maps
    fit, val, test, _ = E.splits("rvce")
    det = train_detector("rvce", "Random Forest", 0.30)
    tally = {"pixel only": [0, 0, 0], "object fill": [0, 0, 0]}
    for v in val:
        vi, vm = v.resampled(0.30)
        if not vm.any():
            continue
        prob = probability_map(det.model, vi, 0.30, feats=feature_maps(vi, 0.30))
        base = clean_mask(prob, 0.30, det.threshold)
        for key, p in (("pixel only", base), ("object fill", object_fill(base, prob, vi, 0.30, OBJECT_FILL["rvce"]))):
            t = tally[key]
            t[0] += int((p & vm).sum()); t[1] += int((p & ~vm).sum()); t[2] += int((~p & vm).sum())
    f1 = lambda tp, fp, fn: 2 * tp / max(1, 2 * tp + fp + fn)
    out["object_fill"] = {"threshold": OBJECT_FILL["rvce"], "val_pixel_f1": {k: f1(*v) for k, v in tally.items()}}
    out["n_train_chips"], out["n_val_chips"] = len(fit), len(val)
    out["n_train_areas_chips_with_panels"] = sum(bool(s.load()[1].any()) for s in fit + val)
    print("object fill", out["object_fill"], "chips", len(fit), len(val), flush=True)
    (Path(__file__).resolve().parent.parent / "results" / "rvce_case.json").write_text(json.dumps(out, indent=1))
    # figure image: Bengaluru detections (amber) and team outlines (green), main campus area
    import numpy as np
    from PIL import Image
    from scipy import ndimage as ndi
    a = Analysis(img, msk, 0.30, train_detector("rvce", "Random Forest", 0.30))
    o = img.astype(np.float32)
    o[a.pred] = 0.45 * o[a.pred] + 0.55 * np.array([245, 158, 11])
    o[a.pred & ~ndi.binary_erosion(a.pred, iterations=2)] = (196, 107, 4)
    o[msk & ~ndi.binary_erosion(msk, iterations=2)] = (22, 163, 74)
    Image.fromarray(o.astype(np.uint8)).crop((0, 450, 1400, 1550)).save(
        Path(__file__).resolve().parent.parent / "figures" / "rvce_overlay.jpg", quality=88)
