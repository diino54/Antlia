"""Cover art that the Steam client already keeps on disk. Nothing is downloaded."""

import os
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, Signal
from PySide6.QtGui import QImage, QImageReader, QPixmap

from steam_client import steam_roots

NAMES = ("header.jpg", "library_header.jpg")


def find_art(appid):
    """The wide header picture of a game, or None."""
    for root in steam_roots():
        cache = Path(root) / "appcache" / "librarycache"
        folder = cache / str(appid)
        for name in NAMES:
            if (folder / name).is_file():
                return folder / name
        # Newer pictures sit one level down, in a folder named after their hash.
        for name in NAMES:
            found = next(iter(sorted(folder.glob(f"*/{name}"))), None)
            if found:
                return found
        if (cache / f"{appid}_header.jpg").is_file():
            return cache / f"{appid}_header.jpg"
    return None


class _Signals(QObject):
    loaded = Signal(int, QImage)


class _Load(QRunnable):
    def __init__(self, appid, size, signals):
        super().__init__()
        self.appid, self.size, self.signals = appid, size, signals

    def run(self):
        image = QImage()
        try:
            path = find_art(self.appid)
            if path is not None:
                reader = QImageReader(os.fspath(path))
                have = reader.size()
                if have.isValid():
                    reader.setScaledSize(have.scaled(self.size, Qt.KeepAspectRatioByExpanding))
                image = reader.read()
        except OSError:
            pass
        try:
            self.signals.loaded.emit(self.appid, image)
        except RuntimeError:
            pass  # the window closed while this was loading


class Covers(QObject):
    """Loads covers in the background, each once; `ready` names the game to repaint."""

    ready = Signal(int)

    def __init__(self, parent, size, ratio):
        super().__init__(parent)
        self.size = QSize(round(size.width() * ratio), round(size.height() * ratio))
        self.ratio = ratio
        self.pictures = {}  # None while loading, a null pixmap when there is no art
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(2)
        self.signals = _Signals()
        self.signals.loaded.connect(self._keep, Qt.QueuedConnection)

    def get(self, appid):
        """The picture, a null pixmap for a game without art, or None while loading."""
        if appid not in self.pictures:
            self.pictures[appid] = None
            self.pool.start(_Load(appid, self.size, self.signals))
        return self.pictures[appid]

    def _keep(self, appid, image):
        picture = QPixmap.fromImage(image)
        if not picture.isNull():
            picture.setDevicePixelRatio(self.ratio)
        self.pictures[appid] = picture
        self.ready.emit(appid)

    def stop(self):
        self.pool.clear()
        self.pool.waitForDone(1000)
