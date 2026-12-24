"""The main window: two columns around the light, and the tasks behind them."""

import re

from PySide6.QtCore import QPoint, QRect, QSettings, QTimer, Qt
from PySide6.QtGui import QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QHBoxLayout, QVBoxLayout, QWidget,
)

from config import load_config, save_config
from constants import APP_TITLE, CONFIG_PATH
from playtime import progress
from steam_client import find_lib, lib_check, lib_missing_hint, resolve_lib
from .achievements import AchievementsPanel
from .animation import FocusRing, animate_buttons
from .appearance import apply_appearance
from .center import CenterPane
from .cloud_panel import CloudPanel
from .design import SettingsScroll
from .dialog import Question
from .dock import Dock
from .entrance import Entrance
from .family_dialog import FamilyDialog
from .game_list import to_games
from .game_panel import GamePanel
from .light import RoomLight
from .parts import count
from .settings_dialog import SettingsDialog
from .tasks import CONFIRMED, Tasks

# What the user should know before quitting; reading and previewing can simply end.
STILL_RUNNING = {
    "idle": "A game is still idling. Minutes that were already idled still count.",
    "auto": "Files are still being deleted. What is already removed stays removed.",
    "delete": "Files are still being deleted. What is already deleted stays deleted.",
    "achievements": "Achievements are still being saved. What Steam has recorded stays.",
}
WIDE = 1160  # below this the achievements fold into a button in the dock


