"""Records a ~30 s demo of the real app: drives it off-screen, saves frames, then adds camera moves, a cursor,
click ripples and captions, and encodes an MP4.   python docs/demo/record_demo.py [out.mp4]"""
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", "C:/Windows/Fonts")
os.environ["QT_SCALE_FACTOR"] = "1.5"          # grab at 2400x1350 so zoomed shots stay sharp
os.environ.setdefault("SOLAR_WORKERS", "2")

W, H = 1600, 900                                # window size (logical px)
SLOW = 4.0                                      # app animations run 4x slower while recording, then sped up
FPS = 30
FRAMES = ROOT / "docs" / "demo" / "_frames"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "Desktop" / "SolarScope_Demo.mp4"

from PySide6 import QtCore, QtWidgets          # noqa: E402

app = QtWidgets.QApplication(sys.argv)
from solarscope.ui import theme, anim           # noqa: E402

app.setStyle("Fusion")
app.setStyleSheet(theme.QSS)
theme.setup_pyqtgraph()

_tween = anim.tween                             # slow every app animation down by SLOW
anim.tween = lambda s, e, ms, *a, **k: _tween(s, e, int(ms * SLOW), *a, **k)
_single = QtCore.QTimer.singleShot
QtCore.QTimer.singleShot = lambda ms, *a: _single(int(ms * SLOW), *a)

from solarscope.ui.main_window import MainWindow   # noqa: E402
from solarscope.ui.widgets import Task              # noqa: E402
from solarscope.ui.explore_page import Job          # noqa: E402

win = MainWindow()
win.resize(W, H)
win.show()

# ------------------------------------------------------------------ timeline
vt = 0.0                     # video time (s)
frames = []                  # (video time, file)
cam = [(0.0, (0, 0, W, H))]  # camera keyframes: (t, rect)
cur = [(0.0, (W * 0.55, H * 0.62))]
clicks, captions = [], []
app_zooms = []               # (t0, t1, view, scene rect from, scene rect to): smooth zoom inside the app


def busy():
    return bool(Task._alive or Job._alive or win.detect.running)


def pump(real_s, record=True):
    """Run the app for real_s seconds; while recording, save frames and advance video time."""
    global vt
    t0 = time.time()
    last = t0
    while time.time() - t0 < real_s:
        app.processEvents()
        now = time.time()
        if record and not busy():
            vt += (now - last) / SLOW
            for za, zb, view, ra, rb in app_zooms:
                if za <= vt <= zb + 0.05:
                    u = ease((vt - za) / (zb - za))
                    r = [x + (y - x) * u for x, y in zip(ra, rb)]
                    view.user_zoomed = True
                    view.fitInView(QtCore.QRectF(*r), QtCore.Qt.KeepAspectRatio)
            if not frames or vt - frames[-1][0] >= 1 / (FPS * 1.6):
                f = FRAMES / f"{len(frames):05d}.jpg"
                win.grab().save(str(f), "JPG", 93)
                frames.append((vt, str(f)))
        last = now
        time.sleep(0.002)


def hold(video_s):
    t = time.time()
    pump(video_s * SLOW)
    if os.environ.get("DEMO_DEBUG"):
        print(f"  real {time.time() - t:.2f}s for {video_s * SLOW:.2f}", flush=True)
    if os.environ.get("DEMO_DEBUG"):
        print(f"vt={vt:.2f} busy={busy()} tasks={len(Task._alive)} jobs={len(Job._alive)} running={win.detect.running}",
              flush=True)


def settle(limit=600):
    t0 = time.time()
    pump(0.3, record=False)
    while busy() and time.time() - t0 < limit:
        pump(0.2, record=False)


def rect_of(w, pad=10):
    p = w.mapTo(win, QtCore.QPoint(0, 0))
    return (p.x() - pad, p.y() - pad, w.width() + 2 * pad, w.height() + 2 * pad)


def centre(w, dx=0.5, dy=0.5):
    p = w.mapTo(win, QtCore.QPoint(int(w.width() * dx), int(w.height() * dy)))
    return (p.x(), p.y())


