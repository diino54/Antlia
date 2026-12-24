"""Center pane: the game list, the activity log, and what stands in for an empty list."""

from datetime import datetime

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QHBoxLayout, QLineEdit, QPlainTextEdit, QStackedLayout, QVBoxLayout, QWidget,
)

from .appearance import TOKENS
from .design import PLOT, FrostedPanel
from .game_list import COVER, ROW, Columns, GameList, ListHeader
from .icons import line_icon
from .parts import button, icon_button, label


class Loading(QWidget):
    """The shape of the list while the first playtimes are on their way."""

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        at = Columns.at(self.width())
        for row in range(self.height() // ROW):
            top = row * ROW
            painter.setBrush(QColor(255, 255, 255, max(5, 20 - row * 2)))
            if at.cover is not None:
                painter.drawRoundedRect(
                    QRectF(at.cover, top + 10, COVER.width(), COVER.height()), 5, 5)
            painter.drawRoundedRect(QRectF(at.name, top + 14, 120 + row * 47 % 90, 9), 4, 4)
            painter.drawRoundedRect(QRectF(at.name, top + 32, 74, 7), 3, 3)
            painter.drawRoundedRect(QRectF(at.time_right - 76, top + 22, 76, 9), 4, 4)


class Message(QWidget):
    """Says why there is no list and offers the next step."""

    pressed = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("clear")
        box = QVBoxLayout(self)
        box.addStretch(2)
        self.title = label("", "stateTitle")
        self.title.setAlignment(Qt.AlignCenter)
        self.text = label("", "plain", wrap=True)
        self.text.setAlignment(Qt.AlignCenter)
        self.text.setFixedWidth(360)
        self.action = button("", "primary", action=lambda: self.pressed.emit(self.kind))
        self.kind = ""
        for widget, space in ((self.title, 6), (self.text, 18), (self.action, 0)):
            box.addWidget(widget, 0, Qt.AlignHCenter)
            box.addSpacing(space)
        box.addStretch(3)

    def say(self, kind, title, text, action):
        self.kind = kind
        self.title.setText(title)
        self.text.setText(text)
        self.text.setFixedHeight(self.text.heightForWidth(360))
        self.action.setText(action)
        # Leaving a filter is no main action; connecting and retrying are.
        self.action.setObjectName("" if kind == "filter" else "primary")
        self.action.style().polish(self.action)


class Activity(QWidget):
    """Everything the tasks reported since the window opened."""

    def __init__(self):
        super().__init__()
        self.setObjectName("clear")
        box = QVBoxLayout(self)
        box.setContentsMargins(12, 3, 6, 4)
        box.setSpacing(8)
        head = QHBoxLayout()
        head.addWidget(label("Activity", "panelTitle"))
        head.addStretch()
        self.copy_button = icon_button("copy", "Copy everything", self.copy, "quiet", 30)
        head.addWidget(self.copy_button)
        box.addLayout(head)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setMaximumBlockCount(5000)
        self.text.setAccessibleName("Activity")
        self.text.setPlaceholderText("Nothing yet. Idling and cloud tasks report here.")
        self.text.viewport().setAutoFillBackground(False)
        self.text.document().setDocumentMargin(0)
        box.addWidget(self.text)

    def add(self, text):
        bar = self.text.verticalScrollBar()
        follow = bar.value() >= bar.maximum() - 4
        cursor = QTextCursor(self.text.document())
        cursor.movePosition(QTextCursor.End)
        if not self.text.document().isEmpty():
            cursor.insertBlock()
        if text.startswith("\n"):
            text = text[1:]
            cursor.insertBlock()
        style = QTextCharFormat()
        style.setForeground(QColor(TOKENS["OFF"]))
        cursor.insertText(datetime.now().strftime("%H:%M:%S  "), style)
        trouble = text.startswith("ERROR") or "ailed" in text and " 0 failed" not in text
        style.setForeground(QColor(TOKENS["ERROR" if trouble else "BODY"]))
        cursor.insertText(text, style)
        if follow:
            bar.setValue(bar.maximum())

    def copy(self):
        QGuiApplication.clipboard().setText(self.text.toPlainText())
        self.copy_button.setToolTip("Copied")


class CenterPane(FrostedPanel):
    refresh = Signal()
    family = Signal()
    searched = Signal(str)

    def __init__(self, light):
        super().__init__(light, PLOT)
        frame = QVBoxLayout(self)
        frame.setContentsMargins(10, 10, 10, 12)
        self.pages = QStackedLayout()  # ignores margins of its own
        frame.addLayout(self.pages)
        games = QWidget()
        games.setObjectName("clear")
        box = QVBoxLayout(games)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(4)
        self.list = GameList(self)
        self.header = ListHeader(self.list)
        box.addWidget(self.header)
        box.addWidget(self.list, 1)
        self.loading, self.message, self.log = Loading(), Message(), Activity()
        library = QWidget()
        library.setObjectName("clear")
        whole = QVBoxLayout(library)
        whole.setContentsMargins(0, 0, 0, 0)
        whole.setSpacing(10)
        top = QHBoxLayout()
        top.setContentsMargins(12, 0, 6, 0)
        top.setSpacing(8)
        top.addWidget(label("Library", "panelTitle"))
        self.total = label()
        top.addWidget(self.total)
        top.addStretch(1)
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setFixedWidth(240)
        self.search.setPlaceholderText("Name or AppID")
        self.search.setAccessibleName("Search games")
        self.search.addAction(line_icon("search", 16), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self.searched.emit)
        top.addWidget(self.search)
        self.refresh_button = icon_button("refresh", "Refresh playtimes", self.refresh.emit)
        top.addWidget(self.refresh_button)
        self.family_button = icon_button("family", "Load family library", self.family.emit)
        top.addWidget(self.family_button)
        whole.addLayout(top)
        self.inner = QStackedLayout()
        for page in (games, self.loading, self.message):
            self.inner.addWidget(page)
        whole.addLayout(self.inner, 1)
        self.games, self.library = games, library
        self.pages.addWidget(library)
        self.pages.addWidget(self.log)

    def show_page(self, page):
        self.inner.setCurrentWidget(page)

    def show_log(self, on):
        self.pages.setCurrentWidget(self.log if on else self.library)
