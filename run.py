"""SolarScope entry point:  python run.py            (python run.py --classic opens the older interface)"""
import multiprocessing
import os
import sys

# at most 2 background feature workers in the app (~1.5 GB RAM each); the experiments use more
os.environ.setdefault("SOLAR_WORKERS", "2")

from PySide6 import QtGui, QtWidgets


def classic(app):
    from solarscope.ui import theme
    from solarscope.ui.main_window import MainWindow
    app.setStyleSheet(theme.QSS)
    pal = app.palette()
    for role, col in ((QtGui.QPalette.Window, theme.BG), (QtGui.QPalette.Base, theme.PANEL),
                      (QtGui.QPalette.Text, theme.TEXT), (QtGui.QPalette.WindowText, theme.TEXT),
                      (QtGui.QPalette.ButtonText, theme.TEXT), (QtGui.QPalette.Highlight, theme.ACCENT)):
        pal.setColor(role, QtGui.QColor(col))
    app.setPalette(pal)
    theme.setup_pyqtgraph()
    return MainWindow()


def main():
    multiprocessing.freeze_support()
    app = QtWidgets.QApplication(sys.argv)
    app.setApplicationName("SolarScope")
    app.setStyle("Fusion")
    if "--classic" in sys.argv:
        w = classic(app)
    else:
        from solarscope.window import Window
        w = Window()
    w.showMaximized()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
