"""Main screen: pick a scene, choose the satellite resolution, see detections, ask why, correct mistakes."""
import os

import numpy as np
from PIL import Image
from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from . import theme
from .image_view import ImageView, heat_rgba, outline, SEG_COLORS
from .widgets import Card, Bars, TreeView, muted, run_task, hline, CLASS_NAMES
from .. import data as D
from ..engine import train_detector, Analysis, APP_MODELS
from ..features import NAMES, GROUPS, N_FEATURES
from ..experiments import GSDS

GROUP_COLORS = {"colour": "#2563EB", "texture": "#9333EA", "geometry": "#EA580C", "context": "#0891B2"}
SENSOR = {0.30: "WorldView-3 / Maxar class", 0.40: "Pléiades Neo class", 0.50: "Pléiades / WorldView-2 class",
          0.65: "SuperView class", 0.80: "Gaofen-2 class", 1.00: "Gaofen / Cartosat class", 1.20: "Coarse VHR"}
DATASET_NAMES = {"rvce": "RVCE campus, Bengaluru (29 cm)", "connecticut": "Connecticut, USA (30 cm)", "bradbury": "Modesto, USA (30 cm)",
                 "jiang_pv08": "China, Gaofen-2 satellite (80 cm)", "clark": "Germany, WorldView-3 satellite (31 cm)"}


