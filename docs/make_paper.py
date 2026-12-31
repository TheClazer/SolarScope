"""Builds the IEEE conference paper: docs/latex/SolarScope_IEEE.tex and its figures.
Scores are read from results/*.json, so the paper cannot drift from the experiments.

    python docs/make_paper.py            text and charts
    python docs/make_paper.py --rvce     also redraws the RVCE figure and its sampling check (needs data/raw/rvce, models/)

Then compile docs/latex/SolarScope_IEEE.tex with pdflatex or tectonic, or upload the folder to Overleaf.
"""
import json
import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT, FIGS, RES = ROOT / "docs" / "latex", ROOT / "docs" / "latex" / "figures", ROOT / "results"
load = lambda n: json.loads((RES / f"{n}.json").read_text(encoding="utf-8"))
f2 = lambda x: f"{x:.2f}"
pc = lambda x: f"{100 * x:.0f}\\%"
BLUE, AMBER, INK, GREY = "#2F6296", "#D98A0B", "#1F2A3C", "#7F8895"
plt.rcParams.update({"font.family": "Times New Roman", "mathtext.fontset": "stix", "font.size": 8, "axes.labelsize": 8,
                     "legend.fontsize": 7, "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.linewidth": .6, "axes.grid": True, "grid.alpha": .25, "grid.linewidth": .5,
                     "legend.frameon": False, "pdf.fonttype": 42, "savefig.bbox": "tight", "savefig.pad_inches": .02})

E1, E2, E3, E4, E5, E6 = (load(n) for n in ("e1_connecticut", "e2_connecticut", "e3_transfer", "e4_connecticut", "e5_connecticut", "e6_adaptation"))
EC, SR, SC, RV = load("e2_clark"), load("shape_rvce"), load("shape_connecticut"), load("rvce_case")
V = {}                                                   # every number quoted in the text


def save(fig, name):
    FIGS.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGS / f"{name}.pdf")
    plt.close(fig)


def wilson(k, n, z=1.96):
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f"{100 * (c - h):.0f}--{100 * (c + h):.0f}\\%"


# ------------------------------------------------------------------ overfitting demonstration (small pixel sample)
def depth_study():
    from solarscope import livelab as L
    from solarscope.ml.base import make_model
    (F, yf), (X, yv), (C, yc) = L.pixels()
    tree = make_model("Decision Tree", {"max_depth": 20, "min_samples_leaf": 1}).fit(F, yf)
    forest = make_model("Random Forest", {"n_trees": 30, "max_depth": 14, "min_samples_leaf": 3}).fit(F, yf)
    d = np.arange(1, 21)
    curve = {n: [L.scores(p, y)["f1"] for p in L.by_depth([tree], A, 20)[1:]]
             for n, A, y in (("Training photos", F, yf), ("Validation photos", X, yv), ("Test photos", C, yc))}
    fig, ax = plt.subplots(figsize=(3.4, 1.85))
    for (n, v), c, s in zip(curve.items(), (INK, BLUE, AMBER), ("-", "--", "-")):
        ax.plot(d, v, s, color=c, lw=1.3, marker="o", ms=2.2, label=n)
    ax.set(xlabel="Maximum depth of the decision tree", ylabel="Pixel F1", ylim=(.74, 1.01), xticks=[1, 5, 10, 15, 20])
    ax.legend(loc="lower center")
    save(fig, "depth")
    tr, va, te = curve.values()
    V.update(d_tr=f2(tr[-1]), d_te=f2(te[-1]), d_best=str(int(np.argmax(va)) + 1), d_best_te=f2(te[int(np.argmax(va))]),
             d_rf=f2(L.scores(forest.predict_proba(C)[:, 1], yc)["f1"]), d_n=f"{len(yf):,}")


