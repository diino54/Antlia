"""The achievements of one game as a checklist: marks first, saved later."""

from datetime import datetime

from PySide6.QtCore import QAbstractListModel, QModelIndex, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractButton, QAbstractItemView, QListView, QStyle, QStyledItemDelegate, QToolTip,
)

from .appearance import TOKENS
from .design import WELL, ScrollFade, with_alpha
from .icons import line_pixmap
from .motion import Motion

ROW = 54
PICTURE = 36
MARK = 18
EDGE = 9  # from the row's edge to its picture and its mark, in line with the heading
FADE = 40
ONE = Qt.UserRole


def share(percent):
    """'74%', and '4.2%' where a whole number would say too little."""
    return f"{percent:.0f}%" if percent >= 9.95 else f"{percent:.1f}%"


def day(moment):
    when = datetime.fromtimestamp(moment)
    return f"{when.day} {when:%B %Y}"


def paint_mark(painter, at, on, changed=False, some=False):
    """A box at the point `at`. Copper only where something is about to change."""
    box = QRectF(at.x() + 0.5, at.y() + 0.5, MARK - 1, MARK - 1)
    if changed:
        painter.setPen(QPen(QColor(TOKENS["ACCENT_EDGE"]), 1))
        painter.setBrush(QColor(TOKENS["ACCENT"]) if on else WELL)
    else:
        painter.setPen(QPen(QColor(255, 255, 255, 60), 1))
        painter.setBrush(QColor(255, 255, 255, 30) if on or some else WELL)
    painter.drawRoundedRect(box, 5, 5)
    if on or some:
        icon = line_pixmap("check" if on else "dash", 14, "#ffffff" if changed else TOKENS["BODY"])
        painter.drawPixmap(QPointF(at.x() + 2, at.y() + 2), icon)


def paint_picture(painter, rect, picture, radius=6, instead="trophy"):
    """A picture with round corners, or a quiet stand-in while there is none."""
    shape = QPainterPath()
    shape.addRoundedRect(QRectF(rect), radius, radius)
    if picture is None or picture.isNull():
        painter.fillPath(shape, QColor(255, 255, 255, 16))
        if picture is not None:
            icon = line_pixmap(instead, 18, TOKENS["OFF"])
            painter.drawPixmap(rect.x() + (rect.width() - 18) // 2,
                               rect.y() + (rect.height() - 18) // 2, icon)
        return
    painter.save()
    painter.setClipPath(shape, Qt.IntersectClip)
    painter.drawPixmap(QRectF(rect), picture, QRectF(picture.rect()))
    painter.restore()


class AchievementModel(QAbstractListModel):
    """Every achievement of a game, the part that is shown, and the marks on them."""

    marked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.all, self.shown = [], []
        self.part = "all"
        self.marks = {}  # {name: wanted}, only where that differs from Steam

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.shown)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        one = self.shown[index.row()]
        if role == ONE:
            return one
        if role == Qt.DisplayRole:
            return one.title
        if role == Qt.AccessibleTextRole:
            state = "unlocked" if one.unlocked else "locked"
            if one.name in self.marks:
                state += ", will be " + ("unlocked" if self.marks[one.name] else "locked")
            return f"{one.title}, {state}"
        return None

    def set_all(self, found, marks=None):
        self.all, marks = list(found), marks or {}
        self.marks = {one.name: marks[one.name] for one in self.all
                      if marks.get(one.name, one.unlocked) != one.unlocked and not one.protected}
        self.arrange()
        self.marked.emit()

    def arrange(self):
        """Unlocked first, the newest on top, then locked, the most common on top. As in Steam."""
        self.beginResetModel()
        self.shown = sorted(
            (one for one in self.all if self.part == "all" or one.unlocked == (self.part == "unlocked")),
            key=lambda one: (not one.unlocked, -one.when if one.unlocked else -one.percent),
        )
        self.endResetModel()

    def wanted(self, one):
        return self.marks.get(one.name, one.unlocked)

    def mark(self, ones, on):
        """Returns the names whose look changed."""
        changed = set()
        for one in ones:
            if one.protected or self.wanted(one) == on:
                continue
            changed.add(one.name)
            if one.unlocked == on:
                del self.marks[one.name]
            else:
                self.marks[one.name] = on
        if changed:
            self.touch()
            self.marked.emit()
        return changed

    def clear(self):
        changed = set(self.marks)
        self.marks.clear()
        self.touch()
        self.marked.emit()
        return changed

    def touch(self):
        if self.shown:
            self.dataChanged.emit(self.index(0), self.index(len(self.shown) - 1))


