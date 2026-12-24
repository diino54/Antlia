"""Line icons drawn at one stroke weight, in the colors a state needs.

Adapted from diino54/Vela, MIT licensed. See assets/VELA-LICENSE.txt.
"""

from functools import lru_cache

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .appearance import TOKENS

STROKE = 1.5  # logical px at every size
SHAPES = {
    "blank": "",
    "refresh": '<path d="M20 8a8 8 0 1 0 0 8M20 3v5h-5"/>',
    "up": '<path d="m6 14.5 6-6 6 6"/>',
    "down": '<path d="m6 9.5 6 6 6-6"/>',
    "search": '<circle cx="10.5" cy="10.5" r="6"/><path d="m15 15 5 5"/>',
    "stop": '<rect x="6.5" y="6.5" width="11" height="11" rx="2"/>',
    "activity": '<path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01"/>',
    "copy": '<rect x="8.5" y="8.5" width="11" height="11" rx="2"/>'
            '<path d="M15.5 8.5v-2a2 2 0 0 0-2-2h-7a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h2"/>',
    "eye": '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z"/>'
           '<circle cx="12" cy="12" r="2.8"/>',
    "game": '<path d="M8 7h8c3 0 5 3 5 9 0 3-3 3-5 0H8c-2 3-5 3-5 0 0-6 2-9 5-9Z"/>'
            '<path d="M7 10v5m-2.5-2.5h5M16 11h.01M18 14h.01"/>',
    "check": '<path d="m5.5 12.5 4.2 4.2 8.8-9.4"/>',
    "dash": '<path d="M7 12h10"/>',
    "close": '<path d="m7 7 10 10M17 7 7 17"/>',
    "lock": '<rect x="5.5" y="10.5" width="13" height="9" rx="2.2"/><path d="M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5"/>',
    "trophy": '<path d="M7.5 4.5h9v5.2a4.5 4.5 0 0 1-9 0ZM12 14.2v3.3M8.5 19.5h7"/>'
              '<path d="M7.5 6H4.2c0 3 1.1 4.8 3.6 5.2M16.5 6h3.3c0 3-1.1 4.8-3.6 5.2"/>',
    "family": '<circle cx="9" cy="8.5" r="3.2"/><path d="M3 19c0-3.6 2.4-5.8 6-5.8s6 2.2 6 5.8"/>'
              '<path d="M15.6 5.6a3 3 0 0 1 0 5.8M17.6 13.8c2.1.7 3.4 2.6 3.4 5.2"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M9.5 1.9h5l.6 2.3 2.1 1.1 2.4-.6 2.5 '
                '4.1-1.8 1.7v2.3l1.8 1.6-2.5 4.1-2.4-.6-2.1 1.1-.6 2.3h-5l-.6-2.3-2.1-1.1-2.4.6'
                'L1.9 14.4l1.8-1.6v-2.3L1.9 8.8l2.5-4.1 2.4.6 2.1-1.1Z" transform="translate(0 .4)"/>',
}


@lru_cache(maxsize=128)
def line_pixmap(name, side, color, ratio=2):
    """One icon in one color; side is in logical pixels."""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="{STROKE * 24 / side:.3f}" '
        f'stroke-linecap="round" stroke-linejoin="round">{SHAPES[name]}</svg>'
    )
    pixmap = QPixmap(QSize(side, side) * ratio)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(QByteArray(svg.encode())).render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def line_icon(name, side, color=TOKENS["BODY"]):
    icon = QIcon()
    for ratio in (1, 2, 3):
        icon.addPixmap(line_pixmap(name, side, color, ratio), QIcon.Normal)
        icon.addPixmap(line_pixmap(name, side, TOKENS["OFF"], ratio), QIcon.Disabled)
    return icon