def ablation_figure():
    gs, names = list(E4["by_gsd"]), ["texture", "context", "colour", "geometry"]
    fig, ax = plt.subplots(figsize=(3.4, 1.7))
    for i, (g, c) in enumerate(zip(gs, (BLUE, AMBER))):
        r = E4["by_gsd"][g]
        ax.bar(np.arange(4) + (i - .5) * .36, [r["all_features_f1"] - r["drop_group"][n] for n in names], .34, color=c,
               label=f"{float(g):.2f} m per pixel")
    ax.axhline(0, color=INK, lw=.7)
    ax.set_xticks(range(4), [n.capitalize() for n in names])
    ax.set_ylabel("Pixel F1 lost")
    ax.grid(axis="x", visible=False)
    ax.legend()
    save(fig, "ablation")
    a, b = E4["by_gsd"][gs[0]], E4["by_gsd"][gs[1]]
    V.update(ab_all=f2(a["all_features_f1"]), ab_tex=f2(a["drop_group"]["texture"]), ab_all8=f2(b["all_features_f1"]),
             ab_tex8=f2(b["drop_group"]["texture"]), ab_only=f2(a["only_group"]["texture"]), ab_geo=f2(a["drop_group"]["geometry"]))


def mean3(d, part, fn):
    return np.mean([[fn(r) for r in d[part][m]] for m in d["matched"]], 0)


def resolution_figure():
    g = np.array(E2["gsds"])
    pix, ins = (lambda r: r["pooled"]["f1"]), (lambda r: r["pooled"]["obj_f1"])
    fig, ax = plt.subplots(1, 3, figsize=(7.1, 1.95), layout="constrained")
    for a, fn, t in ((ax[0], pix, "Pixel F1"), (ax[1], ins, "Installation F1")):
        a.plot(g, mean3(E2, "matched", fn), "o-", color=BLUE, ms=3, lw=1.3, label="Retrained at each resolution")
        a.plot(g, mean3(E2, "trained_fine", fn), "s--", color=AMBER, ms=3, lw=1.3, label="Trained at 0.30 m only")
        a.set(ylabel=t, ylim=(0, .8))
    ax[0].legend(loc="lower left")
    for (b, c, s) in zip(E2["matched"]["Bagging"][0]["size_recall"], (AMBER, GREY, INK), ("s--", "^-", "o-")):
        n = E2["matched"]["Bagging"][0]["size_recall"][b][1]
        lab = {"s": "Under 15 m²", "m": "15 to 60 m²", "l": "Over 60 m²"}[b[0]]
        y = mean3(E2, "matched", lambda r: r["size_recall"][b][0])
        ax[2].plot(g, y, s, color=c, ms=3, lw=1.3)
        ax[2].text(1.2, y[-3:].max() + .05, f"{lab} ({n})", color=c, ha="right", fontsize=7)
    ax[2].set(ylabel="Share found", ylim=(0, 1), yticks=[0, .25, .5, .75, 1])
    for a, k in zip(ax, "abc"):
        a.set_xlabel(f"Metres per pixel\n({k})")
    save(fig, "resolution")
    i8, i12 = E2["gsds"].index(.8), E2["gsds"].index(1.2)
    m, t = mean3(E2, "matched", ins), mean3(E2, "trained_fine", ins)
    mp, tp = mean3(E2, "matched", pix), mean3(E2, "trained_fine", pix)
    sm = mean3(E2, "matched", lambda r: next(v[0] for k, v in r["size_recall"].items() if k[0] == "s"))
    lg = mean3(E2, "matched", lambda r: next(v[0] for k, v in r["size_recall"].items() if k[0] == "l"))
    c8, c, ct = EC["gsds"].index(.8), mean3(EC, "matched", ins), mean3(EC, "trained_fine", ins)
    V.update(r3=f2(m[0]), r8=f2(m[i8]), r12=f2(m[i12]), t8=f2(t[i8]), p8=f2(mp[i8]), tp8=f2(tp[i8]), sm_lo=pc(sm.min()), sm_hi=pc(sm.max()),
             lg_lo=pc(lg.min()), lg_hi=pc(lg.max()), c3=f2(c[0]), c8=f2(c[c8]), ct8=f2(ct[c8]))


