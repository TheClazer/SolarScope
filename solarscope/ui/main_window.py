"""SolarScope main window: Detect · Lab."""
from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from . import theme

HELP = """<b>SolarScope</b> finds solar panel installations in high-resolution satellite images.<br><br>
<b>Detect</b>: pick a tile (test tiles were never seen in training), set the <b>satellite resolution</b>
to simulate sharper or coarser sensors, and choose the classifier.<br>
Orange = detected panels · green outline = panels labelled by people.<br>
<b>Inspect</b> a point to see why it was (not) called a panel. <b>Mark panel / Mark not panel</b> to fix mistakes,
then <b>Retrain</b>.<br><br>
<b>Lab</b>: the research experiments and figures used in the paper.<br><br>
Scroll to zoom, drag to pan. Right-click in Inspect mode marks "not a panel"."""


def logo(size=26):
    pm = QtGui.QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QtGui.QColor("#F59E0B"))
    p.drawRoundedRect(0, 0, size, size, 7, 7)
    p.setBrush(QtGui.QColor("#FFFFFF"))
    cell = (size - 10) / 3
    for i in range(3):
        for j in range(3):
            p.drawRect(QtCore.QRectF(5 + i * cell + 0.8, 5 + j * cell + 0.8, cell - 1.6, cell - 1.6))
    p.end()
    return pm


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SolarScope")
        self.setWindowIcon(QtGui.QIcon(logo(64)))
        self.resize(1560, 940)
        central = QtWidgets.QWidget()
        central.setObjectName("page")
        self.setCentralWidget(central)
        outer = QtWidgets.QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        head = QtWidgets.QWidget()
        head.setObjectName("header")
        head.setFixedHeight(52)
        hl = QtWidgets.QHBoxLayout(head)
        hl.setContentsMargins(16, 0, 14, 0)
        lg = QtWidgets.QLabel()
        lg.setPixmap(logo())
        hl.addWidget(lg)
        brand = QtWidgets.QLabel("SolarScope")
        brand.setObjectName("brand")
        hl.addWidget(brand)
        sub = QtWidgets.QLabel("Automated detection of solar panel installations in high-resolution satellite images")
        sub.setObjectName("faint")
        hl.addSpacing(10)
        hl.addWidget(sub)
        hl.addSpacing(22)
        self.nav = QtWidgets.QButtonGroup(self)
        for i, name in enumerate(("Detect", "Lab")):
            b = QtWidgets.QPushButton(name)
            b.setObjectName("nav")
            b.setCheckable(True)
            self.nav.addButton(b, i)
            hl.addWidget(b)
        hl.addStretch(1)
        hb = QtWidgets.QPushButton("?")
        hb.setFixedWidth(34)
        hb.clicked.connect(lambda: QtWidgets.QMessageBox.information(self, "How SolarScope works", HELP))
        hl.addWidget(hb)
        outer.addWidget(head)
        self.stack = QtWidgets.QStackedWidget()
        self.stack.setMinimumSize(960, 480)
        outer.addWidget(self.stack, 1)
        from .detect_page import DetectPage
        from .lab_page import LabPage
        self.detect = DetectPage()
        self.lab = LabPage()
        self.stack.addWidget(self.detect)
        self.stack.addWidget(self.lab)
        self.nav.idClicked.connect(self.stack.setCurrentIndex)
        self.nav.button(0).setChecked(True)
