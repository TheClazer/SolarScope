"""Resolution study: drag the satellite sharpness and see detection hold up (retrained) or fail (reused).
Images are one example tile, pre-rendered by docs/make_assets.py; every number comes from all test tiles."""
import json

import pyqtgraph as pg
from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from . import theme, anim
from .overview_page import label
from ..paths import BASE

ASSETS = BASE / "assets" / "resolution"
SENSOR = {30: "WorldView-3 / Maxar class", 40: "Pléiades Neo class", 50: "Pléiades / WorldView-2 class",
          65: "SuperView class", 80: "Gaofen-2 class", 100: "Gaofen-1 / Cartosat class", 120: "Coarse VHR"}


class Ticks(QtWidgets.QWidget):
    """Labels under the slider, aligned with its stops; the current one is bold."""

    def __init__(self, values, slider):
        super().__init__()
        self.values, self.slider = values, slider
        self.setFixedHeight(20)
        slider.valueChanged.connect(lambda _: self.update())

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        n = len(self.values)
        pad = 9
        for i, v in enumerate(self.values):
            x = pad + (self.width() - 2 * pad) * i / (n - 1)
            on = i == self.slider.value()
            p.setFont(theme.display_font(9) if on else QtGui.QFont(theme.FONT, 8.5))
            p.setPen(QtGui.QColor(theme.TEXT if on else theme.FAINT))
            if i == 0:
                r, al = QtCore.QRectF(0, 0, 60, 20), Qt.AlignLeft | Qt.AlignVCenter
            elif i == n - 1:
                r, al = QtCore.QRectF(self.width() - 60, 0, 60, 20), Qt.AlignRight | Qt.AlignVCenter
            else:
                r, al = QtCore.QRectF(x - 30, 0, 60, 20), Qt.AlignCenter
            p.drawText(r, al, f"{v} cm")


class Panel(QtWidgets.QFrame):
    def __init__(self, title, sub):
        super().__init__()
        self.setObjectName("card")
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 12)
        lay.setSpacing(6)
        lay.addWidget(label(title, "h3", wrap=False))
        lay.addWidget(label(sub, "muted"))
        self.img = anim.FadeImage(radius=10)
        lay.addWidget(self.img, 1)
        self.stat = label("", "body")
        lay.addWidget(self.stat)


