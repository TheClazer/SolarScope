"""Captures app screenshots for the report (runs the real app off-screen)."""
import sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "docs" / "screenshots"
from PySide6 import QtWidgets
from solarscope.ui import theme

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv); app.setStyle("Fusion"); app.setStyleSheet(theme.QSS); theme.setup_pyqtgraph()
    from solarscope.ui.main_window import MainWindow
    from solarscope.ui.widgets import Task
    w = MainWindow(); w.resize(1600, 960); w.show()

    def pump(s):
        t = time.time()
        while time.time() - t < s:
            app.processEvents(); time.sleep(0.01)

    def wait(mx=1800):
        pump(0.5); t = time.time()
        while Task._alive and time.time() - t < mx:
            pump(0.2)
        pump(0.8)
    dp = w.detect
    wait()
    # a test tile with a mix of rooftop systems (many installations, not one huge farm)
    def score(i):
        sc = dp.sc_box.itemData(i)
        if sc.split != "test":
            return -1
        from scipy import ndimage as ndi
        m = sc.mask
        n = ndi.label(m)[1]
        sc.unload()
        return n if m.sum() < 60000 else n / 10
    best = max(range(dp.sc_box.count()), key=score)
    dp.sc_box.setCurrentIndex(best); wait()
    w.grab().save(str(OUT / "detect.png"))
    a = dp.analysis
    if a.installs:
        ins = max(a.installs, key=lambda i: i["confidence"])
        dp.view.focus_on(ins["x"], ins["y"], 60)
        dp.show_why(int(ins["x"]), int(ins["y"])); pump(1)
        w.grab().save(str(OUT / "why.png"))
    dp.view.fit(); dp.view.user_zoomed = False
    dp.res.setValue(4); wait()
    w.grab().save(str(OUT / "resolution.png"))
    dp.res.setValue(0); wait()
    dp.views["panels"].setChecked(False); dp.views["segments"].setChecked(True); pump(3)
    w.grab().save(str(OUT / "kmeans.png"))
    dp.views["segments"].setChecked(False); dp.views["panels"].setChecked(True)
    w.nav.button(1).click(); pump(2)
    w.grab().save(str(OUT / "lab.png"))
    print("screenshots saved")
