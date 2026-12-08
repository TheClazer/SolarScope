"""SolarScope look: warm paper background, deep ink text, solar amber for everything the detector finds."""
import pyqtgraph as pg
from PySide6 import QtGui

BG = "#F6F5F1"          # paper
PANEL = "#FFFFFF"
SUNKEN = "#EFEDE7"      # image backdrop, tracks
BORDER = "#E3E0D8"
BORDER_STRONG = "#CFCBC0"
TEXT = "#1C2333"        # ink
MUTED = "#646A75"
FAINT = "#9A9EA6"
INK = TEXT
INK_HOVER = "#2C3548"

SOLAR = "#F59E0B"       # detections (fill)
ACCENT = "#B45309"      # amber text / selected state (AA on white)
ACCENT_BG = "#FDF3E1"
TRUTH = "#16A34A"       # human labels
DANGER = "#DC2626"
SUCCESS = "#15803D"
WARN = "#92400E"
WARN_BG = "#FEF6E7"
SKY = "#3A72A8"         # satellite blue: secondary series, evidence bars

FONT = "Segoe UI"
FONT_DISPLAY = "Segoe UI"     # headings use the same family at weight 600

CLUSTER_COLORS = ["#1F5F8B", "#F97316", "#10B981", "#A855F7", "#EF4444", "#14B8A6", "#EAB308", "#EC4899",
                  "#64748B", "#84CC16"]

