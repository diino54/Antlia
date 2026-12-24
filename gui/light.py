"""The boiler is the only lamp in Antlia: a copper fire under the game list.

Adapted from diino54/Vela, MIT licensed. See assets/VELA-LICENSE.txt.

RoomLight paints one cached backdrop for the window, brightest under the list
and falling off toward the edges. Glass surfaces are translucent, so they take
that light without a blur of their own. The fire is banked while nothing runs
and stoked while a game is idled; it never flickers, so it costs nothing.
"""

import math
import random
from functools import lru_cache

from PySide6.QtCore import QEasingCurve, QObject, QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPixmap, QRadialGradient

from .motion import Motion

ROOM = QColor("#0a0807")  # the unlit window
FADE = 900
STEP = 8  # the light is computed at one eighth of the window and scaled up
LAMP = 0.96  # height of the lamp inside the center column: under the list, behind the dock
# Light over the center column, row by row: cool steam at the top, copper fire at the bottom.
COLORS = (
    "1f2c39 23313f 283846 2b3c4b 2a3b4a 26364a 212f42 1c2838",
    "2a2f35 34363a 403d3c 4a413b 473f3a 3d3a3a 323437 292d34",
    "6b3516 874418 a4531b b65c1c b2591b 994d1a 7a3f18 5c2f16",
    "b04c0b cb5a0d e2670f f07011 ec6d10 d8620f bb520d 9a440c",
    "d05a07 ea6a0a fc790e ff8412 ff7f10 f2700c d85f09 b85008",
)
BANKED = 0.62  # how much of the light is left while nothing runs
_grain = None


def color_field(lit):
    """The light as a tiny image; scaling it up smoothly blurs it."""
    rows = [row.split() for row in COLORS]
    image = QImage(len(rows[0]), len(rows), QImage.Format_RGB32)
    for y, row in enumerate(rows):
        for x, name in enumerate(row):
            color = QColor("#" + name)
            if not lit:
                hue, saturation, level, _ = color.getHslF()
                color = QColor.fromHslF(hue, saturation * 0.92, level)
            image.setPixelColor(x, y, color)
    return image


def diffuse(image, radius, passes=2):
    """A true blur for small opaque images: average shifted copies, then repeat.

    Scaling alone leaves visible cells; 64-bit color keeps dark ramps smooth.
    """
    image = image.convertToFormat(QImage.Format_RGBA64_Premultiplied)
    for _ in range(passes):
        for dx, dy in ((1, 0), (0, 1)):
            result = image.copy()
            painter = QPainter(result)
            for count in range(1, 2 * radius + 1):
                shift = (count + 1) // 2 * (1 if count % 2 else -1)
                painter.setOpacity(1 / (count + 1))
                painter.drawImage(shift * dx, shift * dy, image)
            painter.end()
            image = result
    return image


def grain():
    """Fixed fine noise: a matte texture that also hides gradient banding."""
    global _grain
    if _grain is None:
        source = random.Random(1)
        pixels = bytearray()
        for _ in range(160 * 160):
            level = 255 if source.random() < 0.5 else 0
            pixels.extend((level, level, level, source.randrange(0, 6)))
        _grain = QImage(bytes(pixels), 160, 160, 640, QImage.Format_RGBA8888).copy()
    return _grain


