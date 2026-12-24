"""Work that waits for the network, away from the window and from the engine's one task."""

import queue
import threading
import urllib.request

from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtGui import QImage, QPixmap

LARGEST = 2_000_000  # bytes; no achievement picture comes near


class Background(QObject):
    """Runs work in a few threads, the newest request first, and reports in the window's thread."""

    done = Signal(object, object)  # key, and the result or the exception
    _arrived = Signal(object, object)

    def __init__(self, parent, threads=1):
        super().__init__(parent)
        self.waiting = set()
        self.queue = queue.LifoQueue()
        self.threads = threads
        self._arrived.connect(self._report, Qt.QueuedConnection)

    def ask(self, key, work):
        if key in self.waiting:
            return
        self.waiting.add(key)
        self.queue.put((key, work))
        if self.threads:  # started with the first request; daemons never keep Antlia open
            self.threads -= 1
            threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while True:
            key, work = self.queue.get()
            try:
                result = work()
            except Exception as error:
                result = error
            try:
                self._arrived.emit(key, result)
            except RuntimeError:
                return  # the window closed meanwhile

    def _report(self, key, result):
        self.waiting.discard(key)
        self.done.emit(key, result)


class Pictures(QObject):
    """Achievement pictures from Steam's servers, each fetched once and kept while Antlia runs."""

    ready = Signal(str)

    def __init__(self, parent, side, ratio):
        super().__init__(parent)
        self.side, self.ratio = round(side * ratio), ratio
        self.pictures = {}  # None while loading, a null pixmap when there is none
        self.background = Background(self, 4)
        self.background.done.connect(self._keep)

    def get(self, address):
        if not address:
            return QPixmap()
        if address not in self.pictures:
            self.pictures[address] = None
            self.background.ask(address, lambda: self._load(address))
        return self.pictures[address]

    def _load(self, address):
        with urllib.request.urlopen(address, timeout=15) as answer:
            image = QImage.fromData(answer.read(LARGEST))
        if image.width() <= self.side:
            return image
        return image.scaled(QSize(self.side, self.side), Qt.KeepAspectRatioByExpanding,
                            Qt.SmoothTransformation)

    def _keep(self, address, image):
        picture = QPixmap() if isinstance(image, Exception) else QPixmap.fromImage(image)
        if not picture.isNull():
            picture.setDevicePixelRatio(self.ratio)
        self.pictures[address] = picture
        self.ready.emit(address)
