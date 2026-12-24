"""Antlia's shared desktop controls and surfaces, the same as in Vela and Lyra.

Derived from diino54/Vela, Copyright (c) 2026 Szymon Łaszcz, MIT licensed.
See assets/VELA-LICENSE.txt.
"""

import math

from PySide6.QtCore import (
    QEasingCurve, QPoint, QPointF, QRectF, Qt,
)
from PySide6.QtGui import (
    QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient,
)
from PySide6.QtWidgets import (
    QFrame, QScrollArea,
)

from .appearance import TOKENS
from .icons import line_pixmap
from .motion import Motion

GLASS = QColor(17, 12, 9, 124)  # over the lit room
PLOT = QColor(12, 9, 7, 172)  # darker, so covers stay the brightest things
SHEET = QColor(17, 12, 9, 168)  # a dialog over the softened window
WELL = QColor(8, 5, 3, 118)


def with_alpha(color, alpha):
    color = QColor(color)
    color.setAlpha(round(alpha))
    return color


class FrostedPanel(QFrame):
    """A glass pane that takes its color from the window's light behind it."""

    def __init__(self, light, glass=GLASS, radius=16, floating=False):
        super().__init__()
        self.light = light
        self.glass = glass
        self.radius = radius
        self.floating = floating  # a dialog: lit from above instead of by the lamp

    def fill(self, painter):
        """The glass itself, without its edge."""
        painter.fillRect(self.rect(), self.glass)
        sheen = QLinearGradient(0, 0, 0, 120)
        sheen.setColorAt(0, QColor(255, 255, 255, 13))
        sheen.setColorAt(1, QColor(255, 255, 255, 0))
        painter.fillRect(QRectF(0, 0, self.width(), 120), sheen)

    def paint_beneath(self, painter, child):
        """Paint what lies under a child, so it can be opaque or hide content."""
        painter.save()
        painter.translate(-child.mapTo(self.window(), QPoint()))
        self.light.paint(painter)
        painter.translate(self.mapTo(self.window(), QPoint()))
        self.fill(painter)
        painter.restore()

    def edge(self):
        """A pen that is brighter where the pane faces the lamp."""
        rim, rect = self.light.rim(), QRectF(self.rect())
        if self.floating:
            fall = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            fall.setColorAt(0, with_alpha(rim, 118))
            fall.setColorAt(min(1.0, 90 / max(1.0, rect.height())), with_alpha(rim, 52))
            fall.setColorAt(1, with_alpha(rim, 34))
            return QPen(fall, 1)
        lamp = QPointF(self.mapFrom(self.window(), self.light.lamp()))
        near = math.hypot(
            max(rect.left() - lamp.x(), 0, lamp.x() - rect.right()),
            max(rect.top() - lamp.y(), 0, lamp.y() - rect.bottom()),
        )
        far = max(1.0, *(
            math.hypot(lamp.x() - x, lamp.y() - y)
            for x in (rect.left(), rect.right()) for y in (rect.top(), rect.bottom())
        ))
        glow = QRadialGradient(lamp, far)
        start = near / far
        for step, alpha in ((0.0, 140), (0.22, 92), (0.55, 48), (1.0, 26)):
            glow.setColorAt(start + (1 - start) * step, with_alpha(rim, alpha))
        return QPen(glow, 1)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), self.radius, self.radius)
        painter.setClipPath(shape)
        self.fill(painter)
        painter.setClipping(False)
        painter.setPen(self.edge())
        painter.drawPath(shape)


class ScrollFade(QFrame):
    """Dissolve scrolled content into the glass at an edge that hides more."""

    def __init__(self, parent, pane, top=False, arrow=True):
        super().__init__(parent)
        self.pane = pane
        self.top = top
        self.arrow = arrow  # not needed next to a visible scroll bar
        self.amount = 0.0
        self.present = False
        self.motion = Motion(self)
        self.motion.setDuration(220)
        self.motion.setEasingCurve(QEasingCurve.OutCubic)
        self.motion.valueChanged.connect(self.set_amount)
        self.motion.finished.connect(self.finish_transition)
        self.hide()
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)

    def set_amount(self, amount):
        self.amount = float(amount)
        self.update()

    def finish_transition(self):
        if not self.present:
            self.hide()

    def settle(self):
        """Jump to the end of a running transition."""
        self.motion.stop()
        self.set_amount(1.0 if self.present else 0.0)
        self.finish_transition()

    def set_present(self, present):
        if self.present == present:
            return
        self.present = present
        self.motion.stop()
        self.show()
        self.motion.setStartValue(self.amount)
        self.motion.setEndValue(1.0 if present else 0.0)
        self.motion.start()

    def paintEvent(self, event):
        scale = self.devicePixelRatioF()
        layer = QPixmap(round(self.width() * scale), round(self.height() * scale))
        layer.setDevicePixelRatio(scale)
        layer.fill(Qt.transparent)
        painter = QPainter(layer)
        self.pane.paint_beneath(painter, self)
        near, far = (0, self.height()) if self.top else (self.height(), 0)
        gradient = QLinearGradient(0, near, 0, far)
        for stop, alpha in ((0, 255), (0.25, 225), (0.6, 90), (1, 0)):
            gradient.setColorAt(stop, QColor(0, 0, 0, alpha))
        painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        painter.fillRect(self.rect(), gradient)
        painter.end()
        painter = QPainter(self)
        painter.setOpacity(self.amount)
        painter.drawPixmap(0, 0, layer)
        if not self.arrow:
            return
        side = 14
        icon = line_pixmap("up" if self.top else "down", side, TOKENS["QUIET"])
        painter.drawPixmap((self.width() - side) // 2, 1 if self.top else self.height() - side - 1, icon)


class SettingsScroll(QScrollArea):
    def __init__(self, pane):
        super().__init__()
        self.viewport().setAutoFillBackground(False)
        self.fade = ScrollFade(self.viewport(), pane)
        self.top_fade = ScrollFade(self.viewport(), pane, top=True)
        self.verticalScrollBar().rangeChanged.connect(self.update_fade)
        self.verticalScrollBar().valueChanged.connect(self.update_fade)

    def update_fade(self, *_):
        viewport = self.viewport()
        self.fade.setGeometry(0, max(0, viewport.height() - 48), viewport.width(), 48)
        self.fade.set_present(self.verticalScrollBar().value() < self.verticalScrollBar().maximum())
        self.fade.raise_()
        self.top_fade.setGeometry(0, 0, viewport.width(), 48)
        self.top_fade.set_present(self.verticalScrollBar().value() > self.verticalScrollBar().minimum())
        self.top_fade.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_fade()
