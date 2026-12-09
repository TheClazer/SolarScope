"""Overview: what SolarScope does, how it works and what we found, in plain words, for a first-time viewer."""
from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from . import theme, anim
from ..facts import facts, pct
from ..paths import BASE

ASSETS = BASE / "assets" / "resolution"
TOPIC = "Automated Detection of Solar Panel Installations Using High-Resolution Satellite Images"


def label(text, name="body", wrap=True):
    l = QtWidgets.QLabel(text)
    l.setObjectName(name)
    l.setWordWrap(wrap)
    l.setTextFormat(Qt.RichText)
    return l


def rule():
    f = QtWidgets.QFrame()
    f.setObjectName("rule")
    return f


class Pipeline(QtWidgets.QWidget):
    """Four connected steps; the connector draws itself in when the page is first shown."""

    STEPS = [("Satellite image", "Any very-high-resolution image, 30 cm to 120 cm per pixel."),
             ("20 ground-scale clues", "Colour, texture, shape and surroundings, each measured in metres."),
             ("Classifier", "Seven classical models written from scratch; random forest by default."),
             ("Installations", "Pixels grouped into installations, counted, with area and kW.")]

    def __init__(self):
        super().__init__()
        self.t = 0.0
        self.setMinimumHeight(150)

    def play(self):
        anim.tween(0, 1, 900, self._set)

    def _set(self, v):
        self.t = v
        self.update()

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        n = len(self.STEPS)
        W = self.width()
        col = W / n
        cy = 22
        x0, x1 = col / 2, col * (n - 0.5)
        p.setPen(QtGui.QPen(QtGui.QColor(theme.BORDER), 2))
        p.drawLine(QtCore.QPointF(x0, cy), QtCore.QPointF(x1, cy))
        p.setPen(QtGui.QPen(QtGui.QColor(theme.SOLAR), 2.5))
        p.drawLine(QtCore.QPointF(x0, cy), QtCore.QPointF(x0 + (x1 - x0) * self.t, cy))
        ft = theme.display_font(10)
        fb = QtGui.QFont(theme.FONT, 9)
        for i, (title, text) in enumerate(self.STEPS):
            cx = col * (i + 0.5)
            reached = self.t >= (i / max(1, n - 1)) - 1e-6
            p.setPen(Qt.NoPen)
            p.setBrush(QtGui.QColor(theme.TEXT if reached else theme.PANEL))
            p.drawEllipse(QtCore.QPointF(cx, cy), 14, 14)
            p.setPen(QtGui.QPen(QtGui.QColor(theme.TEXT), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QtCore.QPointF(cx, cy), 14, 14)
            p.setFont(theme.display_font(9))
            p.setPen(QtGui.QColor("white" if reached else theme.TEXT))
            p.drawText(QtCore.QRectF(cx - 14, cy - 14, 28, 28), Qt.AlignCenter, str(i + 1))
            p.setFont(ft)
            p.setPen(QtGui.QColor(theme.TEXT))
            p.drawText(QtCore.QRectF(cx - col / 2 + 8, cy + 24, col - 16, 22), Qt.AlignHCenter | Qt.AlignTop, title)
            p.setFont(fb)
            p.setPen(QtGui.QColor(theme.MUTED))
            p.drawText(QtCore.QRectF(cx - col / 2 + 14, cy + 48, col - 28, 70), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap,
                       text)


class Finding(QtWidgets.QWidget):
    def __init__(self, number, text):
        super().__init__()
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(0, 10, 0, 10)
        lay.setSpacing(16)
        n = label(number, "stat", wrap=False)
        n.setMinimumWidth(150)
        n.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        lay.addWidget(n)
        t = label(text, "body")
        lay.addWidget(t, 1)


class OverviewPage(QtWidgets.QWidget):
    go = QtCore.Signal(int)            # ask the window to open another page

    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        sa = QtWidgets.QScrollArea()
        sa.setWidgetResizable(True)
        outer.addWidget(sa)
        holder = QtWidgets.QWidget()
        holder.setObjectName("page")
        sa.setWidget(holder)
        hl = QtWidgets.QHBoxLayout(holder)
        hl.setContentsMargins(28, 24, 28, 28)
        col = QtWidgets.QWidget()
        col.setMaximumWidth(1240)
        hl.addStretch(1)
        hl.addWidget(col, 100)
        hl.addStretch(1)
        root = QtWidgets.QVBoxLayout(col)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(18)
        f = facts()

        # ---------------- hero
        hero = QtWidgets.QHBoxLayout()
        hero.setSpacing(32)
        left = QtWidgets.QVBoxLayout()
        left.setSpacing(12)
        left.addWidget(label("AIML project · RV College of Engineering, Bengaluru", "muted"))
        left.addWidget(label("Finding rooftop solar from space", "h1"))
        left.addWidget(label(
            "SolarScope looks at a satellite image and marks every solar panel installation it can find. "
            "It then counts them and estimates their area and power capacity. It also explains each decision, "
            "and you can correct its mistakes.", "lead"))
        left.addWidget(label(
            "Behind it is one research question: <b>how sharp does the satellite image have to be?</b> "
            "Satellites see the ground at very different sharpness (from 30 cm to over 1 m per pixel), "
            "and sharper imagery costs far more.", "body"))
        left.addWidget(label(f"<i>Project topic: {TOPIC}</i>", "muted"))
        left.addSpacing(6)
        btns = QtWidgets.QHBoxLayout()
        b = QtWidgets.QPushButton("Start the live demo")
        b.setObjectName("primary")
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda: self.go.emit(1))
        btns.addWidget(b)
        b = QtWidgets.QPushButton("Look anywhere on Earth  →")
        b.setObjectName("link")
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda: self.go.emit(2))
        btns.addWidget(b)
        b = QtWidgets.QPushButton("See the resolution study  →")
        b.setObjectName("link")
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda: self.go.emit(3))
        btns.addWidget(b)
        btns.addStretch(1)
        left.addLayout(btns)
        left.addStretch(1)
        hero.addLayout(left, 11)

        right = QtWidgets.QVBoxLayout()
        right.setSpacing(6)
        self.hero_img = anim.FadeImage(radius=14)
        self.hero_img.setMinimumSize(380, 330)
        right.addWidget(self.hero_img, 1)
        self.hero_cap = label("", "muted")
        right.addWidget(self.hero_cap)
        hero.addLayout(right, 9)
        root.addLayout(hero)
        self._frames = self._load_frames()
        self._i = 0
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self._next_frame)

        # ---------------- how it works
        root.addWidget(rule())
        root.addWidget(label("How it works", "h2"))
        self.pipe = Pipeline()
        root.addWidget(self.pipe)

        # ---------------- findings
        root.addWidget(rule())
        root.addWidget(label("What we found", "h2"))
        grid = QtWidgets.QGridLayout()
        grid.setHorizontalSpacing(40)
        grid.setVerticalSpacing(0)
        items = []
        if "objrec_range" in f:
            lo, hi = f["objrec_range"]
            items.append((f"{lo*100:.0f}–{hi*100:.0f}%",
                          "of installations are still found at every sharpness from 30 cm to 120 cm per pixel, "
                          "<b>if the detector is retrained for that sensor</b> (USA test tiles)."))
            items.append((f"{f['f1_80_fine']:.2f}",
                          f"pixel F1 at 80 cm when a 30 cm detector is reused unchanged, against "
                          f"{f['f1_80_retrained']:.2f} when retrained: <b>train for the sensor you will use.</b>"))
            items.append((f"{f['small_mean']*100:.0f}% vs {f['large_mean']*100:.0f}%",
                          "of small (under 15 m²) and large (over 60 m²) rooftop systems found: "
                          "<b>small home systems are the hard part</b>, at every resolution."))
        rv = f.get("rvce")
        if rv:
            d = rv["detectors"]
            blr = d["Trained in Bengaluru + object fill"]
            k = round(blr["obj_recall"] * rv["n_true"])
            items.append((f"0 → {k} of {rv['n_true']}",
                          "installations found on the RVCE campus: detectors trained in the USA and Germany find "
                          "none; one trained on nearby Bengaluru areas finds most. <b>Train for the region, too.</b>"))
        for i, (num, text) in enumerate(items):
            grid.addWidget(Finding(num, text), i // 2 * 2, i % 2)
            if i // 2 == 0:
                grid.addWidget(rule(), 1, i % 2)
        root.addLayout(grid)

        # ---------------- gap + data
        root.addWidget(rule())
        gap = QtWidgets.QHBoxLayout()
        gap.setSpacing(40)
        a = QtWidgets.QVBoxLayout()
        a.setAlignment(Qt.AlignTop)
        a.setSpacing(6)
        a.addWidget(label("The gap this project looks at", "h3"))
        a.addWidget(label(
            "Most published solar-panel maps use sharp aerial photos and deep neural networks trained for one country. "
            "Few studies measure, installation by installation, how detection changes as satellite sharpness drops, "
            "or test whether a detector carries over to Indian rooftops. SolarScope measures both, with "
            "interpretable models whose every decision can be inspected.", "body"))
        a.addStretch(1)
        gap.addLayout(a, 1)
        b2 = QtWidgets.QVBoxLayout()
        b2.setAlignment(Qt.AlignTop)
        b2.setSpacing(6)
        b2.addWidget(label("Data and method", "h3"))
        b2.addWidget(label(
            "Four open datasets: Connecticut and Modesto (USA, 30 cm aerial), China (Gaofen-2 satellite, 80 cm), "
            "Germany (WorldView-3 satellite, 31 cm). A Bengaluru case study uses 29 cm satellite basemap imagery. "
            "All machine learning (trees, KNN, naive Bayes, logistic regression, bagging, random forest, AdaBoost, "
            "K-means) is implemented from scratch in NumPy.", "body"))
        b2.addStretch(1)
        gap.addLayout(b2, 1)
        root.addLayout(gap)
        root.addWidget(rule())
        root.addWidget(label("Pooja Nagesh · Rayyan Shaikh · Aiman Suhana &nbsp;&nbsp;|&nbsp;&nbsp; Guide: Prof. Mekhala "
                             "Vinod Purohit &nbsp;&nbsp;|&nbsp;&nbsp; Dept. of CSE (Cyber Security), RVCE", "faint"))
        root.addStretch(1)

    # ---------------- hero frames: one rooftop scene at falling sharpness
    def _load_frames(self):
        frames = []
        for g in (30, 50, 80, 120):
            p = ASSETS / f"img_{g}.jpg"
            if p.exists():
                pm = QtGui.QPixmap(str(p))
                s = pm.width()
                c = int(s * 0.5)               # zoom in so the loss of detail is visible
                pm = pm.copy((s - c) // 2, (s - c) // 2, c, c)
                frames.append((g, pm))
        return frames

    def _next_frame(self):
        if not self._frames:
            self.hero_cap.setText("Run docs/make_assets.py to add the sharpness preview.")
            return
        g, pm = self._frames[self._i % len(self._frames)]
        self.hero_img.caption = f"{g} cm per pixel"
        self.hero_img.set_pixmap(pm, ms=420)
        self.hero_cap.setText("The same rooftops as a satellite would see them at 30, 50, 80 and 120 cm per pixel. "
                              "Connecticut test imagery (CC BY 4.0).")
        self._i += 1

    def showEvent(self, e):
        super().showEvent(e)
        self._next_frame()
        self.timer.start(2200)
        self.pipe.t = 0
        QtCore.QTimer.singleShot(150, self.pipe.play)

    def hideEvent(self, e):
        self.timer.stop()
        super().hideEvent(e)