def render_light(lit, size, stage, lamp, scale):
    """Paint the window's backdrop around the center column's rectangle."""
    width, height = max(2, size.width() // STEP), max(2, size.height() // STEP)
    colors = color_field(lit).convertToFormat(QImage.Format_RGBA64_Premultiplied)
    small = QRectF(stage.x() / STEP, stage.y() / STEP, stage.width() / STEP, stage.height() / STEP)
    strength = 1.0 if lit else BANKED
    field = QImage(width, height, QImage.Format_RGBA64_Premultiplied)
    field.fill(Qt.black)
    painter = QPainter(field)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    grow = small.width() * 0.1
    # A wide wash over the whole room, then the halo right behind the column.
    painter.setOpacity(0.5 * strength)
    painter.drawImage(QRectF(0, 0, width, height), colors)
    painter.setOpacity(strength)
    painter.drawImage(small.adjusted(-grow, -grow, grow, grow), colors)
    painter.end()
    field = diffuse(field, max(3, width // 26))
    painter = QPainter(field)
    painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    center = lamp / STEP
    reach = math.hypot(max(center.x(), width - center.x()), max(center.y(), height - center.y()))
    fall = QRadialGradient(QPointF(0, 0), 1.0)
    for stop, alpha in ((0, 200), (0.3, 172), (0.55, 124), (0.8, 82), (1, 50)):
        fall.setColorAt(stop, QColor(0, 0, 0, alpha))
    painter.translate(center)
    painter.scale(reach, reach * 0.86)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(fall))
    painter.drawRect(QRectF(-4, -4, 8, 8))
    painter.end()
    canvas = QImage(round(size.width() * scale), round(size.height() * scale), QImage.Format_RGBX64)
    canvas.fill(ROOM)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    painter.drawImage(QRectF(canvas.rect()), field)
    painter.fillRect(canvas.rect(), QBrush(grain()))
    painter.end()
    result = QPixmap.fromImage(canvas.convertToFormat(QImage.Format_RGB32))
    result.setDevicePixelRatio(scale)
    return result


@lru_cache(maxsize=2)
def pale(lit):
    """The light as one pale color, for the edges of glass."""
    image = color_field(lit).scaled(1, 1, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    color = image.pixelColor(0, 0)
    return QColor.fromHslF(color.hslHueF(), min(0.9, color.hslSaturationF() + 0.2), 0.82)


class RoomLight(QObject):
    """Own the light, its dimming and the cached backdrops."""

    changed = Signal()

    def __init__(self, window, stage):
        super().__init__(window)
        self.window = window
        self.stage = stage  # function returning the center column's rectangle in the window
        self.lit = False
        self.amount = 0.0  # 1 is fully stoked
        self.cache = {}
        self.motion = Motion(self)
        self.motion.setDuration(FADE)
        self.motion.setEasingCurve(QEasingCurve.OutCubic)
        self.motion.valueChanged.connect(self._advance)

    def set_lit(self, lit, animate=True):
        if lit == self.lit:
            return
        self.lit = lit
        self.motion.stop()
        if animate and self.window.isVisible():
            self.motion.setStartValue(self.amount)
            self.motion.setEndValue(float(lit))
            self.motion.start()
        else:
            self._advance(lit)

    def _advance(self, value):
        self.amount = float(value)
        self.changed.emit()

    def lamp(self):
        """The brightest point, in window coordinates."""
        stage = QRectF(self.stage())
        return QPointF(stage.center().x(), stage.top() + stage.height() * LAMP)

    def rim(self):
        return QColor(*(
            round(low + (high - low) * self.amount)
            for low, high in zip(pale(False).getRgb()[:3], pale(True).getRgb()[:3], strict=True)
        ))

    def key(self):
        """Changes whenever the painted light does."""
        return self.amount, self.window.size(), QRectF(self.stage())

    def _pixmap(self, lit):
        """One backdrop, rendered again only when the room changes."""
        stage, scale = QRectF(self.stage()), self.window.devicePixelRatioF()
        key = (self.window.size(), stage, scale)
        if self.cache.get(lit, (None,))[0] != key:
            picture = render_light(lit, self.window.size(), stage, self.lamp(), scale)
            self.cache[lit] = (key, picture)
        return self.cache[lit][1]

    def paint_beneath(self, painter, child):
        """The bare light behind a child, for fades outside the panels."""
        painter.save()
        painter.translate(-child.mapTo(self.window, QPoint()))
        self.paint(painter)
        painter.restore()

    def paint(self, painter, strength=1.0):
        """Light the window from (0, 0); strength 0 is the dark room."""
        opacity = painter.opacity()
        if strength < 1:
            painter.fillRect(self.window.rect(), ROOM)
        if self.amount < 1:
            painter.setOpacity(opacity * strength)
            painter.drawPixmap(0, 0, self._pixmap(False))
        if self.amount > 0:
            painter.setOpacity(opacity * strength * self.amount)
            painter.drawPixmap(0, 0, self._pixmap(True))
        painter.setOpacity(opacity)


def soften(image, radius):
    """A wide blur of a whole window image, for the room behind a dialog."""
    size = image.size()
    small = image.scaled(size / STEP, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    small = diffuse(small, max(2, radius // STEP))
    return small.scaled(size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).convertToFormat(
        QImage.Format_RGB32
    )
