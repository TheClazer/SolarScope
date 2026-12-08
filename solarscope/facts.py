"""Headline numbers, read from results/*.json, so the app, the paper and the slides quote the same values."""
import json
from functools import lru_cache

from .paths import BASE

RES = BASE / "results"
MODEL = "Random Forest"
SMALL, LARGE = "small (<15 m²)", "large (>60 m²)"


def _load(name):
    p = RES / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


@lru_cache(None)
def facts():
    f = {}
    e1 = _load("e1_connecticut")
    if e1:
        m = e1["models"]
        best = max(m, key=lambda k: m[k]["pooled"]["f1"])
        f["n_models"] = len(m)
        f["best_model"], f["best_f1"], f["best_obj_recall"] = best, m[best]["pooled"]["f1"], m[best]["obj_recall"]
        f["rf_f1"], f["rf_obj_recall"] = m[MODEL]["pooled"]["f1"], m[MODEL]["obj_recall"]
        f["n_test_tiles"] = e1.get("n_test_tiles")
    e2 = _load("e2_connecticut")
    if e2:
        g = e2["gsds"]
        mt, fn = e2["matched"][MODEL], e2["trained_fine"][MODEL]
        i80 = g.index(0.8)
        f["gsds"] = g
        f["ct_retrained_obj_recall"] = [r["obj_recall"] for r in mt]
        f["ct_retrained_f1"] = [r["pooled"]["f1"] for r in mt]
        f["ct_fine_obj_recall"] = [r["obj_recall"] for r in fn]
        f["ct_fine_f1"] = [r["pooled"]["f1"] for r in fn]
        f["ct_small_recall"] = [r["size_recall"][SMALL][0] for r in mt]
        f["ct_large_recall"] = [r["size_recall"][LARGE][0] for r in mt]
        f["f1_80_retrained"], f["f1_80_fine"] = mt[i80]["pooled"]["f1"], fn[i80]["pooled"]["f1"]
        f["objrec_range"] = (min(f["ct_retrained_obj_recall"]), max(f["ct_retrained_obj_recall"]))
        f["small_mean"] = sum(f["ct_small_recall"]) / len(g)
        f["large_mean"] = sum(f["ct_large_recall"]) / len(g)
    c = _load("e2_clark")
    if c:
        i30, i80 = c["gsds"].index(0.3), c["gsds"].index(0.8)
        mt, fn = c["matched"][MODEL], c["trained_fine"][MODEL]
        f["wv3_obj_f1_30"] = mt[i30]["pooled"]["obj_f1"]
        f["wv3_obj_f1_80_retrained"] = mt[i80]["pooled"]["obj_f1"]
        f["wv3_obj_f1_80_fine"] = fn[i80]["pooled"]["obj_f1"]
        f["wv3_objrec_80_retrained"], f["wv3_objrec_80_fine"] = mt[i80]["obj_recall"], fn[i80]["obj_recall"]
    e3 = _load("e3_transfer")
    if e3:
        f["within_f1"] = {k: v["pooled"]["f1"] for k, v in e3["within"].items()}
        tr = {k: v["pooled"]["f1"] for k, v in e3["transfer"].items()}
        f["transfer_f1"] = tr
        f["transfer_best"] = max(tr.items(), key=lambda kv: kv[1])
        f["transfer_median"] = sorted(tr.values())[len(tr) // 2]
    e4 = _load("e4_connecticut")
    if e4:
        drops = {g: {k: d["all_features_f1"] - v for k, v in d["drop_group"].items()} for g, d in e4["by_gsd"].items()}
        f["texture_drop"] = {g: v["texture"] for g, v in drops.items()}
    e5 = _load("e5_connecticut")
    if e5:
        f["kmeans_best_f1"] = e5["best_cluster_f1_mean"]
    e6 = _load("e6_adaptation")
    if e6:
        f["clicks"], f["clicks_f1"] = e6["clicks"], e6["f1"]
    rv = _load("rvce_case")
    if rv:
        f["rvce"] = rv
    return f


def pct(x):
    return f"{x * 100:.0f}%"
