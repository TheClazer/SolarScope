"""Turn results/*.json into publication figures (figures/*.png). Used by the paper, report and Lab tab.

Run:  python -m solarscope.figures
"""
import json
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .paths import BASE
ROOT = BASE
RES, FIG = ROOT / "results", ROOT / "figures"
# restrained palette shared with the app: satellite blue, solar amber, ink, slate, deep amber, light blue, sand
COL = ["#3A72A8", "#D98A0B", "#2B3445", "#8A93A3", "#A8540A", "#8DB0D2", "#CDB07A"]
SHORT = {"Decision Tree": "Tree", "Logistic Regression": "LogReg", "Random Forest": "R. Forest",
         "Naive Bayes": "N. Bayes", "AdaBoost": "AdaBoost", "Bagging": "Bagging", "KNN": "KNN"}
SENSORS = [(0.31, "WorldView-3"), (0.50, "Pléiades"), (0.80, "Gaofen-2"), (1.0, "")]

plt.rcParams.update({"font.family": "Segoe UI", "font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.22, "grid.color": "#B8B4AA",
                     "axes.edgecolor": "#9A9EA6", "axes.labelcolor": "#2B3445", "text.color": "#2B3445",
                     "xtick.color": "#646A75", "ytick.color": "#646A75", "axes.titleweight": "semibold",
                     "axes.titlesize": 10, "legend.frameon": False,
                     "figure.dpi": 160, "savefig.bbox": "tight"})


def load(name):
    p = RES / f"{name}.json"
    return json.loads(p.read_text()) if p.exists() else None


def save(fig, name):
    FIG.mkdir(exist_ok=True)
    fig.savefig(FIG / f"{name}.png")
    plt.close(fig)
    return FIG / f"{name}.png"


def fig_models(src="connecticut"):
    d = load(f"e1_{src}")
    if not d:
        return None
    names = list(d["models"])
    f1 = [d["models"][n]["pooled"]["f1"] for n in names]
    iou = [d["models"][n]["pooled"]["iou"] for n in names]
    orec = [d["models"][n]["obj_recall"] for n in names]
    x = np.arange(len(names))
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.2))
    w = 0.27
    ax[0].bar(x - w, f1, w, label="Pixel F1", color=COL[0])
    ax[0].bar(x, iou, w, label="IoU", color=COL[5])
    ax[0].bar(x + w, orec, w, label="Installations found", color=COL[2])
    ax[0].set_xticks(x, [SHORT[n] for n in names], rotation=30, ha="right")
    ax[0].set_ylim(0, 1)
    ax[0].legend(frameon=False, fontsize=8)
    ax[0].set_title(f"Detection quality at {d['gsd']*100:.0f} cm ({len(names)} classifiers)")
    for i, n in enumerate(names):
        c = d["models"][n].get("pr_curve") or []
        if c:
            ax[1].plot([r[2] for r in c], [r[1] for r in c], color=COL[i % 7], lw=1.6, label=SHORT[n])
    ax[1].set_xlabel("Recall")
    ax[1].set_ylabel("Precision")
    ax[1].set_xlim(0, 1)
    ax[1].set_ylim(0, 1)
    ax[1].legend(frameon=False, fontsize=7)
    ax[1].set_title("Precision–recall curves")
    return save(fig, "fig_models")


def _band(ax, g, series, color, label):
    a = np.array(series, float)
    ax.fill_between(g, a.min(0), a.max(0), color=color, alpha=0.15, lw=0)
    ax.plot(g, a.mean(0), "o-", color=color, label=label)


