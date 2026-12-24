"""Starts the Qt application."""

import signal
import sys

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from constants import APP_TITLE
from .appearance import ASSETS
from .window import AntliaWindow


def run():
    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_TITLE)
    app.setApplicationDisplayName(APP_TITLE)
    app.setDesktopFileName("antlia")
    app.setStyle("Fusion")  # the same controls on every desktop
    app.setWindowIcon(QIcon(str(ASSETS / "antlia.svg")))
    window = AntliaWindow()
    window.show()
    # Let Python see Ctrl+C in the terminal.
    signal.signal(signal.SIGINT, lambda *_: window.close())
    alive = QTimer()
    alive.timeout.connect(lambda: None)
    alive.start(400)
    return app.exec()