class AchievementRows(QStyledItemDelegate):
    def __init__(self, view, pictures):
        super().__init__(view)
        self.view, self.pictures = view, pictures

    def sizeHint(self, option, index):
        return QSize(0, ROW)

    def paint(self, painter, option, index):
        one, model, view = index.data(ONE), index.model(), self.view
        wide = option.rect.width()
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        current = view.keyboard and view.hasFocus() and index == view.currentIndex()
        if current or option.state & QStyle.State_MouseOver and not one.protected:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(255, 255, 255, 14))
            painter.drawRoundedRect(QRectF(option.rect).adjusted(0.5, 1.5, -0.5, -1.5), 10, 10)
        painter.translate(option.rect.topLeft())
        on, changed = model.wanted(one), one.name in model.marks
        place = QRect(EDGE, (ROW - PICTURE) // 2, PICTURE, PICTURE)
        paint_picture(painter, place, self.pictures.get(one.picture(on)))
        if one.name in view.turning and view.amount < 1:  # the other look fades out over it
            before = self.pictures.get(one.picture(not on))
            if before is not None and not before.isNull():
                painter.setOpacity(1 - view.amount)
                paint_picture(painter, place, before)
                painter.setOpacity(1)
        spot = QPointF(wide - EDGE - MARK, (ROW - MARK) / 2)
        if one.protected:
            painter.drawPixmap(spot + QPointF(1, 1), line_pixmap("lock", 16, TOKENS["QUIET"]))
        else:
            paint_mark(painter, spot, on, changed)
        left = place.right() + 1 + 12
        room = wide - EDGE - MARK - 12 - left
        self.paint_text(painter, option, one, QRect(left, 0, room, ROW), on, changed)
        painter.restore()

    def paint_text(self, painter, option, one, room, on, changed):
        font = QFont(option.font)
        font.setPixelSize(13)
        font.setWeight(QFont.DemiBold)
        painter.setFont(font)
        painter.setPen(QColor(TOKENS["TEXT" if on else "BODY"]))
        painter.drawText(QRect(room.x(), 8, room.width(), 20), Qt.AlignLeft | Qt.AlignVCenter,
                         QFontMetrics(font).elidedText(one.title, Qt.ElideRight, room.width()))
        font.setPixelSize(12)
        font.setWeight(QFont.Normal)
        painter.setFont(font)
        metrics = QFontMetrics(font)
        line = QRect(room.x(), 27, room.width(), 18)
        percent = share(one.percent)
        painter.setPen(QColor(TOKENS["QUIET"]))
        painter.drawText(line, Qt.AlignRight | Qt.AlignVCenter, percent)
        line.setWidth(line.width() - metrics.horizontalAdvance(percent) - 10)
        if changed:
            painter.setPen(QColor(TOKENS["ACTIVE"]))
        painter.drawText(line, Qt.AlignLeft | Qt.AlignVCenter,
                         metrics.elidedText(self.second_line(one, on, changed), Qt.ElideRight,
                                            line.width()))

    @staticmethod
    def second_line(one, on, changed):
        if changed:
            return "Will unlock" if on else "Will lock"
        return one.text or "Hidden achievement"


class AchievementList(QListView):
    """A click or Space marks a row; nothing reaches Steam from here."""

    focus_ring = True
    toggled = Signal(object)  # the achievement whose mark was pressed

    def __init__(self, pane, pictures):
        super().__init__()
        self.keyboard = False  # the current row shows only while the arrows are in use
        self.locked = False  # while Steam saves
        self.turning, self.amount = set(), 1.0
        self.setMouseTracking(True)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.verticalScrollBar().setSingleStep(18)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.NoSelection)
        self.setAccessibleName("Achievements")
        self.viewport().setAutoFillBackground(False)
        self.items = AchievementModel(self)
        self.setModel(self.items)
        self.pictures = pictures
        pictures.ready.connect(lambda _: self.viewport().update())
        self.rows = AchievementRows(self, pictures)
        self.setItemDelegate(self.rows)
        self.motion = Motion(self)
        self.motion.setDuration(220)
        self.motion.valueChanged.connect(self._turn)
        self.fades = [
            ScrollFade(self.viewport(), pane, top=top, arrow=not top) for top in (True, False)
        ]
        bar = self.verticalScrollBar()
        bar.rangeChanged.connect(self.update_fades)
        bar.valueChanged.connect(self.update_fades)

    def _turn(self, value):
        self.amount = float(value)
        self.viewport().update()

    def turn(self, names):
        """Let the pictures of these achievements change over."""
        self.turning = names
        self.motion.stop()
        self.motion.setStartValue(0.0)
        self.motion.setEndValue(1.0)
        self.motion.start()

    def mark(self, ones, on):
        if not self.locked:
            self.turn(self.items.mark(ones, on))

    def _press(self, index):
        if index.isValid():
            one = index.data(ONE)
            self.mark([one], not self.items.wanted(one))

    def mousePressEvent(self, event):
        self.keyboard = False
        super().mousePressEvent(event)
        if event.button() == Qt.LeftButton:
            self._press(self.indexAt(event.position().toPoint()))

    mouseDoubleClickEvent = mousePressEvent  # two quick clicks are two clicks

    def keyPressEvent(self, event):
        self.keyboard = True
        if event.key() == Qt.Key_Space and not event.isAutoRepeat():
            self._press(self.currentIndex())
            return
        super().keyPressEvent(event)
        self.viewport().update()

    def scrollTo(self, index, hint=QAbstractItemView.EnsureVisible):
        """Bring a row into the clear part between the fades."""
        if not self.keyboard:
            return  # a click must not move the row under the pointer
        super().scrollTo(index, hint)
        row, bar = self.visualRect(index), self.verticalScrollBar()
        below = row.bottom() - (self.viewport().height() - FADE)
        if row.top() < FADE:
            bar.setValue(bar.value() + row.top() - FADE)
        elif below > 0:
            bar.setValue(bar.value() + below)

    def update_fades(self, *_):
        bar, view = self.verticalScrollBar(), self.viewport()
        for fade in self.fades:
            fade.setGeometry(0, 0 if fade.top else max(0, view.height() - FADE), view.width(), FADE)
            fade.set_present(bar.value() > bar.minimum() if fade.top else bar.value() < bar.maximum())
            fade.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_fades()

    def viewportEvent(self, event):
        if event.type() == event.Type.ToolTip:
            index = self.indexAt(event.pos())
            if index.isValid():
                QToolTip.showText(event.globalPos(), self.describe(index.data(ONE)), self)
                return True
        return super().viewportEvent(event)

    def describe(self, one):
        lines = [one.title, one.text or "Hidden achievement"]
        if one.unlocked:
            lines.append(f"Unlocked on {day(one.when)}" if one.when else "Unlocked")
        lines.append(f"{share(one.percent)} of players have it")
        if one.protected:
            lines.append("Only the game itself can change this one")
        return "\n".join(lines)