def rvce_figure():
    """Labels, first forest and full pipeline on the campus, plus the same models on a denser prediction grid."""
    from scipy import ndimage as ndi
    from solarscope import experiments as E, scan, shape as S
    from solarscope.engine import train_detector
    from solarscope.train_shape import score, votes
    scene, det, st, check = E.splits("rvce")[2][0], train_detector("rvce", "Random Forest", .3), scan.shape_stage(), {}
    for grid in (150_000, 350_000, 2_500_000):
        img, truth, p = votes(det.model, scene, max_points=grid)
        one = S.propose(img, p, .3, det.threshold, st["fill"])
        lab, F = S.blobs(img, p, .3, S.propose(img, p, .3, st["propose"], st["fill"]))
        two = S.finish(img, p, lab, F, st["model"].predict_proba(F)[:, 1], st["cut"], .3)[1]
        check[str(grid)] = {k: {a: float(b) for a, b in score([(m, truth)]).items()} for k, m in (("one", one), ("whole", two))}
        if grid == 150_000:
            draw = img, truth, one, two
    (RES / "rvce_grid_check.json").write_text(json.dumps(check, indent=1))
    img, truth, one, two = draw
    from solarscope.detect import group_labels
    base = img.astype(float).mean(2, keepdims=True) * .55 + 255 * .45
    fig, ax = plt.subplots(1, 2, figsize=(7.1, 3.15), layout="constrained")
    good, bad, lab_c = (31, 98, 170), (222, 110, 0), "#111111"
    for a, m, t in zip(ax, (one, two), ("(a) First forest with object fill", "(b) Full detector")):
        o, (g, n) = np.repeat(base, 3, 2), group_labels(m, .3)
        hit = np.concatenate([[False], np.asarray(ndi.maximum(truth, g, range(1, n + 1))).astype(bool)])
        o[m & hit[g]], o[m & ~hit[g]] = good, bad
        a.imshow(o.astype(np.uint8))
        a.contour(ndi.binary_dilation(truth, iterations=2), [.5], colors=lab_c, linewidths=.55)
        c = np.array(ndi.center_of_mass(m, g, np.flatnonzero(~hit)[1:]))
        a.scatter(c[:, 1], c[:, 0], s=26, facecolors="none", edgecolors=[np.array(bad) / 255], linewidths=.7)
        a.set_axis_off()
        a.set_title(f"{t}: {hit.sum()} correct, {n - hit.sum()} false", fontsize=8, y=-.09)
        a.plot([80, 80 + 200 / .3], [2215, 2215], color="black", lw=2.5, solid_capstyle="butt")
        a.text(80 + 100 / .3, 2165, "200 m", ha="center", fontsize=7, weight="bold",
               bbox={"facecolor": "white", "alpha": .8, "edgecolor": "none", "pad": 1})
    fig.savefig(FIGS / "rvce.pdf", dpi=300)
    plt.close(fig)


