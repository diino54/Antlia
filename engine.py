"""All task logic, no GUI. Talks to the outside through callbacks."""
import json
import os
import re
import subprocess
import sys
import threading
import time

import auto_cloud
import family
from constants import (
    LAUNCH_WAIT, LOAD_WAIT, POLL_EVERY, POLL_MAX, SETTLE, SYNC_WAIT,
)
from errors import AuthError, ToolError
from playtime import duration
from web_api import fetch_games, games_to_dict, get_playtime

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")


class Engine:
    def __init__(self, log, status, progress, on_games, on_idle=lambda appid, added, total: None,
                 on_code=lambda address: None, on_saved=lambda appid, changes: None):
        self.log, self.status, self.progress, self.on_games = log, status, progress, on_games
        self.stop_event = threading.Event()
        self.on_idle = on_idle       # AppID (None when a session ends), minutes added, minutes to add
        self.on_code = on_code       # the address a QR code has to show
        self.on_saved = on_saved     # AppID and the {name: unlocked} that Steam confirmed
        self.proc = None
        self.idle_appid = None
        self.titles, self.saved = {}, {}

    # ---- worker processes ----
    def run_worker(self, args, task=""):
        """Run one worker to its end; `task` is a line it reads from its input first."""
        cmd = [sys.executable, MAIN, *args]
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                             errors="replace", env=env, creationflags=flags)
        self.proc = p
        if self.stop_event.is_set():            # Stop came before there was a process to tell
            self.stop()
        if task:
            try:
                p.stdin.write(task + "\n")
                p.stdin.flush()
            except OSError:
                pass                            # it ended already; its exit code tells why
        if args[0] == "--idle-worker":
            self.idle_appid = int(args[1])
            self.on_idle(self.idle_appid, 0.0, float(args[2]))
        try:
            for line in p.stdout:
                line = line.rstrip()
                if line:
                    self._worker_line(line)
        finally:
            rc = p.wait()
            self.proc = None
            if self.idle_appid is not None:
                self.idle_appid = None
                self.on_idle(None, 0.0, 0.0)
        return rc

    def _worker_line(self, line):
        m = re.search(r"idling:\s*([\d.]+)\s*/\s*([\d.]+)", line)
        if m:                                   # progress goes to the status bar, not the log
            done, total = float(m.group(1)), float(m.group(2))
            self.status(f"Idling: {done:.1f} / {total:.0f} min")
            self.on_idle(self.idle_appid, done, total)
            if total > 0:
                self.progress(100.0 * done / total)
            return
        m = re.fullmatch(r"  (unlocked|locked): (.+)", line)
        if m and m.group(2) in self.titles:     # the user knows it by its title
            self.saved[m.group(2)] = m.group(1) == "unlocked"
            line = f"  {m.group(1).capitalize()}: {self.titles[m.group(2)]}"
        self.log(line)

    def stop(self):
        self.stop_event.set()
        p = self.proc
        if p and p.poll() is None:
            try:
                p.stdin.write("stop\n")
                p.stdin.flush()
            except Exception:
                pass
            threading.Timer(10, lambda: p.poll() is None and p.kill()).start()

    # ---- API ----
    def refresh(self, creds):
        self.status("Fetching game list...")
        games = games_to_dict(fetch_games(*creds))
        self.on_games(games)
        self.log(f"Fetched {len(games)} games.")

    def task_family(self, creds):
        """Read the family library after a QR login and add it to the list."""
        self.log("\nLoading the family library")
        found = family.read(creds[1], self.stop_event, self.on_code, self.status, self.log)
        if found is None:
            self.log("Stopped, the family library was not loaded.")
            return
        self.log(f"Family library: {found} games.")
        self._quiet_refresh(creds)

    def wait_for_update(self, creds, appid, before, target):
        """Polls until the API shows the new playtime. Returns None if it never did, so the
        caller can't mistake an outdated value for a fresh one."""
        deadline, value = time.monotonic() + POLL_MAX, None
        while not self.stop_event.is_set():
            try:
                now = get_playtime(*creds, appid)
            except AuthError:
                raise
            except ToolError:
                now = None                      # temporary failure, keep polling
            if now is not None and now != before:
                if now >= target:
                    return now
                if value is None:               # may be a partial update: wait a bit more
                    deadline = time.monotonic() + SETTLE
                value = now
            if time.monotonic() >= deadline:
                break
            self.stop_event.wait(POLL_EVERY)
        return value

    def _quiet_refresh(self, creds):
        try:
            self.on_games(games_to_dict(fetch_games(*creds)))
        except Exception:
            pass

    # ---- tasks ----
    def task_idle_target(self, creds, lib, appid, name, target):
        current = get_playtime(*creds, appid)
        if current is None:
            raise ToolError(f"Game {appid} is not in your library list.")
        self.log(f"{name}: currently {duration(current)}, target {duration(target)}.")
        remaining = target - current
        if remaining <= 0:
            self.log("Target already reached, nothing to do.")
            return
        if self.stop_event.is_set():
            self.log("Stopped before idling began.")
            return
        self.log(f"To add: {duration(remaining)}.")
        rc = self.run_worker(["--idle-worker", str(appid), str(remaining), lib])
        if self.stop_event.is_set():
            self.log("Stopped manually.")
        elif rc != 0:
            self.log(f"Idling failed (exit code {rc}).")
            return
        self.status("Waiting for the API to update...")
        self.log("Waiting for Steam to record the session...")
        after = self.wait_for_update(creds, appid, current, target)
        if after is None:
            if not self.stop_event.is_set():
                self.log("The API hasn't shown the new playtime yet. Refresh the list in a few "
                         "minutes before idling again.")
        else:
            self.log(f"Playtime after idling: {duration(after)} ({after} min), target: {duration(target)}.")
            if after < target and not self.stop_event.is_set():
                self.log("The API may be lagging. Refresh the list in a few minutes.")
        self._quiet_refresh(creds)
        self.progress(100)

    def _log_auto_cloud(self, files):
        if not files:
            return
        total = sum(file.size for file in files) / 1024
        self.log(f"  Auto-Cloud files: {len(files)}  (total {total:.1f} KB)")
        for file in files[:50]:
            self.log(f"    - {file.name}  ({file.size} B)")
        if len(files) > 50:
            self.log(f"    ... and {len(files) - 50} more")
        self.log("  Steam copies these to the cloud by itself. The list is as of the last sync here.")

    def task_cloud(self, lib, appid, delete, steam_id=""):
        self.log(f"\n[{appid}] {'DELETING cloud files' if delete else 'cloud preview'}")
        self.status("Cloud: " + ("deleting..." if delete else "preview..."))
        rc = self.run_worker(["--cloud-worker", str(appid), lib, "1" if delete else "0"])
        if rc != 0:
            self.log(f"  {'Deleting' if delete else 'Preview'} failed (exit code {rc}).")
        elif not delete:
            self._log_auto_cloud(auto_cloud.auto_cloud_files(steam_id, appid))
            self.log("  Nothing was deleted, this was only a preview.")

    def task_achievements(self, lib, appid, name, changes):
        """`changes` is {Steam's name: (whether to unlock it, title)}."""
        self.log(f"\n[{appid}] Changing achievements of {name}")
        self.titles, self.saved = {one: title for one, (_, title) in changes.items()}, {}
        rc = self.run_worker(["--achievement-worker", str(appid), lib],
                             json.dumps({one: on for one, (on, _) in changes.items()}))
        if self.saved:
            self.on_saved(appid, self.saved)
        if rc != 0:
            self.log(f"  Changing achievements failed (exit code {rc}).")

    def _wait(self, ready, seconds=None):
        """Wait until ready() is true. False when time ran out or the user pressed Stop."""
        deadline = time.monotonic() + seconds if seconds is not None else None
        while not ready():
            if deadline is not None and time.monotonic() >= deadline:
                return False
            if self.stop_event.wait(1):
                return False
        return True

    def task_auto_delete(self, steam_id, appid, name):
        """Delete Auto-Cloud files: while the user runs the game, they leave the disk, and
        Steam deletes them from the cloud when the game closes. The last line is the result."""
        self.log(f"\n[{appid}] DELETING Auto-Cloud files")
        if auto_cloud.game_running(appid):
            raise ToolError(f"{name} is already running. Close it first, then delete again.")
        source = auto_cloud.records_path(steam_id, appid)
        records = auto_cloud.read_records(source) if source else []
        if not records:
            raise ToolError("Steam has no Auto-Cloud files of this game on this computer.")
        paths = auto_cloud.locate_all(records, appid)

        self.log(f"  {len(paths)} files found on the disk. Waiting for the game to start...")
        self.status(f"Start {name} in Steam")
        if not self._wait(lambda: auto_cloud.game_running(appid), LAUNCH_WAIT):
            self.log("Stopped, nothing was deleted" if self.stop_event.is_set()
                     else "The game was not started, nothing was deleted")
            return
        self.status(f"{name} is loading, keep it open")
        self.stop_event.wait(LOAD_WAIT)
        if self.stop_event.is_set():
            self.log("Stopped, nothing was deleted")
            return
        if not auto_cloud.game_running(appid):
            raise ToolError("The game closed too early. Nothing was deleted.")
        gone = [path for path in paths.values() if not os.path.isfile(path)]
        if gone:
            raise ToolError(f"The game changed its files: {gone[0]} is missing. Nothing was deleted.")
        auto_cloud.remove(list(paths.values()))
        self.log(f"  Removed {len(paths)} files from the disk. Steam updates the cloud when "
                 "the game closes.")

        self.status(f"Now close {name}")
        if not self._wait(lambda: not auto_cloud.game_running(appid)):
            self.log("Stopped waiting. Close the game, then preview to see what is left")
            return
        closed = time.time()
        self.status("Waiting for Steam to update the cloud")
        names = {record.name for record in records}

        def left():
            return names & {record.name for record in auto_cloud.read_records(source)}

        def synced():
            try:
                return os.path.getmtime(source) >= closed - 5
            except FileNotFoundError:
                return True            # no files are left

        self._wait(lambda: synced() and not left(), SYNC_WAIT)
        rest = left()
        if not rest:
            self.log(f"Steam deleted all {len(names)} files from the cloud")
        elif not synced():
            self.log("Steam has not updated the cloud yet. Preview again in a while")
        else:
            back = sum(os.path.isfile(path) for path in paths.values())
            self.log(f"{len(rest)} of {len(names)} files are still in the cloud"
                     + (f". The game saved {back} of them again" if back else ""))
