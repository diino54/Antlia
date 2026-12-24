"""
Antlia - playtime idler + Steam Cloud manager in one window.

Run:            python3 main.py
Requirements:   64-bit Python 3.10+ with PySide6 6.6 or newer, Steam running and logged in.
                No game has to be installed: the program talks to the library that
                ships with the Steam client itself (steamclient64.dll / steamclient.so /
                steamclient.dylib).
                Fedora: `sudo dnf install python3-pyside6`.

Window:
  Left    - achievements of the selected game, or of the whole account
  Center  - your games with search; Activity shows the log
  Right   - the selected game with the playtime to reach, and its Steam Cloud files

Notes:
  * The API key is stored locally in  ~/.steam_toolkit.json  (plain text).
  * Games with VAC (CS2, Dota 2, TF2...) are best left alone.
  * Deleting from the cloud is IRREVERSIBLE. It works only for files written through the
    Remote Storage API and only for games on your account. Auto-Cloud files (Linux only)
    are deleted while you run the game.
"""
import sys

from constants import IS_MAC, IS_WIN
from workers import achievement_worker, cloud_worker, idle_worker


def main():
    args = sys.argv[1:]
    if args and args[0] == "--idle-worker":
        idle_worker(args[1], float(args[2]), args[3])
        return
    if args and args[0] == "--cloud-worker":
        cloud_worker(args[1], args[2], args[3] == "1")
        return
    if args and args[0] == "--achievement-worker":
        achievement_worker(args[1], args[2])
        return
    try:
        from gui.app import run      # workers never get here, so they don't need PySide6
    except ImportError as e:
        if (e.name or "").split(".")[0] not in ("PySide6", "shiboken6"):
            raise
        hint = ("sudo dnf install python3-pyside6   (elsewhere: pip install PySide6)"
                if not IS_WIN and not IS_MAC else "pip install PySide6")
        sys.exit(f"PySide6 6.6 or newer is missing. Install it with: {hint}")
    sys.exit(run())


if __name__ == "__main__":
    main()
