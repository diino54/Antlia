"""The pill under the list: what is happening, how far it is, and Stop."""

from PySide6.QtCore import QEasingCurve, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QHBoxLayout, QWidget

from .appearance import TOKENS
from .design import FrostedPanel
from .icons import line_icon
from .motion import Motion
from .parts import button, icon_button


class RunStatus(QWidget):
    """One line of text, a quieter detail at its right, and a thin progress bar."""

    def __init__(self):
        super().__init__()
        self.text, self.detail, self.state = "Ready", "", ""
        self.amount, self.active = 0.0, False
        self.motion = Motion(self)
        self.motion.setDuration(600)
        self.motion.setEasingCurve(QEasingCurve.OutCubic)
        self.motion.valueChanged.connect(self._move)

    def _move(self, value):
        self.amount = float(value)
        self.update()

    def say(self, text, detail="", state=""):
        self.text, self.detail, self.state = text, detail, state
        self.setToolTip(text if state == "error" else "")
        self.setAccessibleName(f"{text}. {detail}" if detail else text)
        self.update()

    def set_progress(self, percent):
        """None hides the bar."""
        self.motion.stop()
        if percent is None:
            self.active, self.amount = False, 0.0
            self.update()
            return
        start = self.amount if self.active and percent / 100 >= self.amount else 0.0
        self.active = True
        self.motion.setStartValue(start)
        self.motion.setEndValue(percent / 100)
        self.motion.start()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        middle = self.height() / 2 - (5 if self.active else 0)
        line = QRectF(0, middle - 11, self.width(), 22)
        small = QFont(self.font())
        small.setPixelSize(12)
        painter.setFont(small)
        room = painter.fontMetrics().horizontalAdvance(self.detail) if self.detail else 0
        painter.setPen(QColor(TOKENS["QUIET"]))
        painter.drawText(line, Qt.AlignRight | Qt.AlignVCenter, self.detail)
        painter.setFont(self.font())
        painter.setPen(QColor(TOKENS["ERROR" if self.state == "error" else "TEXT"]))
        width = self.width() - (room + 14 if room else 0)
        painter.drawText(
            QRectF(0, line.y(), width, line.height()), Qt.AlignLeft | Qt.AlignVCenter,
            painter.fontMetrics().elidedText(self.text, Qt.ElideRight, int(width)),
        )
        if self.active:
            track = QRectF(0, self.height() / 2 + 10, self.width(), 3)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(255, 255, 255, 34))
            painter.drawRoundedRect(track, 1.5, 1.5)
            track.setWidth(max(3.0, track.width() * self.amount))
            painter.setBrush(QColor(TOKENS["ACCENT_EDGE"]))
            painter.drawRoundedRect(track, 1.5, 1.5)


class Dock(FrostedPanel):
    stop = Signal()
    settings = Signal()
    activity = Signal(bool)
    achievements = Signal(bool)

    def __init__(self, light):
        super().__init__(light, radius=27)
        self.setFixedHeight(54)
        self.setMaximumWidth(720)
        row = QHBoxLayout(self)
        row.setContentsMargins(7, 7, 7, 7)
        row.setSpacing(4)
        self.activity_button = icon_button("activity", "Activity", None, "dockTool", 40, 20)
        self.activity_button.setCheckable(True)
        self.activity_button.toggled.connect(self.activity.emit)
        self.settings_button = icon_button(
            "settings", "Settings", self.settings.emit, "dockTool", 40, 20
        )
        row.addWidget(self.activity_button)
        row.addWidget(self.settings_button)
        # Only while the window is too narrow for the panel itself.
        self.achievements_button = icon_button("trophy", "Achievements", None, "dockTool", 40, 20)
        self.achievements_button.setCheckable(True)
        self.achievements_button.toggled.connect(self.achievements.emit)
        self.achievements_button.hide()
        row.addWidget(self.achievements_button)
        row.addSpacing(10)
        self.status = RunStatus()
        row.addWidget(self.status, 1)
        row.addSpacing(14)
        self.stop_button = button("Stop", "dockStop", "", self.stop.emit)
        self.stop_button.setToolTip("End the session now; minutes already idled still count")
        self.stop_button.setIcon(line_icon("stop", 16, TOKENS["TEXT"]))
        self.stop_button.setIconSize(QSize(16, 16))
        self.stop_button.hide()
        row.addWidget(self.stop_button)