def fit16x9(r, min_w=520):
    x, y, w, h = r
    cx, cy = x + w / 2, y + h / 2
    w = max(w, h * 16 / 9, min_w)
    w = min(w, W)
    h = w * 9 / 16
    x = min(max(cx - w / 2, 0), W - w)
    y = min(max(cy - h / 2, 0), H - h)
    return (x, y, w, h)


def camera(r, dur=0.9):
    cam.append((vt, cam_at(vt)))
    cam.append((vt + dur, fit16x9(r)))


def cursor(p, dur=0.6):
    cur.append((vt, cur_at(vt)))
    cur.append((vt + dur, p))


def click():
    clicks.append(vt)


def caption(text, sub, dur):
    captions.append((vt, vt + dur, text, sub))


def ease(u):
    u = min(max(u, 0.0), 1.0)
    return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


def interp(track, t):
    if t <= track[0][0]:
        return track[0][1]
    for (t0, a), (t1, b) in zip(track, track[1:]):
        if t0 <= t <= t1:
            u = ease((t - t0) / (t1 - t0)) if t1 > t0 else 1
            return tuple(x + (y - x) * u for x, y in zip(a, b))
    return track[-1][1]


def cam_at(t):
    return interp(sorted(cam, key=lambda k: k[0]), t)


def cur_at(t):
    return interp(sorted(cur, key=lambda k: k[0]), t)


def view_rect(view):
    r = view.mapToScene(view.viewport().rect()).boundingRect()
    return (r.x(), r.y(), r.width(), r.height())


def app_zoom(view, img_rect, dur):
    """Zoom the app's own image view (re-rendered at full detail) to an image-pixel rectangle."""
    s = view.scale_f
    x, y, w, h = img_rect
    app_zooms.append((vt, vt + dur, view, view_rect(view), (x * s, y * s, w * s, h * s)))


def img_to_win(view, x, y):
    vp = view.mapFromScene(QtCore.QPointF(x * view.scale_f, y * view.scale_f))
    p = view.viewport().mapTo(win, vp)
    return (p.x(), p.y())