QSS = f"""
* {{ font-family: '{FONT}', sans-serif; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QDialog {{ background: {BG}; }}
QWidget#page {{ background: {BG}; }}
QWidget#header {{ background: {PANEL}; border-bottom: 1px solid {BORDER}; }}
QLabel#brand {{ font-family: '{FONT}'; font-weight: 600; font-size: 14pt; }}
QLabel#brandSub {{ color: {MUTED}; font-size: 8.5pt; }}

QLabel#h1 {{ font-family: '{FONT}'; font-weight: 600; font-size: 24pt; color: {TEXT}; }}
QLabel#h2 {{ font-family: '{FONT}'; font-weight: 600; font-size: 14pt; color: {TEXT}; }}
QLabel#h3 {{ font-family: '{FONT}'; font-weight: 600; font-size: 11pt; color: {TEXT}; }}
QLabel#lead {{ font-size: 11.5pt; color: #3A4150; }}
QLabel#body {{ font-size: 10pt; color: #3A4150; }}
QLabel#muted {{ color: {MUTED}; font-size: 9pt; }}
QLabel#faint {{ color: {FAINT}; font-size: 8.5pt; }}
QLabel#big {{ font-family: '{FONT}'; font-weight: 600; font-size: 20pt; color: {TEXT}; }}
QLabel#kpi {{ font-family: '{FONT}'; font-weight: 600; font-size: 16pt; color: {TEXT}; }}
QLabel#stat {{ font-family: '{FONT}'; font-weight: 600; font-size: 26pt; color: {ACCENT}; }}
QLabel#stepNum {{ background: {TEXT}; color: white; border-radius: 10px; font-family: '{FONT}'; font-weight: 600;
    font-size: 8.5pt; min-width: 20px; max-width: 20px; min-height: 20px; max-height: 20px; }}
QLabel#stepTitle {{ font-family: '{FONT}'; font-weight: 600; font-size: 9.5pt; color: {TEXT}; }}
QLabel#badge {{ background: {SUNKEN}; color: {MUTED}; border-radius: 9px; padding: 2px 9px; font-size: 8pt; }}
QLabel#note {{ background: {WARN_BG}; color: {WARN}; border-radius: 8px; padding: 6px 10px; font-size: 9pt; }}
QLabel#warn {{ background: {WARN_BG}; color: {WARN}; border-radius: 8px; padding: 5px 10px; font-size: 9pt; }}

QFrame#card {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 12px; }}
QFrame#plain {{ background: transparent; border: none; }}
QFrame#rule {{ background: {BORDER}; max-height: 1px; min-height: 1px; border: none; }}
QFrame#imageFrame {{ background: {SUNKEN}; border: 1px solid {BORDER}; border-radius: 12px; }}
QLabel#cardTitle {{ font-family: '{FONT}'; font-weight: 600; font-size: 10.5pt; }}

QPushButton {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px 13px; }}
QPushButton:hover {{ border-color: {BORDER_STRONG}; background: #FBFAF7; }}
QPushButton:pressed {{ background: {SUNKEN}; }}
QPushButton:checked {{ background: {ACCENT_BG}; border-color: #E9B872; color: {ACCENT}; }}
QPushButton:disabled {{ color: #B0B2B6; }}
QPushButton#primary {{ background: {INK}; color: white; border: 1px solid {INK}; font-family: '{FONT}'; font-weight: 600;
    padding: 8px 18px; }}
QPushButton#primary:hover {{ background: {INK_HOVER}; }}
QPushButton#primary:disabled {{ background: #A9AEB8; border-color: #A9AEB8; }}
QPushButton#link {{ border: none; background: transparent; color: {ACCENT}; padding: 4px 2px; font-family: '{FONT}'; font-weight: 600; }}
QPushButton#link:hover {{ color: #92400E; text-decoration: underline; }}
QPushButton#nav {{ border: none; background: transparent; color: {MUTED}; padding: 14px 14px; border-radius: 0;
    font-size: 10.5pt; }}
QPushButton#nav:hover {{ color: {TEXT}; }}
QPushButton#nav:checked {{ color: {TEXT}; background: transparent; }}
QPushButton#ghost {{ border: none; background: transparent; color: {MUTED}; padding: 6px 10px; }}
QPushButton#ghost:hover {{ background: {SUNKEN}; color: {TEXT}; }}
QPushButton#toggle {{ border-radius: 14px; padding: 4px 12px; font-size: 9pt; }}

QComboBox {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 8px; padding: 5px 9px; min-height: 20px; }}
QComboBox:hover {{ border-color: {BORDER_STRONG}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {PANEL}; border: 1px solid {BORDER}; selection-background-color: {ACCENT_BG};
    selection-color: {ACCENT}; outline: none; padding: 4px; }}
QSlider::groove:horizontal {{ height: 4px; background: {BORDER}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {PANEL}; border: 2px solid {SOLAR}; width: 14px; height: 14px; margin: -7px 0;
    border-radius: 9px; }}
QSlider::handle:horizontal:hover {{ border-color: {ACCENT}; }}
QSlider::sub-page:horizontal {{ background: {SOLAR}; border-radius: 2px; }}
QProgressBar {{ background: {SUNKEN}; border: none; border-radius: 2px; max-height: 4px; }}
QProgressBar::chunk {{ background: {SOLAR}; border-radius: 2px; }}
QTableWidget {{ background: {PANEL}; border: none; gridline-color: transparent; selection-background-color: {ACCENT_BG};
    selection-color: {TEXT}; }}
QTableWidget::item {{ border-bottom: 1px solid #F0EEE8; padding: 3px; }}
QHeaderView::section {{ background: {PANEL}; border: none; border-bottom: 1px solid {BORDER}; padding: 5px;
    color: {MUTED}; font-size: 8.5pt; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 9px; }}
QScrollBar::handle:vertical {{ background: #D8D5CC; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; }}
QScrollBar::handle:horizontal {{ background: #D8D5CC; border-radius: 4px; min-width: 30px; }}
QToolTip {{ background: {TEXT}; color: white; border: none; padding: 6px 9px; border-radius: 6px; }}
QMessageBox QLabel {{ font-size: 10pt; }}
"""


def display_font(size):
    f = QtGui.QFont(FONT, size)
    f.setWeight(QtGui.QFont.DemiBold)
    return f


def setup_pyqtgraph():
    pg.setConfigOptions(background=PANEL, foreground=MUTED, antialias=True)


def style_plot(pw, title=None, left=None, bottom=None):
    pi = pw.getPlotItem() if hasattr(pw, "getPlotItem") else pw
    pi.showGrid(x=True, y=True, alpha=0.10)
    f = QtGui.QFont(FONT, 8)
    for ax in ("left", "bottom"):
        a = pi.getAxis(ax)
        a.setPen(pg.mkPen(BORDER))
        a.setTextPen(pg.mkPen(MUTED))
        a.setTickFont(f)
        a.enableAutoSIPrefix(False)
    style = {"color": MUTED, "font-size": "8.5pt", "font-family": FONT}
    if left:
        pi.setLabel("left", left, **style)
    if bottom:
        pi.setLabel("bottom", bottom, **style)
    if title:
        pi.setTitle(title, color=TEXT, size="10pt")
    pi.getViewBox().setMenuEnabled(False)
    pi.hideButtons()
    return pi
