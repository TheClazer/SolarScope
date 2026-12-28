"""The desktop window: shows web/dist, served by server.py from this same process."""
import os
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView

from .paths import BASE
from .server import WEB, start


class Page(QWebEnginePage):
    """Stays inside the app: any other address opens in the normal browser."""

    def __init__(self, profile, home, parent):
        super().__init__(profile, parent)
        self.home = QtCore.QUrl(home)

    def acceptNavigationRequest(self, url, kind, main_frame):
        if url.scheme() in ("blob", "data") or (url.host() == self.home.host() and url.port() == self.home.port()):
            return True
        if kind == QWebEnginePage.NavigationTypeLinkClicked and url.scheme() in ("http", "https"):
            QtGui.QDesktopServices.openUrl(url)
        return False

    def createWindow(self, kind):
        p = Page(self.profile(), self.home.toString(), self)     # target=_blank links end up in the browser
        p.urlChanged.connect(lambda u: (QtGui.QDesktopServices.openUrl(u), p.deleteLater()))
        return p

    def javaScriptConsoleMessage(self, level, text, line, source):
        if level == QWebEnginePage.ErrorMessageLevel:
            print("page:", text, f"({Path(source).name}:{line})", flush=True)


class Window(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        if not (WEB / "index.html").exists():
            raise FileNotFoundError(f"The interface is missing ({WEB}). Run: cd web, npm install, npm run build")
        self.server, url = start()
        self.setWindowTitle("SolarScope")
        icon = BASE / "assets" / "solarscope.ico"
        if icon.exists():
            self.setWindowIcon(QtGui.QIcon(str(icon)))
        self.setMinimumSize(1080, 660)
        self.resize(1480, 900)
        self.profile = QWebEngineProfile(self)                    # in memory only: nothing about the user is stored
        self.profile.downloadRequested.connect(self.save)
        self.view = QWebEngineView(self)
        self.page = Page(self.profile, url, self.view)
        self.page.setBackgroundColor(QtGui.QColor("#e8eef2"))
        self.view.setPage(self.page)
        self.view.setContextMenuPolicy(QtCore.Qt.NoContextMenu)
        self.setCentralWidget(self.view)
        self.view.load(QtCore.QUrl(url))
        QtGui.QShortcut(QtGui.QKeySequence("F11"), self, self.full)

    def full(self):
        self.showMaximized() if self.isFullScreen() else self.showFullScreen()

    def save(self, item):
        folder = QtCore.QStandardPaths.writableLocation(QtCore.QStandardPaths.DocumentsLocation)
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Save", os.path.join(folder, item.downloadFileName()))
        if path:
            item.setDownloadDirectory(os.path.dirname(path))
            item.setDownloadFileName(os.path.basename(path))
            item.accept()
        else:
            item.cancel()

    def closeEvent(self, e):
        self.page.deleteLater()                                  # the page must go before its profile
        self.server.shutdown()
        super().closeEvent(e)
