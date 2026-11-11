"""Clean light minimal theme."""
import pyqtgraph as pg
from PySide6 import QtGui

BG = "#F5F5F2"
PANEL = "#FFFFFF"
BORDER = "#E5E3DC"
TEXT = "#1B1B19"
MUTED = "#6F6E68"
FAINT = "#A3A29B"
ACCENT = "#2563EB"
ACCENT_BG = "#EAF0FE"
DANGER = "#DC2626"
SUCCESS = "#16A34A"
WARN = "#B45309"
WARN_BG = "#FEF3C7"
PURPLE = "#7C3AED"

GROUND = "#E9ECE3"
GROUND_2 = "#DDE3D3"
ROAD = "#FFFFFF"
ROAD_EDGE = "#B9B7AE"
LANE = "#D2D0C8"
TRAFFIC = ["#8E8C85", "#A39C8E", "#7F8791", "#9A8F9C", "#8A958A"]
OBSTACLE = "#F59E0B"

VERSION_COLORS = ["#64748B", "#2563EB", "#DC2626", "#16A34A", "#9333EA", "#EA580C", "#0891B2", "#DB2777",
                  "#65A30D", "#B45309"]
CLUSTER_COLORS = ["#2563EB", "#F97316", "#10B981", "#A855F7", "#EF4444", "#14B8A6", "#EAB308", "#EC4899",
                  "#64748B", "#84CC16"]
FONT = "Segoe UI"

QSS = f"""
* {{ font-family: '{FONT}', 'Inter', sans-serif; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QDialog {{ background: {BG}; }}
QWidget#page {{ background: {BG}; }}
QWidget#header {{ background: {PANEL}; border-bottom: 1px solid {BORDER}; }}
QLabel#brand {{ font-size: 13pt; font-weight: 700; letter-spacing: 0.2px; }}
QFrame#card {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 12px; }}
QFrame#strip {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 12px; }}
QLabel#cardTitle {{ font-weight: 600; font-size: 10pt; }}
QLabel#muted {{ color: {MUTED}; font-size: 9pt; }}
QLabel#faint {{ color: {FAINT}; font-size: 8.5pt; }}
QLabel#big {{ font-size: 18pt; font-weight: 700; }}
QLabel#badge {{ background: #F1F0EB; color: {MUTED}; border-radius: 8px; padding: 2px 8px; font-size: 8pt; font-weight: 600; }}
QLabel#step {{ color: {FAINT}; padding: 4px 10px; border-radius: 11px; font-size: 9pt; font-weight: 600; }}
QLabel#stepOn {{ color: white; background: {ACCENT}; padding: 4px 10px; border-radius: 11px; font-size: 9pt; font-weight: 600; }}
QLabel#stepDone {{ color: {SUCCESS}; padding: 4px 10px; border-radius: 11px; font-size: 9pt; font-weight: 600; }}
QLabel#coach {{ font-size: 10pt; }}
QLabel#warn {{ background: {WARN_BG}; color: {WARN}; border-radius: 8px; padding: 4px 10px; font-size: 9pt; }}
QTabWidget::pane {{ border: none; background: {BG}; }}
QTabBar::tab {{ background: transparent; padding: 7px 14px; margin-right: 4px; border-radius: 8px; color: {MUTED}; }}
QTabBar::tab:selected {{ background: {ACCENT_BG}; color: {ACCENT}; font-weight: 600; }}
QTabBar::tab:hover:!selected {{ background: #ECEBE6; }}
QPushButton {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px 13px; }}
QPushButton:hover {{ border-color: #C6C4BB; background: #FAFAF8; }}
QPushButton:pressed {{ background: #F0F0EC; }}
QPushButton:checked {{ background: {ACCENT_BG}; border-color: {ACCENT}; color: {ACCENT}; font-weight: 600; }}
QPushButton:disabled {{ color: #AAA9A3; }}
QPushButton#primary {{ background: {ACCENT}; color: white; border: 1px solid {ACCENT}; font-weight: 600; padding: 6px 16px; }}
QPushButton#primary:hover {{ background: #1D4ED8; }}
QPushButton#primary:disabled {{ background: #9DB7F3; border-color: #9DB7F3; color: white; }}
QPushButton#nav {{ border: none; background: transparent; color: {MUTED}; padding: 7px 16px; border-radius: 9px; font-size: 10.5pt; }}
QPushButton#nav:hover {{ background: #F1F0EB; }}
QPushButton#nav:checked {{ background: {ACCENT_BG}; color: {ACCENT}; font-weight: 600; }}
QPushButton#ghost {{ border: none; background: transparent; color: {MUTED}; padding: 6px 10px; }}
QPushButton#ghost:hover {{ background: #F1F0EB; color: {TEXT}; }}
QPushButton#seg {{ border-radius: 8px; padding: 6px 14px; }}
QPushButton#chip {{ border-radius: 13px; padding: 4px 12px; min-height: 18px; text-align: left; }}
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 8px;
    padding: 4px 8px; min-height: 20px; }}
QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {{ border-color: #C6C4BB; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {PANEL}; border: 1px solid {BORDER}; selection-background-color: {ACCENT_BG};
    selection-color: {ACCENT}; outline: none; padding: 4px; }}
QCheckBox {{ spacing: 7px; }}
QSlider::groove:horizontal {{ height: 4px; background: {BORDER}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {PANEL}; border: 2px solid {ACCENT}; width: 12px; height: 12px; margin: -6px 0; border-radius: 8px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
QProgressBar {{ background: #ECEBE6; border: none; border-radius: 3px; max-height: 6px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
QTableWidget {{ background: {PANEL}; border: none; gridline-color: {BORDER}; }}
QHeaderView::section {{ background: {PANEL}; border: none; border-bottom: 1px solid {BORDER}; padding: 5px;
    color: {MUTED}; font-weight: 600; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 9px; }}
QScrollBar::handle:vertical {{ background: #D6D4CC; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; }}
QScrollBar::handle:horizontal {{ background: #D6D4CC; border-radius: 4px; min-width: 30px; }}
QMenu {{ background: {PANEL}; border: 1px solid {BORDER}; padding: 5px; border-radius: 8px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {ACCENT_BG}; color: {ACCENT}; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 4px 6px; }}
QToolTip {{ background: {TEXT}; color: white; border: none; padding: 5px 8px; border-radius: 6px; }}
"""


def setup_pyqtgraph():
    pg.setConfigOptions(background=PANEL, foreground=MUTED, antialias=True)


def style_plot(pw, title=None, left=None, bottom=None):
    pi = pw.getPlotItem() if hasattr(pw, "getPlotItem") else pw
    pi.showGrid(x=True, y=True, alpha=0.12)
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