class MarkAll(QAbstractButton):
    """The box above the boxes: marks everything the list shows, or nothing."""

    def __init__(self, view):
        super().__init__()
        self.view = view
        self.setFixedSize(MARK + 12, MARK + 12)
        view.items.marked.connect(self.refresh)
        view.items.modelReset.connect(self.refresh)
        self.clicked.connect(self._press)
        self.refresh()

    def ones(self):
        return [one for one in self.view.items.shown if not one.protected]

    def refresh(self):
        items = self.view.items
        states = {items.wanted(one) for one in self.ones()}
        self.on, self.some = states == {True}, len(states) == 2
        self.setEnabled(bool(states) and not self.view.locked)
        name = "Unmark all shown" if self.on else "Mark all shown"
        self.setToolTip(name)
        self.setAccessibleName(name)
        self.update()

    def _press(self):
        self.view.mark(self.ones(), not self.on)

    def enterEvent(self, event):
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        if self.underMouse() and self.isEnabled():
            painter.setPen(Qt.NoPen)
            painter.setBrush(with_alpha("#ffffff", 20))
            painter.drawRoundedRect(self.rect(), 8, 8)
        if not self.isEnabled():
            painter.setOpacity(0.5)
        paint_mark(painter, QPointF(6, 6), self.on, some=self.some)
