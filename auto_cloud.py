"""Auto-Cloud files of a game: listing and deleting them.

Steam syncs these files itself, so the Remote Storage API never lists them. The list comes
from the records Steam keeps on this computer.

Steam deletes such a file from the cloud when it disappears from the disk while the game is
running. Only a game that Steam itself started counts: an idling session leaves no launch
record, and Steam then ignores missing files. So the user starts and closes the real game.
"""
import hashlib
import os
import re
import sys
from dataclasses import dataclass

from errors import ToolError
from steam_client import steam_roots

CAN_DELETE = sys.platform.startswith("linux")   # the places and the game's process are known only here
ACCOUNT_BASE = 76561197960265728       # SteamID64 of account number 0
ENTRY = re.compile(r'"((?:[^"\\]|\\.)+)"\s*\{([^{}]*)\}')
FIELD = re.compile(r'"(\w+)"\s+"([^"]*)"')
GAME_FOLDER = "1"
# Steam's numbers for Windows folders, inside the game's Proton prefix.
PREFIX_FOLDERS = {"2": "Documents", "3": "AppData/Local", "4": "AppData/Roaming",
                  "9": "Saved Games", "12": "AppData/LocalLow"}


@dataclass(frozen=True)
class Record:
    name: str
    size: int
    root: str
    sha: str


def parse_records(text):
    """The Auto-Cloud files in a remotecache.vdf, by name."""
    files = []
    for name, body in ENTRY.findall(text):
        field = dict(FIELD.findall(body))
        # Root 0 is the Remote Storage API; a persist state other than 0 is no longer in the cloud.
        if field.get("root", "0") == "0" or field.get("persiststate", "0") != "0":
            continue
        size = field.get("size", "")
        files.append(Record(name.replace("\\\\", "\\"), int(size) if size.isdigit() else 0,
                            field["root"], field.get("sha", "").lower()))
    return sorted(files, key=lambda file: file.name)


def records_path(steam_id, appid):
    """Where Steam keeps this account's records of the game, or None."""
    if not str(steam_id).isdigit() or int(steam_id) <= ACCOUNT_BASE:
        return None
    account = str(int(steam_id) - ACCOUNT_BASE)
    for root in steam_roots():
        path = os.path.join(root, "userdata", account, str(appid), "remotecache.vdf")
        if os.path.isfile(path):
            return path
    return None


def read_records(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as records:
            return parse_records(records.read())
    except FileNotFoundError:
        return []                      # Steam removes the file together with its last entry


def auto_cloud_files(steam_id, appid):
    """The records of this account, or an empty list when Steam has none here."""
    path = records_path(steam_id, appid)
    try:
        return read_records(path) if path else []
    except OSError:
        return []


# ---- the files on the disk ----
def libraries():
    """Every folder with Steam games."""
    found = []
    for root in steam_roots():
        found.append(root)
        try:
            with open(os.path.join(root, "steamapps", "libraryfolders.vdf"),
                      encoding="utf-8", errors="replace") as listing:
                found += re.findall(r'"path"\s+"([^"]+)"', listing.read())
        except OSError:
            pass
    return list(dict.fromkeys(os.path.realpath(path) for path in found))


def base_folders(root, appid):
    """The folders a record with this root number can start from."""
    bases = []
    for library in libraries():
        apps = os.path.join(library, "steamapps")
        if root in PREFIX_FOLDERS:
            bases.append(os.path.join(apps, "compatdata", str(appid), "pfx", "drive_c", "users",
                                      "steamuser", PREFIX_FOLDERS[root]))
        elif root == GAME_FOLDER:
            try:
                with open(os.path.join(apps, f"appmanifest_{appid}.acf"),
                          encoding="utf-8", errors="replace") as manifest:
                    folder = re.search(r'"installdir"\s+"([^"]+)"', manifest.read())
            except OSError:
                continue
            if folder:
                bases.append(os.path.join(apps, "common", folder[1]))
    return [os.path.realpath(base) for base in bases if os.path.isdir(base)]


def digest(path):
    with open(path, "rb") as file:
        return hashlib.sha1(file.read()).hexdigest()


def locate(record, appid):
    """The file of a record. It must be exactly what Steam last synced, or this is None."""
    parts = record.name.replace("\\", "/").split("/")
    if not record.sha or any(part in ("", ".", "..") for part in parts):
        return None
    for base in base_folders(record.root, appid):
        path = os.path.join(base, *parts)
        # A link could lead to a file that is not the game's.
        if os.path.realpath(path) == path and os.path.isfile(path) and digest(path) == record.sha:
            return path
    return None


def locate_all(records, appid):
    """{record: path}, or an error: with one file in doubt nothing may be deleted."""
    paths = {record: locate(record, appid) for record in records}
    missing = [record.name for record, path in paths.items() if path is None]
    if missing:
        raise ToolError(f"{len(missing)} of {len(records)} files are not on this computer as "
                        f"Steam last synced them, for example {missing[0]}. Nothing was deleted. "
                        "Start and close the game once, then preview again.")
    return paths


def game_running(appid):
    """Whether Steam itself started this game; idling does not count."""
    for entry in os.listdir("/proc"):
        if entry.isdigit():
            try:
                with open(f"/proc/{entry}/cmdline", "rb") as file:
                    args = file.read().split(b"\0")
            except OSError:
                continue
            if b"SteamLaunch" in args and f"AppId={appid}".encode() in args:
                return True
    return False


def remove(paths):
    """Delete the files; put all of them back if one cannot be deleted."""
    kept = {}
    try:
        for path in paths:
            with open(path, "rb") as file:
                kept[path] = file.read()
    except OSError as error:
        raise ToolError(f"A file could not be read, so nothing was deleted: {error}")
    try:
        for path in paths:
            os.remove(path)
    except OSError as error:
        for path, content in kept.items():
            if not os.path.exists(path):
                with open(path, "wb") as file:
                    file.write(content)
        raise ToolError(f"A file could not be deleted, so all were put back: {error}")
