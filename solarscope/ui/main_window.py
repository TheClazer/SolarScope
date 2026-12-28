"""SolarScope main window: Overview · Live detection · Explore · Resolution study · Lab."""
from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from . import theme, anim

PAGES = ["Overview", "Live detection", "Explore", "Resolution study", "Lab"]

HELP = f"""<h3 style='margin:0'>What is SolarScope?</h3>
<p>It finds solar panel installations in high-resolution satellite images, counts them and estimates their area and
power. It also tests <b>how sharp a satellite image must be</b> for this to work.</p>
<p><b>Overview</b>: the project in one page.<br>
<b>Live detection</b>: pick a place (the RVCE campus opens first), a satellite sharpness and a classifier. Amber areas
are panels SolarScope found; green outlines are the labels (AI-drafted for Bengaluru). Click <i>Explain</i> and then any spot to see why.
Mark mistakes and retrain.<br>
<b>Explore</b>: type any place on Earth. SolarScope downloads today's satellite photo, finds the panels and shows which
way they face. The time machine flips back through older photos of the same spot.<br>
<b>Resolution study</b>: drag the slider to see detection on coarser satellites, with and without retraining.<br>
<b>Lab</b>: every experiment and figure from the paper.</p>
<p style='color:{theme.MUTED}'>Scroll to zoom, drag to move. Right-click in Explain mode marks a false alarm.</p>"""


def logo(size=26):
    """Amber tile with a 3x3 panel grid."""
    pm = QtGui.QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QtGui.QColor(theme.SOLAR))
    p.drawRoundedRect(QtCore.QRectF(0, 0, size, size), size * 0.26, size * 0.26)
    p.setBrush(QtGui.QColor(theme.TEXT))
    pad = size * 0.2
    cell = (size - 2 * pad) / 3
    for i in range(3):
        for j in range(3):
            p.drawRoundedRect(QtCore.QRectF(pad + i * cell + 0.9, pad + j * cell + 0.9, cell - 1.8, cell - 1.8), 1, 1)
    p.end()
    return pm


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SolarScope · Automated detection of solar panel installations")
        self.setWindowIcon(QtGui.QIcon(logo(64)))
        self.resize(1500, 920)
        self.setMinimumSize(1240, 700)
        central = QtWidgets.QWidget()
        central.setObjectName("page")
        self.setCentralWidget(central)
        outer = QtWidgets.QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        head = QtWidgets.QWidget()
        head.setObjectName("header")
        head.setFixedHeight(58)
        hl = QtWidgets.QHBoxLayout(head)
        hl.setContentsMargins(20, 0, 16, 0)
        hl.setSpacing(0)
        lg = QtWidgets.QLabel()
        lg.setPixmap(logo())
        hl.addWidget(lg)
        hl.addSpacing(10)
        names = QtWidgets.QVBoxLayout()
        names.setSpacing(0)
        names.addStretch(1)
        brand = QtWidgets.QLabel("SolarScope")
        brand.setObjectName("brand")
        names.addWidget(brand)
        sub = QtWidgets.QLabel("Solar panels in satellite images")
        sub.setObjectName("brandSub")
        names.addWidget(sub)
        names.addStretch(1)
        hl.addLayout(names)
        hl.addSpacing(36)
        self.nav = QtWidgets.QButtonGroup(self)
        self.nav_btns = []
        for i, name in enumerate(PAGES):
            b = QtWidgets.QPushButton(name)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.nav.addButton(b, i)
            self.nav_btns.append(b)
            hl.addWidget(b)
        hl.addStretch(1)
        hb = QtWidgets.QPushButton("How to use")
        hb.setObjectName("ghost")
        hb.setCursor(Qt.PointingHandCursor)
        hb.clicked.connect(self.show_help)
        hl.addWidget(hb)
        outer.addWidget(head)
        self.underline = anim.NavUnderline(head)

        self.stack = QtWidgets.QStackedWidget()
        outer.addWidget(self.stack, 1)
        from .overview_page import OverviewPage
        from .detect_page import DetectPage
        from .resolution_page import ResolutionPage
        from .lab_page import LabPage
        from .explore_page import ExplorePage
        self.overview = OverviewPage()
        self.detect = DetectPage()
        self.explore = ExplorePage()
        self.resolution = ResolutionPage()
        self.lab = LabPage()
        for w in (self.overview, self.detect, self.explore, self.resolution, self.lab):
            self.stack.addWidget(w)
        self.overview.go.connect(self.open_page)
        self.nav.idClicked.connect(self.open_page)
        self.nav_btns[0].setChecked(True)
        QtCore.QTimer.singleShot(0, lambda: self.underline.move_to(self.nav_btns[0], animate=False))

    def open_page(self, i):
        self.nav_btns[i].setChecked(True)
        self.underline.move_to(self.nav_btns[i])
        if self.stack.currentIndex() != i:
            self.stack.setCurrentIndex(i)
            anim.fade_in(self.stack.currentWidget(), anim.FAST + 40)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        b = self.nav.checkedButton()
        if b:
            self.underline.move_to(b, animate=False)

    def show_help(self):
        m = QtWidgets.QMessageBox(self)
        m.setWindowTitle("How to use SolarScope")
        m.setTextFormat(Qt.RichText)
        m.setText(HELP)
        m.setIconPixmap(logo(40))
        m.exec()
