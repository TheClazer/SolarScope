"""Photographs the desktop app for the README and reports:  python docs/make_screenshots.py   (opens the window for ~40 s)"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "docs" / "screenshots"
from PySide6 import QtWidgets

from solarscope.window import Window


def main():
    app = QtWidgets.QApplication(sys.argv)
    w = Window()
    w.resize(1366, 740)
    w.show()

    def pump(s):
        t = time.time()
        while time.time() - t < s:
            app.processEvents()
            time.sleep(.01)

    def js(code):
        got = []
        w.page.runJavaScript(code, 0, got.append)
        while not got:
            pump(.02)
        return got[0]

    def until(code, s=60):
        t = time.time()
        while not js(code):
            if time.time() - t > s:
                raise TimeoutError(code)
            pump(.2)

    def click(text):
        ok = js("(()=>{const b=[...document.querySelectorAll('button')].find(b=>b.textContent.trim().startsWith(%r));"
                "if(!b||b.disabled)return 0;b.click();return 1})()" % text)
        if not ok:
            raise LookupError(text)

    def shot(name, wait):
        pump(wait)
        w.grab().save(str(OUT / f"{name}.png"))
        print(name)

    until("document.querySelectorAll('.places button').length>2")
    js("document.querySelector('.places button').click()")
    until("!!document.querySelector('.steps')")
    shot("map", 7)
    click("Lab")
    shot("lab_tree", 4)
    click("Search")
    shot("search", 4)
    click("Results")
    pump(1)
    click("Two forests")
    shot("results", 2)
    w.close()


if __name__ == "__main__":
    main()