class AntliaWindow(QWidget):
    def __init__(self, cfg=None, settings=None):
        super().__init__()
        self.cfg = load_config() if cfg is None else cfg
        self.settings = settings or QSettings("Antlia", "Antlia")
        self.tasks = Tasks(self)
        self.dialog = self.asking = None
        self.leaving = False
        self.entered = False
        self.placed = None  # whether the achievements stand at the left
        self.setWindowTitle(APP_TITLE)
        self.setMinimumSize(900, 600)
        self.resize(1400, 780)
        apply_appearance(self)
        self.light = RoomLight(self, self._stage)
        self._build()
        self._connect()
        self.games = self.center.list.games
        geometry = self.settings.value("geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        animate_buttons(self)

    # ---------- layout ----------
    def _build(self):
        self.row = row = QHBoxLayout(self)
        row.setContentsMargins(20, 20, 20, 20)
        row.setSpacing(18)
        self.achievements = AchievementsPanel(self.light)
        row.addWidget(self.achievements)
        self.column = QWidget()
        self.column.setObjectName("clear")
        middle = QVBoxLayout(self.column)
        middle.setContentsMargins(0, 0, 0, 0)
        middle.setSpacing(16)
        self.center = CenterPane(self.light)
        middle.addWidget(self.center, 1)
        self.dock = Dock(self.light)
        dock_row = QHBoxLayout()
        dock_row.addStretch(1)
        dock_row.addWidget(self.dock, 100)
        dock_row.addStretch(1)
        middle.addLayout(dock_row)
        row.addWidget(self.column, 1)

        # The two panels can need more height than a small window has.
        scroll = SettingsScroll(self.light)
        scroll.setFixedWidth(268)
        scroll.setWidgetResizable(True)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFocusPolicy(Qt.NoFocus)
        right = QWidget()
        right.setObjectName("clear")
        scroll.setWidget(right)
        self.right = scroll
        right.setAutoFillBackground(False)
        stack = QVBoxLayout(right)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setSpacing(12)
        self.game = GamePanel(self.light)
        self.cloud = CloudPanel(self.light)
        stack.addWidget(self.game)
        stack.addWidget(self.cloud, 1)
        row.addWidget(scroll)

    def _connect(self):
        self.center.refresh.connect(self.refresh)
        self.center.family.connect(self.load_family)
        self.center.searched.connect(self._filter)
        self.center.list.chosen.connect(self._choose)
        self.center.header.sorted_by.connect(self._sort)
        self.center.message.pressed.connect(self._message_action)
        self.game.idle.connect(self.idle)
        self.cloud.preview.connect(self.preview_cloud)
        self.cloud.delete.connect(self.ask_delete)
        self.cloud.delete_auto.connect(self.ask_delete_auto)
        self.game.deselect.connect(lambda: self.center.list.choose(None))
        self.achievements.chosen.connect(self._open_game)
        self.achievements.save.connect(self.ask_achievements)
        self.dock.achievements.connect(self._place_achievements)
        self.dock.stop.connect(self.stop)
        self.dock.settings.connect(self.open_settings)
        self.dock.activity.connect(self.center.show_log)
        tasks = self.tasks
        for signal, slot in (
            (tasks.logged, self._logged), (tasks.status, self._status),
            (tasks.progressed, self._progress), (tasks.games, self._loaded),
            (tasks.idling, self._idling), (tasks.finished, self._finished),
            (tasks.code, self._code), (tasks.saved, self.achievements.saved),
        ):
            signal.connect(slot, Qt.QueuedConnection)
        self.light.changed.connect(self.update)
        for keys, action in (
            (QKeySequence.Find, self._find),
            (QKeySequence.Refresh, self.refresh), ("Ctrl+Q", self.close),
        ):
            QShortcut(QKeySequence(keys), self, action)

    def _stage(self):
        """The center column, which the light surrounds."""
        return QRect(self.column.mapTo(self, QPoint()), self.column.size())

    def _place_achievements(self, *_):
        """At the left if there is room, otherwise in place of the right column, on request."""
        wide = self.width() >= WIDE
        button, panel = self.dock.achievements_button, self.achievements
        button.setVisible(not wide)
        self.row.removeWidget(panel)
        self.row.insertWidget(0 if wide else self.row.count(), panel)
        panel.setVisible(wide or button.isChecked())
        self.right.setVisible(wide or not button.isChecked())
        self.placed = wide
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.placed != (self.width() >= WIDE):
            self._place_achievements()

    def paintEvent(self, event):
        self.light.paint(QPainter(self))

    def focusNextPrevChild(self, forward):
        return FocusRing.follow(self, super().focusNextPrevChild(forward))

    # ---------- settings ----------
    def creds(self):
        """(key, SteamID64), or None after opening Settings."""
        key = str(self.cfg.get("api_key", "")).strip()
        steam_id = str(self.cfg.get("steam_id", "")).strip()
        if key and re.fullmatch(r"\d{17}", steam_id):
            return key, steam_id
        self.open_settings("Add your Web API key and SteamID64 first.")
        return None

    def has_account(self):
        return bool(self.cfg.get("api_key")) and bool(self.cfg.get("steam_id"))

    def open_settings(self, reason=""):
        dialog = SettingsDialog(
            self, str(self.cfg.get("api_key", "")), str(self.cfg.get("steam_id", "")), reason
        )
        dialog.saved.connect(self._account_saved)
        self._open(dialog)

    def _account_saved(self, key, steam_id):
        self.cfg.update(api_key=key, steam_id=steam_id)
        try:
            save_config(self.cfg)
        except OSError as error:
            self._logged(f"ERROR: {CONFIG_PATH} could not be written: {error}")
            self.dock.status.say("Settings could not be saved, see Activity", state="error")
            return
        self.dialog.closed.connect(self.refresh)

    def _open(self, dialog):
        if self.dialog is not None:
            dialog.deleteLater()
            return
        self.dialog = dialog
        animate_buttons(dialog)
        dialog.closed.connect(self._dialog_closed)
        dialog.open()

    def _dialog_closed(self):
        self.dialog = None

    def library_path(self):
        """The library that ships with Steam. For unusual installs a "lib" path can be added
        to the settings file by hand; there is no field for it in the window."""
        custom = resolve_lib(self.cfg.get("lib"))
        if custom:
            good, why = lib_check(custom)
            if good:
                return custom
            self._logged(f"The \"lib\" path in {CONFIG_PATH} can't be used ({custom}): {why}. "
                         "Searching automatically...")
        path = find_lib()
        if not path:
            self._logged(f"ERROR: {lib_missing_hint()}")
            self.dock.status.say(lib_missing_hint(), state="error")
        return path

    # ---------- list ----------
    def _find(self):
        self.dock.activity_button.setChecked(False)
        self.center.search.setFocus()
        self.center.search.selectAll()

    def _filter(self, needle):
        self.games.needle = needle
        self.games.arrange()
        self.center.list.scrollToTop()
        self._show_page()
        self._show_total()

    def _show_total(self):
        shown, every = len(self.games.shown), count(len(self.games.games), "game")
        self.center.total.setText(f"{shown} of {every}" if self.games.needle.strip() else every)

    def _sort(self, key, descending):
        self.games.key, self.games.descending = key, descending
        self.games.arrange()
        self.center.list.scrollToTop()

    def _choose(self, appid):
        self._show_game()
        self.achievements.show_game(appid)
        if self.tasks.kind not in ("preview", "delete", "auto"):
            self.cloud.set_appid(appid)

    def _open_game(self, appid):
        """A game picked at the left; the search must not hide it."""
        self.dock.activity_button.setChecked(False)
        if not self.games.index_of(appid).isValid():
            self.center.search.clear()
        self.center.list.choose(appid)

    def _show_game(self):
        game = self.games.games.get(self.center.list.appid)
        running = game and game.appid == self.games.running
        self.game.running = (self.games.added, self.games.total) if running else None
        self.game.show_game(game)

    def _show_page(self, problem=""):
        center = self.center
        self.achievements.expect_library(self.tasks.kind == "refresh")
        if self.games.games:
            if self.games.shown:
                center.show_page(center.games)
            else:
                center.message.say(
                    "filter", "No game matches",
                    f"Nothing in your library matches “{self.games.needle.strip()}”.",
                    "Show all games",
                )
                center.show_page(center.message)
        elif self.tasks.kind == "refresh":
            center.show_page(center.loading)
        elif not self.has_account():
            center.message.say(
                "account", "Connect your Steam account",
                "Antlia needs a Web API key and your SteamID64 to read your playtimes.",
                "Open Settings",
            )
            center.show_page(center.message)
        else:
            center.message.say(
                "retry", "Playtimes could not be loaded",
                problem or "Steam returned no games.", "Try again",
            )
            center.show_page(center.message)

    def _message_action(self, kind):
        {"filter": self.center.search.clear, "account": self.open_settings,
         "retry": self.refresh}[kind]()

    # ---------- tasks ----------
    def _run(self, kind, text, *args):
        if not self.tasks.run(kind, *args):
            return
        self.dock.status.say(text)
        self.dock.status.set_progress(None)
        self._set_busy(True)

    def _set_busy(self, busy):
        idling = busy and self.tasks.kind == "idle"
        can_stop = idling or busy and self.tasks.kind == "auto"
        self.dock.stop_button.setVisible(can_stop)
        self.dock.stop_button.setEnabled(True)
        self.center.refresh_button.setEnabled(not busy)
        self.center.family_button.setEnabled(not busy)
        self.game.set_busy(busy)
        self.cloud.set_busy(busy)
        saving = self.saving_appid if busy and self.tasks.kind == "achievements" else None
        self.achievements.set_busy(busy, saving)
        self.light.set_lit(idling, animate=Entrance.wanted(self))

    def refresh(self):
        creds = None if self.tasks.busy or self.dialog else self.creds()
        if creds:
            self._run("refresh", "Reading playtimes from Steam…", creds)
            self._show_page()

    def load_family(self):
        creds = None if self.tasks.busy or self.dialog else self.creds()
        if creds:
            dialog = FamilyDialog(self)
            dialog.wanted.connect(lambda: self._read_family(creds))
            dialog.closed.connect(self._family_closed)
            self._open(dialog)
            self._read_family(creds)

    def _read_family(self, creds):
        self._run("family", "Loading the family library…", creds)

    def _family_closed(self):
        if self.tasks.kind == "family":
            self.stop()

    def idle(self, appid, target):
        creds = self.creds()
        path = creds and self.library_path()
        if path:
            name = self.games.games[appid].name
            self._run("idle", name, creds, path, appid, name, target)

    def preview_cloud(self, appid):
        path = self.library_path()
        if path:
            self.cloud_appid = appid
            self.cloud.say("Asking Steam…")
            self._run("preview", f"Reading cloud files of {self._name(appid)}…",
                      path, appid, False, str(self.cfg.get("steam_id", "")).strip())

    def ask_delete(self, appid, files):
        name = self._name(appid)
        self._open(Question(
            self, f"Delete {count(files, 'cloud file')}?",
            f"This removes the Steam Cloud files of {name} from your account. "
            "Saves and progress in them are gone for good; they cannot be restored.",
            "Delete", lambda: self.delete_cloud(appid), danger=True, word="YES",
        ))

    def delete_cloud(self, appid):
        path = self.library_path()
        if path:
            self.cloud_appid = appid
            self._run("delete", f"Deleting cloud files of {self._name(appid)}…", path, appid, True)

    def ask_delete_auto(self, appid, files):
        name = self._name(appid)
        self._open(Question(
            self, f"Delete {count(files, 'Auto-Cloud file')}?",
            f"These are the saves of {name}, on this computer and in the cloud. You will be asked "
            "to start the game in Steam. Antlia then removes the files, and Steam deletes them from "
            "the cloud when you close the game. No copy is kept.\n\n"
            "Wait for the message in the bar below before you close it.",
            "Delete", lambda: self.delete_auto(appid), danger=True, word="YES",
        ))

    def delete_auto(self, appid):
        self.cloud_appid = appid
        self._run("auto", "Checking the files…",
                  str(self.cfg.get("steam_id", "")).strip(), appid, self._name(appid))

    def ask_achievements(self, appid, changes):
        """Unlocking can be undone, so the button is enough; locking loses the dates."""
        lock = sum(not on for on, _ in changes.values())
        if not lock:
            self.save_achievements(appid, changes)
            return
        them = "its date" if lock == 1 else "their dates"
        rest = len(changes) - lock
        also = f" {count(rest, 'other')} will be unlocked." if rest else ""
        self._open(Question(
            self, f"Lock {count(lock, 'achievement')}?",
            f"Steam forgets when you earned {'it' if lock == 1 else 'them'} in {self._name(appid)}. "
            f"Unlocking again sets {them} to that day.{also}",
            f"Lock {lock}", lambda: self.save_achievements(appid, changes),
        ))

    def save_achievements(self, appid, changes):
        path = self.library_path()
        if path:
            self.saving_appid = appid
            self._run("achievements", f"Saving {count(len(changes), 'achievement')} of "
                      f"{self._name(appid)}…", path, appid, self._name(appid), changes)

    def _name(self, appid):
        game = self.games.games.get(appid)
        return game.name if game else f"AppID {appid}"

    def stop(self):
        self.dock.stop_button.setEnabled(False)
        self.dock.status.say("Stopping…")
        self.tasks.stop()

    # ---------- reports from the tasks ----------
    def _logged(self, text):
        self.center.log.add(text)
        confirmed = CONFIRMED.search(text)
        if confirmed and self.games.running is not None:
            self.games.set_minutes(self.games.running, int(confirmed[1]))
            self._show_game()

    def _code(self, address):
        if isinstance(self.dialog, FamilyDialog):
            self.dialog.show_code(address)

    def _status(self, text):
        if isinstance(self.dialog, FamilyDialog):
            self.dialog.say(text)
        if self.tasks.kind == "auto" and not self.tasks.stopping:
            self.dock.status.say(text)
            self.cloud.say(text + ".")

    def _progress(self, percent):
        if self.tasks.kind == "idle":
            self.dock.status.set_progress(percent)

    def _idling(self, appid, added, total):
        if appid is None:  # the session ended; Steam still has to report it
            appid, added, total = self.games.running, self.games.total, self.games.total
        fresh = appid != self.games.running
        self.games.set_running(appid, added, total)
        if fresh:
            self.center.list.reveal_game(appid)
        self._show_game()
        if self.tasks.stopping:
            return
        waiting = total and added >= total
        detail = "Waiting for Steam" if waiting else progress(added, total)
        self.dock.status.say(self._name(appid), detail)

    def _loaded(self, found):
        self.games.set_games(to_games(found))
        self._show_total()
        self._show_page()
        self._show_game()
        self.achievements.set_library(
            (str(self.cfg.get("api_key", "")).strip(), str(self.cfg.get("steam_id", "")).strip()),
            {game.appid: game.name for game in self.games.games.values()},
            fresh=self.tasks.kind in ("refresh", "family"),
        )
        entrance = self.findChild(Entrance)
        if entrance:
            entrance.refresh()

    def _finished(self, kind, good, text):
        self.games.set_running(None)
        self.dock.status.set_progress(None)
        self.dock.status.say(text, state="" if good else "error")
        self._set_busy(False)
        self._show_game()
        if kind == "refresh":
            self._show_page("" if good else text)
        elif kind == "preview":
            found = self.tasks.cloud_files() if good else None
            if found:
                self.cloud.show_files(self.cloud_appid, found, self.tasks.auto_files())
                QTimer.singleShot(50, self._show_delete)  # after the panel has grown
            else:
                self.cloud.say(text, "error")
        elif kind == "family" and isinstance(self.dialog, FamilyDialog):
            if good:
                self.dialog.dismiss()
            else:
                self.dialog.fail(text)
        elif kind == "auto":
            self.cloud.forget()
            self.cloud.say(text + ("" if text.endswith(".") else "."), "" if good else "error")
        elif kind == "delete":
            self.cloud.show_deleted("" if good else text + ". ")
        if self.leaving:
            self.close()

    def _show_delete(self):
        """A small window hides the new results below its edge."""
        if self.cloud.delete_button.isVisibleTo(self.cloud):
            bar = self.right.verticalScrollBar()
            bar.setValue(bar.maximum())  # Delete is the last thing in the column

    # ---------- window ----------
    def showEvent(self, event):
        super().showEvent(event)
        if event.spontaneous() or self.entered:
            return
        self.entered = True
        self.center.list.setFocus()
        if self.has_account():
            self.refresh()
        else:
            self._show_page()
        if Entrance.wanted(self):
            panels = (self.achievements, self.center, self.dock, self.game, self.cloud)
            Entrance(self, [panel for panel in panels if panel.isVisible()])

    def closeEvent(self, event):
        if self.tasks.kind == "family" and not self.leaving:
            event.ignore()
            self._leave()  # a login that was just approved still has to be ended
            return
        lost = STILL_RUNNING.get(self.tasks.kind)
        if lost and not self.leaving:
            event.ignore()
            if self.dialog is None:
                self.asking = Question(self, "Stop and quit?", lost, "Stop and quit", self._leave)
                self._open(self.asking)
            elif self.dialog is not self.asking:
                self.dialog.closed.connect(self.close)  # asks once this one is out of the way
                self.dialog.dismiss()
            return
        self.settings.setValue("geometry", self.saveGeometry())
        self.center.list.covers.stop()
        self.achievements.overview.covers.stop()
        self.game.cover.covers.stop()
        super().closeEvent(event)

    def _leave(self):
        self.leaving = True
        self.tasks.stop()
        self.hide()
        if not self.tasks.busy:
            self.close()
        # The engine ends a stuck session itself after ten seconds.
        QTimer.singleShot(12000, self.close)
