"""The game list: cover, name and playtime in every row, with progress where one idles."""

from dataclasses import dataclass

from PySide6.QtCore import (
    QAbstractListModel, QModelIndex, QPointF, QRect, QRectF, QSize, Qt, Signal,
)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QListView, QPushButton, QStyle, QStyledItemDelegate, QToolTip, QWidget,
)

from playtime import duration, progress
from web_api import SHARED_TAG
from .appearance import TOKENS
from .art import Covers
from .design import ScrollFade, with_alpha
from .icons import line_icon, line_pixmap

ROW = 54
FADE = 40  # what the fades cover at both ends of the list
COVER = QSize(73, 34)  # the shape of Steam's header pictures
GAME = Qt.UserRole


@dataclass(frozen=True)
class Game:
    appid: int
    name: str
    minutes: int
    shared: bool = False


def to_games(found):
    """Turn the engine's {appid: (name, minutes)} into rows."""
    games = []
    for appid, (name, minutes) in found.items():
        shared = name.endswith(SHARED_TAG)
        games.append(Game(appid, name.removesuffix(SHARED_TAG), minutes, shared))
    return games


@dataclass(frozen=True)
class Columns:
    """Where each part of a row sits for one list width; the header uses it too."""

    cover: int | None
    name: int
    name_width: int
    time_right: int
    time_width: int = 150

    @classmethod
    def at(cls, width):
        cover = 12 if width >= 420 else None
        name = 12 if cover is None else cover + COVER.width() + 14
        right = width - 20
        return cls(cover, name, right - cls.time_width - name, right)


