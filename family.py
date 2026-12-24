"""The Steam family library: read once after a QR login, then kept on this computer.

Steam gives the whole library only to a logged-in user; a Web API key is refused. The login
lives in memory, is used for two questions and then ended. Only the list of games is saved.
"""
import base64
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from config import write_private
from constants import FAMILY_PATH, LOGIN_WAIT
from errors import ToolError

API = "https://api.steampowered.com/"
DEVICE = {"device_friendly_name": "Antlia", "platform_type": 2}      # 2: a web browser
PASSING = {10, 16, 20, 48, 84}         # Steam's results for busy, timeout and the like
# Steam lists what was played in the last two weeks. A saved playtime that was compared with
# that list less than two weeks ago cannot have missed a session.
FRESH = 13 * 24 * 3600


# ---- the saved list ----
def load(steam_id):
    """{"seen": time, "games": {AppID: [name, minutes]}} of this account, or None."""
    try:
        with open(FAMILY_PATH, encoding="utf-8") as file:
            saved = json.load(file)
        if saved["steam_id"] != str(steam_id):
            return None
        return {"seen": float(saved["seen"]), "games": {
            int(appid): [str(name), int(minutes)]
            for appid, (name, minutes) in saved["games"].items()}}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def save(steam_id, seen, games):
    write_private(FAMILY_PATH, {"steam_id": str(steam_id), "seen": seen, "games": games})


def missing_games(steam_id, owned, recent):
    """Saved family games that Steam's answers leave out, as rows like those of the Web API.

    `recent` is the list of recently played games, or None if Steam did not answer. A row
    whose playtime may be out of date is marked "_stale"."""
    saved = load(steam_id)
    if saved is None:
        return []
    games, seen, now = saved["games"], saved["seen"], time.time()
    fresh = 0 <= now - seen < FRESH
    if recent is not None:
        changed = False
        for game in recent:
            known, minutes = games.get(game["appid"]), game.get("playtime_forever", 0)
            if known and known[1] != minutes:
                known[1] = minutes
                changed = True
        if changed or fresh and now - seen > 3600:
            try:
                save(steam_id, now if fresh else seen, games)
            except OSError:
                pass                   # the list still works, it only ages sooner
    listed = set(owned) | {game["appid"] for game in recent or []}
    return [{"appid": appid, "name": name, "playtime_forever": minutes, "_shared": True,
             "_stale": not fresh or recent is None}
            for appid, (name, minutes) in games.items() if appid not in listed]


# ---- Steam ----
class Refused(ToolError):
    pass


def _ask(method, values, token=None, post=False):
    """One question to Steam. No error may show the address, because it can hold the login."""
    query = {"access_token": token} if token else {}
    if not post:
        query.update(values)
    body = urllib.parse.urlencode({"input_json": json.dumps(values)}).encode() if post else None
    try:
        with urllib.request.urlopen(f"{API}{method}/v1/?{urllib.parse.urlencode(query)}", body,
                                    timeout=30) as answer:
            result = int(answer.headers.get("x-eresult") or 1)
            found = json.load(answer).get("response", {})
    except urllib.error.HTTPError as error:
        kind = ToolError if error.code == 429 or error.code >= 500 else Refused
        raise kind(f"Steam refused the family library (HTTP {error.code}).") from None
    except Exception as error:
        raise ToolError(f"Can't reach Steam ({type(error).__name__}).") from None
    if result != 1:
        kind = ToolError if result in PASSING else Refused
        raise kind(f"Steam refused the family library (result {result}).")
    return found


def _account(token):
    """The SteamID64 a login belongs to."""
    try:
        part = token.split(".")[1]
        return str(json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))["sub"])
    except (IndexError, KeyError, ValueError):
        raise ToolError("Steam's login could not be read.") from None


def _login(stop, show, status):
    """Show codes until one is approved. The login, also when Stop came last, or None."""
    begun = _ask("IAuthenticationService/BeginAuthSessionViaQR",
                 dict(DEVICE, device_details=DEVICE, website_id="Community"), post=True)
    client, deadline = begun["client_id"], time.monotonic() + LOGIN_WAIT
    show(begun["challenge_url"])
    while True:
        stopped = stop.wait(float(begun.get("interval", 5)))
        try:                           # once more after Stop: a login approved just now has to end
            answer = _ask("IAuthenticationService/PollAuthSessionStatus",
                          {"client_id": client, "request_id": begun["request_id"]}, post=True)
        except Refused:
            if stopped:
                return None
            raise ToolError("The login was declined or has expired.") from None
        except ToolError:
            answer = {}                # a short outage
        if answer.get("refresh_token"):
            return answer
        if stopped:
            return None
        if time.monotonic() >= deadline:
            raise ToolError("Nobody scanned the code in time.")
        client = answer.get("new_client_id") or client
        if answer.get("new_challenge_url"):
            show(answer["new_challenge_url"])
        if answer.get("had_remote_interaction"):
            status("Now confirm the login on your phone")


def _library(steam_id, token):
    """{AppID: [name, minutes]} of the games that only others in the family own."""
    group = _ask("IFamilyGroupsService/GetFamilyGroupForUser", {"steamid": steam_id}, token)
    if not int(group.get("family_groupid") or 0):
        raise ToolError("This account is not in a Steam family.")
    found = _ask("IFamilyGroupsService/GetSharedLibraryApps", {
        "family_groupid": group["family_groupid"], "steamid": steam_id, "include_own": "true",
    }, token).get("apps")
    if not found:
        raise ToolError("Steam returned an empty family library.")
    return {app["appid"]: [app.get("name") or f"AppID {app['appid']}", app.get("rt_playtime", 0)]
            for app in found
            if steam_id not in app.get("owner_steamids", []) and not app.get("exclude_reason")}


def read(steam_id, stop, show, status, log):
    """Log in, read and save the family library. The number of games, or None after Stop."""
    login = _login(stop, show, status)
    if login is None:
        return None
    try:
        if stop.is_set():
            return None
        if _account(login["refresh_token"]) != steam_id:
            raise ToolError("That is not the Steam account from Settings. Nothing was loaded.")
        if not login.get("access_token"):
            raise ToolError("Steam gave no access to the family library.")
        status("Reading the family library")
        asked = time.time()
        games = _library(steam_id, login["access_token"])
    finally:
        try:
            _ask("IAuthenticationService/RevokeToken",
                 {"token": login["refresh_token"], "revoke_action": 1},
                 login.get("access_token"), post=True)
            log("The login was used once and has been ended.")
        except ToolError:
            log("The login could not be ended. Remove the device \"Antlia\" in Steam under "
                "Settings, Security.")
    try:
        save(steam_id, asked, games)
    except OSError as error:
        raise ToolError(f"The family library could not be saved: {error}")
    return len(games)
