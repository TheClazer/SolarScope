"""Live detection, laid out as steps: 1 choose a place, 2 choose the satellite sharpness, 3 choose a classifier,
4 read the result, 5 ask why (and correct mistakes)."""
import os

import numpy as np
from PIL import Image
from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from . import theme, anim
from .image_view import ImageView, heat_rgba, outline, SEG_COLORS
from .widgets import Card, Bars, muted, run_task, CLASS_NAMES
from .. import data as D
from ..engine import train_detector, Analysis, APP_MODELS, CACHE
from ..features import NAMES, GROUPS, N_FEATURES
from ..experiments import GSDS

BAR = theme.SKY            # one calm colour for every clue bar
SENSOR = {0.30: "WorldView-3 / Maxar class", 0.40: "Pléiades Neo class", 0.50: "Pléiades / WorldView-2 class",
          0.65: "SuperView class", 0.80: "Gaofen-2 class", 1.00: "Gaofen-1 / Cartosat class", 1.20: "Coarse VHR"}
DATASET_NAMES = {"rvce": "RVCE campus, Bengaluru", "connecticut": "Connecticut, USA (aerial)",
                 "bradbury": "Modesto, USA (aerial)", "jiang_pv08": "China (Gaofen-2 satellite)",
                 "clark": "Germany (WorldView-3 satellite)"}
MODEL_HELP = {"Random Forest": "many decision trees voting (default)", "Decision Tree": "one tree of yes/no questions",
              "KNN": "compares with the most similar known pixels", "Logistic Regression": "a weighted sum of the clues",
              "Naive Bayes": "probabilities of each clue", "AdaBoost": "small trees that fix each other's mistakes",
              "Bagging": "trees trained on resampled data"}


def step(num, title):
    w = QtWidgets.QWidget()
    l = QtWidgets.QHBoxLayout(w)
    l.setContentsMargins(0, 0, 0, 0)
    l.setSpacing(7)
    n = QtWidgets.QLabel(str(num))
    n.setObjectName("stepNum")
    n.setAlignment(Qt.AlignCenter)
    l.addWidget(n)
    t = QtWidgets.QLabel(title)
    t.setObjectName("stepTitle")
    l.addWidget(t)
    l.addStretch(1)
    return w


