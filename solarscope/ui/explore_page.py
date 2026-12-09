"""Explore: type any place, SolarScope downloads today's satellite photo of it and finds the panels; then a time
machine flips through every older photo of the same spot (Esri World Imagery Wayback, 2014 onwards)."""
import datetime as dt
import math
import traceback

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from . import theme, anim
from .image_view import ImageView, outline
from .widgets import Card, muted
from .. import explore as X

DIRS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def nice_date(s):
    try:
        return dt.date.fromisoformat(s).strftime("%d %b %Y").lstrip("0")
    except Exception:
        return s or "date unknown"


class Job(QtCore.QThread):
    """fn(say) in the background; say(text) updates the status line."""
    said = QtCore.Signal(str)
    ok = QtCore.Signal(object)
    failed = QtCore.Signal(str)
    _alive = set()

    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        Job._alive.add(self)
        self.finished.connect(lambda: Job._alive.discard(self))

    def run(self):
        try:
            self.ok.emit(self.fn(self.said.emit))
        except Exception as e:
            self.failed.emit(str(e) if isinstance(e, ValueError) else traceback.format_exc(limit=2))


class Compass(QtWidgets.QWidget):
    """Eight spokes, one per compass direction, as long as the number of arrays facing that way."""

    def __init__(self):
        super().__init__()
        self.counts = [0] * 8
        self.setFixedHeight(150)

    def set_counts(self, counts):
        self.counts = counts
        self.update()

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        c = QtCore.QPointF(self.width() / 2, self.height() / 2)
        R = min(self.width(), self.height()) / 2 - 16
        p.setPen(QtGui.QPen(QtGui.QColor(theme.BORDER), 1))
        p.setBrush(Qt.NoBrush)
        for f in (1.0, 0.5):
            p.drawEllipse(c, R * f, R * f)
        top = max(self.counts) or 1
        f = p.font()
        f.setPointSizeF(8)
        p.setFont(f)
        for i, n in enumerate(self.counts):
            a = math.radians(i * 45 - 90)
            u = QtCore.QPointF(math.cos(a), math.sin(a))
            if n:                                  # a wedge centred on the direction, as long as its share
                r = R * (0.25 + 0.75 * n / top)
                path = QtGui.QPainterPath(c)
                path.arcTo(QtCore.QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), -(i * 45 - 90) - 18, 36)
                path.closeSubpath()
                p.setPen(QtGui.QPen(QtGui.QColor(theme.ACCENT), 1))
                p.setBrush(QtGui.QColor(245, 158, 11, 170))
                p.drawPath(path)
            p.setPen(QtGui.QColor(theme.TEXT if n else theme.FAINT))
            lp = c + u * (R + 10)
            p.drawText(QtCore.QRectF(lp.x() - 16, lp.y() - 8, 32, 16), Qt.AlignCenter,
                       DIRS[i] + (f" {n}" if n else ""))
        p.setPen(Qt.NoPen)
        p.setBrush(QtGui.QColor(theme.TEXT))
        p.drawEllipse(c, 3, 3)


