"""Zoomable, pannable satellite image with overlays (detections, heatmap, K-means segments, ground truth)."""
import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt
from scipy import ndimage as ndi

from . import theme

SEG_COLORS = np.array([[37, 99, 235], [249, 115, 22], [16, 185, 129], [168, 85, 247], [239, 68, 68],
                       [20, 184, 166], [234, 179, 8], [236, 72, 153], [100, 116, 139], [132, 204, 22]], np.uint8)


def to_qimage(arr):
    arr = np.ascontiguousarray(arr)
    h, w = arr.shape[:2]
    if arr.ndim == 2:
        q = QtGui.QImage(arr.data, w, h, w, QtGui.QImage.Format_Grayscale8)
    elif arr.shape[2] == 3:
        q = QtGui.QImage(arr.data, w, h, 3 * w, QtGui.QImage.Format_RGB888)
    else:
        q = QtGui.QImage(arr.data, w, h, 4 * w, QtGui.QImage.Format_RGBA8888)
    return q.copy()


def heat_rgba(p, alpha=0.65):
    """Probability -> transparent-to-orange-to-red overlay."""
    p = np.clip(p, 0, 1)
    rgba = np.zeros(p.shape + (4,), np.uint8)
    rgba[..., 0] = 255
    rgba[..., 1] = (200 * (1 - p)).astype(np.uint8)
    rgba[..., 2] = 30
    rgba[..., 3] = (255 * alpha * np.clip((p - 0.15) / 0.85, 0, 1)).astype(np.uint8)
    return rgba


def outline(mask, width=1):
    if not mask.any():
        return mask
    return mask & ~ndi.binary_erosion(mask, iterations=width)


class ImageView(QtWidgets.QGraphicsView):
    clicked = QtCore.Signal(int, int, int)       # x, y (image pixels), mouse button

    def __init__(self):
        super().__init__()
        self.setScene(QtWidgets.QGraphicsScene(self))
        self.setRenderHints(QtGui.QPainter.SmoothPixmapTransform | QtGui.QPainter.Antialiasing)
        self.setDragMode(QtWidgets.QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QtWidgets.QGraphicsView.AnchorUnderMouse)
        self.setBackgroundBrush(QtGui.QColor(theme.SUNKEN))
        self.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.img_item = self.scene().addPixmap(QtGui.QPixmap())
        self.ov_item = self.scene().addPixmap(QtGui.QPixmap())
        self.marks = []
        self.shape = None
        self.scale_f = 1.0
        self.user_zoomed = False
        self._press = None
        self.placeholder = self.scene().addText("")
        f = QtGui.QFont(theme.FONT, 13)
        self.placeholder.setFont(f)
        self.placeholder.setDefaultTextColor(QtGui.QColor(theme.MUTED))

    def set_message(self, text):
        self.placeholder.setPlainText(text)
        self.placeholder.setVisible(bool(text))
        if text:
            r = self.placeholder.boundingRect()
            c = self.mapToScene(self.viewport().rect().center())
            self.placeholder.setPos(c.x() - r.width() / 2, c.y() - r.height() / 2)

    def set_image(self, img, fit=True, scale=1.0):
        """`scale` keeps a coarser (resampled) image at the same size on screen as the sharp one."""
        self.shape = img.shape[:2]
        self.scale_f = scale
        self.img_item.setPixmap(QtGui.QPixmap.fromImage(to_qimage(img)))
        for it in (self.img_item, self.ov_item):
            it.setScale(scale)
        self.scene().setSceneRect(0, 0, img.shape[1] * scale, img.shape[0] * scale)
        self.ov_item.setPixmap(QtGui.QPixmap())
        self.set_message("")
        if fit:
            self.user_zoomed = False
            self.fit()

    def set_overlay(self, rgba, fade=False):
        self.ov_item.setPixmap(QtGui.QPixmap.fromImage(to_qimage(rgba)) if rgba is not None else QtGui.QPixmap())
        if fade:                                   # detections appear softly instead of popping in
            from . import anim
            self.ov_item.setOpacity(0.0)
            anim.tween(0, 1, 380, lambda v: self.ov_item.setOpacity(v))
        else:
            self.ov_item.setOpacity(1.0)

    def fit(self):
        if self.shape:
            self.fitInView(self.scene().sceneRect(), Qt.KeepAspectRatio)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if not self.user_zoomed:
            self.fit()

    def showEvent(self, e):
        super().showEvent(e)
        if not self.user_zoomed:
            self.fit()

    def focus_on(self, x, y, size):
        s = self.scale_f
        self.user_zoomed = True
        self.fitInView(QtCore.QRectF((x - size) * s, (y - size) * s, 2 * size * s, 2 * size * s), Qt.KeepAspectRatio)

    def add_mark(self, x, y, positive):
        x, y = x * self.scale_f, y * self.scale_f
        col = QtGui.QColor(theme.SUCCESS if positive else theme.DANGER)
        r = max(4.0, 7 / max(self.transform().m11(), 1e-3))
        it = self.scene().addEllipse(x - r, y - r, 2 * r, 2 * r, QtGui.QPen(QtGui.QColor("white"), r * 0.25), QtGui.QBrush(col))
        self.marks.append(it)

    def clear_marks(self):
        for m in self.marks:
            self.scene().removeItem(m)
        self.marks = []

    def wheelEvent(self, e):
        f = 1.2 if e.angleDelta().y() > 0 else 1 / 1.2
        self.user_zoomed = True
        self.scale(f, f)

    def mousePressEvent(self, e):
        self._press = e.position()
        if e.button() == Qt.LeftButton:
            self.user_zoomed = True
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        if self._press is not None and (e.position() - self._press).manhattanLength() < 5 and self.shape:
            p = self.mapToScene(e.position().toPoint())
            x, y = int(p.x() / self.scale_f), int(p.y() / self.scale_f)
            if 0 <= x < self.shape[1] and 0 <= y < self.shape[0]:
                self.clicked.emit(x, y, 1 if e.button() == Qt.LeftButton else 2)
        self._press = None
