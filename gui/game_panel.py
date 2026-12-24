"""Upper right: the selected game, the playtime it should reach, and the button for it."""

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from playtime import duration, parse_target
from .appearance import TOKENS, set_state
from .art import Covers
from .design import FrostedPanel
from .icons import line_pixmap
from .parts import button, icon_button, label


class Cover(QWidget):
    """The game's header picture, 230 × 107, or a quiet stand-in."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(107)
        self.appid = None
        self.covers = Covers(self, QSize(230, 107), max(2.0, self.devicePixelRatioF()))
        self.covers.ready.connect(lambda appid: self.update())

    def show_game(self, appid):
        self.appid = appid
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        rect = QRectF(self.rect())
        shape = QPainterPath()
        shape.addRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)
        picture = self.covers.get(self.appid) if self.appid is not None else None
        if picture is not None and not picture.isNull():
            painter.save()
            painter.setClipPath(shape)
            size = picture.deviceIndependentSize()
            size.scale(rect.size(), Qt.KeepAspectRatioByExpanding)
            place = QRectF(0, 0, size.width(), size.height())
            place.moveCenter(rect.center())
            painter.drawPixmap(place, picture, QRectF(picture.rect()))
            painter.restore()
        else:
            painter.fillPath(shape, QColor(255, 255, 255, 12))
            icon = line_pixmap("game", 28, TOKENS["OFF"])
            painter.drawPixmap(round(rect.center().x()) - 14, round(rect.center().y()) - 14, icon)
        painter.setPen(QPen(QColor(255, 255, 255, 34), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(shape)


LONGEST = 100_000 * 60  # minutes; anything above is a typing mistake


class GamePanel(FrostedPanel):
    idle = Signal(int, int)  # AppID, target in minutes
    deselect = Signal()

    def __init__(self, light):
        super().__init__(light)
        self.game, self.busy = None, False
        self.running = None  # (minutes added, minutes to add) while this game idles
        panel = QVBoxLayout(self)
        panel.setContentsMargins(19, 17, 19, 17)
        panel.setSpacing(0)
        head = QHBoxLayout()
        head.addWidget(label("Selected game", "panelTitle"))
        head.addStretch()
        self.close_button = icon_button("close", "Deselect", self.deselect.emit, "quiet", 24, 16)
        head.addWidget(self.close_button)
        panel.addLayout(head)
        panel.addSpacing(14)
        self.empty = label(
            "Choose a game in the list to raise its playtime or look at its cloud files.",
            "meta", wrap=True,
        )
        panel.addWidget(self.empty)
        self.body = QWidget()
        self.body.setObjectName("clear")
        panel.addWidget(self.body)
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self.cover = Cover()
        body.addWidget(self.cover)
        body.addSpacing(12)
        self.name = label("", "gameName", wrap=True)
        body.addWidget(self.name)
        body.addSpacing(2)
        self.played = label()
        body.addWidget(self.played)
        body.addSpacing(16)
        body.addWidget(label("Raise playtime to", "sectionTitle"))
        body.addSpacing(8)
        self.target = QLineEdit()
        self.target.setPlaceholderText("17h or 50h30m")
        self.target.setAccessibleName("Target playtime")
        self.target.setToolTip("Total playtime: minutes, 17h or 50h30m")
        self.target.textChanged.connect(self.update_action)
        self.target.returnPressed.connect(self.start)
        body.addWidget(self.target)
        body.addSpacing(8)
        self.hint = label("", "meta", wrap=True)
        body.addWidget(self.hint)
        body.addSpacing(10)
        self.start_button = button("Idle", "primary", action=self.start)
        body.addWidget(self.start_button)
        self.show_game(None)

    def show_game(self, game):
        """Show a game; a target typed for the same game stays until it is reached."""
        same = game and self.game and game.appid == self.game.appid
        self.game = game
        self.empty.setVisible(game is None)
        self.close_button.setVisible(game is not None)
        self.body.setVisible(game is not None)
        if game is None:
            return
        self.cover.show_game(game.appid)
        self.name.setText(game.name)
        played = f"{duration(game.minutes)} played" if game.minutes else "Not played"
        self.played.setText(f"{played} · Family" if game.shared else played)
        tip = f"{game.minutes} min, AppID {game.appid}"
        if game.shared:
            tip += "\nBorrowed: works only while a copy in your Steam family is free"
        self.played.setToolTip(tip)
        if not same or self.reached():
            self.target.clear()
        self.update_action()

    def reached(self):
        try:
            return parse_target(self.target.text()) <= self.game.minutes
        except ValueError:
            return False

    def set_busy(self, busy):
        self.busy = busy
        self.update_action()

    def goal(self):
        """(target, problem): what the field asks for, or why it cannot be done."""
        text = self.target.text().strip()
        if not text:
            return None, ""
        try:
            target = parse_target(text)
        except ValueError:
            return None, "Write it as minutes, 17h or 50h30m."
        if target <= self.game.minutes:
            return None, f"It already has {duration(self.game.minutes)}. Playtime can only go up."
        if target > LONGEST:
            return None, "That is more than 100 000 hours."
        return target, ""

    def update_action(self, *_):
        if self.game is None:
            return
        target, problem = self.goal()
        wrong = target is None and bool(self.target.text().strip())
        set_state(self.target, "error" if wrong else "")
        set_state(self.hint, "error" if wrong else "")
        self.hint.setText(problem)
        self.hint.setVisible(bool(problem))
        self.target.setEnabled(self.running is None)
        minutes = self.game.minutes
        if self.running:
            self.start_button.setText("Idling…")
        elif target is not None:
            self.start_button.setText(f"Idle for {duration(target - minutes)}")
        else:
            self.start_button.setText("Idle")
        ready = target is not None and not self.busy
        self.start_button.setEnabled(ready)
        self.start_button.setToolTip(
            "Another task is running" if self.busy and not self.running else ""
        )

    def start(self):
        target, _ = self.goal() if self.game else (None, "")
        if target is not None and not self.busy:
            self.idle.emit(self.game.appid, target)