# ------------------------------------------------------------------ tables
def tables():
    order = sorted(E1["models"], key=lambda m: -E1["models"][m]["pooled"]["obj_f1"])
    nice = {"KNN": "$k$-nearest neighbours", "Naive Bayes": "Naive Bayes", "Random Forest": "Random forest",
            "Decision Tree": "Decision tree", "Logistic Regression": "Logistic regression"}
    keys = ["precision", "recall", "f1", "obj_precision", "obj_recall", "obj_f1"]
    top = {k: max(E1["models"][m]["pooled"][k] for m in order) for k in keys}
    row = lambda m: " & ".join([nice.get(m, m)] + [(r"\textbf{%s}" if E1["models"][m]["pooled"][k] == top[k] else "%s")
                                                   % f2(E1["models"][m]["pooled"][k]) for k in keys]) + r" \\"
    V["t_models"] = "\n".join(map(row, order))
    M = {m: E1["models"][m] for m in order}
    ci = lambda m: "--".join(f2(x) for x in M[m]["scene_f1_ci"])
    V.update(rf_o=f2(M["Random Forest"]["pooled"]["obj_f1"]), rf_p=f2(M["Random Forest"]["pooled"]["f1"]),
             bg_o=f2(M["Bagging"]["pooled"]["obj_f1"]), bg_p=f2(M["Bagging"]["pooled"]["f1"]), nb_o=f2(M["Naive Bayes"]["pooled"]["obj_f1"]),
             ad_o=f2(M["AdaBoost"]["pooled"]["obj_f1"]), ad_r=f2(M["AdaBoost"]["pooled"]["recall"]), rf_ci=ci("Random Forest"), bg_ci=ci("Bagging"),
             n_px=f"{E1['n_train_pixels']:,}")
    src = [("connecticut", "Connecticut"), ("bradbury", "Modesto"), ("clark", "Germany"), ("jiang_pv08", "China")]

    def cell(a, b):
        r = E3["within"][a] if a == b else E3["transfer"][f"{a} → {b}"]
        t = f"{f2(r['pooled']['f1'])} / {f2(r['pooled']['obj_f1'])}"
        return r"\textbf{%s}" % t if a == b else t
    V["t_transfer"] = "\n".join(" & ".join([n] + [cell(a, b) for b, _ in src]) + r" \\" for a, n in src)
    V.update(w_mean=f2(np.mean([v["pooled"]["f1"] for v in E3["within"].values()])), x_mean=f2(np.mean([v["pooled"]["f1"] for v in E3["transfer"].values()])),
             x_best=f2(max(v["pooled"]["f1"] for v in E3["transfer"].values())))
    line = lambda n, r: f"{n} & {pc(r['found'])} & {pc(r['correct'])} & {f2(r['installation_f1'])} & {f2(r['pixel_f1'])} " + r"\\"
    stage = (("First forest", "test_one_stage"), ("With shape check", "test_two_stage"), ("With completion", "test_whole"))
    V["t_shape"] = "\n".join([r"\multicolumn{5}{l}{\emph{RVCE campus, Bengaluru (17 installations)}} \\"] + [line(n, SR[k]) for n, k in stage]
                             + [r"\hline", r"\multicolumn{5}{l}{\emph{Connecticut, 30 tiles (%d installations)}} \\" % SC["test_whole"]["n_true"]]
                             + [line(n, SC[k]) for n, k in stage])
    one, two = SR["test_one_stage"], SR["test_whole"]
    n = lambda r, a, b: round(r[a] * r[b])
    fo, co, ft, ct = n(one, "found", "n_true"), n(one, "correct", "n_pred"), n(two, "found", "n_true"), n(two, "correct", "n_pred")
    q = lambda r: f"{pc(r['found'])} & {pc(r['correct'])} & {f2(r['installation_f1'])}"
    V["t_grid"] = "\n".join(f"{int(k):,} & {q(g['one'])} & {q(g['whole'])} " + r"\\" for k, g in load("rvce_grid_check").items())
    fill = RV["object_fill"]["val_pixel_f1"]
    V.update(s1f=pc(one["found"]), s1c=pc(one["correct"]), s2f=pc(two["found"]), s2c=pc(two["correct"]), s1n=str(one["n_pred"]), s2n=str(two["n_pred"]),
             s1fk=str(fo), s1ck=str(co), s2fk=str(ft), s2ck=str(ct), s1fi=wilson(fo, 17), s2fi=wilson(ft, 17), s2ci=wilson(ct, two["n_pred"]),
             s1o=f2(one["installation_f1"]), s2o=f2(two["installation_f1"]), blobs=f"{SR['training_blobs']:,}", real=str(SR["training_blobs_real"]),
             k1c=pc(SC["test_one_stage"]["correct"]), k2c=pc(SC["test_whole"]["correct"]), k1f=pc(SC["test_one_stage"]["found"]),
             k2f=pc(SC["test_whole"]["found"]), k1o=f2(SC["test_one_stage"]["installation_f1"]), k2o=f2(SC["test_whole"]["installation_f1"]),
             k1p=f2(SC["test_one_stage"]["pixel_f1"]), k2p=f2(SC["test_whole"]["pixel_f1"]),
             fill0=f2(fill["pixel only"]), fill1=f2(fill["object fill"]), km=f2(E5["best_cluster_f1_mean"]),
             cl0=f2(E6["f1"][0]), cl2=f2(E6["f1"][-1]), clt=f2(E6["target_only_f1"]))


if __name__ == "__main__":
    if "--rvce" in sys.argv:
        FIGS.mkdir(parents=True, exist_ok=True)
        rvce_figure()
    depth_study(), ablation_figure(), resolution_figure(), tables()
    tex = (ROOT / "docs" / "paper_template.tex").read_text(encoding="utf-8")
    for k, v in V.items():
        if f"<<{k}>>" not in tex:
            print("not used in the text:", k, v[:40])
        tex = tex.replace(f"<<{k}>>", v)
    assert "<<" not in tex, tex[tex.index("<<"):][:40]
    (OUT / "SolarScope_IEEE.tex").write_text(tex, encoding="utf-8")
    print("wrote", OUT / "SolarScope_IEEE.tex")
