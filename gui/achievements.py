"""Left: achievements of the selected game, or of the whole account while none is selected."""

from dataclasses import replace
from time import time

from PySide6.QtCore import QEasingCurve, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QStackedLayout, QVBoxLayout, QWidget

from achievements import fetch_account, fetch_game
from errors import ToolError
from .account_view import ACROSS, DOWN, GAP, INSET, TILE, AccountView, paint_bar
from .achievement_list import EDGE, MARK, PICTURE, ROW, AchievementList, MarkAll
from .appearance import set_state
from .background import Background, Pictures
from .design import FrostedPanel
from .motion import Motion
from .parts import button, label

ACCOUNT = "account"
FOOTER = 48
PAUSE = 160  # ms; walking through the list with the arrows asks Steam only once at the end


class Bar(QWidget):
    """Unlocked, and in copper what the marks would add."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(3)
        self.part = self.added = 0.0

    def show_parts(self, part, added):
        self.part, self.added = part, added
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        paint_bar(painter, QRectF(self.rect()), self.part, self.added)


class Waiting(QWidget):
    """The shape of what is coming while Steam answers."""

    account = False

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        (self.paint_account if self.account else self.paint_list)(painter)

    def paint_account(self, painter):
        painter.setBrush(QColor(255, 255, 255, 18))
        right = self.width() - INSET
        for row, width in enumerate((66, 104, 122)):
            painter.drawRoundedRect(QRectF(INSET, 4 + row * 25, width, 9), 4, 4)
            painter.drawRoundedRect(QRectF(right - 34, 4 + row * 25, 34, 9), 4, 4)
        painter.setBrush(QColor(255, 255, 255, 13))
        for at in range(ACROSS * DOWN):
            painter.drawRoundedRect(QRectF(INSET + at % ACROSS * (TILE + GAP),
                                           115 + at // ACROSS * (TILE + GAP), TILE, TILE), 9, 9)

    def paint_list(self, painter):
        for row in range(self.height() // ROW):
            top = row * ROW
            painter.setBrush(QColor(255, 255, 255, max(5, 20 - row * 2)))
            painter.drawRoundedRect(QRectF(EDGE, top + 9, PICTURE, PICTURE), 6, 6)
            left = EDGE + PICTURE + 12
            painter.drawRoundedRect(QRectF(left, top + 14, 96 + row * 37 % 60, 9), 4, 4)
            painter.drawRoundedRect(QRectF(left, top + 32, 128 - row * 23 % 50, 7), 3, 3)


class AchievementsPanel(FrostedPanel):
    save = Signal(int, object)  # AppID, {Steam's name: (whether to unlock it, title)}
    chosen = Signal(int)  # a game picked in the account view

    def __init__(self, light):
        super().__init__(light)
        self.setFixedWidth(320)
        self.creds = None
        self.expected = False  # the library is on its way
        self.names = {}  # {AppID: name} of the library, for the account view
        self.appid, self.busy, self.saving = None, False, None
        self.games, self.marks, self.account = {}, {}, None
        self.age = 0  # answers to questions from before a refresh are dropped
        self.background = Background(self, 3)
        self.background.done.connect(self._arrived)
        self.pause = QTimer(self)
        self.pause.setSingleShot(True)
        self.pause.setInterval(PAUSE)
        self.pause.timeout.connect(self._ask)
        pictures = Pictures(self, 48, max(2.0, self.devicePixelRatioF()))

        whole = QVBoxLayout(self)
        whole.setContentsMargins(10, 17, 10, 10)
        whole.setSpacing(0)
        head = QHBoxLayout()
        head.setContentsMargins(9, 0, 9, 0)
        head.addWidget(label("Achievements", "panelTitle"))
        head.addStretch()
        self.total = label()
        head.addWidget(self.total)
        whole.addLayout(head)
        whole.addSpacing(14)

        self.pages = QStackedLayout()
        whole.addLayout(self.pages, 1)
        self.checklist = QWidget()
        self.checklist.setObjectName("clear")
        box = QVBoxLayout(self.checklist)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        self.bar = Bar()
        line = QHBoxLayout()
        line.setContentsMargins(9, 0, 9, 0)
        line.addWidget(self.bar)
        box.addLayout(line)
        box.addSpacing(10)
        self.list = AchievementList(self, pictures)
        tools = QHBoxLayout()
        tools.setContentsMargins(0, 0, EDGE - 6, 0)
        tools.setSpacing(0)
        self.parts = QButtonGroup(self)
        for part, text in (("all", "All"), ("locked", "Locked"), ("unlocked", "Unlocked")):
            choice = QPushButton(text)
            choice.setObjectName("filter")
            choice.setCheckable(True)
            choice.setChecked(part == "all")
            choice.setAutoDefault(False)
            choice.clicked.connect(lambda _=False, part=part: self._show_part(part))
            self.parts.addButton(choice)
            tools.addWidget(choice)
        tools.addStretch()
        self.mark_all = MarkAll(self.list)
        tools.addWidget(self.mark_all)
        box.addLayout(tools)
        box.addSpacing(4)
        self.nothing = label("", "meta", wrap=True)
        self.nothing.setContentsMargins(9, 8, 9, 0)
        self.nothing.hide()
        box.addWidget(self.nothing)
        box.addWidget(self.list, 1)
        self.footer = QWidget()
        self.footer.setObjectName("clear")
        self.footer.setFixedHeight(0)
        foot = QHBoxLayout(self.footer)
        foot.setContentsMargins(2, FOOTER - 38, 2, 2)
        foot.setSpacing(8)
        self.discard = button("Discard", action=self._discard)
        self.apply = button("", "primary", action=self._save)
        foot.addWidget(self.discard)
        foot.addWidget(self.apply, 1)
        box.addWidget(self.footer)
        self.slide = Motion(self)
        self.slide.setDuration(200)
        self.slide.setEasingCurve(QEasingCurve.OutCubic)
        self.slide.valueChanged.connect(lambda value: self.footer.setFixedHeight(round(value)))

        self.overview = AccountView(self, pictures)
        self.waiting = Waiting()
        self.message = QWidget()
        self.message.setObjectName("clear")
        box = QVBoxLayout(self.message)
        box.setContentsMargins(9, 0, 9, 0)
        box.setSpacing(12)
        self.text = label("", "meta", wrap=True)
        self.again = button("Try again", action=self._retry)
        box.addWidget(self.text)
        box.addWidget(self.again, 0, Qt.AlignLeft)
        box.addStretch()
        for page in (self.checklist, self.overview, self.waiting, self.message):
            self.pages.addWidget(page)
        self.list.items.marked.connect(self._marked)
        self.overview.chosen.connect(self.chosen.emit)
        self._marked()
        self.show_game(None)

    # ---------- what to show ----------
    def set_library(self, creds, names, fresh=False):
        """The account and its games; `fresh` drops everything Steam said before."""
        creds = creds if all(creds) else None  # without both there is nothing to ask
        new = fresh or creds != self.creds or not self.names
        self.creds, self.names = creds, names
        if new:
            self.age += 1
            self.games.clear()
            self.account = None
            self.show_game(self.appid)

    def expect_library(self, expected):
        if self.expected != expected:
            self.expected = expected
            if not self.names:
                self._show()

    def show_game(self, appid):
        if self.appid is not None and self.list.items.marks:
            self.marks[self.appid] = dict(self.list.items.marks)  # they wait for a return
        elif self.appid is not None:
            self.marks.pop(self.appid, None)
        self.appid = appid
        self.list.items.set_all([])  # what is there belongs to the game shown before
        self.pause.stop()
        self._show()

    def _show(self):
        """The page for what is known now, asking Steam for the rest."""
        known = self.account if self.appid is None else self.games.get(self.appid)
        self.total.setText("All games" if self.appid is None else "")
        self.waiting.account = self.appid is None
        self.waiting.update()
        if not self.names and self.expected:
            self.pages.setCurrentWidget(self.waiting)
        elif not self.creds or not self.names:
            self._say("Your achievements appear here once your library is loaded.")
        elif known is None:
            self.pages.setCurrentWidget(self.waiting)
            self.pause.start()
        elif isinstance(known, Exception):
            self._say(str(known) if isinstance(known, ToolError) else
                      f"The achievements could not be read ({type(known).__name__}).", True)
        elif self.appid is None:
            self._show_account(known)
        elif not known:
            self._say("This game has no achievements.")
        else:
            self._show_list(known)

    def _say(self, text, failed=False):
        set_state(self.text, "error" if failed else "")
        self.text.setText(text)
        self.again.setVisible(failed)
        self.pages.setCurrentWidget(self.message)

    def _show_account(self, account):
        if not account.started:
            self._say("No achievements yet. Choose a game in the list to see what it offers.")
            return
        self.overview.show_account(account, self.names)
        self.pages.setCurrentWidget(self.overview)

    def _show_list(self, found):
        self.list.turning = set()
        self.list.items.set_all(found, self.marks.get(self.appid))
        self.list.scrollToTop()
        self.pages.setCurrentWidget(self.checklist)

    def _show_part(self, part):
        self.list.items.part = part
        self.list.items.arrange()
        self.list.scrollToTop()
        self._marked()

    # ---------- asking Steam ----------
    def _ask(self):
        if not self.creds:
            return
        creds, appid = self.creds, self.appid
        if appid is None:
            appids = list(self.names)
            self.background.ask((self.age, ACCOUNT), lambda: fetch_account(*creds, appids))
        else:
            self.background.ask((self.age, appid), lambda: fetch_game(*creds, appid))

    def _arrived(self, key, result):
        age, what = key
        if age != self.age:
            return
        if what == ACCOUNT:
            self.account = result
        else:
            self.games[what] = result
        if what == (ACCOUNT if self.appid is None else self.appid):
            self._show()

    def _retry(self):
        if self.appid is None:
            self.account = None
        else:
            self.games.pop(self.appid, None)
        self._show()

    # ---------- marks ----------
    def _marked(self):
        items = self.list.items
        unlock = sum(items.marks.values())
        lock = len(items.marks) - unlock
        if items.all:
            have, every = sum(one.unlocked for one in items.all), len(items.all)
            if self.appid is not None:
                self.total.setText(f"{have} of {every}")
            self.bar.show_parts((have - lock) / every, unlock / every)
        self.nothing.setVisible(bool(items.all) and not items.shown)
        self.nothing.setText("Every achievement is unlocked." if items.part == "locked"
                             else "Nothing is unlocked yet.")
        saving = self.saving is not None and self.saving == self.appid
        steps = [f"unlock {unlock}"] * bool(unlock) + [f"lock {lock}"] * bool(lock)
        self.apply.setText("Saving…" if saving else ", ".join(steps).capitalize())
        self.apply.setEnabled(not self.busy)
        self.apply.setToolTip("Another task is running" if self.busy and not saving else "")
        self.discard.setEnabled(not saving)
        self.list.locked = saving
        self.mark_all.refresh()
        self._open_footer(bool(items.marks))

    def _open_footer(self, wanted):
        target = FOOTER if wanted else 0
        if self.slide.state() == Motion.Running and self.slide.endValue() == target:
            return
        self.slide.stop()
        self.footer.setEnabled(wanted)  # not reachable with Tab while it is closed
        if self.footer.height() != target:
            self.slide.setStartValue(float(self.footer.height()))
            self.slide.setEndValue(float(target))
            self.slide.start()

    def _discard(self):
        self.list.turn(self.list.items.clear())
        self.list.setFocus()

    def _save(self):
        items = self.list.items
        titles = {one.name: one.title for one in items.all}
        changes = {name: (on, titles[name]) for name, on in items.marks.items()}
        if changes and not self.busy:
            self.save.emit(self.appid, changes)

    # ---------- reports ----------
    def set_busy(self, busy, saving=None):
        """`saving` is the AppID whose achievements are being changed."""
        self.busy, self.saving = busy, saving
        self._marked()

    def saved(self, appid, done):
        """Steam confirmed these; anything else stays marked."""
        known = self.games.get(appid)
        if isinstance(known, list):
            self.games[appid] = [
                replace(one, unlocked=done[one.name], when=round(time()) if done[one.name] else 0)
                if one.name in done and one.unlocked != done[one.name] else one for one in known]
        self.account = None  # asked again when it is next shown
        marks = self.list.items.marks if appid == self.appid else self.marks.get(appid, {})
        left = {name: on for name, on in marks.items() if name not in done}
        self.marks[appid] = left
        if appid == self.appid and isinstance(known, list):
            at = self.list.verticalScrollBar().value()
            self.list.items.set_all(self.games[appid], left)
            self.list.verticalScrollBar().setValue(at)
