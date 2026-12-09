"""Captures app screenshots for the README and report (runs the real app off-screen, then exits).
   python docs/make_screenshots.py"""
import os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "docs" / "screenshots"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", "C:/Windows/Fonts")     # offscreen Qt needs the font folder on Windows
from PySide6 import QtWidgets
from solarscope.ui import theme

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv); app.setStyle("Fusion"); app.setStyleSheet(theme.QSS); theme.setup_pyqtgraph()
    from solarscope.ui.main_window import MainWindow
    from solarscope.ui.widgets import Task
    from solarscope.ui.explore_page import Job
    OUT.mkdir(parents=True, exist_ok=True)
    w = MainWindow(); w.resize(1600, 960); w.show()

    def pump(s):
        t = time.time()
        while time.time() - t < s:
            app.processEvents(); time.sleep(0.01)

    def wait(mx=1800):
        pump(0.5); t = time.time()
        while (Task._alive or Job._alive) and time.time() - t < mx:
            pump(0.2)
        pump(0.8)

    def shot(name):
        pump(0.6)
        w.grab().save(str(OUT / f"{name}.png"))
        print("saved", name, flush=True)

    dp = w.detect
    wait()
    w.open_page(0); pump(2.5); shot("overview")
    w.open_page(1); wait()
    a = dp.analysis
    if a is not None and a.installs:                       # explain the most confident detection
        ins = max(a.installs, key=lambda i: i["confidence"])
        dp.show_why(int(ins["x"]), int(ins["y"])); pump(0.6)
    shot("detect")
    w.open_page(2); pump(0.5); wait(); pump(2.5); wait(); pump(1.0); shot("explore")
    ep = w.explore
    if len(ep.frames) > 2:                                  # time machine: an early photo with today's outlines
        ep.slider.setValue(1); pump(0.8); shot("explore_then")
        ep.slider.setValue(ep.slider.maximum()); pump(0.5)
    w.open_page(3)
    w.resolution.slider.setValue(4); pump(1.2); shot("resolution")
    w.open_page(4); pump(1.5); shot("lab")
    print("screenshots saved")