class GameModel(QAbstractListModel):
    """Every game, and the filtered and sorted part of them that is shown."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.games, self.shown = {}, []
        self.needle = ""
        self.key, self.descending = "name", False
        self.running, self.added, self.total = None, 0.0, 0.0

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.shown)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        game = self.shown[index.row()]
        if role == GAME:
            return game
        if role == Qt.DisplayRole:
            return game.name
        if role == Qt.AccessibleTextRole:
            played = f"{duration(game.minutes)} played" if game.minutes else "not played"
            return f"{game.name}, {played}"
        return None

    def set_games(self, games):
        self.games = {game.appid: game for game in games}
        self.arrange()

    def set_minutes(self, appid, minutes):
        """A playtime that Steam confirmed while a task is still running."""
        game = self.games.get(appid)
        if game and game.minutes != minutes:
            changed = Game(appid, game.name, minutes, game.shared)
            self.games[appid] = changed
            # The row stays where it is, even if the filter would drop it now.
            self.shown = [changed if old.appid == appid else old for old in self.shown]
            self.touch(appid)

    def set_running(self, appid, added=0.0, total=0.0):
        before, self.running = self.running, appid
        self.added, self.total = added, total
        for changed in {before, appid} - {None}:
            self.touch(changed)

    def touch(self, appid):
        index = self.index_of(appid)
        if index.isValid():
            self.dataChanged.emit(index, index)

    def index_of(self, appid):
        for row, game in enumerate(self.shown):
            if game.appid == appid:
                return self.index(row)
        return QModelIndex()

    def arrange(self):
        self.beginResetModel()
        needle = self.needle.strip().lower()
        shown = [
            game for game in self.games.values()
            if not needle or needle in game.name.lower() or needle in str(game.appid)
        ]
        shown.sort(key=lambda game: game.name.lower())
        if self.key == "minutes":
            shown.sort(key=lambda game: game.minutes, reverse=self.descending)
        elif self.descending:
            shown.reverse()
        self.shown = shown
        self.endResetModel()


class GameDelegate(QStyledItemDelegate):
    def __init__(self, view, covers):
        super().__init__(view)
        self.view, self.covers = view, covers

    def sizeHint(self, option, index):
        return QSize(0, ROW)

    def paint(self, painter, option, index):
        game, model = index.data(GAME), index.model()
        at = Columns.at(option.rect.width())
        row = QRect(option.rect)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        self.paint_ground(painter, row, option, game.appid == model.running)
        painter.translate(row.topLeft())
        if at.cover is not None:
            self.paint_cover(painter, QRect(at.cover, (ROW - COVER.height()) // 2,
                                            COVER.width(), COVER.height()), game.appid)
        name_font, small = QFont(option.font), QFont(option.font)
        name_font.setPixelSize(13)
        name_font.setWeight(QFont.DemiBold)
        small.setPixelSize(12)
        metrics = QFontMetrics(name_font)
        painter.setFont(name_font)
        painter.setPen(QColor(TOKENS["TEXT"]))
        painter.drawText(QRect(at.name, 8, at.name_width, 20), Qt.AlignLeft | Qt.AlignVCenter,
                         metrics.elidedText(game.name, Qt.ElideRight, at.name_width))
        painter.setFont(small)
        painter.setPen(QColor(TOKENS["QUIET"]))
        meta = [f"AppID {game.appid}" if at.cover is not None else str(game.appid)]
        if game.shared:
            meta.append("Family")
        painter.drawText(QRect(at.name, 27, at.name_width, 18), Qt.AlignLeft | Qt.AlignVCenter,
                         QFontMetrics(small).elidedText(
                             " · ".join(meta), Qt.ElideRight, at.name_width))
        self.paint_time(painter, at, game, QFont(option.font))
        painter.restore()

    def paint_ground(self, painter, row, option, running):
        shape = QRectF(row).adjusted(0.5, 1.5, -0.5, -1.5)
        if option.state & QStyle.State_Selected:
            painter.setPen(QPen(with_alpha(TOKENS["ACCENT_EDGE"], 150), 1))
            painter.setBrush(with_alpha(TOKENS["ACCENT"], 74))
        elif running or option.state & QStyle.State_MouseOver:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(255, 255, 255, 14))
        else:
            return
        painter.drawRoundedRect(shape, 10, 10)

    def paint_cover(self, painter, rect, appid):
        picture = self.covers.get(appid)
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(rect), 5, 5)
        if picture is None or picture.isNull():
            painter.fillPath(shape, QColor(255, 255, 255, 16))
            if picture is not None:
                icon = line_pixmap("game", 18, TOKENS["OFF"])
                painter.drawPixmap(rect.center() - QPointF(8.5, 8.5).toPoint(), icon)
            return
        painter.save()
        painter.setClipPath(shape)
        size = picture.deviceIndependentSize()
        painter.drawPixmap(
            QPointF(rect.x() + (rect.width() - size.width()) / 2,
                    rect.y() + (rect.height() - size.height()) / 2), picture
        )
        painter.restore()

    def paint_time(self, painter, at, game, font):
        model = self.view.model()
        place = QRect(at.time_right - at.time_width, 0, at.time_width, ROW)
        text = duration(game.minutes) if game.minutes else "Not played"
        color = TOKENS["BODY" if game.minutes else "OFF"]
        if game.appid == model.running:
            waiting = model.total and model.added >= model.total
            detail = "Waiting for Steam" if waiting else progress(model.added, model.total)
            font.setPixelSize(12)
            painter.setFont(font)
            painter.setPen(QColor(TOKENS["ACTIVE"]))
            painter.drawText(QRect(place.x(), 27, place.width(), 18),
                             Qt.AlignRight | Qt.AlignVCenter, detail)
            place = QRect(place.x(), 8, place.width(), 20)
        font.setPixelSize(13)
        painter.setFont(font)
        painter.setPen(QColor(color))
        painter.drawText(place, Qt.AlignRight | Qt.AlignVCenter, text)


class GameList(QListView):
    """The rows; `chosen` is the selected AppID, or None."""

    focus_ring = True  # Tab marks the whole list; the arrows move the selection
    chosen = Signal(object)
    resized = Signal()

    def __init__(self, pane):
        super().__init__()
        self.setMouseTracking(True)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.verticalScrollBar().setSingleStep(18)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setAccessibleName("Games")
        self.viewport().setAutoFillBackground(False)
        self.games = GameModel(self)
        self.setModel(self.games)
        self.covers = Covers(self, COVER, max(2.0, self.devicePixelRatioF()))
        self.covers.ready.connect(self.games.touch)
        self.rows = GameDelegate(self, self.covers)
        self.setItemDelegate(self.rows)
        self.appid = None
        self._quiet = False
        self._again = False  # the press landed on the row that was already chosen
        self.selectionModel().currentChanged.connect(self._current)
        self.games.modelReset.connect(self._reselect)
        self.fades = [
            ScrollFade(self.viewport(), pane, top=top, arrow=False) for top in (True, False)
        ]
        bar = self.verticalScrollBar()
        bar.rangeChanged.connect(self.update_fades)
        bar.valueChanged.connect(self.update_fades)

    def _current(self, current, _previous):
        if current.isValid() and not self._quiet:
            self.appid = current.data(GAME).appid
            self.chosen.emit(self.appid)

    def choose(self, appid):
        """Choose a game from outside the list, or none."""
        index = self.games.index_of(appid)
        if index.isValid():
            self.setCurrentIndex(index)
            self.reveal_game(appid)
        elif appid != self.appid:  # none, or one that the search hides
            self._quiet = True
            self.setCurrentIndex(QModelIndex())
            self.clearSelection()
            self._quiet = False
            self.appid = appid
            self.chosen.emit(appid)

    def mousePressEvent(self, event):
        index = self.indexAt(event.position().toPoint())
        left = event.button() == Qt.LeftButton
        self._again = left and (not index.isValid() or index.data(GAME).appid == self.appid)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        """A second click on the chosen game, or one beside the games, chooses none."""
        super().mouseReleaseEvent(event)
        index = self.indexAt(event.position().toPoint())
        if self._again and (not index.isValid() or index.data(GAME).appid == self.appid):
            self.choose(None)
        self._again = False

    def mouseDoubleClickEvent(self, event):
        """The second click of a double click is no wish to undo the first."""
        self._again = False
        event.accept()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and self.appid is not None:
            self.choose(None)
            return
        super().keyPressEvent(event)

    def focusInEvent(self, event):
        """Qt makes the first row current here, without showing it as chosen."""
        self._quiet = True
        super().focusInEvent(event)
        if not self.selectionModel().hasSelection():
            self.selectionModel().clearCurrentIndex()
        self._quiet = False

    def _reselect(self):
        """Keep the choice through filtering, even while its row is hidden."""
        index = self.games.index_of(self.appid)
        if index.isValid():
            self._quiet = True
            self.setAutoScroll(False)  # new playtimes must not move the list
            self.setCurrentIndex(index)
            self.setAutoScroll(True)
            self._quiet = False

    def scrollTo(self, index, hint=QAbstractItemView.EnsureVisible):
        """Bring a row into the clear part between the fades."""
        super().scrollTo(index, hint)
        if hint == QAbstractItemView.EnsureVisible and index.isValid():
            row, bar = self.visualRect(index), self.verticalScrollBar()
            below = row.bottom() - (self.viewport().height() - FADE)
            if row.top() < FADE:
                bar.setValue(bar.value() + row.top() - FADE)
            elif below > 0:
                bar.setValue(bar.value() + below)

    def reveal_game(self, appid):
        index = self.games.index_of(appid)
        if index.isValid():
            self.scrollTo(index)

    def update_fades(self, *_):
        bar, view = self.verticalScrollBar(), self.viewport()
        for fade in self.fades:
            fade.setGeometry(0, 0 if fade.top else max(0, view.height() - FADE), view.width(), FADE)
            fade.set_present(bar.value() > bar.minimum() if fade.top else bar.value() < bar.maximum())
            fade.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_fades()
        self.resized.emit()

    def viewportEvent(self, event):
        if event.type() == event.Type.ToolTip:
            index = self.indexAt(event.pos())
            if index.isValid():
                QToolTip.showText(event.globalPos(), self.describe(index.data(GAME)), self)
                return True
        return super().viewportEvent(event)

    def describe(self, game):
        return f"{game.name}\n{game.minutes} min"


class ListHeader(QWidget):
    """Column names that sort the list; they line up with the rows below."""

    sorted_by = Signal(str, bool)

    def __init__(self, view):
        super().__init__()
        self.view = view
        view.resized.connect(self.place)
        self.setFixedHeight(26)
        self.key, self.descending = "name", False
        self.buttons = {}
        for key, text in (("name", "Game"), ("minutes", "Playtime")):
            button = QPushButton(text, self)
            button.setObjectName("columnHead")
            button.setCheckable(True)
            button.setIconSize(QSize(14, 14))
            if key == "name":
                button.setLayoutDirection(Qt.RightToLeft)  # the arrow follows the text
            button.setCursor(Qt.ArrowCursor)
            button.clicked.connect(lambda _=False, key=key: self.sort(key))
            self.buttons[key] = button
        self.show_order()

    def sort(self, key):
        if key == self.key:
            self.descending = not self.descending
        else:
            # Longest playtime first; otherwise the natural order.
            self.key, self.descending = key, key == "minutes"
        self.show_order()
        self.sorted_by.emit(self.key, self.descending)

    def show_order(self):
        for key, button in self.buttons.items():
            button.setChecked(key == self.key)
            name = "down" if self.descending else "up"
            button.setIcon(line_icon(name if key == self.key else "blank", 14, TOKENS["TEXT"]))
            order = "descending" if self.descending else "ascending"
            button.setToolTip(f"Sorted {order}" if key == self.key else "Sort by this column")
        self.place()

    def place(self):
        at = Columns.at(self.view.viewport().width())
        for key, button in self.buttons.items():
            # The text lines up with the rows; around it are 10 px of padding, a gap and the arrow.
            width = button.fontMetrics().horizontalAdvance(button.text()) + 38
            left = at.time_right + 10 - width if key == "minutes" else at.name - 10
            button.setGeometry(left, 0, width, self.height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.place()