class DetectPage(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        self.datasets = D.available(demos=True)
        self.scene = None
        self.custom = None                 # (name, image) of a user-opened image
        self.analysis = None
        self.detectors = {}
        self.token = 0
        self.tool = "inspect"

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        # ---------------- toolbar
        bar = QtWidgets.QHBoxLayout()
        bar.setSpacing(8)
        self.ds_box = QtWidgets.QComboBox()
        for k in self.datasets:
            self.ds_box.addItem(DATASET_NAMES.get(k, k), k)
        self.ds_box.currentIndexChanged.connect(self._fill_scenes)
        bar.addWidget(self.ds_box)
        self.sc_box = QtWidgets.QComboBox()
        self.sc_box.setMinimumWidth(190)
        self.sc_box.currentIndexChanged.connect(lambda _: self.load_scene())
        bar.addWidget(self.sc_box)
        for txt, d in (("‹", -1), ("›", 1)):
            b = QtWidgets.QPushButton(txt)
            b.setFixedWidth(34)
            b.setToolTip("Previous / next scene")
            b.clicked.connect(lambda _=False, d=d: self.sc_box.setCurrentIndex(
                (self.sc_box.currentIndex() + d) % max(1, self.sc_box.count())))
            bar.addWidget(b)
        b = QtWidgets.QPushButton("Open image…")
        b.setObjectName("ghost")
        b.clicked.connect(self.open_image)
        bar.addWidget(b)
        bar.addStretch(1)
        bar.addWidget(muted("Satellite resolution"))
        self.res = QtWidgets.QSlider(Qt.Horizontal)
        self.res.setRange(0, len(GSDS) - 1)
        self.res.setPageStep(1)
        self.res.setFixedWidth(170)
        self.res.valueChanged.connect(self._res_label)
        self.res.sliderReleased.connect(self.analyse)
        self.res.valueChanged.connect(lambda _: None if self.res.isSliderDown() else self.analyse())
        bar.addWidget(self.res)
        self.res_lbl = QtWidgets.QLabel()
        self.res_lbl.setMinimumWidth(210)
        bar.addWidget(self.res_lbl)
        bar.addSpacing(6)
        self.model_box = QtWidgets.QComboBox()
        self.model_box.addItems(APP_MODELS)
        self.model_box.setToolTip("Which classifier finds the panels")
        self.model_box.currentIndexChanged.connect(lambda _: self.analyse())
        bar.addWidget(self.model_box)
        root.addLayout(bar)

        # ---------------- view + tool row
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(6)
        self.views = {}
        for key, txt, tip, on in (("panels", "Detected panels", "Orange = where the brain found panels", True),
                                  ("heat", "Confidence heatmap", "How sure the brain is, pixel by pixel", False),
                                  ("segments", "K-means segments", "Unsupervised grouping of the image into regions", False),
                                  ("truth", "Ground truth", "Green outline = panels labelled by people", True)):
            b = QtWidgets.QPushButton(txt)
            b.setCheckable(True)
            b.setChecked(on)
            b.setToolTip(tip)
            b.toggled.connect(lambda _: self.render())
            row.addWidget(b)
            self.views[key] = b
        row.addSpacing(18)
        self.tools = QtWidgets.QButtonGroup(self)
        for key, txt, tip in (("inspect", "Inspect", "Click anywhere to see why the brain decided that"),
                              ("panel", "Mark panel", "Click on a missed panel"),
                              ("not", "Mark not panel", "Click on a false detection")):
            b = QtWidgets.QPushButton(txt)
            b.setCheckable(True)
            b.setChecked(key == "inspect")
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, k=key: setattr(self, "tool", k))
            self.tools.addButton(b)
            row.addWidget(b)
        row.addStretch(1)
        self.status = muted("")
        self.status.setWordWrap(False)
        row.addWidget(self.status)
        self.progress = QtWidgets.QProgressBar()
        self.progress.setFixedWidth(120)
        self.progress.setTextVisible(False)
        self.progress.hide()
        row.addWidget(self.progress)
        root.addLayout(row)

        # ---------------- image + side panel
        mid = QtWidgets.QHBoxLayout()
        mid.setSpacing(10)
        frame = QtWidgets.QFrame()
        frame.setObjectName("card")
        fl = QtWidgets.QVBoxLayout(frame)
        fl.setContentsMargins(1, 1, 1, 1)
        self.view = ImageView()
        self.view.clicked.connect(self.on_click)
        fl.addWidget(self.view)
        mid.addWidget(frame, 1)

        side = QtWidgets.QScrollArea()
        side.setWidgetResizable(True)
        side.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        side.setFixedWidth(392)
        inner = QtWidgets.QWidget()
        inner.setObjectName("page")
        side.setWidget(inner)
        sl = QtWidgets.QVBoxLayout(inner)
        sl.setContentsMargins(0, 0, 8, 0)
        sl.setSpacing(10)

        c = Card("Result")
        self.kpis = QtWidgets.QGridLayout()
        self.kpi = {}
        for i, (k, lab) in enumerate((("n", "installations"), ("area", "panel area"), ("kw", "est. capacity"))):
            v = QtWidgets.QLabel("–")
            v.setObjectName("big")
            l = muted(lab)
            self.kpis.addWidget(v, 0, i)
            self.kpis.addWidget(l, 1, i)
            self.kpi[k] = v
        c.add(self.kpis)
        self.truth_lbl = muted("")
        c.add(self.truth_lbl)
        sl.addWidget(c)

        self.why = Card("Why here?")
        self.why_hint = muted("Choose Inspect and click anywhere on the image.")
        self.why.add(self.why_hint)
        self.why_prob = QtWidgets.QLabel("")
        self.why.add(self.why_prob)
        self.why_bars = Bars(row_h=17, label_w=118)
        self.why.add(self.why_bars)
        self.why_note = muted("")
        self.why.add(self.why_note)
        sl.addWidget(self.why)

        c = Card("Your corrections")
        self.corr_lbl = muted("Use Mark panel / Mark not panel to fix mistakes, then retrain.")
        c.add(self.corr_lbl)
        r2 = QtWidgets.QHBoxLayout()
        self.retrain_btn = QtWidgets.QPushButton("Retrain with corrections")
        self.retrain_btn.setObjectName("primary")
        self.retrain_btn.clicked.connect(self.retrain)
        r2.addWidget(self.retrain_btn)
        b = QtWidgets.QPushButton("Undo all")
        b.clicked.connect(self.undo_corrections)
        r2.addWidget(b)
        c.add(r2)
        sl.addWidget(c)

        c = Card("Installations")
        self.table = QtWidgets.QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Area (m²)", "Capacity (kW)", "Confidence"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.table.setMinimumHeight(220)
        self.table.cellClicked.connect(self._zoom_to)
        c.add(self.table)
        sl.addWidget(c, 1)
        mid.addWidget(side)
        root.addLayout(mid, 1)

        self._res_label(0)
        self._fill_scenes()

    # ------------------------------------------------------------------ scenes
    def gsd(self):
        return GSDS[self.res.value()]

    def _res_label(self, _=None):
        g = self.gsd()
        self.res_lbl.setText(f"<b>{g*100:.0f} cm</b> per pixel · <span style='color:{theme.MUTED}'>{SENSOR.get(g, '')}</span>")

    def source(self):
        return self.ds_box.currentData()

    def det_source(self):
        """Dataset whose detector is used. Unlabelled demo scenes borrow one (RVCE uses Connecticut)."""
        sc = self.datasets.get(self.source(), [None])[0]
        return (sc.meta.get("detector") if sc else None) or self.source()

    def _fill_scenes(self):
        self.sc_box.blockSignals(True)
        self.sc_box.clear()
        src = self.source()
        if src:
            scenes = self.datasets[src]
            # test tiles first: those were never seen in training
            for sc in sorted(scenes, key=lambda s: (s.split != "test", s.name)):
                self.sc_box.addItem(f"{sc.name}  ·  {'test' if sc.split == 'test' else 'training'} tile", sc)
            native = scenes[0].gsd
            first = next((i for i, g in enumerate(GSDS) if g >= native - 0.011), 0)
            self.res.blockSignals(True)
            self.res.setValue(first)
            self.res.blockSignals(False)
            self._res_label()
        self.sc_box.blockSignals(False)
        self.load_scene()

    def load_scene(self):
        self.custom = None
        self.scene = self.sc_box.currentData()
        self.view.clear_marks()
        self.analyse(fit=True)

    def open_image(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Open a satellite or aerial image", "",
                                                        "Images (*.png *.jpg *.jpeg *.tif *.tiff *.bmp)")
        if not path:
            return
        g, ok = QtWidgets.QInputDialog.getDouble(self, "Image resolution", "Metres per pixel (ground sampling distance):",
                                                 0.30, 0.05, 2.0, 2)
        if not ok:
            return
        img = np.array(Image.open(path).convert("RGB"))
        self.custom = (os.path.basename(path), img, g)
        self.view.clear_marks()
        self.analyse(fit=True)

    # ------------------------------------------------------------------ analysis
    def current_pixels(self):
        g = self.gsd()
        if self.custom:
            name, img, native = self.custom
            if g > native * 1.01:
                s = native / g
                img = np.array(Image.fromarray(img).resize((int(img.shape[1] * s), int(img.shape[0] * s)), Image.BOX))
            return img, None, max(g, native), max(g, native) / native
        if self.scene is None:
            return None, None, g, 1.0
        img, msk = self.scene.resampled(g)
        gg = max(g, self.scene.gsd)
        return img, msk, gg, gg / self.scene.gsd

    def analyse(self, fit=False):
        img, msk, gsd, scale = self.current_pixels()
        if img is None:
            self.view.set_message("No dataset found in data/raw")
            return
        self.view.set_image(img, fit=fit or self.view.shape is None, scale=scale)
        self.token += 1
        tok = self.token
        src, name = self.det_source(), self.model_box.currentText()
        key = (src, name, round(gsd, 2))
        self._busy(True, f"Finding panels with {name} at {gsd*100:.0f} cm…")

        def job(report):
            det = self.detectors.get(key) or train_detector(src, name, gsd, report=report)
            return det, Analysis(img, msk, gsd, det)

        def done(res):
            if tok != self.token:
                return
            det, an = res
            self.detectors[key] = det
            self.analysis = an
            self._busy(False)
            self.why_hint.show()                     # old explanation belongs to the previous image
            self.why_prob.setText("")
            self.why_bars.set_items([])
            self.why_note.setText("")
            self.render()
            self.refresh_side()

        run_task(self, job, on_done=done, on_progress=self._prog, on_error=lambda e: self._busy(False, "Failed"))

    def _busy(self, on, text=""):
        self.progress.setVisible(on)
        self.progress.setRange(0, 0) if on else None
        self.status.setText(text)

    def _prog(self, i, n):
        self.progress.setRange(0, n)
        self.progress.setValue(i)
        if "training" not in self.status.text():
            self.status.setText(f"Training {self.model_box.currentText()} once for this resolution (cached after)…")

    # ------------------------------------------------------------------ rendering
    def render(self):
        a = self.analysis
        if a is None:
            return
        h, w = a.pred.shape
        rgba = np.zeros((h, w, 4), np.uint8)
        if self.views["segments"].isChecked():
            seg = a.kmeans()
            rgba[..., :3] = SEG_COLORS[seg % len(SEG_COLORS)]
            rgba[..., 3] = 110
        if self.views["heat"].isChecked():
            hm = heat_rgba(a.prob)
            on = hm[..., 3] > 0
            rgba[on] = hm[on]
        if self.views["panels"].isChecked():
            fill = a.pred
            rgba[fill] = (245, 158, 11, 120)
            rgba[outline(fill, 2)] = (245, 158, 11, 255)
        if self.views["truth"].isChecked() and a.truth is not None:
            rgba[outline(a.truth, 2)] = (34, 197, 94, 255)
        self.view.set_overlay(rgba)

    def refresh_side(self):
        a = self.analysis
        n = len(a.installs)
        area = sum(i["area_m2"] for i in a.installs)
        self.kpi["n"].setText(f"{n}")
        self.kpi["area"].setText(f"{area:,.0f} m²")
        self.kpi["kw"].setText(f"{area * 0.2:,.0f} kW")
        bengaluru = self.source() == "rvce" and not self.custom
        if a.scores:
            s = a.scores
            who = "the team's panel outlines" if bengaluru else "the human labels"
            self.truth_lbl.setText(
                f"Against {who}: found <b>{s['obj_recall']*100:.0f}%</b> of {s['n_true']} installations · "
                f"<b>{s['obj_precision']*100:.0f}%</b> of detections are real · pixel F1 <b>{s['f1']:.2f}</b>")
        elif a.truth is not None:
            self.truth_lbl.setText("This tile has no labelled panels. Any detection here is a false alarm.")
        else:
            self.truth_lbl.setText("Your own image: no ground truth to compare with.")
        if bengaluru:
            seen = "a test scene never used in training" if self.scene.split == "test" else "a training chip"
            self.truth_lbl.setText(self.truth_lbl.text() + f"<br><span style='font-size:8pt'>Trained on Peenya, "
                                   f"Electronic City and Whitefield (Bengaluru), with object-based fill; this is {seen}. Outlines drawn by the project team "
                                   f"(AI-assisted). {self.scene.meta['attribution']}.</span>")
        if self.source() == "clark" and not self.custom:
            self.truth_lbl.setText(self.truth_lbl.text() + "<br><span style='font-size:8pt'>Labels are boxes, so pixel "
                                   "scores understate quality. © 2023 Maxar Technologies, imagery under CC BY-NC 4.0.</span>")
        self.table.setRowCount(n)
        for r, ins in enumerate(sorted(a.installs, key=lambda i: -i["area_m2"])):
            for c, v in enumerate((f"{ins['area_m2']:,.1f}", f"{ins['kw']:,.1f}", f"{ins['confidence']*100:.0f}%")):
                it = QtWidgets.QTableWidgetItem(v)
                it.setData(Qt.UserRole, ins)
                it.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(r, c, it)
        self._corr_text()
        self.status.setText(f"{self.model_box.currentText()} · threshold {a.det.threshold:.2f} · "
                            f"{a.gsd*100:.0f} cm · scroll to zoom, drag to pan")

    def _zoom_to(self, row, _col):
        ins = self.table.item(row, 0).data(Qt.UserRole)
        x0, y0, x1, y1 = ins["bbox"]
        self.view.focus_on((x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, y1 - y0, 40 / max(self.analysis.gsd, 0.1) * 0.3))

    # ------------------------------------------------------------------ interaction
    def on_click(self, x, y, button):
        a = self.analysis
        if a is None:
            return
        tool = self.tool
        if tool == "inspect" and button == 2:
            tool = "not"
        if tool == "inspect":
            self.show_why(x, y)
        else:
            positive = tool == "panel"
            a.correct(x, y, 1 if positive else 0)
            self.view.add_mark(x, y, positive)
            self._corr_text()

    def show_why(self, x, y):
        ex = self.analysis.explain(x, y)
        p = ex["prob"]
        verdict = "Panel" if p >= self.analysis.det.threshold else "Not a panel"
        col = "#B45309" if verdict == "Panel" else theme.MUTED
        self.why_hint.hide()
        self.why_prob.setText(f"<span style='font-size:13pt;font-weight:700;color:{col}'>{verdict}</span>"
                              f"&nbsp;&nbsp;<span style='color:{theme.MUTED}'>panel probability {p*100:.0f}% "
                              f"(threshold {self.analysis.det.threshold*100:.0f}%)</span>")
        pct = ex["pct"]
        self.why_bars.set_items([(NAMES[i], float(pct[i]), GROUP_COLORS[GROUPS[i]], f"{pct[i]*100:.0f}") for i in range(N_FEATURES)])
        note = "Bars: where this spot ranks among all training pixels (percentile). Colour = clue group: " \
               "blue colour · purple texture · orange geometry · teal context."
        if "path" in ex:
            steps = []
            f = ex["features"]
            for n in ex["path"][:-1]:
                steps.append(f"{NAMES[n.feature]} {'≤' if f[n.feature] <= n.threshold else '>'} {n.threshold:.2f}")
            leaf = ex["path"][-1]
            note = "Tree path: " + " → ".join(steps[:6]) + (" → …" if len(steps) > 6 else "") + \
                   f"  ⇒  {CLASS_NAMES[int(np.argmax(leaf.value))]}<br>" + note
        self.why_note.setText(note)

    def _corr_text(self):
        a = self.analysis
        n = len(a.det.corrections) if a else 0
        self.corr_lbl.setText(f"{n} correction{'s' if n != 1 else ''} so far. Each click teaches the brain a small patch "
                              "of pixels; retraining takes a few seconds." if n else
                              "Use Mark panel / Mark not panel to fix mistakes, then retrain.")
        self.retrain_btn.setEnabled(n > 0)

    def retrain(self):
        a = self.analysis
        if not a or not a.det.corrections:
            return
        self._busy(True, "Retraining with your corrections…")

        def job(report=None):
            a.det.retrain()
            a.update()
            return a

        def done(_):
            self._busy(False)
            self.render()
            self.refresh_side()
            self.status.setText("Retrained with your corrections. Every scene now uses the updated brain.")
        run_task(self, job, on_done=done, on_error=lambda e: self._busy(False, "Retrain failed"))

    def undo_corrections(self):
        a = self.analysis
        if not a:
            return
        a.det.corrections = []
        self.view.clear_marks()
        key = (self.det_source(), self.model_box.currentText(), round(a.gsd, 2))
        self.detectors.pop(key, None)
        self.analyse()