class ResolutionPage(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        self.study = json.loads((ASSETS / "study.json").read_text()) if (ASSETS / "study.json").exists() else None
        self.cm = [int(round(g * 100)) for g in (self.study["gsds"] if self.study else [0.3, 0.4, 0.5, 0.65, 0.8, 1.0, 1.2])]
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(22, 16, 22, 16)
        root.setSpacing(12)

        head = QtWidgets.QHBoxLayout()
        t = QtWidgets.QVBoxLayout()
        t.setSpacing(4)
        t.addWidget(label("How sharp must the satellite image be?", "h2"))
        t.addWidget(label("Drag the slider to simulate a coarser satellite. Left: a detector retrained for that sharpness. "
                          "Right: the 30 cm detector reused unchanged, which is what happens when a model meets a new sensor.",
                          "body"))
        head.addLayout(t, 1)
        head.addSpacing(24)
        sbox = QtWidgets.QVBoxLayout()
        sbox.setSpacing(2)
        self.res_lbl = label("", "h3", wrap=False)
        self.res_lbl.setAlignment(Qt.AlignRight)
        sbox.addWidget(self.res_lbl)
        self.slider = QtWidgets.QSlider(Qt.Horizontal)
        self.slider.setRange(0, len(self.cm) - 1)
        self.slider.setPageStep(1)
        self.slider.setMinimumWidth(420)
        self.slider.setCursor(Qt.PointingHandCursor)
        sbox.addWidget(self.slider)
        sbox.addWidget(Ticks(self.cm, self.slider))
        head.addLayout(sbox)
        root.addLayout(head)

        body = QtWidgets.QHBoxLayout()
        body.setSpacing(12)
        self.left = Panel("Retrained for this sensor", "A detector trained on imagery of this sharpness.")
        self.right = Panel("Trained at 30 cm, reused", "The sharp-image detector applied to coarser imagery.")
        body.addWidget(self.left, 1)
        body.addWidget(self.right, 1)

        side = QtWidgets.QFrame()
        side.setObjectName("card")
        side.setFixedWidth(360)
        sl = QtWidgets.QVBoxLayout(side)
        sl.setContentsMargins(14, 12, 14, 12)
        sl.setSpacing(8)
        sl.addWidget(label("Installations found (all test tiles)", "h3"))
        theme.setup_pyqtgraph()
        self.plot = pg.PlotWidget()
        pi = theme.style_plot(self.plot, left="found (%)", bottom="cm per pixel")
        pi.setYRange(0, 100)
        pi.setMouseEnabled(False, False)
        self.plot.setMinimumHeight(220)
        sl.addWidget(self.plot, 1)
        leg = QtWidgets.QHBoxLayout()
        for col, txt, dash in ((theme.SOLAR, "retrained", False), (theme.SKY, "30 cm reused", False),
                               ("#B9BCC2", "small systems", True)):
            sw = QtWidgets.QLabel()
            pm = QtGui.QPixmap(18, 4)
            pm.fill(QtGui.QColor(col))
            sw.setPixmap(pm)
            leg.addWidget(sw)
            leg.addWidget(label(txt, "faint", wrap=False))
            leg.addSpacing(6)
        leg.addStretch(1)
        sl.addLayout(leg)
        self.verdict = label("", "note")
        sl.addWidget(self.verdict)
        self.truth_btn = QtWidgets.QPushButton("Show human labels")
        self.truth_btn.setObjectName("toggle")
        self.truth_btn.setCheckable(True)
        self.truth_btn.toggled.connect(lambda _: self.show_level(self.slider.value(), animate=False))
        sl.addWidget(self.truth_btn, 0, Qt.AlignLeft)
        att = self.study["attribution"] if self.study else ""
        sl.addWidget(label(f"Images: one example test tile ({self.study['tile'] if self.study else '–'}). "
                           f"Numbers: every Connecticut test tile, random forest. {att}.", "faint"))
        body.addWidget(side)
        root.addLayout(body, 1)

        self._draw_curves()
        self.marker = pg.InfiniteLine(angle=90, pen=pg.mkPen(theme.TEXT, width=1, style=Qt.DashLine))
        self.plot.addItem(self.marker)
        self.slider.valueChanged.connect(lambda v: self.show_level(v))
        self._mx = self.cm[0]
        self.truth = QtGui.QPixmap(str(ASSETS / "truth.png")) if (ASSETS / "truth.png").exists() else None
        self.show_level(0, animate=False)

    def _draw_curves(self):
        if not self.study:
            return
        x = self.cm
        series = [([r["obj_recall"] * 100 for r in self.study["retrained"]], theme.SOLAR, Qt.SolidLine),
                  ([r["obj_recall"] * 100 for r in self.study["fine"]], theme.SKY, Qt.SolidLine)]
        sr = [r.get("size_recall") for r in self.study["retrained"]]
        if all(sr):
            series.append(([s["small (<15 m²)"][0] * 100 for s in sr], "#B9BCC2", Qt.DashLine))
        for y, col, style in series:
            self.plot.plot(x, y, pen=pg.mkPen(col, width=2.4, style=style), symbol="o", symbolSize=6,
                           symbolBrush=col, symbolPen=pg.mkPen("w", width=1))
        self.plot.getPlotItem().setXRange(25, 125, padding=0)

    def show_level(self, i, animate=True):
        c = self.cm[i]
        self.res_lbl.setText(f"{c} cm per pixel  <span style='color:{theme.MUTED};font-weight:400;font-size:9pt'>"
                             f"· {SENSOR.get(c, '')}</span>")
        ms = anim.MID if animate else 0
        for panel, kind in ((self.left, "retrained"), (self.right, "fine")):
            img = ASSETS / f"img_{c}.jpg"
            ov = ASSETS / f"{kind}_{c}.png"
            if img.exists():
                panel.img.set_pixmap(QtGui.QPixmap(str(img)), ms=ms)
                layers = [(QtGui.QPixmap(str(ov)) if ov.exists() else None, 1.0)]
                if self.truth_btn.isChecked():
                    layers.append((self.truth, 1.0))
                panel.img.set_layers(layers)
            else:
                panel.img.caption = "Run docs/make_assets.py"
                panel.img.update()
        if self.study:
            r, fz = self.study["retrained"][i], self.study["fine"][i]
            self.left.stat.setText(f"<b>{r['obj_recall']*100:.0f}%</b> of installations found · pixel F1 <b>{r['f1']:.2f}</b>")
            self.right.stat.setText(f"<b>{fz['obj_recall']*100:.0f}%</b> of installations found · pixel F1 <b>{fz['f1']:.2f}</b>")
            if c == 30:
                v = "At 30 cm both are the same detector. Move the slider to a coarser satellite."
            else:
                gap = r["f1"] - fz["f1"]
                v = (f"At {c} cm, retraining for the sensor keeps pixel F1 at {r['f1']:.2f}; reusing the 30 cm "
                     f"detector gives {fz['f1']:.2f}" + (f", a loss of {gap:.2f}." if gap > 0.02 else "."))
            self.verdict.setText(v)
        start = self._mx
        self._mx = c
        if animate:
            anim.tween(start, c, anim.MID, lambda v: self.marker.setValue(v))
        else:
            self.marker.setValue(c)
