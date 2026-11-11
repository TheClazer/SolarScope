"""Lab: the research results as figures with plain-language takeaways (same figures as the paper)."""
import json
import sys
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from .widgets import Card, muted, run_task
from .. import figures as FG

RES = FG.RES

SECTIONS = [
    ("fig_resolution", "How sharp must the satellite imagery be?", "Main research question · Unit III",
     "The same detectors trained and tested at 30 cm to 120 cm per pixel. Dashed: trained on sharp imagery and applied "
     "to coarser imagery (a sensor mismatch). Middle: small rooftop systems vanish first."),
    ("fig_models", "Seven classifiers compared", "Units III–IV",
     "Decision tree, KNN, naive Bayes, logistic regression, bagging, random forest and AdaBoost on the same pixels. "
     "Thresholds chosen on a validation split, scores on unseen test tiles."),
    ("fig_features", "Which clues matter?", "Unit III · interpretability",
     "Random-forest feature importance at two resolutions, and how much F1 is lost when a whole group of clues "
     "is removed (ablation)."),
    ("fig_transfer", "Does it work somewhere else?", "Generalisation",
     "Detectors trained on one city or sensor and tested on another."),
    ("fig_kmeans", "Unsupervised segmentation", "Unit V · K-means",
     "Elbow and silhouette to choose k, and how well the best single cluster matches the real panels."),
    ("fig_adaptation", "Fixing it with a few clicks", "Human in the loop",
     "Correction clicks from a new city added to a foreign detector: do a few clicks repair it?"),
]


def takeaway(fig):
    def load(n):
        p = RES / f"{n}.json"
        return json.loads(p.read_text()) if p.exists() else None
    try:
        if fig == "fig_models":
            d = load("e1_connecticut")
            best = max(d["models"].items(), key=lambda kv: kv[1]["pooled"]["f1"])
            return (f"Best: {best[0]} with pixel F1 {best[1]['pooled']['f1']:.2f} and {best[1]['obj_recall']*100:.0f}% "
                    "of installations found.")
        if fig == "fig_resolution":
            d = load("e2_connecticut")
            rf = d["matched"].get("Random Forest")
            g = d["gsds"]
            f = [r["pooled"]["f1"] for r in rf]
            half = next((g[i] for i, v in enumerate(f) if v < f[0] / 2), None)
            return (f"F1 falls from {f[0]:.2f} at {g[0]*100:.0f} cm to {f[-1]:.2f} at {g[-1]*100:.0f} cm"
                    + (f"; it halves by {half*100:.0f} cm." if half else "."))
        if fig == "fig_features":
            d = load("e4_connecticut")
            fine = d["by_gsd"][sorted(d["by_gsd"])[0]]
            drops = {k: fine["all_features_f1"] - v for k, v in fine["drop_group"].items()}
            k = max(drops, key=drops.get)
            return f"At 30 cm the {k} clues matter most: removing them costs {drops[k]:.2f} F1."
        if fig == "fig_kmeans":
            d = load("e5_connecticut")
            return f"The best single K-means cluster reaches F1 {d['best_cluster_f1_mean']:.2f} without any labels."
        if fig == "fig_adaptation":
            d = load("e6_adaptation")
            return f"F1 goes from {d['f1'][0]:.2f} with no clicks to {d['f1'][-1]:.2f} with {d['clicks'][-1]} clicks."
        if fig == "fig_transfer":
            d = load("e3_transfer")
            w = list(d["within"].values())
            t = list(d["transfer"].values())
            if w and t:
                return (f"Same-source F1 averages {sum(x['pooled']['f1'] for x in w)/len(w):.2f}; "
                        f"cross-source {sum(x['pooled']['f1'] for x in t)/len(t):.2f}.")
    except Exception:
        return ""
    return ""


class FigureLabel(QtWidgets.QLabel):
    def __init__(self):
        super().__init__()
        self.pm = None
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumHeight(220)

    def set_path(self, p):
        self.pm = QtGui.QPixmap(str(p)) if p and Path(p).exists() else None
        if self.pm is None:
            self.setText("Not run yet. Press “Run experiments”.")
        self._fit()

    def resizeEvent(self, e):
        self._fit()
        super().resizeEvent(e)

    def _fit(self):
        if self.pm:
            self.setPixmap(self.pm.scaled(self.width() - 4, 2000, Qt.KeepAspectRatio, Qt.SmoothTransformation))


class LabPage(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        top = QtWidgets.QHBoxLayout()
        top.addWidget(muted("Every figure here also appears in the paper. Results come from unseen test tiles."))
        top.addStretch(1)
        self.prog = muted("")
        top.addWidget(self.prog)
        b = QtWidgets.QPushButton("Run experiments")
        b.setToolTip("Re-runs all experiments in the background (takes a while), then refreshes the figures")
        b.clicked.connect(self.run_all)
        top.addWidget(b)
        lay.addLayout(top)
        sa = QtWidgets.QScrollArea()
        sa.setWidgetResizable(True)
        inner = QtWidgets.QWidget()
        inner.setObjectName("page")
        sa.setWidget(inner)
        self.grid = QtWidgets.QVBoxLayout(inner)
        self.grid.setSpacing(12)
        self.cards = []
        for key, title, badge, text in SECTIONS:
            c = Card(title, badge=badge)
            c.add(muted(text))
            tk = QtWidgets.QLabel("")
            tk.setWordWrap(True)
            tk.setObjectName("warn")
            c.add(tk)
            fl = FigureLabel()
            c.add(fl, 1)
            self.grid.addWidget(c)
            self.cards.append((key, fl, tk))
        self.grid.addStretch(1)
        lay.addWidget(sa, 1)
        self.refresh()

    def refresh(self):
        for f in FG.ALL:
            try:
                f()
            except Exception:
                pass
        for key, fl, tk in self.cards:
            fl.set_path(FG.FIG / f"{key}.png")
            t = takeaway(key)
            tk.setText(t)
            tk.setVisible(bool(t))

    def run_all(self):
        from .. import experiments as E

        def job(report):
            keys = list(E.ALL)
            for i, k in enumerate(keys):
                report(i, len(keys))
                E.ALL[k]()
            return True

        self.prog.setText("Running experiments…")
        run_task(self, job, on_progress=lambda i, n: self.prog.setText(f"Running experiment {i+1} of {n}…"),
                 on_done=lambda _: (self.prog.setText("Done."), self.refresh()))
