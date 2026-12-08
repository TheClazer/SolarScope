"""Small, purposeful animations: page fades, number count-ups, image cross-fades, a sliding nav underline."""
from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from . import theme

FAST, MID = 160, 260
EASE = QtCore.QEasingCurve.OutCubic
_keep = set()          # running animations must stay referenced


def _hold(a):
    _keep.add(a)
    a.finished.connect(lambda: _keep.discard(a))
    a.start()
    return a


def fade_in(w, ms=MID):
    """Fade a widget in, then remove the effect (effects slow down image views and plots if left on)."""
    eff = QtWidgets.QGraphicsOpacityEffect(w)
    eff.setOpacity(0.0)
    w.setGraphicsEffect(eff)
    a = QtCore.QPropertyAnimation(eff, b"opacity", w)
    a.setDuration(ms)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setEasingCurve(EASE)
    a.finished.connect(lambda: w.setGraphicsEffect(None))
    return _hold(a)


def tween(start, end, ms, on_value, on_done=None, easing=EASE):
    a = QtCore.QVariantAnimation()
    a.setStartValue(float(start))
    a.setEndValue(float(end))
    a.setDuration(ms)
    a.setEasingCurve(easing)
    a.valueChanged.connect(on_value)
    if on_done:
        a.finished.connect(on_done)
    return _hold(a)


class CountLabel(QtWidgets.QLabel):
    """A number that counts up to its new value. fmt receives a float."""

    def __init__(self, fmt=lambda v: f"{v:,.0f}", parent=None):
        super().__init__("–", parent)
        self.fmt, self.value, self._a = fmt, None, None

    def set_value(self, v, ms=520):
        start = self.value if self.value is not None else 0.0
        self.value = float(v)
        if self._a:
            self._a.stop()
        self._a = tween(start, v, ms, lambda x: self.setText(self.fmt(x)))

    def clear(self):
        self.value = None
        self.setText("–")


class FadeImage(QtWidgets.QWidget):
    """Shows a QPixmap scaled to fit; set_pixmap cross-fades from the previous one."""

    def __init__(self, parent=None, radius=10, bg=theme.SUNKEN):
        super().__init__(parent)
        self.cur, self.prev, self.t, self.radius, self.bg = None, None, 1.0, radius, QtGui.QColor(bg)
        self.layers = []           # extra pixmaps drawn on top (e.g. overlays), list of (pixmap, opacity)
        self.caption = ""
        self.setMinimumSize(120, 120)

    def set_pixmap(self, pm, ms=MID):
        self.prev, self.cur = self.cur, pm
        if self.prev is None or ms <= 0:
            self.t = 1.0
            self.update()
            return
        self.t = 0.0
        tween(0, 1, ms, self._step)

    def set_layers(self, layers):
        self.layers = layers
        self.update()

    def _step(self, v):
        self.t = v
        self.update()

    def _target(self, pm):
        s = pm.size().scaled(self.size(), Qt.KeepAspectRatio)
        return QtCore.QRect((self.width() - s.width()) // 2, (self.height() - s.height()) // 2, s.width(), s.height())

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        p.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, False)     # keep pixels crisp: sharpness is the point
        path = QtGui.QPainterPath()
        path.addRoundedRect(QtCore.QRectF(self.rect()), self.radius, self.radius)
        p.setClipPath(path)
        p.fillRect(self.rect(), self.bg)
        if self.prev is not None and self.t < 1:
            p.setOpacity(1.0)
            p.drawPixmap(self._target(self.prev), self.prev)
        if self.cur is not None:
            p.setOpacity(self.t)
            r = self._target(self.cur)
            p.drawPixmap(r, self.cur)
            for pm, op in self.layers:
                if pm is not None:
                    p.setOpacity(self.t * op)
                    p.drawPixmap(r, pm)
        if self.caption:
            p.setOpacity(1.0)
            f = theme.display_font(9)
            p.setFont(f)
            fm = QtGui.QFontMetrics(f)
            w = fm.horizontalAdvance(self.caption) + 18
            box = QtCore.QRectF(10, 10, w, 24)
            p.setPen(Qt.NoPen)
            p.setBrush(QtGui.QColor(255, 255, 255, 230))
            p.drawRoundedRect(box, 12, 12)
            p.setPen(QtGui.QColor(theme.TEXT))
            p.drawText(box, Qt.AlignCenter, self.caption)


class NavUnderline(QtWidgets.QWidget):
    """A 3 px amber bar under the selected nav button that slides between buttons."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.x, self.w = 0.0, 0.0
        self.raise_()

    def move_to(self, btn, animate=True):
        g = btn.geometry()
        tx, tw = float(g.x() + 12), float(g.width() - 24)
        self.setGeometry(0, self.parent().height() - 3, self.parent().width(), 3)
        if not animate or self.w == 0:
            self.x, self.w = tx, tw
            self.update()
            return
        sx, sw = self.x, self.w
        tween(0, 1, MID, lambda t: self._set(sx + (tx - sx) * t, sw + (tw - sw) * t))

    def _set(self, x, w):
        self.x, self.w = x, w
        self.update()

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QtGui.QColor(theme.SOLAR))
        p.drawRoundedRect(QtCore.QRectF(self.x, 0, self.w, 3), 1.5, 1.5)
