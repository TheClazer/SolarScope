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
    ("fig_resolution", "How sharp must the satellite imagery be?", "Main research question",
     "The same detectors trained and tested at 30 cm to 120 cm per pixel. Dashed: trained on sharp imagery and applied "
     "to coarser imagery (a sensor mismatch). Middle: small rooftop systems vanish first."),
    ("fig_models", "Seven classifiers compared", "Classifier comparison",
     "Decision tree, KNN, naive Bayes, logistic regression, bagging, random forest and AdaBoost on the same pixels. "
     "Thresholds chosen on a validation split, scores on unseen test tiles."),
    ("fig_features", "Which clues matter?", "Interpretability",
     "Random-forest feature importance at two resolutions, and how much F1 is lost when a whole group of clues "
     "is removed (ablation)."),
    ("fig_transfer", "Does it work somewhere else?", "Generalisation",
     "Detectors trained on one city or sensor and tested on another."),
    ("fig_kmeans", "Unsupervised segmentation", "Unsupervised learning",
     "Elbow and silhouette to choose k, and how well the best single cluster matches the real panels."),
    ("fig_rvce", "Does it work on our campus?", "Bengaluru case study",
     "Detectors trained in the USA, in Germany and on three other Bengaluru areas, tested on the RVCE campus "
     "(never used for training). Outlines AI-drafted, to be checked by the team; imagery: Esri, Maxar, Earthstar Geographics, GIS User Community."),
    ("fig_adaptation", "Fixing it with a few clicks", "Human in the loop",
     "Correction clicks from a new city added to a foreign detector: do a few clicks repair it?"),
]


def takeaway(fig):
    """One plain-language sentence per figure, from the same numbers as the paper."""
    from ..facts import facts
    f = facts()
    try:
        if fig == "fig_models":
            return (f"Best: {f['best_model']} with pixel F1 {f['best_f1']:.2f}, finding {f['best_obj_recall']*100:.0f}% "
                    "of installations. Tree ensembles beat single models; naive Bayes is weakest (its clues overlap).")
        if fig == "fig_resolution":
            lo, hi = f["objrec_range"]
            return (f"Retrained for each sharpness, {lo*100:.0f}-{hi*100:.0f}% of installations are found from 30 to 120 cm. "
                    f"Reusing the 30 cm detector at 80 cm drops pixel F1 to {f['f1_80_fine']:.2f} "
                    f"(retrained: {f['f1_80_retrained']:.2f}). Small systems are always the hardest.")
        if fig == "fig_features":
            t = f["texture_drop"]
            return ("Texture matters most at both resolutions: removing the texture clues costs "
                    + " and ".join(f"{v:.2f} F1 at {float(g)*100:.0f} cm" for g, v in sorted(t.items())) + ".")
        if fig == "fig_kmeans":
            return (f"Without labels, the best single K-means cluster only reaches F1 {f['kmeans_best_f1']:.2f}: "
                    "colour regions alone do not isolate panels.")
        if fig == "fig_adaptation":
            c, v = f["clicks"], f["clicks_f1"]
            return (f"F1 stays near {v[0]:.2f} from {c[0]} to {c[-1]} correction clicks: a few clicks cannot repair a "
                    "foreign detector; local training data is needed.")
        if fig == "fig_rvce" and f.get("rvce"):
            rv = f["rvce"]
            blr = rv["detectors"]["Trained in Bengaluru + object fill"]
            return (f"Detectors trained abroad find none of the {rv['n_true']} RVCE installations; the Bengaluru detector finds "
                    f"{blr['obj_recall']*100:.0f}%, though only {blr['obj_precision']*100:.0f}% of its detections are real panels.")
        if fig == "fig_transfer":
            w = f["within_f1"]
            (pair, best) = f["transfer_best"]
            return (f"Within one source, pixel F1 reaches up to {max(w.values()):.2f}; across sources the median is "
                    f"{f['transfer_median']:.2f} (best: {pair}, {best:.2f}). Detectors must be trained for the region.")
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
        intro = muted("Every experiment from the paper. All scores come from test images the models never saw during training.")
        intro.setWordWrap(False)
        top.addWidget(intro)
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
            tk.setObjectName("note")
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
