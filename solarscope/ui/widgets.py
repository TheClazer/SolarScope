"""Reusable widgets: cards, bars, decision tree view, background tasks."""
import traceback

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from . import theme

CLASS_NAMES = ["Not panel", "Panel"]
CLASS_COLORS = ["#94A3B8", "#F59E0B"]


def qcolor(c, alpha=None):
    q = QtGui.QColor(c)
    if alpha is not None:
        q.setAlpha(int(alpha))
    return q


def lerp_color(a, b, t):
    a, b = QtGui.QColor(a), QtGui.QColor(b)
    t = float(np.clip(t, 0, 1))
    return QtGui.QColor(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t),
                        int(a.blue() + (b.blue() - a.blue()) * t))


def muted(text):
    l = QtWidgets.QLabel(text)
    l.setObjectName("muted")
    l.setWordWrap(True)
    return l


class Card(QtWidgets.QFrame):
    def __init__(self, title="", subtitle=None, parent=None, badge=None):
        super().__init__(parent)
        self.setObjectName("card")
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 12)
        lay.setSpacing(6)
        self.header = QtWidgets.QHBoxLayout()
        self.title = QtWidgets.QLabel(title)
        self.title.setObjectName("cardTitle")
        self.header.addWidget(self.title)
        if badge:
            b = QtWidgets.QLabel(badge)
            b.setObjectName("badge")
            b.setToolTip("Where this sits in the syllabus")
            self.header.addWidget(b)
        self.header.addStretch(1)
        lay.addLayout(self.header)
        if subtitle:
            lay.addWidget(muted(subtitle))
        self.body = QtWidgets.QVBoxLayout()
        self.body.setSpacing(6)
        lay.addLayout(self.body, 1)

    def add(self, w, stretch=0):
        if isinstance(w, QtWidgets.QLayout):
            self.body.addLayout(w, stretch)
        else:
            self.body.addWidget(w, stretch)
        return w

    def add_header(self, w):
        if isinstance(w, QtWidgets.QLabel):
            w.setWordWrap(False)
        self.header.addWidget(w)
        return w


class Bars(QtWidgets.QWidget):
    """Horizontal labelled bars. items: list of (label, value 0..1, color, text)."""

    def __init__(self, row_h=19, label_w=58, parent=None):
        super().__init__(parent)
        self.items = []
        self.row_h, self.label_w = row_h, label_w
        self.highlight = None
        self.marker = None
        self.setMinimumHeight(row_h * 2)

    def set_items(self, items, highlight=None, marker=None):
        self.items, self.highlight, self.marker = items, highlight, marker
        self.setFixedHeight(self.row_h * max(1, len(items)) + 2)
        self.updateGeometry()
        self.update()

    def sizeHint(self):
        return QtCore.QSize(260, self.row_h * max(1, len(self.items)) + 2)

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        w = self.width()
        f = p.font()
        f.setPointSizeF(8.5)
        p.setFont(f)
        bar_x = self.label_w
        bar_w = max(10, w - bar_x - 44)
        for i, it in enumerate(self.items):
            label, val, col, txt = it
            y = i * self.row_h
            if val is None:                                  # group heading row
                fh = theme.display_font(8)
                p.setFont(fh)
                p.setPen(qcolor(theme.TEXT))
                p.drawText(QtCore.QRectF(0, y + 2, w, self.row_h), Qt.AlignBottom | Qt.AlignLeft, label)
                p.setFont(f)
                continue
            hl = i == self.highlight
            p.setPen(qcolor(theme.TEXT if hl else theme.MUTED))
            if hl:
                fb = QtGui.QFont(f)
                fb.setBold(True)
                p.setFont(fb)
            p.drawText(QtCore.QRectF(0, y, bar_x - 6, self.row_h), Qt.AlignVCenter | Qt.AlignLeft, label)
            p.setFont(f)
            r = QtCore.QRectF(bar_x, y + self.row_h * 0.28, bar_w, self.row_h * 0.44)
            p.setPen(Qt.NoPen)
            p.setBrush(qcolor(getattr(theme, "SUNKEN", "#EFEEE9")))
            p.drawRoundedRect(r, 3, 3)
            p.setBrush(qcolor(col, 255 if (self.highlight is None or hl) else 150))
            p.drawRoundedRect(QtCore.QRectF(r.x(), r.y(), max(0.0, min(1.0, val)) * r.width(), r.height()), 3, 3)
            if self.marker is not None and i == self.marker:
                p.setPen(QtGui.QPen(qcolor(theme.TEXT), 1.5))
                p.drawText(QtCore.QRectF(bar_x + bar_w + 2, y, 42, self.row_h), Qt.AlignVCenter | Qt.AlignRight, "◀ you")
            else:
                p.setPen(qcolor(theme.TEXT if hl else theme.MUTED))
                p.drawText(QtCore.QRectF(bar_x + bar_w + 2, y, 42, self.row_h), Qt.AlignVCenter | Qt.AlignRight, txt)