def slider_x(s, v):
    st = s.style()
    opt = QtWidgets.QStyleOptionSlider()
    s.initStyleOption(opt)
    hr = st.subControlRect(QtWidgets.QStyle.CC_Slider, opt, QtWidgets.QStyle.SC_SliderHandle, s)
    span = s.width() - hr.width()
    x = QtWidgets.QStyle.sliderPositionFromValue(s.minimum(), s.maximum(), v, span) + hr.width() / 2
    p = s.mapTo(win, QtCore.QPoint(int(x), s.height() // 2))
    return (p.x(), p.y())


# ------------------------------------------------------------------ the demo
if __name__ == "__main__":
    shutil.rmtree(FRAMES, ignore_errors=True)
    FRAMES.mkdir(parents=True)
    dp, ep = win.detect, win.explore

    # warm-up, not recorded: load the RVCE scene and Explore's cache
    win.open_page(1)
    settle()
    win.open_page(2)
    settle()
    pump(1.0, record=False)
    settle()
    win.open_page(0)
    pump(1.5, record=False)

    # 1. title (0-3 s)
    caption("SolarScope", "Finds solar panels in satellite images", 3.0)
    camera((0, 0, W, H), 0.01)
    hold(0.6)
    camera((40, 70, 1000, 560), 2.2)
    hold(2.4)

    # 2. live detection on RVCE: the scan (3-10 s)
    cursor(centre(win.nav_btns[1]), 0.5)
    hold(0.55)
    click()
    win.open_page(1)
    dp.views["truth"].setChecked(False)
    hold(0.3)
    camera((0, 0, W, H), 0.4)
    dp.analyse()
    settle()                                     # detector is cached: this is only the image analysis
    caption("Scans the RVCE campus", "Amber: every solar array it found, pixel by pixel", 2.6)
    camera(rect_of(dp.view, 0), 1.0)
    hold(2.2)
    a = dp.analysis
    import numpy as np
    big = sorted(a.installs, key=lambda i: -i["area_m2"] * i["confidence"])[:6]
    ins = max(big, key=lambda i: i["confidence"])
    x0, y0, x1, y1 = ins["bbox"]
    caption("Zoom in", f"{ins['area_m2']:,.0f} m² of panels on one roof, about {ins['kw']:,.0f} kW", 2.6)
    side = max(x1 - x0, y1 - y0) * 3.0
    cxm, cym = (x0 + x1) / 2, (y0 + y1) / 2
    app_zoom(dp.view, (cxm - side * 0.8, cym - side / 2, side * 1.6, side), 1.4)
    hold(2.6)

    # 3. explain one decision
    sub = a.prob[y0:y1, x0:x1] * a.pred[y0:y1, x0:x1]
    yy, xx = np.unravel_index(np.argmax(sub), sub.shape)
    px, py = x0 + int(xx), y0 + int(yy)
    caption("Explains every decision", "Click a spot: verdict, confidence and the clues behind it", 3.4)
    cursor(img_to_win(dp.view, px, py), 0.7)
    hold(0.75)
    click()
    dp.show_why(px, py)
    hold(0.5)
    r = rect_of(dp.why, 12)
    camera((r[0] - 420, r[1] - 60, r[2] + 440, r[3] + 120), 0.8)
    hold(2.2)

    # 4. explore: any place, today's photo, direction (14-22 s)
    cursor(centre(win.nav_btns[2]), 0.5)
    camera((0, 0, W, H), 0.6)
    hold(0.6)
    click()
    win.open_page(2)
    hold(0.3)
    cursor(centre(ep.go_btn), 0.5)
    hold(0.55)
    click()
    ep.open_place(12.9231, 77.5000, "RVCE campus")
    settle()
    caption("Look anywhere on Earth", "Type a place: it downloads today's satellite photo and finds the arrays", 3.0)
    camera(rect_of(ep.view, 0), 1.0)
    hold(2.8)
    settle()                                      # time machine frames (cached)
    big = max(ep.result["installs"], key=lambda i: i["area_m2"] if i["facing"] else 0)
    x0, y0, x1, y1 = big["bbox"]
    cxm, cym = (x0 + x1) / 2, (y0 + y1) / 2
    caption("Which way they face", "Arrows: the direction each array faces, read from its panel rows", 2.4)
    app_zoom(ep.view, (cxm - 260, cym - 170, 520, 340), 1.0)
    hold(2.2)
    app_zoom(ep.view, (0, 0, ep.view.shape[1], ep.view.shape[0]), 0.6)
    hold(0.6)
    r = rect_of(ep.compass.parentWidget(), 6)
    camera((r[0] - 500, r[1] - 120, r[2] + 520, r[3] + 200), 0.8)
    hold(1.4)

    # 5. time machine (22-30 s)
    s = ep.slider
    a_, b_ = rect_of(ep.view, 0), rect_of(s.parentWidget(), 0)
    top, bottom = a_[1], b_[1] + b_[3]
    camera((a_[0], top, a_[2], bottom - top), 0.8)
    cursor(slider_x(s, s.maximum()), 0.5)
    hold(0.6)
    caption("Time machine", "Jan 2017: bare roofs. Jan 2018: panels. Today's arrays stay outlined.", 6.2)
    for v in range(s.maximum(), -1, -1):          # drag back to the oldest photo
        cursor(slider_x(s, v), 0.12)
        s.setValue(v)
        hold(0.13)
    hold(1.8)
    cursor(slider_x(s, 1), 0.3)
    hold(0.3)
    s.setValue(1)
    hold(2.0)
    for v in range(2, s.maximum() + 1):
        cursor(slider_x(s, v), 0.12)
        s.setValue(v)
        hold(0.13)
    hold(0.6)
    camera((0, 0, W, H), 0.9)
    caption("SolarScope", "RV College of Engineering  ·  AIML (IS353IA)", 2.4)
    hold(2.4)

    json.dump({"frames": frames, "cam": cam, "cur": cur, "clicks": clicks, "captions": captions, "vt": vt},
              open(FRAMES / "timeline.json", "w"))
    print(f"recorded {len(frames)} frames, {vt:.1f} s of video")
    subprocess.run([sys.executable, str(Path(__file__).with_name("compose_demo.py")), str(FRAMES), str(OUT)], check=True)