def arrow_item(cx, cy, bearing, length):
    """Arrow from an array's centre towards the way it faces (bearing: 0 = north, clockwise)."""
    a = math.radians(bearing - 90)
    ux, uy = math.cos(a), math.sin(a)
    tip = QtCore.QPointF(cx + ux * length, cy + uy * length)
    path = QtGui.QPainterPath(QtCore.QPointF(cx, cy))
    path.lineTo(tip)
    h = max(5.0, length * 0.32)
    for s in (+1, -1):
        b = a + math.pi + s * 0.5
        path.moveTo(tip)
        path.lineTo(tip.x() + math.cos(b) * h, tip.y() + math.sin(b) * h)
    group = QtWidgets.QGraphicsItemGroup()
    for col, w in (("#1C2333", 6.0), ("#FFFFFF", 3.0)):
        it = QtWidgets.QGraphicsPathItem(path)
        it.setPen(QtGui.QPen(QtGui.QColor(col), w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        group.addToGroup(it)
    return group


class ExplorePage(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        self.place = None            # (lat, lon, name)
        self.result = None           # scan of today's photo
        self.today = None            # (image, meta)
        self.frames = []             # aligned photos through time, oldest first
        self.job = None
        self.token = 0
        self.play_timer = QtCore.QTimer(self)
        self.play_timer.setInterval(1100)
        self.play_timer.timeout.connect(self._play_step)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # ---------------- search
        bar = QtWidgets.QFrame()
        bar.setObjectName("card")
        bl = QtWidgets.QVBoxLayout(bar)
        bl.setContentsMargins(16, 12, 16, 12)
        bl.setSpacing(8)
        r = QtWidgets.QHBoxLayout()
        r.setSpacing(8)
        t = QtWidgets.QLabel("Look anywhere on Earth")
        t.setObjectName("h3")
        r.addWidget(t)
        r.addSpacing(10)
        self.query = QtWidgets.QLineEdit()
        self.query.setPlaceholderText("A place name, or latitude, longitude  (e.g. 12.9231, 77.5000)")
        self.query.setClearButtonEnabled(True)
        self.query.returnPressed.connect(self.go)
        r.addWidget(self.query, 1)
        self.go_btn = QtWidgets.QPushButton("Find panels")
        self.go_btn.setObjectName("primary")
        self.go_btn.setCursor(Qt.PointingHandCursor)
        self.go_btn.clicked.connect(self.go)
        r.addWidget(self.go_btn)
        r.addSpacing(12)
        r.addWidget(muted("Try"))
        for name, lat, lon in X.PRESETS:
            b = QtWidgets.QPushButton(name)
            b.setObjectName("toggle")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, n=name, la=lat, lo=lon: self.open_place(la, lo, n))
            r.addWidget(b)
        bl.addLayout(r)
        bl.addWidget(muted("SolarScope downloads today's satellite photo of a 300 × 300 m square around that spot and "
                           "looks for solar panels. It was trained on Bengaluru rooftops, so it works best in Indian "
                           "cities; elsewhere expect more misses and false alarms."))
        root.addWidget(bar)

        # ---------------- image + side
        mid = QtWidgets.QHBoxLayout()
        mid.setSpacing(12)
        left = QtWidgets.QVBoxLayout()
        left.setSpacing(6)
        tb = QtWidgets.QHBoxLayout()
        tb.setSpacing(5)
        tb.addWidget(muted("Show"))
        self.show_panels = self._toggle("Panels", "Amber: panels found in today's photo", True)
        self.show_dirs = self._toggle("Direction", "Arrows: which way each array faces", True)
        tb.addWidget(self.show_panels)
        tb.addWidget(self.show_dirs)
        tb.addStretch(1)
        self.where = muted("")
        self.where.setWordWrap(False)
        tb.addWidget(self.where)
        left.addLayout(tb)

        frame = QtWidgets.QFrame()
        frame.setObjectName("imageFrame")
        fl = QtWidgets.QVBoxLayout(frame)
        fl.setContentsMargins(1, 1, 1, 1)
        self.view = ImageView()
        self.view.set_message("Pick a place above")
        fl.addWidget(self.view)
        left.addWidget(frame, 1)

        # ---------------- time machine
        tm = QtWidgets.QFrame()
        tm.setObjectName("card")
        tl = QtWidgets.QVBoxLayout(tm)
        tl.setContentsMargins(14, 10, 14, 10)
        tl.setSpacing(4)
        r = QtWidgets.QHBoxLayout()
        r.setSpacing(10)
        t = QtWidgets.QLabel("Time machine")
        t.setObjectName("h3")
        r.addWidget(t)
        self.play = QtWidgets.QPushButton("Play")
        self.play.setCursor(Qt.PointingHandCursor)
        self.play.setFixedWidth(64)
        self.play.clicked.connect(self.toggle_play)
        r.addWidget(self.play)
        self.slider = QtWidgets.QSlider(Qt.Horizontal)
        self.slider.setPageStep(1)
        self.slider.setTickPosition(QtWidgets.QSlider.TicksBelow)
        self.slider.setTickInterval(1)
        self.slider.setCursor(Qt.PointingHandCursor)
        self.slider.valueChanged.connect(self.show_frame)
        r.addWidget(self.slider, 1)
        self.when = QtWidgets.QLabel("")
        self.when.setMinimumWidth(190)
        r.addWidget(self.when)
        tl.addLayout(r)
        self.tm_hint = muted("")
        tl.addWidget(self.tm_hint)
        left.addWidget(tm)

        foot = QtWidgets.QHBoxLayout()
        self.status = muted("")
        self.status.setWordWrap(False)
        foot.addWidget(self.status, 1)
        self.progress = QtWidgets.QProgressBar()
        self.progress.setFixedWidth(110)
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 0)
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

        c = Card("Found in today's photo")
        self.place_lbl = QtWidgets.QLabel("")
        self.place_lbl.setObjectName("h2")
        self.place_lbl.setWordWrap(True)
        c.add(self.place_lbl)
        g = QtWidgets.QGridLayout()
        g.setHorizontalSpacing(14)
        self.kpi = {"n": anim.CountLabel(lambda v: f"{v:,.0f}"), "area": anim.CountLabel(lambda v: f"{v:,.0f} m²"),
                    "kw": anim.CountLabel(lambda v: f"{v:,.0f} kW")}
        for i, (k, lab) in enumerate((("n", "solar arrays"), ("area", "panel area"), ("kw", "estimated capacity"))):
            self.kpi[k].setObjectName("kpi")
            g.addWidget(self.kpi[k], 0, i)
            g.addWidget(muted(lab), 1, i)
        c.add(g)
        self.photo_lbl = muted("")
        self.photo_lbl.setTextFormat(Qt.RichText)
        c.add(self.photo_lbl)
        sl.addWidget(c)

        c = Card("Which way they face")
        self.compass = Compass()
        c.add(self.compass)
        self.face_lbl = muted("")
        self.face_lbl.setTextFormat(Qt.RichText)
        c.add(self.face_lbl)
        sl.addWidget(c)

        c = Card("Arrays", subtitle="Largest first. Click a row to zoom to it.")
        self.table = QtWidgets.QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Area (m²)", "Capacity (kW)", "Faces"])
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.table.setMinimumHeight(160)
        self.table.cellClicked.connect(self._zoom_to)
        c.add(self.table)
        sl.addWidget(c, 1)
        att = QtWidgets.QLabel(X.ATTRIBUTION + ". Place search: © OpenStreetMap contributors.")
        att.setObjectName("faint")
        att.setWordWrap(True)
        sl.addWidget(att)
        mid.addWidget(side)
        root.addLayout(mid, 1)
        self._set_tm_enabled(False)

    def _toggle(self, text, tip, on):
        b = QtWidgets.QPushButton(text)
        b.setObjectName("toggle")
        b.setCheckable(True)
        b.setChecked(on)
        b.setToolTip(tip)
        b.toggled.connect(lambda _: self.show_frame(self.slider.value()))
        return b

    def showEvent(self, e):
        super().showEvent(e)
        if self.place is None and self.job is None:          # open on the college the first time
            QtCore.QTimer.singleShot(150, lambda: self.open_place(*X.PRESETS[0][1:], X.PRESETS[0][0]))

    # ------------------------------------------------------------------ jobs
    def _run(self, fn, on_ok):
        self.token += 1
        tok = self.token
        job = Job(fn)
        job.said.connect(lambda t: self._busy(True, t) if tok == self.token else None)
        job.ok.connect(lambda r: on_ok(r) if tok == self.token else None)
        job.failed.connect(lambda m: self._failed(m) if tok == self.token else None)
        self.job = job
        job.start()

    def _busy(self, on, text=""):
        self.progress.setVisible(on)
        self.status.setText(text)
        self.go_btn.setEnabled(not on)

    def _failed(self, msg):
        self._busy(False, "")
        self.view.set_message("Could not open that place")
        QtWidgets.QMessageBox.warning(self, "Could not open that place",
                                      msg if len(msg) < 300 else "Check the internet connection and try again.\n\n" + msg[-600:])

    def go(self):
        text = self.query.text().strip()
        if not text:
            return
        self.stop_play()

        def find(say):
            say("Finding the place…")
            return X.parse_place(text)
        self._run(find, lambda r: self.open_place(*r))

    def open_place(self, lat, lon, name):
        self.stop_play()
        self.place = (lat, lon, name)
        self.query.setText(f"{lat:.5f}, {lon:.5f}" if name[0].isdigit() else name)
        self.where.setText(f"{lat:.5f}°, {lon:.5f}°  ·  300 × 300 m")
        self.frames = []
        self._set_tm_enabled(False)
        self.view.clear_items()

        def work(say):
            say("Downloading today's satellite photo…")
            img, meta = X.newest(lat, lon)
            say("Looking for solar panels…")
            return img, meta, X.scan(img, lat)
        self._run(work, self._scanned)

    def _scanned(self, res):
        img, meta, result = res
        self.today, self.result = (img, meta), result
        self._busy(False, "")
        self.view.set_image(img, fit=True)
        self.place_lbl.setText(self.place[2])
        self._render_today(scan=True)
        ins = result["installs"]
        area = sum(i["area_m2"] for i in ins)
        self.kpi["n"].set_value(len(ins))
        self.kpi["area"].set_value(area)
        self.kpi["kw"].set_value(area * 0.2)
        self.photo_lbl.setText(f"Photo taken <b>{nice_date(meta['captured'])}</b>. Arrays under {X.MIN_AREA_M2} m² "
                               f"are left out: most of those are false alarms. Capacity assumes 0.2 kW per m².")
        counts = [0] * 8
        for i in ins:
            if i["facing"]:
                counts[DIRS.index(i["facing"][1])] += 1
        self.compass.set_counts(counts)
        known = sum(counts)
        best = "S" if self.place[0] >= 0 else "N"
        good = sum(counts[DIRS.index(d)] for d in DIRS if best in d)
        self.face_lbl.setText(
            (f"<b>{good} of {known}</b> arrays with a clear direction face roughly "
             f"{'south' if best == 'S' else 'north'}, towards the sun's path. " if known else
             "No array has rows clear enough to read a direction. ") +
            "Read from the direction of the panel rows; a photo from above cannot see the tilt, so this is inferred.")
        self.table.setRowCount(len(ins))
        for r, i in enumerate(sorted(ins, key=lambda i: -i["area_m2"])):
            face = i["facing"][1] if i["facing"] else "–"
            for c, v in enumerate((f"{i['area_m2']:,.0f}", f"{i['kw']:,.1f}", face)):
                it = QtWidgets.QTableWidgetItem(v)
                it.setData(Qt.UserRole, i)
                it.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(r, c, it)
        QtCore.QTimer.singleShot(1600, self.load_history)

    def load_history(self):
        lat, lon, _ = self.place

        def work(say):
            def rep(i, n, when):
                say(f"Time machine: fetching the {nice_date(when)} photo ({i + 1} of {n})…")
            say("Time machine: looking up older photos of this spot…")
            return X.history(lat, lon, report=rep)
        self._run(work, self._history_ready)

    def _history_ready(self, frames):
        self._busy(False, "")
        self.frames = frames
        if len(frames) < 2:
            self.tm_hint.setText("Esri has only one sharp photo of this spot, so there is nothing to compare.")
            return
        self._set_tm_enabled(True)
        self.slider.blockSignals(True)
        self.slider.setRange(0, len(frames) - 1)
        self.slider.setValue(len(frames) - 1)
        self.slider.blockSignals(False)
        self._label_when(len(frames) - 1)
        first, last = frames[0], frames[-1]
        self.tm_hint.setText(f"{len(frames)} photos of this spot, {nice_date(first['captured'])} to "
                             f"{nice_date(last['captured'])}. Drag back or press Play: today's panels stay outlined, so "
                             "you can see when each one appeared. Older photos are aligned approximately.")
        self.status.setText("Time machine ready.")

    def _set_tm_enabled(self, on):
        for w in (self.slider, self.play):
            w.setEnabled(on)
        if not on:
            self.when.setText("")
            self.tm_hint.setText("Older photos of this spot load after the scan.")

    # ------------------------------------------------------------------ drawing
    def _overlay(self, fill):
        m = self.result["mask"]
        rgba = np.zeros(m.shape + (4,), np.uint8)
        if self.show_panels.isChecked():
            if fill:
                rgba[m] = (245, 158, 11, 120)
            rgba[outline(m, 2 if fill else 3)] = (217, 119, 6, 255) if fill else (255, 196, 0, 255)
        return rgba

    def _arrows(self):
        self.view.clear_items()
        if not self.show_dirs.isChecked():
            return
        for i in self.result["installs"]:
            if not i["facing"]:
                continue
            x0, y0, x1, y1 = i["bbox"]
            L = float(np.clip(0.45 * max(x1 - x0, y1 - y0), 22, 70))
            self.view.add_item(arrow_item((x0 + x1) / 2, (y0 + y1) / 2, i["facing"][0], L))

    def _render_today(self, scan=False):
        self.view.set_overlay(self._overlay(True), scan=scan)
        if scan:
            self.view.clear_items()
            QtCore.QTimer.singleShot(1550, lambda: self._arrows() if self.slider.value() == self.slider.maximum()
                                     or not self.frames else None)
        else:
            self._arrows()

    def _label_when(self, i):
        f = self.frames[i]
        self.when.setText(f"<b>{nice_date(f['captured'])}</b>" + ("  (today's photo)" if i == len(self.frames) - 1
                                                                   else f"  ·  {i + 1} of {len(self.frames)}"))

    def show_frame(self, i):
        if self.result is None:
            return
        if not self.frames or i == len(self.frames) - 1:
            self.view.set_image(self.today[0], fit=False)
            self._render_today()
        else:
            self.view.set_image(self.frames[i]["image"], fit=False)
            self.view.set_overlay(self._overlay(False))
            self.view.clear_items()
        if self.frames:
            self._label_when(i)

    def toggle_play(self):
        if self.play_timer.isActive():
            self.stop_play()
        else:
            self.play.setText("Pause")
            if self.slider.value() == self.slider.maximum():
                self.slider.setValue(0)
            self.play_timer.start()

    def stop_play(self):
        self.play_timer.stop()
        self.play.setText("Play")

    def _play_step(self):
        if self.slider.value() >= self.slider.maximum():
            self.stop_play()
            return
        self.slider.setValue(self.slider.value() + 1)

    def _zoom_to(self, row, _col):
        i = self.table.item(row, 0).data(Qt.UserRole)
        x0, y0, x1, y1 = i["bbox"]
        self.view.focus_on((x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, y1 - y0, 60))