class TreeView(QtWidgets.QWidget):
    """Draws a decision tree; nodes on the active decision path are labelled and highlighted."""

    def __init__(self, max_levels=6, parent=None):
        super().__init__(parent)
        self.tree = None
        self.path_ids = set()
        self.path = []
        self.max_levels = max_levels
        self.setMinimumHeight(190)
        self._layout = None

    def set_tree(self, tree):
        if tree is not self.tree:
            self.tree = tree
            self._layout = None
        self.update()

    def set_path(self, path):
        self.path = path or []
        self.path_ids = {n.id for n in self.path}
        self.update()

    def _compute(self):
        levels = min(self.tree.depth(), self.max_levels)
        pos, edges, order = {}, [], [0]

        def walk(n, d):
            if n.is_leaf or d >= levels:
                x = order[0]
                order[0] += 1
                pos[n.id] = (x, d, n)
                return x
            xl = walk(n.left, d + 1)
            xr = walk(n.right, d + 1)
            edges.append((n.id, n.left.id))
            edges.append((n.id, n.right.id))
            x = (xl + xr) / 2
            pos[n.id] = (x, d, n)
            return x

        walk(self.tree.root, 0)
        self._layout = (pos, edges, max(order[0], 1), levels)

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        if self.tree is None:
            p.setPen(qcolor(theme.MUTED))
            p.drawText(self.rect(), Qt.AlignCenter, "No tree yet")
            return
        if self._layout is None:
            self._compute()
        pos, edges, n_leaves, levels = self._layout
        W, H = self.width(), self.height()
        top, bottom = 14, 30
        lh = (H - top - bottom) / max(levels, 1)
        sx = (W - 30) / n_leaves

        def xy(nid):
            x, d, _ = pos[nid]
            return 15 + (x + 0.5) * sx, top + d * lh

        for a, b in edges:
            on = a in self.path_ids and b in self.path_ids
            p.setPen(QtGui.QPen(qcolor(theme.ACCENT if on else "#D9D7CF"), 2.6 if on else 1))
            p.drawLine(QtCore.QPointF(*xy(a)), QtCore.QPointF(*xy(b)))
        f = p.font()
        f.setPointSizeF(7.6)
        p.setFont(f)
        fm = QtGui.QFontMetrics(f)
        labels = []
        for nid, (x, d, n) in pos.items():
            cx, cy = xy(nid)
            on = nid in self.path_ids
            col = CLASS_COLORS[int(np.argmax(n.value))]
            if on or sx > 46:
                if n.is_leaf:
                    txt = f"{CLASS_NAMES[int(np.argmax(n.value))]} {n.value.max()*100:.0f}%"
                elif d >= levels:
                    txt = "…"
                else:
                    txt = f"{FEATURE_NAMES[n.feature]} ≤ {n.threshold:.2f}"
                labels.append((on, cx, cy, txt, col, n.is_leaf))
            else:
                p.setPen(Qt.NoPen)
                p.setBrush(qcolor(col, 200) if n.is_leaf else qcolor("#C9C7BE"))
                p.drawEllipse(QtCore.QPointF(cx, cy), 3.2, 3.2)
        for on, cx, cy, txt, col, leaf in sorted(labels, key=lambda t: t[0]):
            w = fm.horizontalAdvance(txt) + 10
            r = QtCore.QRectF(cx - w / 2, cy - 9, w, 18)
            if r.left() < 1:
                r.moveLeft(1)
            if r.right() > W - 1:
                r.moveRight(W - 1)
            if leaf:
                p.setPen(Qt.NoPen)
                p.setBrush(qcolor(col, 255 if on else 70))
                p.drawRoundedRect(r, 5, 5)
                p.setPen(qcolor("#FFFFFF" if on else theme.TEXT))
            else:
                p.setPen(QtGui.QPen(qcolor(theme.ACCENT if on else theme.BORDER), 1.4 if on else 1))
                p.setBrush(qcolor(theme.ACCENT_BG if on else theme.PANEL))
                p.drawRoundedRect(r, 5, 5)
                p.setPen(qcolor(theme.ACCENT if on else theme.TEXT))
            p.drawText(r, Qt.AlignCenter, txt)
        # beyond the drawn levels: describe the rest of the path in text
        extra = [n for n in self.path if n.depth >= levels and not n.is_leaf]
        p.setPen(qcolor(theme.MUTED))
        if extra:
            leaf = self.path[-1]
            txt = f"+{len(extra)} deeper decisions → {CLASS_NAMES[int(np.argmax(leaf.value))]}"
            p.drawText(QtCore.QRectF(0, H - 20, W, 18), Qt.AlignCenter, txt)