def fig_resolution(src="connecticut"):
    d = load(f"e2_{src}")
    if not d:
        return None
    g = np.array(d["gsds"])
    fig, ax = plt.subplots(1, 3, figsize=(11, 3.3))
    for i, (name, rs) in enumerate(d["matched"].items()):
        ax[0].plot(g, [r["pooled"]["f1"] for r in rs], "o-", color=COL[i], label=f"{SHORT[name]}, retrained")
    for i, (name, rs) in enumerate(d["trained_fine"].items()):
        ax[0].plot(g[:len(rs)], [r["pooled"]["f1"] for r in rs], "o--", color=COL[i], alpha=0.5,
                   label=f"{SHORT[name]}, trained at 30 cm")
    ax[0].set_xlabel("Ground sampling distance (m / pixel)")
    ax[0].set_ylabel("Pixel F1")
    ax[0].set_title("Retrained for the sensor (solid) vs not (dashed)")
    ax[0].legend(frameon=False, fontsize=6.5, loc="lower left")
    y1 = ax[0].get_ylim()[1]
    for gs, nm in SENSORS:
        if nm:
            ax[0].axvline(gs, color="#999", lw=0.8, ls=":")
            ax[0].text(gs + 0.01, y1 - 0.005, nm, rotation=90, fontsize=6.5, color="#777", va="top")
    models = list(d["matched"])
    bins = list(d["matched"][models[0]][0]["size_recall"])
    for j, b in enumerate(bins):
        series = [[(r["size_recall"][b][0] or 0) for r in d["matched"][m]] for m in models]
        _band(ax[1], g, series, COL[[3, 0, 1][j % 3]], b)
    ax[1].set_xlabel("Ground sampling distance (m / pixel)")
    ax[1].set_ylabel("Share of installations found")
    ax[1].set_ylim(0, 1.02)
    ax[1].set_title("By installation size (mean of 3 classifiers)")
    ax[1].legend(frameon=False, fontsize=7)
    _band(ax[2], g, [[r["pooled"]["obj_recall"] for r in d["matched"][m]] for m in models], COL[2], "installations found")
    _band(ax[2], g, [[r["pooled"]["obj_precision"] for r in d["matched"][m]] for m in models], COL[1], "detections correct")
    ax[2].set_xlabel("Ground sampling distance (m / pixel)")
    ax[2].set_ylim(0, 1.02)
    ax[2].set_title("Installation level (mean, band = range)")
    ax[2].legend(frameon=False, fontsize=7)
    return save(fig, "fig_resolution" if src == "connecticut" else f"fig_resolution_{src}")


def fig_features(src="connecticut"):
    d = load(f"e4_{src}")
    if not d:
        return None
    gsds = list(d["by_gsd"])
    fig, ax = plt.subplots(1, 2, figsize=(9.5, 3.6))
    names = d["features"]
    w = 0.4
    x = np.arange(len(names))
    for i, gs in enumerate(gsds):
        imp = np.array(d["by_gsd"][gs]["importance"])
        ax[0].barh(x + (i - 0.5) * w, imp, w, color=COL[i * 2], label=f"{float(gs)*100:.0f} cm")
    ax[0].set_yticks(x, names, fontsize=7)
    ax[0].invert_yaxis()
    ax[0].set_xlabel("Random-forest importance")
    ax[0].legend(frameon=False, fontsize=8)
    ax[0].set_title("Which clues matter, and at which resolution")
    groups = sorted(d["by_gsd"][gsds[0]]["drop_group"])
    xg = np.arange(len(groups))
    for i, gs in enumerate(gsds):
        r = d["by_gsd"][gs]
        drop = [r["all_features_f1"] - r["drop_group"][g] for g in groups]
        ax[1].bar(xg + (i - 0.5) * w, drop, w, color=COL[i * 2], label=f"{float(gs)*100:.0f} cm")
    ax[1].set_xticks(xg, [g.capitalize() for g in groups])
    ax[1].set_ylabel("F1 lost when removed")
    ax[1].legend(frameon=False, fontsize=8)
    ax[1].set_title("Ablation: removing one feature group")
    return save(fig, "fig_features")


def fig_kmeans(src="connecticut"):
    d = load(f"e5_{src}")
    if not d:
        return None
    fig, ax = plt.subplots(1, 3, figsize=(10, 2.9))
    k, v = zip(*d["elbow"])
    ax[0].plot(k, v, "o-", color=COL[0])
    ax[0].set_title("Elbow method")
    ax[0].set_xlabel("k")
    ax[0].set_ylabel("Inertia")
    k, v = zip(*d["silhouette"])
    ax[1].plot(k, v, "o-", color=COL[4])
    ax[1].set_title("Silhouette score")
    ax[1].set_xlabel("k")
    ax[2].hist(d["best_cluster_f1"], bins=8, color=COL[3], alpha=0.8)
    ax[2].axvline(d["best_cluster_f1_mean"], color="#111", ls="--")
    ax[2].set_title(f"Best single cluster vs panels (k={d['k']})")
    ax[2].set_xlabel("F1 of best cluster per scene")
    return save(fig, "fig_kmeans")