def swatch(color, outline_only=False):
    pm = QtGui.QPixmap(14, 14)
    pm.fill(Qt.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    c = QtGui.QColor(color)
    if outline_only:
        p.setPen(QtGui.QPen(c, 2))
        p.setBrush(Qt.NoBrush)
    else:
        p.setPen(QtGui.QPen(c.darker(115), 1.5))
        f = QtGui.QColor(c)
        f.setAlpha(150)
        p.setBrush(f)
    p.drawRoundedRect(QtCore.QRectF(1.5, 1.5, 11, 11), 3, 3)
    p.end()
    l = QtWidgets.QLabel()
    l.setPixmap(pm)
    return l


class DetectPage(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        self.datasets = D.available(demos=True)
        self.scene = None
        self.custom = None                 # (name, image, gsd) of a user-opened image
        self.analysis = None
        self.detectors = {}
        self.token = 0
        self.running = self.pending = False
        self.tool = "inspect"

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # ---------------- steps 1-3: choose
        bar = QtWidgets.QFrame()
        bar.setObjectName("card")
        bl = QtWidgets.QHBoxLayout(bar)
        bl.setContentsMargins(16, 10, 16, 12)
        bl.setSpacing(26)

        s1 = QtWidgets.QVBoxLayout()
        s1.setSpacing(6)
        s1.addWidget(step(1, "Choose a place"))
        r = QtWidgets.QHBoxLayout()
        r.setSpacing(6)
        self.ds_box = QtWidgets.QComboBox()
        for k in self.datasets:
            self.ds_box.addItem(DATASET_NAMES.get(k, k), k)
        self.ds_box.setToolTip("Where the satellite image comes from")
        self.ds_box.currentIndexChanged.connect(self._fill_scenes)
        r.addWidget(self.ds_box)
        self.sc_box = QtWidgets.QComboBox()
        self.sc_box.setMinimumWidth(150)
        self.sc_box.setToolTip("Which image. Test images were never used to train the detector.")
        self.sc_box.currentIndexChanged.connect(lambda _: self.load_scene())
        r.addWidget(self.sc_box)
        for txt, d, tip in (("‹", -1, "Previous image"), ("›", 1, "Next image")):
            b = QtWidgets.QPushButton(txt)
            b.setFixedWidth(32)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, d=d: self.sc_box.setCurrentIndex(
                (self.sc_box.currentIndex() + d) % max(1, self.sc_box.count())))
            r.addWidget(b)
        b = QtWidgets.QPushButton("Open…")
        b.setObjectName("ghost")
        b.setToolTip("Analyse any satellite or aerial image from your computer")
        b.clicked.connect(self.open_image)
        r.addWidget(b)
        s1.addLayout(r)
        bl.addLayout(s1)

        s2 = QtWidgets.QVBoxLayout()
        s2.setSpacing(6)
        s2.addWidget(step(2, "Choose the satellite sharpness"))
        r = QtWidgets.QHBoxLayout()
        self.res = QtWidgets.QSlider(Qt.Horizontal)
        self.res.setRange(0, len(GSDS) - 1)
        self.res.setPageStep(1)
        self.res.setMinimumWidth(150)
        self.res.setCursor(Qt.PointingHandCursor)
        self.res.setToolTip("Simulates a coarser satellite: each pixel covers more ground")
        self.res.valueChanged.connect(self._res_label)
        self.res.sliderReleased.connect(self.analyse)
        self.res.valueChanged.connect(lambda _: None if self.res.isSliderDown() else self.analyse())
        r.addWidget(self.res, 1)
        self.res_lbl = QtWidgets.QLabel()
        self.res_lbl.setMinimumWidth(150)
        r.addWidget(self.res_lbl)
        s2.addLayout(r)
        bl.addLayout(s2, 1)

        s3 = QtWidgets.QVBoxLayout()
        s3.setSpacing(6)
        s3.addWidget(step(3, "Choose a classifier"))
        self.model_box = QtWidgets.QComboBox()
        for m in APP_MODELS:
            self.model_box.addItem(m)
            self.model_box.setItemData(self.model_box.count() - 1, MODEL_HELP.get(m, ""), Qt.ToolTipRole)
        self.model_box.setToolTip("Which machine-learning model decides, pixel by pixel")
        self.model_box.currentIndexChanged.connect(lambda _: self.analyse())
        s3.addWidget(self.model_box)
        bl.addLayout(s3)
        root.addWidget(bar)

        # ---------------- image + side panel
        mid = QtWidgets.QHBoxLayout()
        mid.setSpacing(12)
        left = QtWidgets.QVBoxLayout()
        left.setSpacing(6)

        tb = QtWidgets.QHBoxLayout()
        tb.setSpacing(5)
        tb.addWidget(self._nowrap("Show"))
        self.views = {}
        for key, txt, tip, on in (("panels", "Detections", "Amber: where SolarScope found panels", True),
                                  ("truth", "Labels", "Green outline: labelled panels (AI-drafted for Bengaluru)", True),
                                  ("heat", "Confidence", "How sure the model is, pixel by pixel", False),
                                  ("segments", "Regions", "K-means: unsupervised grouping of the image into regions",
                                   False)):
            b = QtWidgets.QPushButton(txt)
            b.setObjectName("toggle")
            b.setCheckable(True)
            b.setChecked(on)
            b.setToolTip(tip)
            b.toggled.connect(lambda _: self.render())
            tb.addWidget(b)
            self.views[key] = b
        tb.addSpacing(16)
        tb.addWidget(self._nowrap("Click to"))
        self.tools = QtWidgets.QButtonGroup(self)
        for key, txt, tip in (("inspect", "Explain", "Click any spot to see why it was or was not called a panel"),
                              ("panel", "Missed panel", "Click on a panel the model missed (teaches it)"),
                              ("not", "False alarm", "Click on a wrong detection (teaches it)")):
            b = QtWidgets.QPushButton(txt)
            b.setObjectName("toggle")
            b.setCheckable(True)
            b.setChecked(key == "inspect")
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, k=key: setattr(self, "tool", k))
            self.tools.addButton(b)
            tb.addWidget(b)
        tb.addStretch(1)
        left.addLayout(tb)

        frame = QtWidgets.QFrame()
        frame.setObjectName("imageFrame")
        fl = QtWidgets.QVBoxLayout(frame)
        fl.setContentsMargins(1, 1, 1, 1)
        self.view = ImageView()
        self.view.clicked.connect(self.on_click)
        fl.addWidget(self.view)
        left.addWidget(frame, 1)

        foot = QtWidgets.QHBoxLayout()
        foot.setSpacing(6)
        foot.addWidget(swatch(theme.SOLAR))
        foot.addWidget(self._nowrap("found by SolarScope"))
        foot.addSpacing(10)
        foot.addWidget(swatch(theme.TRUTH, outline_only=True))
        foot.addWidget(self._nowrap("labelled panels"))
        foot.addSpacing(10)
        foot.addWidget(self._nowrap("Scroll to zoom, drag to move."))
        foot.addStretch(1)
        self.status = muted("")
        self.status.setWordWrap(False)
        foot.addWidget(self.status)
        self.progress = QtWidgets.QProgressBar()
        self.progress.setFixedWidth(110)
        self.progress.setTextVisible(False)
        self.progress.hide()
        foot.addWidget(self.progress)
        left.addLayout(foot)
        mid.addLayout(left, 1)

        side = QtWidgets.QScrollArea()
        side.setWidgetResizable(True)
        side.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        side.setFixedWidth(384)
        inner = QtWidgets.QWidget()
        inner.setObjectName("page")
        side.setWidget(inner)
        sl = QtWidgets.QVBoxLayout(inner)
        sl.setContentsMargins(0, 0, 8, 0)
        sl.setSpacing(10)

        c = Card("")
        c.header.insertWidget(0, step(4, "Result"))
        g = QtWidgets.QGridLayout()
        g.setHorizontalSpacing(14)
        self.kpi = {"n": anim.CountLabel(lambda v: f"{v:,.0f}"), "area": anim.CountLabel(lambda v: f"{v:,.0f} m²"),
                    "kw": anim.CountLabel(lambda v: f"{v:,.0f} kW")}
        for i, (k, lab) in enumerate((("n", "installations found"), ("area", "panel area"), ("kw", "estimated capacity"))):
            self.kpi[k].setObjectName("kpi")
            g.addWidget(self.kpi[k], 0, i)
            g.addWidget(muted(lab), 1, i)
        c.add(g)
        self.truth_lbl = muted("")
        self.truth_lbl.setTextFormat(Qt.RichText)
        c.add(self.truth_lbl)
        sl.addWidget(c)

        self.why = Card("")
        self.why.header.insertWidget(0, step(5, "Why here?"))
        self.why_hint = muted("Choose “Explain” above the image and click any spot to see whether the model calls it "
                              "a panel, and why.")
        self.why.add(self.why_hint)
        self.why_prob = QtWidgets.QLabel("")
        self.why_prob.setWordWrap(True)
        self.why_prob.setTextFormat(Qt.RichText)
        self.why.add(self.why_prob)
        self.why_more = QtWidgets.QPushButton("Show all 20 clues")
        self.why_more.setObjectName("ghost")
        self.why_more.setCheckable(True)
        self.why_more.setCursor(Qt.PointingHandCursor)
        self.why_more.toggled.connect(self._toggle_clues)
        self.why_more.hide()
        self.why.add(self.why_more)
        self.why_bars = Bars(row_h=17, label_w=118)
        self.why_bars.hide()
        self.why.add(self.why_bars)
        self.why_note = muted("")
        self.why_note.hide()
        self.why.add(self.why_note)
        sl.addWidget(self.why)

        c = Card("Teach it")
        self.corr_lbl = muted("")
        c.add(self.corr_lbl)
        r2 = QtWidgets.QHBoxLayout()
        self.retrain_btn = QtWidgets.QPushButton("Retrain with my corrections")
        self.retrain_btn.setObjectName("primary")
        self.retrain_btn.clicked.connect(self.retrain)
        r2.addWidget(self.retrain_btn)
        b = QtWidgets.QPushButton("Undo all")
        b.clicked.connect(self.undo_corrections)
        r2.addWidget(b)
        c.add(r2)
        sl.addWidget(c)

        c = Card("Installations", subtitle="Largest first. Click a row to zoom to it.")
        self.table = QtWidgets.QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Area (m²)", "Capacity (kW)", "Confidence"])
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.table.setMinimumHeight(200)
        self.table.cellClicked.connect(self._zoom_to)
        c.add(self.table)
        sl.addWidget(c, 1)
        mid.addWidget(side)
        root.addLayout(mid, 1)

        self._res_label(0)
        self._fill_scenes()

    @staticmethod
    def _nowrap(text):
        l = muted(text)
        l.setWordWrap(False)
        return l

    # ------------------------------------------------------------------ scenes
    def gsd(self):
        return GSDS[self.res.value()]

    def _res_label(self, _=None):
        g = self.gsd()
        self.res_lbl.setText(f"<b>{g*100:.0f} cm</b> per pixel")
        self.res_lbl.setToolTip(SENSOR.get(g, ""))
        self.res.setToolTip(f"{g*100:.0f} cm per pixel ({SENSOR.get(g, '')}). Drag to simulate a coarser satellite.")

    def source(self):
        return self.ds_box.currentData()

    def det_source(self):
        """Dataset whose detector is used. Unlabelled demo scenes can borrow one via meta['detector']."""
        sc = self.datasets.get(self.source(), [None])[0]
        return (sc.meta.get("detector") if sc else None) or self.source()

    def _fill_scenes(self):
        self.sc_box.blockSignals(True)
        self.sc_box.clear()
        src = self.source()
        if src:
            scenes = self.datasets[src]
            # test images first: those were never seen in training
            for sc in sorted(scenes, key=lambda s: (s.split != "test", s.name)):
                self.sc_box.addItem(f"{sc.name}  ·  {'test' if sc.split == 'test' else 'training'} image", sc)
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
        g, ok = QtWidgets.QInputDialog.getDouble(self, "Image sharpness",
                                                 "Ground size of one pixel, in metres (e.g. 0.30):", 0.30, 0.05, 2.0, 2)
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
            self.view.set_message("No images found in data/raw")
            return
        self.view.set_image(img, fit=fit or self.view.shape is None, scale=scale)
        self.analysis = None
        self._clear_side(gsd)
        if self.running:                 # one job at a time: the newest request runs when the current one ends
            self.pending = True
            return
        self.running, self.pending = True, False
        self.token += 1
        tok = self.token
        src, name = self.det_source(), self.model_box.currentText()
        key = (src, name, round(gsd, 2))
        self._busy(True, f"Looking for panels at {gsd*100:.0f} cm per pixel…")

        def job(report):
            det = self.detectors.get(key) or train_detector(src, name, gsd, report=report)
            return det, Analysis(img, msk, gsd, det)

        def finish():
            self.running = False
            if self.pending:
                self.pending = False
                self.analyse()
                return True
            return False

        def failed(e):
            self._busy(False, "Failed")
            finish()

        def done(res):
            if finish():                 # the user moved on meanwhile: that newer request is now running
                self.detectors[key] = res[0]
                return
            det, an = res
            self.detectors[key] = det
            self.analysis = an
            self._busy(False)
            self.why_hint.show()                     # old explanation belongs to the previous image
            self.why_prob.setText("")
            self.why_bars.set_items([])
            self.why_note.setText("")
            self.why_more.hide()
            self._toggle_clues(False)
            self.render(scan=True)
            self.refresh_side()

        run_task(self, job, on_done=done, on_progress=self._prog, on_error=failed)

    def _clear_side(self, gsd):
        """Never show the previous image's numbers next to a new image."""
        for k in self.kpi.values():
            k.clear()
        self.table.setRowCount(0)
        src = self.det_source()
        cached = (src, self.model_box.currentText(), round(gsd, 2)) in self.detectors or             (CACHE / f"{src}_{self.model_box.currentText().replace(' ', '')}_{gsd:.2f}.pkl").exists()
        self.truth_lbl.setText("Working…" if cached else
                               f"First time at this place and sharpness: the detector is being trained now and "
                               f"saved, which can take a few minutes and uses a lot of CPU. Next time it opens "
                               f"instantly.")
        self.why_hint.show()
        self.why_prob.setText("")
        self.why_more.hide()
        self._toggle_clues(False)

    def _busy(self, on, text=""):
        self.progress.setVisible(on)
        self.progress.setRange(0, 0) if on else None
        self.status.setText(text)

    def _prog(self, i, n):
        self.progress.setRange(0, n)
        self.progress.setValue(i)
        if "Training" not in self.status.text():
            self.status.setText(f"Training {self.model_box.currentText()} for this sharpness (one time only)…")

    # ------------------------------------------------------------------ rendering
    def render(self, fade=False, scan=False):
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
            rgba[outline(fill, 2)] = (217, 119, 6, 255)
        if self.views["truth"].isChecked() and a.truth is not None:
            rgba[outline(a.truth, 2)] = (22, 163, 74, 255)
        self.view.set_overlay(rgba, fade=fade, scan=scan)

    def refresh_side(self):
        a = self.analysis
        n = len(a.installs)
        area = sum(i["area_m2"] for i in a.installs)
        self.kpi["n"].set_value(n)
        self.kpi["area"].set_value(area)
        self.kpi["kw"].set_value(area * 0.2)
        bengaluru = self.source() == "rvce" and not self.custom
        if a.scores:
            s = a.scores
            who = "the team's panel outlines" if bengaluru else "the panels people labelled"
            self.truth_lbl.setText(
                f"Compared with {who}: found <b>{s['obj_recall']*100:.0f}%</b> of the {s['n_true']} installations, "
                f"and <b>{s['obj_precision']*100:.0f}%</b> of its detections are real. Pixel F1 <b>{s['f1']:.2f}</b>.")
        elif a.truth is not None:
            self.truth_lbl.setText("Nobody labelled panels in this image, so any detection here is a false alarm.")
        else:
            self.truth_lbl.setText("Your own image: there are no labels to compare with. Capacity assumes 0.2 kW per m².")
        if bengaluru:
            seen = "a test image never used for training" if self.scene.split == "test" else "a training image"
            self.truth_lbl.setText(self.truth_lbl.text() + f"<br><span style='font-size:8pt;color:{theme.FAINT}'>Trained on "
                                   f"Peenya, Electronic City and Whitefield (Bengaluru) with object-based fill; this is "
                                   f"{seen}. Outlines AI-drafted, to be checked by the project team. "
                                   f"{self.scene.meta['attribution']}.</span>")
        if self.source() == "clark" and not self.custom:
            self.truth_lbl.setText(self.truth_lbl.text() + f"<br><span style='font-size:8pt;color:{theme.FAINT}'>Labels "
                                   "are boxes, so pixel scores understate quality. © 2023 Maxar Technologies, imagery "
                                   "under CC BY-NC 4.0.</span>")
        self.table.setRowCount(n)
        for r, ins in enumerate(sorted(a.installs, key=lambda i: -i["area_m2"])):
            for c, v in enumerate((f"{ins['area_m2']:,.1f}", f"{ins['kw']:,.1f}", f"{ins['confidence']*100:.0f}%")):
                it = QtWidgets.QTableWidgetItem(v)
                it.setData(Qt.UserRole, ins)
                it.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(r, c, it)
        self._corr_text()
        self.status.setText(f"{self.model_box.currentText()} · {a.gsd*100:.0f} cm per pixel · "
                            f"decision threshold {a.det.threshold:.2f}")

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
        col = theme.ACCENT if verdict == "Panel" else theme.MUTED
        self.why_hint.hide()
        pct = ex["pct"]
        reasons = self._reasons(ex["features"], pct, verdict == "Panel")
        self.why_prob.setText(f"<span style='font-size:13pt;font-weight:600;color:{col}'>{verdict}</span>"
                              f"&nbsp;&nbsp;<span style='color:{theme.MUTED}'>{p*100:.0f}% sure "
                              f"(needs {self.analysis.det.threshold*100:.0f}% to count)</span>"
                              + (f"<br><span style='color:{theme.TEXT}'>Mainly because of its {reasons}.</span>"
                                 if reasons else ""))
        self.why_more.show()
        items = []
        for g, title in (("colour", "Colour"), ("texture", "Texture"), ("geometry", "Shape"), ("context", "Surroundings")):
            items.append((title, None, None, ""))                     # group heading
            for i in range(N_FEATURES):
                if GROUPS[i] == g:
                    items.append((NAMES[i], float(pct[i]), BAR, f"{pct[i]*100:.0f}"))
        self.why_bars.set_items(items)
        note = "Each bar shows how this spot ranks on that clue among all training pixels, from 0 (lowest) to 100 (highest)."
        if "path" in ex:
            steps = []
            f = ex["features"]
            for n in ex["path"][:-1]:
                steps.append(f"{NAMES[n.feature]} {'≤' if f[n.feature] <= n.threshold else '>'} {n.threshold:.2f}")
            leaf = ex["path"][-1]
            note = "The tree asked: " + " → ".join(steps[:6]) + (" → …" if len(steps) > 6 else "") + \
                   f"  ⇒  {CLASS_NAMES[int(np.argmax(leaf.value))]}<br>" + note
        self.why_note.setTextFormat(Qt.RichText)
        self.why_note.setText(note)
        anim.fade_in(self.why, 200)

    def _reasons(self, f, pct, panel):
        """The 2-3 clues that push this spot most towards the verdict, in words."""
        det = self.analysis.det
        X, y = det.X, det.y
        if not (y == 1).any() or not (y == 0).any():
            return ""
        m1, m0 = X[y == 1].mean(0), X[y == 0].mean(0)
        sd = X.std(0) + 1e-6
        side = np.sign(m1 - m0) if panel else np.sign(m0 - m1)
        push = (f - (m1 + m0) / 2) * side / sd
        top = [i for i in np.argsort(-push)[:3] if push[i] > 0.3]
        word = lambda q: "high" if q >= 0.67 else "low" if q <= 0.33 else "middling"
        parts = [f"{word(pct[i])} {NAMES[i].lower()}" for i in top]
        return ", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else "".join(parts)

    def _toggle_clues(self, on):
        if self.why_more.isChecked() != on:
            self.why_more.setChecked(on)
            return
        self.why_bars.setVisible(on)
        self.why_note.setVisible(on)
        self.why_more.setText("Hide the clues" if on else "Show all 20 clues")

    def _corr_text(self):
        a = self.analysis
        n = len(a.det.corrections) if a else 0
        self.corr_lbl.setText(f"{n} correction{'s' if n != 1 else ''} so far. Retraining takes a few seconds and "
                              "applies to every image." if n else
                              "Spotted a mistake? Choose “Missed panel” or “False alarm”, click the spot, "
                              "then retrain.")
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
            self.render(scan=True)
            self.refresh_side()
            self.status.setText("Retrained with your corrections.")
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
