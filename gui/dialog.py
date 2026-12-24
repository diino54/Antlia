"""Dialogs: a pane of glass over the window, which softens into light behind it.

Adapted from diino54/Vela, MIT licensed. See assets/VELA-LICENSE.txt.

Only a cached picture of the pane moves; the live controls appear once it is still.
"""

from PySide6.QtCore import QEasingCurve, QEvent, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget,
)
from shiboken6 import isValid

from .animation import FocusRing
from .design import SHEET, FrostedPanel
from .entrance import snapshot
from .light import soften
from .motion import Motion
from .parts import button, label


def softened(window, pane):
    """The window as it is now: sharp, and blurred with a shadow under the pane."""
    sharp = window.grab()
    image = sharp.toImage().convertToFormat(QImage.Format_RGB32)
    image.setDevicePixelRatio(1)
    soft = soften(image, 48)
    painter = QPainter(soft)
    painter.scale(sharp.devicePixelRatio(), sharp.devicePixelRatio())
    painter.fillRect(window.rect(), QColor(8, 6, 5, 96))
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(0, 0, 0, 7))
    for spread in range(2, 46, 3):
        shadow = QRectF(pane).adjusted(-spread, -spread + 16, spread, spread + 16)
        painter.drawRoundedRect(shadow, 16 + spread, 16 + spread)
    painter.end()
    return sharp, QPixmap.fromImage(soft)


class Dialog(QWidget):
    """Fill `self.body`, then open(). Escape, Cancel or a click outside dismiss it."""

    closed = Signal()
    width_limit = 460

    def __init__(self, window, title):
        super().__init__(window)
        self.progress, self.closing, self.room = 0.0, False, None
        self.pane = FrostedPanel(window.light, SHEET, radius=18, floating=True)
        self.pane.setParent(self)
        self.pane.setAccessibleName(title)
        self.body = QVBoxLayout(self.pane)
        self.body.setContentsMargins(24, 22, 24, 24)
        self.body.setSpacing(0)
        self.body.addWidget(label(title, "dialogTitle"))
        self.body.addSpacing(12)
        self.proxy = QLabel(self)
        self.proxy.setScaledContents(True)
        self.proxy.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.opacity = QGraphicsOpacityEffect(self.proxy)
        self.proxy.setGraphicsEffect(self.opacity)
        self.motion = Motion(self)
        self.motion.setEasingCurve(QEasingCurve.OutCubic)
        self.motion.valueChanged.connect(self._animate)
        self.motion.finished.connect(self._settled)
        escape = QShortcut(QKeySequence("Escape"), self, self.dismiss)
        escape.setContext(Qt.WidgetWithChildrenShortcut)
        self.first = None  # the control that receives the keyboard
        self.before = None
        self.asleep = []
        window.installEventFilter(self)
        self.hide()

    def _fit(self):
        self.setGeometry(self.parentWidget().rect())
        width = min(self.width_limit, self.width() - 48)
        if self.body.hasHeightForWidth():
            height = self.body.totalHeightForWidth(width)
        else:
            height = self.body.totalMinimumSize().height()
        size = QSize(width, min(height, self.height() - 48))
        self.target = QRect(
            (self.width() - size.width()) // 2, (self.height() - size.height()) // 2,
            size.width(), size.height(),
        )
        self.pane.setGeometry(self.target)

    def open(self):
        window = self.parentWidget()
        self.before = window.focusWidget()
        self.pane.show()
        self.pane.ensurePolished()
        self._fit()
        self.room = softened(window, self.target)
        self.asleep = [
            child for child in window.findChildren(QWidget, options=Qt.FindDirectChildrenOnly)
            if child is not self and child.isEnabled() and not child.isWindow()
        ]
        for child in self.asleep:
            child.setEnabled(False)
        self.show()
        self.raise_()
        self._cover()
        self.setFocus()
        self._run(1.0)

    def _cover(self):
        self.body.activate()
        self.proxy.setPixmap(snapshot(self.pane))
        self.pane.hide()
        self.proxy.show()
        self.proxy.raise_()

    def _run(self, target):
        self.motion.stop()
        self.motion.setDuration(400 if target else 260)
        self.motion.setStartValue(self.progress)
        self.motion.setEndValue(target)
        self.motion.start()

    def _animate(self, value):
        self.progress = float(value)
        inset, drop = round(12 * (1 - value)), round(16 * (1 - value))
        self.proxy.setGeometry(self.target.adjusted(inset, inset + drop, -inset, -inset + drop))
        self.opacity.setOpacity(value)
        self.update()

    def _settled(self):
        if self.closing:
            self._leave()
            return
        self.pane.show()
        self.proxy.hide()
        (self.first or self.pane).setFocus()

    def dismiss(self):
        if self.closing:
            return
        self.closing = True
        if self.pane.isVisible():
            self._cover()
        self._run(0.0)

    def _leave(self):
        self.parentWidget().removeEventFilter(self)
        for child in self.asleep:
            if isValid(child):
                child.setEnabled(True)
        self.hide()
        if self.before is not None and isValid(self.before) and self.before.isEnabled():
            self.before.setFocus(Qt.OtherFocusReason)
        self.closed.emit()
        self.deleteLater()

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Resize and self.isVisible():
            self._fit()
            if self.motion.state() == Motion.Running:
                self._animate(self.progress)
        return False

    def mousePressEvent(self, event):
        if not self.target.contains(event.position().toPoint()):
            self.dismiss()

    def focusNextPrevChild(self, forward):
        return FocusRing.follow(self.window(), super().focusNextPrevChild(forward))

    def paintEvent(self, event):
        if self.room is None:
            return
        painter = QPainter(self)
        sharp, soft = self.room
        if self.progress < 1:
            painter.drawPixmap(self.rect(), sharp)
        painter.setOpacity(self.progress)
        painter.drawPixmap(self.rect(), soft)


class Question(Dialog):
    """Asks before something that cannot be taken back. `word` has to be typed first."""

    def __init__(self, window, title, text, accept, action, danger=False, word=None):
        super().__init__(window, title)
        self.action, self.word = action, word
        self.body.addWidget(label(text, "plain", wrap=True))
        self.answer = None
        if word:
            self.body.addSpacing(18)
            self.body.addWidget(label(f"Type {word} to continue", "sectionTitle"))
            self.body.addSpacing(8)
            self.answer = QLineEdit()
            self.answer.setAccessibleName(f"Type {word} to continue")
            self.answer.textChanged.connect(self._check)
            self.answer.returnPressed.connect(self._accept)
            self.body.addWidget(self.answer)
        self.body.addSpacing(22)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch()
        self.cancel = button("Cancel", action=self.dismiss)
        self.confirm = button(accept, "danger" if danger else "primary", action=self._accept)
        row.addWidget(self.cancel)
        row.addWidget(self.confirm)
        self.body.addLayout(row)
        self.first = self.answer or (self.cancel if danger else self.confirm)
        self._check()

    def ready(self):
        return self.word is None or self.answer.text().strip().upper() == self.word

    def _check(self, *_):
        self.confirm.setEnabled(self.ready())

    def _accept(self):
        if self.ready() and not self.closing:
            self.closed.connect(self.action)
            self.dismiss()