class Task(QtCore.QThread):
    """Run fn(*args, report=cb) in a background thread."""
    finished_ok = QtCore.Signal(object)
    failed = QtCore.Signal(str)
    progress = QtCore.Signal(int, int)
    _alive = set()

    def __init__(self, fn, *args, **kw):
        super().__init__()
        self.fn, self.args, self.kw = fn, args, kw
        Task._alive.add(self)
        self.finished.connect(lambda: Task._alive.discard(self))

    def run(self):
        try:
            res = self.fn(*self.args, report=lambda i, n: self.progress.emit(i, n), **self.kw)
            self.finished_ok.emit(res)
        except Exception:
            self.failed.emit(traceback.format_exc())


def run_task(parent, fn, *args, on_done=None, on_progress=None, on_error=None, **kw):
    t = Task(fn, *args, **kw)
    if on_done:
        t.finished_ok.connect(on_done)
    if on_progress:
        t.progress.connect(on_progress)

    def err(msg):
        if on_error:
            on_error(msg)
        QtWidgets.QMessageBox.warning(parent, "Something went wrong", msg[-1500:])
    t.failed.connect(err)
    t.start()
    return t


class Segmented(QtWidgets.QWidget):
    changed = QtCore.Signal(str)

    def __init__(self, options, parent=None):
        super().__init__(parent)
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.group = QtWidgets.QButtonGroup(self)
        self.buttons = {}
        for o in options:
            b = QtWidgets.QPushButton(o)
            b.setCheckable(True)
            self.group.addButton(b)
            lay.addWidget(b)
            self.buttons[o] = b
            b.clicked.connect(lambda _=False, o=o: self.changed.emit(o))
        self.buttons[options[0]].setChecked(True)

    def set(self, o):
        self.buttons[o].setChecked(True)

    def value(self):
        for o, b in self.buttons.items():
            if b.isChecked():
                return o


def hline():
    f = QtWidgets.QFrame()
    f.setFrameShape(QtWidgets.QFrame.HLine)
    f.setStyleSheet(f"color: {theme.BORDER}; background: {theme.BORDER}; max-height: 1px;")
    return f


from ..features import NAMES as FEATURE_NAMES  # noqa: E402