def fig_transfer():
    d = load("e3_transfer")
    if not d:
        return None
    nice = lambda k: (k.replace("connecticut", "Connecticut").replace("bradbury", "Modesto")
                      .replace("jiang_pv08", "China (Gaofen-2)").replace("clark", "Germany (WV-3)"))
    items = [(nice(k), v["pooled"]["f1"], "within") for k, v in d["within"].items()] + \
            [(nice(k), v["pooled"]["f1"], "transfer") for k, v in d["transfer"].items()]
    fig, ax = plt.subplots(figsize=(6.5, 0.45 * len(items) + 1))
    y = np.arange(len(items))
    ax.barh(y, [i[1] for i in items], color=[COL[2] if i[2] == "within" else COL[1] for i in items])
    ax.set_yticks(y, [i[0] for i in items], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.set_xlabel("Pixel F1  (dark: same source, amber: trained elsewhere)")
    ax.set_title("Does a detector trained on one source work on another?")
    return save(fig, "fig_transfer")


def fig_adapt():
    d = load("e6_adaptation")
    if not d:
        return None
    fig, ax = plt.subplots(figsize=(4.8, 3))
    ax.plot(d["clicks"], d["f1"], "o-", color=COL[0])
    ax.set_xlabel("Correction clicks in the new source")
    ax.set_ylabel("Pixel F1")
    ax.set_title(f"Correcting a Connecticut detector on {d['dst'].replace('bradbury', 'Modesto')}")
    if d.get("target_only_f1") is not None:
        ax.axhline(d["target_only_f1"], color=COL[2], ls="--", lw=1)
        ax.text(d["clicks"][-1], d["target_only_f1"], "trained on local labels", ha="right", va="bottom", fontsize=7,
                color=COL[2])
    ax.set_ylim(0, 1)
    return save(fig, "fig_adaptation")


def fig_resolution_clark():
    return fig_resolution("clark")


def fig_rvce():
    """Bengaluru case study: RVCE campus detections (image made by docs/rvce_case.py) and detectors compared."""
    d = load("rvce_case")
    img = FIG / "rvce_overlay.jpg"
    if not d or not img.exists():
        return None
    from PIL import Image
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.9), gridspec_kw={"width_ratios": [1.35, 1]}, layout="constrained")
    ax[0].imshow(Image.open(img))
    ax[0].set_axis_off()
    ax[0].set_title("RVCE campus: detections (amber), AI-drafted outlines (green)")
    names = {"Trained in Connecticut, USA": "Trained in USA\n(Connecticut)",
             "Trained in Germany (WorldView-3)": "Trained in Germany\n(WorldView-3)",
             "Trained in Bengaluru + object fill": "Trained in Bengaluru\n(+ object fill)"}
    keys = list(d["detectors"])
    rec = [d["detectors"][k]["obj_recall"] for k in keys]
    prec = [d["detectors"][k]["obj_precision"] for k in keys]
    y = np.arange(len(keys))
    ax[1].barh(y - 0.18, rec, 0.34, color=COL[1], label="installations found")
    ax[1].barh(y + 0.18, prec, 0.34, color=COL[0], label="detections correct")
    for yy, v in zip(y, rec):
        ax[1].text(v + 0.02, yy - 0.18, f"{v*100:.0f}%", va="center", fontsize=8)
    for yy, v in zip(y, prec):
        ax[1].text(v + 0.02, yy + 0.18, f"{v*100:.0f}%", va="center", fontsize=8)
    ax[1].set_yticks(y, [names.get(k, k) for k in keys], fontsize=8)
    ax[1].invert_yaxis()
    ax[1].set_xlim(0, 1)
    ax[1].set_xlabel(f"Share of the {d['n_true']} RVCE installations / of detections")
    ax[1].legend(loc="lower right", fontsize=8)
    ax[1].set_title("Detector trained where?")
    return save(fig, "fig_rvce")


ALL = [fig_models, fig_resolution, fig_resolution_clark, fig_features, fig_kmeans, fig_transfer, fig_adapt, fig_rvce]

if __name__ == "__main__":
    for f in ALL:
        print(f.__name__, f())
