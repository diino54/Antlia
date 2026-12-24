"""Achievements: of one game, and of the whole account. Changing them is a worker's job.

Reading needs only the Web API key. The account comes from a call that takes up to a hundred
games at once and names every achievement the user has unlocked in them.
"""
import os
import struct
import threading
from dataclasses import dataclass
from urllib.parse import quote, urlencode

from errors import AuthError, ToolError
from steam_client import steam_roots
from web_api import _api_get

API = "https://api.steampowered.com/"
PICTURES = "https://cdn.steamstatic.com/steamcommunity/public/images/apps/"
BATCH, AT_ONCE = 100, 4


@dataclass(frozen=True)
class Achievement:
    appid: int
    name: str              # Steam's own name for it, never shown
    title: str
    text: str
    percent: float         # of all players
    unlocked: bool = False
    when: int = 0          # Unix time, 0 when Steam does not know
    lit: str = ""          # file names of the two pictures
    unlit: str = ""
    protected: bool = False  # only the game's own server may change it

    def picture(self, unlocked):
        file = self.lit if unlocked else self.unlit or self.lit
        return f"{PICTURES}{self.appid}/{quote(file)}" if file else ""


@dataclass(frozen=True)
class Standing:
    """How far the account is in one game."""
    appid: int
    unlocked: int
    total: int


@dataclass(frozen=True)
class Account:
    started: tuple         # Standing of every game with at least one achievement unlocked
    rarest: tuple          # Achievement, the rarest first

    @property
    def unlocked(self):
        return sum(game.unlocked for game in self.started)

    @property
    def complete(self):
        return sum(game.unlocked >= game.total for game in self.started)

    @property
    def average(self):
        """Percent, over the games with at least one, the way Steam counts it."""
        shares = [min(1.0, game.unlocked / game.total) for game in self.started]
        return 100 * sum(shares) / len(shares) if shares else 0.0

    @property
    def nearly(self):
        """Unfinished games, the ones closest to completion first."""
        open_ones = [game for game in self.started if game.unlocked < game.total]
        return sorted(open_ones, key=lambda game: (-game.unlocked / game.total, game.total))


# ---- reading ----
def _percent(value):
    try:
        return float(value or 0)
    except ValueError:
        return 0.0


def fetch_game(api_key, steam_id, appid):
    """The game's achievements in Steam's order; an empty list if it has none."""
    known = _api_get(f"{API}IPlayerService/GetGameAchievements/v1/?" + urlencode(
        {"key": api_key, "appid": appid, "language": "english"}
    )).get("response", {}).get("achievements")
    if not known:
        return []
    try:
        stats = _api_get(f"{API}ISteamUserStats/GetPlayerAchievements/v1/?" + urlencode(
            {"key": api_key, "steamid": steam_id, "appid": appid}))
    except AuthError:
        raise ToolError("Steam did not show your achievements. Make Game details public in your "
                        "Steam privacy settings, then try again.") from None
    mine = {entry["apiname"]: entry
            for entry in stats.get("playerstats", {}).get("achievements", [])}
    guarded, found = protected(appid), []
    for entry in known:
        name = entry["internal_name"]
        own = mine.get(name, {})
        if entry.get("archived") and not own.get("achieved"):
            continue                       # the game no longer offers it
        found.append(Achievement(
            appid, name, entry.get("localized_name") or name, entry.get("localized_desc") or "",
            _percent(entry.get("player_percent_unlocked")), bool(own.get("achieved")),
            own.get("unlocktime", 0), entry.get("icon", ""), entry.get("icon_gray", ""),
            name in guarded))
    return found


def _together(work, parts):
    """work(part) for every part, a few at once, in order. The first problem is raised."""
    results, problems = [None] * len(parts), []
    room = threading.Semaphore(AT_ONCE)

    def run(at):
        with room:
            try:
                if not problems:
                    results[at] = work(parts[at])
            except Exception as error:
                problems.append(error)

    # Daemon threads, so an answer that never comes cannot keep Antlia open.
    threads = [threading.Thread(target=run, args=(at,), daemon=True) for at in range(len(parts))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    if problems:
        raise problems[0]
    return results


def fetch_account(api_key, steam_id, appids, rarest=15):
    """Where the account stands in all these games."""
    def ask(part):
        wanted = {"key": api_key, "steamid": steam_id, "language": "english",
                  "max_achievements": 10000}
        wanted.update((f"appids[{at}]", appid) for at, appid in enumerate(part))
        return _api_get(f"{API}IPlayerService/GetTopAchievementsForGames/v1/?"
                        + urlencode(wanted)).get("response", {}).get("games", [])

    appids = list(appids)
    parts = [appids[at:at + BATCH] for at in range(0, len(appids), BATCH)]
    started, unlocked = [], []
    for game in (game for part in _together(ask, parts) for game in part):
        mine, total = game.get("achievements", []), game.get("total_achievements", 0)
        if not mine or not total:
            continue
        started.append(Standing(game["appid"], len(mine), total))
        unlocked += [Achievement(
            game["appid"], f"{entry.get('statid')}/{entry.get('bit')}", entry.get("name", ""),
            entry.get("desc", ""), _percent(entry.get("player_percent_unlocked")), True, 0,
            entry.get("icon", ""), entry.get("icon_gray", "")) for entry in mine]
    unlocked.sort(key=lambda one: (one.percent, one.title))
    return Account(tuple(started), tuple(unlocked[:rarest]))


# ---- what Steam keeps on this computer ----
def _parse(data, at=0):
    """One level of Steam's binary key-value format, and where it ends."""
    found = {}
    while at < len(data):
        kind, at = data[at], at + 1
        if kind in (8, 11):
            break
        end = data.index(0, at)
        key, at = data[at:end].decode("utf-8", "replace"), end + 1
        if kind == 0:
            found[key], at = _parse(data, at)
        elif kind == 1:
            end = data.index(0, at)
            found[key], at = data[at:end].decode("utf-8", "replace"), end + 1
        elif kind in (2, 3, 4, 6):
            found[key], at = struct.unpack_from("<i", data, at)[0], at + 4
        elif kind in (7, 10):
            found[key], at = struct.unpack_from("<q", data, at)[0], at + 8
        else:
            raise ValueError(f"unknown kind {kind}")
    return found, at


def protected(appid):
    """Names of achievements that only the game's server may change, as far as Steam has saved
    the game's list here. Without that list nothing is known, and Steam refuses them itself."""
    names = set()
    for root in steam_roots():
        path = os.path.join(root, "appcache", "stats", f"UserGameStatsSchema_{appid}.bin")
        try:
            with open(path, "rb") as file:
                stats = _parse(file.read())[0][str(appid)]["stats"]
            for stat in stats.values():
                bits = stat.get("bits", {}) if isinstance(stat, dict) else {}
                names |= {bit["name"] for bit in bits.values()
                          if isinstance(bit, dict) and int(bit.get("permission", 0)) & 3}
        except (OSError, ValueError, KeyError, AttributeError, IndexError, struct.error):
            continue
    return names
