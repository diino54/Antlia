"""Steam Web API: game list and playtime."""
import json
import urllib.error
import urllib.parse
import urllib.request

import family
from errors import AuthError, ToolError

SHARED_TAG = " [family/recent]"


def _api_get(url):
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise AuthError(f"The API rejected the key (HTTP {e.code}). Check your API key.")
        raise ToolError(f"Steam API error: HTTP {e.code}")
    except Exception as e:
        raise ToolError(f"Can't reach the Steam API: {e}")


def fetch_games(api_key, steam_id):
    """Owned games with playtime in minutes (Steam Web API), plus games from the
    'recently played' list that you don't own (family-shared games you played in the
    last two weeks) and from the saved family library. The latter are marked with
    "_shared": True."""
    base = "https://api.steampowered.com/IPlayerService/"
    qs = urllib.parse.urlencode({
        "key": api_key, "steamid": steam_id, "include_appinfo": 1,
        "include_played_free_games": 1, "format": "json",
    })
    data = _api_get(f"{base}GetOwnedGames/v1/?{qs}")
    games = data.get("response", {}).get("games")
    if games is None:
        raise ToolError("The API returned no game list. Check the SteamID and make sure "
                        "'Game details' is Public in your profile privacy settings.")
    owned = {g["appid"] for g in games}
    recent = None
    try:        # best effort: a failure here must not break the owned list
        rq = urllib.parse.urlencode({"key": api_key, "steamid": steam_id, "count": 0,
                                     "format": "json"})
        answer = _api_get(f"{base}GetRecentlyPlayedGames/v1/?{rq}")
        recent = answer.get("response", {}).get("games", [])
    except ToolError:
        pass
    games += [dict(g, _shared=True) for g in recent or [] if g["appid"] not in owned]
    return games + family.missing_games(steam_id, owned, recent)


def games_to_dict(games):
    out = {}
    for g in games:
        name = g.get("name", f"AppID {g['appid']}")
        if g.get("_shared"):
            name += SHARED_TAG
        out[g["appid"]] = (name, g.get("playtime_forever", 0))
    return out


def get_playtime(api_key, steam_id, appid):
    for g in fetch_games(api_key, steam_id):
        if g["appid"] == appid:
            if g.get("_stale"):        # adding to an old playtime would overshoot the target
                raise ToolError("Steam doesn't show the current playtime of this family game. Try "
                                "again, and if that doesn't help, load the family library again.")
            return g.get("playtime_forever", 0)
    return None
