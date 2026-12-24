"""Small pieces the panels share."""

from PySide6.QtCore import QSize
from PySide6.QtWidgets import QLabel, QPushButton, QSizePolicy

from .icons import line_icon


def label(text="", role="meta", wrap=False):
    widget = QLabel(text)
    widget.setObjectName(role)
    widget.setWordWrap(wrap)
    if wrap:
        widget.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
    return widget


def button(text, role=None, tip="", action=None):
    widget = QPushButton(text)
    if role:
        widget.setObjectName(role)
    widget.setToolTip(tip)
    widget.setAutoDefault(False)
    if action:
        widget.clicked.connect(lambda: action())
    return widget


class SquareButton(QPushButton):
    """Keeps its size in tight layouts, where the stylesheet would let it shrink."""

    def __init__(self, side):
        super().__init__()
        self.side = QSize(side, side)

    def sizeHint(self):
        return self.side

    minimumSizeHint = sizeHint


def icon_button(icon, name, action=None, role="iconButton", side=36, size=18):
    """An icon always comes with a tooltip and an accessible name."""
    widget = SquareButton(side)
    widget.setObjectName(role)
    widget.setToolTip(name)
    widget.setAutoDefault(False)
    if action:
        widget.clicked.connect(lambda: action())
    widget.setIcon(line_icon(icon, size))
    widget.setIconSize(QSize(size, size))
    widget.setFixedSize(side, side)
    widget.setAccessibleName(name)
    return widget


def count(number, one, many=None):
    return f"{number} {one if number == 1 else many or one + 's'}"
