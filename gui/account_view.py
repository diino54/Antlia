"""What the left panel shows while no game is selected: the achievements of the whole account."""

from PySide6.QtCore import QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from .achievement_list import paint_picture, share
from .appearance import TOKENS
from .art import Covers
from .design import SettingsScroll
from .parts import label

ACROSS, DOWN = 5, 3
TILE, GAP = 48, 10
NEAREST = 8
COVER = QSize(60, 28)
INSET = 9  # what the texts keep from the edge of the rows


def number(value):
    return f"{value:,}".replace(",", "\u00a0")


class Tile(QAbstractButton):
    """One rare achievement; pressing it opens its game."""

    def __init__(self, pictures):
        super().__init__()
        self.setObjectName("tile")
        self.setFixedSize(TILE, TILE)
        self.pictures, self.one = pictures, None

    def show_one(self, one, game):
        self.one = one
        self.setVisible(one is not None)
        if one:
            text = f"{one.title}\n{one.text}\n" if one.text else f"{one.title}\n"
            self.setToolTip(f"{text}{game}, {share(one.percent)} of players have it")
            self.setAccessibleName(f"{one.title}, {game}, {share(one.percent)} of players")
        self.update()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.update()

    def paintEvent(self, event):
        if not self.one:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        paint_picture(painter, self.rect(), self.pictures.get(self.one.picture(True)), 9)
        over = self.underMouse()
        painter.setPen(QPen(QColor(255, 255, 255, 120 if over else 34), 1))
        painter.setBrush(QColor(255, 255, 255, 26) if over else Qt.NoBrush)
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 9, 9)


class Nearest(QAbstractButton):
    """A game that is not complete yet: cover, name, what is left, and how far it is."""

    def __init__(self, covers):
        super().__init__()
        self.setObjectName("row")
        self.setFixedHeight(46)
        self.covers, self.standing, self.name = covers, None, ""

    def show_game(self, standing, name):
        self.standing, self.name = standing, name
        self.setVisible(standing is not None)
        if standing:
            self.setToolTip(f"{name}\n{standing.unlocked} of {standing.total} unlocked")
            self.setAccessibleName(f"{name}, {standing.unlocked} of {standing.total} unlocked")
        self.update()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.update()

    def paintEvent(self, event):
        if not self.standing:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.setPen(Qt.NoPen)
        if self.underMouse():
            painter.setBrush(QColor(255, 255, 255, 14))
            painter.drawRoundedRect(QRectF(self.rect()), 10, 10)
        place = QRect(INSET, (self.height() - COVER.height()) // 2, COVER.width(), COVER.height())
        paint_picture(painter, place, self.covers.get(self.standing.appid), 5, "game")
        left = place.right() + 1 + 12
        room = QRect(left, 7, self.width() - INSET - left, 20)
        font = QFont(self.font())
        font.setPixelSize(12)
        painter.setFont(font)
        rest = f"{number(self.standing.total - self.standing.unlocked)} left"
        painter.setPen(QColor(TOKENS["QUIET"]))
        painter.drawText(room, Qt.AlignRight | Qt.AlignVCenter, rest)
        room.setWidth(room.width() - QFontMetrics(font).horizontalAdvance(rest) - 10)
        font.setPixelSize(13)
        font.setWeight(QFont.DemiBold)
        painter.setFont(font)
        painter.setPen(QColor(TOKENS["TEXT"]))
        painter.drawText(room, Qt.AlignLeft | Qt.AlignVCenter,
                         QFontMetrics(font).elidedText(self.name, Qt.ElideRight, room.width()))
        paint_bar(painter, QRectF(left, 33, self.width() - INSET - left, 3),
                  self.standing.unlocked / self.standing.total)


def paint_bar(painter, track, part, added=0.0):
    """What is unlocked, in the color of text; what is about to be added, in copper."""
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(255, 255, 255, 34))
    painter.drawRoundedRect(track, 1.5, 1.5)
    for amount, color in ((part + added, TOKENS["ACCENT_EDGE"]), (part, TOKENS["QUIET"])):
        if amount > 0 and (added or color != TOKENS["ACCENT_EDGE"]):
            filled = QRectF(track)
            filled.setWidth(max(3.0, track.width() * min(1.0, amount)))
            painter.setBrush(QColor(color))
            painter.drawRoundedRect(filled, 1.5, 1.5)


