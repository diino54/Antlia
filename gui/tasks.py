"""Runs the engine's tasks in a thread and reports back as Qt signals.

Also turns the engine's log into the one sentence the dock shows at the end.
"""

import re
import threading

from PySide6.QtCore import QObject, Qt, Signal

from engine import Engine
from errors import ToolError
from playtime import duration

CLOUD_FILE = re.compile(r"^\s+- (.*)  \((\d+) B\)$")
CLOUD_TOTAL = re.compile(r"Files in cloud: (\d+)\s+\(total ([\d.]+) KB\)")
AUTO_TOTAL = re.compile(r"Auto-Cloud files: (\d+)\s+\(total ([\d.]+) KB\)")
FAMILY = re.compile(r"^Family library: (\d+) games")
CHANGED = re.compile(r"Changed: (\d+)/(\d+)")
DELETED = re.compile(r"Deleted: (\d+)/(\d+)")
CONFIRMED = re.compile(r"Playtime after idling: .*\((\d+) min\)")


class Tasks(QObject):
    logged = Signal(str)
    status = Signal(str)
    progressed = Signal(float)
    games = Signal(object)
    idling = Signal(object, float, float)  # AppID or None, minutes added, minutes to add
    saved = Signal(int, object)  # AppID, {achievement: unlocked} that Steam confirmed
    code = Signal(str)  # the address for a QR code
    finished = Signal(str, bool, str)  # kind, success, sentence
    _done = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.kind = None
        self.lines = []
        self.engine = Engine(
            log=self.logged.emit, status=self.status.emit, progress=self.progressed.emit,
            on_games=self.games.emit, on_idle=self.idling.emit,
            on_code=self.code.emit, on_saved=self.saved.emit,
        )
        self.logged.connect(self._collect, Qt.QueuedConnection)
        self._done.connect(self._finish, Qt.QueuedConnection)

    @property
    def busy(self):
        return self.kind is not None

    @property
    def stopping(self):
        return self.busy and self.engine.stop_event.is_set()

    def run(self, kind, *args):
        """Start one task; the engine works on one at a time."""
        if self.busy:
            return False
        work = {
            "refresh": self.engine.refresh, "idle": self.engine.task_idle_target,
            "preview": self.engine.task_cloud,
            "delete": self.engine.task_cloud, "auto": self.engine.task_auto_delete,
            "family": self.engine.task_family, "achievements": self.engine.task_achievements,
        }[kind]
        self.kind, self.lines = kind, []
        self.engine.stop_event.clear()

        def body():
            problem = ""
            try:
                work(*args)
            except ToolError as error:
                problem = str(error)
            except Exception as error:  # shown instead of dying silently in a thread
                problem = f"Unexpected error: {error!r}"
            if problem:
                self.logged.emit(f"ERROR: {problem}")
            self._done.emit(problem)

        threading.Thread(target=body, daemon=True).start()
        return True

    def stop(self):
        self.engine.stop()

    def _collect(self, text):
        self.lines.append(text)

    def _finish(self, problem):
        kind, self.kind = self.kind, None
        good, sentence = (False, problem) if problem else self.outcome(kind)
        self.finished.emit(kind, good, sentence)

    def outcome(self, kind):
        """What happened, from the lines this task logged."""
        lines = [line.strip() for line in self.lines]
        failure = next((i for i, line in enumerate(lines) if "failed (exit code" in line), None)
        if failure is not None:
            # The worker explains itself in the line before.
            return False, lines[failure - 1] if failure else lines[failure]
        if kind == "auto":
            return True, lines[-1]
        if self.engine.stop_event.is_set():
            return True, "Stopped"
        if kind == "refresh":
            return True, "Playtimes are up to date"
        if kind == "family":
            found = next((match for line in lines if (match := FAMILY.search(line))), None)
            return True, f"Family library loaded, {found[1]} games"
        if kind == "achievements":
            done = next(match for line in lines if (match := CHANGED.search(line)))
            if done[1] != done[2]:
                return False, f"Steam changed only {done[1]} of {done[2]} achievements"
            return True, f"Steam saved {done[1]} achievement{'' if done[1] == '1' else 's'}"
        if kind == "idle":
            confirmed = next((line for line in lines if line.startswith("Playtime after")), None)
            if confirmed:
                minutes = CONFIRMED.search(confirmed)
                return True, f"Steam confirmed {duration(int(minutes[1]))}"
            if any("nothing to do" in line for line in lines):
                return True, "Already at that playtime"
            return True, "Idled. Steam has not confirmed the new playtime yet"
        if kind == "preview":
            return True, "Cloud preview ready"
        gone = next((match for line in lines if (match := DELETED.search(line))), None)
        if gone and gone[1] != gone[2]:
            return False, f"Steam deleted only {gone[1]} of {gone[2]} files"
        return True, "Cloud files deleted"

    def cloud_files(self, heading=CLOUD_TOTAL):
        """(count, kilobytes, first names) of the last cloud task; None if it has no such list."""
        found, names = None, []
        for line in self.lines:
            if CLOUD_TOTAL.search(line) or AUTO_TOTAL.search(line):
                if found:
                    break  # the other list begins
                found = heading.search(line)
            elif found and (file := CLOUD_FILE.match(line)):
                names.append(file[1])
        return (int(found[1]), float(found[2]), names) if found else None

    def auto_files(self):
        return self.cloud_files(AUTO_TOTAL)
