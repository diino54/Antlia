"""Small paint-only transitions that leave button geometry and input unchanged.

From diino54/Vela, MIT licensed. See assets/VELA-LICENSE.txt.
"""

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QAbstractSlider, QComboBox, QPushButton, QWidget

from .appearance import TOKENS
from .motion import Motion


# Corners that differ from the usual 9 px, as set in the stylesheet.
CORNERS = {"dockTool": 20, "dockStop": 20, "quiet": 8, "columnHead": 6,
           "tile": 10, "row": 10, "filter": 8}


def corner(control):
    """Radius for a shape drawn 1 px inside the control, so it follows its outline."""
    return CORNERS.get(control.objectName(), 9) - 1


class _Highlight(QWidget):
    def __init__(self, button):
        super().__init__(button)
        self.amount = 0.0
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.NoFocus)
        self.setGeometry(button.rect())
        self.show()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(255, 255, 255, round(self.amount)))
        radius = corner(self.parentWidget())
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), radius, radius)


class FocusRing(QWidget):
    """The one focus border of buttons, lists and sliders, for keyboard users only.

    Stylesheets cannot tell a click from Tab, so they draw no :focus border on
    these controls. A ring is created for a Tab step and removed by the next
    focus change or by a click. Number fields keep their own border.
    """

    def __init__(self, control):
        super().__init__(control)
        self.control = control
        self.active = True
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setGeometry(control.rect())
        control.installEventFilter(self)
        self.show()

    @classmethod
    def follow(cls, window, moved):
        """Mark where a Tab step ended; returns the step's own result."""
        control = window.focusWidget() if moved else None
        if isinstance(control, (QAbstractButton, QAbstractSlider, QComboBox)) or hasattr(
            control, "focus_ring"
        ):
            if not any(ring.active and ring.control is control for ring in window.findChildren(cls)):
                cls(control)
        return moved

    def eventFilter(self, watched, event):
        kind = event.type()
        if kind == QEvent.Resize:
            self.setGeometry(self.control.rect())
        elif kind == QEvent.MouseButtonPress or (
            kind == QEvent.FocusOut
            and event.reason() not in (Qt.ActiveWindowFocusReason, Qt.PopupFocusReason)
        ):
            self.active = False
            self.control.removeEventFilter(self)
            self.hide()
            self.deleteLater()
        return False

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor(TOKENS["FOCUS"]), 1.5))
        radius = corner(self.control)
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), radius, radius)


class ButtonMotion(QObject):
    def __init__(self, button):
        super().__init__(button)
        self.button = button
        self.overlay = _Highlight(button)
        self.animation = Motion(self)
        self.animation.setEasingCurve(QEasingCurve.OutCubic)
        self.animation.valueChanged.connect(self.update_amount)
        button.installEventFilter(self)
        button.toggled.connect(lambda _: self.pulse_toggle())

    def pulse_toggle(self):
        self.animation.stop()
        self.animation.setStartValue(32.)
        self.animation.setEndValue(20. if self.button.underMouse() else 0.)
        self.animation.setDuration(340)
        self.animation.start()

    def update_amount(self, amount):
        self.overlay.amount = float(amount)
        self.overlay.update()

    def transition(self, pressed=False):
        hovered = 20 if self.button.underMouse() else 0
        target = (0 if pressed else hovered) if self.button.isEnabled() else 0
        self.animation.stop()
        self.animation.setStartValue(self.overlay.amount)
        self.animation.setEndValue(float(target))
        self.animation.setDuration(110 if pressed else 200)
        self.animation.start()

    def eventFilter(self, watched, event):
        kind = event.type()
        if kind == QEvent.Resize:
            self.overlay.setGeometry(self.button.rect())
        elif kind in (
            QEvent.Enter, QEvent.Leave, QEvent.EnabledChange, QEvent.MouseButtonRelease,
            QEvent.KeyRelease,
        ):
            self.transition()
        elif kind in (QEvent.MouseButtonPress, QEvent.KeyPress):
            self.transition(pressed=True)
        return False


def animate_buttons(root):
    """Give every button below `root` its hover and press feedback, once."""
    for button in root.findChildren(QPushButton):
        if not button.findChildren(ButtonMotion, options=Qt.FindDirectChildrenOnly):
            ButtonMotion(button)