class AccountView(SettingsScroll):
    """Three facts, a wall of the rarest pictures, and the games closest to completion."""

    chosen = Signal(int)  # AppID

    def __init__(self, pane, pictures):
        super().__init__(pane)
        self.setWidgetResizable(True)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.NoFocus)
        inside = QWidget()
        inside.setObjectName("clear")
        self.setWidget(inside)
        inside.setAutoFillBackground(False)
        whole = QVBoxLayout(inside)
        whole.setContentsMargins(0, 0, 0, 8)
        whole.setSpacing(0)
        box = QVBoxLayout()
        box.setContentsMargins(INSET, 0, INSET, 0)
        box.setSpacing(0)
        whole.addLayout(box)
        self.facts = {}
        for name, tip in (
            ("Unlocked", "Achievements in all games of your library"),
            ("Complete games", "Of the games in which you have at least one achievement"),
            ("Average completion", "Of the games in which you have at least one achievement"),
        ):
            row = QHBoxLayout()
            row.addWidget(label(name, "fact"))
            row.addStretch()
            self.facts[name] = label("", "value")
            self.facts[name].setToolTip(tip)
            row.addWidget(self.facts[name])
            box.addLayout(row)
            box.addSpacing(7)
        box.addSpacing(15)
        self.rarest_title = label("Rarest you have", "sectionTitle")
        box.addWidget(self.rarest_title)
        box.addSpacing(10)
        wall = QGridLayout()
        wall.setContentsMargins(0, 0, 0, 0)
        wall.setSpacing(GAP)
        self.tiles = []
        for at in range(ACROSS * DOWN):
            tile = Tile(pictures)
            tile.clicked.connect(lambda _=False, tile=tile: self.chosen.emit(tile.one.appid))
            pictures.ready.connect(lambda _, tile=tile: tile.update())
            wall.addWidget(tile, at // ACROSS, at % ACROSS)
            self.tiles.append(tile)
        wall.setColumnStretch(ACROSS, 1)
        box.addLayout(wall)
        box.addSpacing(22)
        self.nearest_title = label("Closest to complete", "sectionTitle")
        box.addWidget(self.nearest_title)
        whole.addSpacing(6)
        self.covers = Covers(self, COVER, max(2.0, self.devicePixelRatioF()))
        rows = QVBoxLayout()
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(2)
        self.nearest = []
        for _ in range(NEAREST):
            row = Nearest(self.covers)
            row.clicked.connect(lambda _=False, row=row: self.chosen.emit(row.standing.appid))
            self.covers.ready.connect(lambda _, row=row: row.update())
            rows.addWidget(row)
            self.nearest.append(row)
        whole.addLayout(rows)
        whole.addStretch()

    def show_account(self, account, names):
        """`names` is {AppID: name} of the library."""
        self.facts["Unlocked"].setText(number(account.unlocked))
        self.facts["Complete games"].setText(f"{account.complete} of {len(account.started)}")
        self.facts["Average completion"].setText(f"{account.average:.0f}%")
        for tile, one in zip(self.tiles, account.rarest + (None,) * len(self.tiles)):
            tile.show_one(one, names.get(one.appid, "") if one else "")
        self.rarest_title.setVisible(bool(account.rarest))
        nearly = account.nearly
        for row, game in zip(self.nearest, nearly + [None] * len(self.nearest)):
            row.show_game(game, names.get(game.appid, f"AppID {game.appid}") if game else "")
        self.nearest_title.setVisible(bool(nearly))
