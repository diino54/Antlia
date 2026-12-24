# Architecture

Antlia is plain Python with PySide6 as its only dependency. Start it with `python3 main.py`; there is no build step.

## Modules

### Logic, without any GUI

| File | Role |
| :-- | :-- |
| `main.py` | Entry point. Opens the window, or becomes a worker when called with `--idle-worker`, `--cloud-worker` or `--achievement-worker` |
| `engine.py` | Every task: refresh, idle, cloud preview and deletion, Auto-Cloud deletion, changing achievements. Reports through callbacks |
| `workers.py` | What a worker process does: idle for a number of minutes, list and delete cloud files, or change achievements |
| `steam_client.py` | Finds the Steam client library and opens a session with it through `ctypes` |
| `auto_cloud.py` | Reads Steam's records of Auto-Cloud files, finds the files on the disk and removes them |
| `web_api.py` | Game list and playtimes from the Steam Web API |
| `achievements.py` | Reads the achievements of a game and of the account, and which ones only a server may change |
| `family.py` | QR login, the Steam family library, and the saved list of its games |
| `qr_code.py` | Draws the login address as a QR code, as rows of dark and light |
| `playtime.py` | Reads a target such as `50h30m`, and writes playtimes one way everywhere |
| `config.py`, `constants.py`, `errors.py` | Settings file, waiting times, and errors whose text the user sees |

### The window, in `gui/`

| File | Role |
| :-- | :-- |
| `app.py`, `window.py` | Start of Qt; the main window, which connects panels and tasks |
| `tasks.py` | Runs one engine task at a time in a thread, and turns its log into one final sentence |
| `center.py`, `game_list.py` | Library with search, the list itself, Activity, and the messages shown instead of a list |
| `game_panel.py`, `cloud_panel.py`, `dock.py` | Selected game, Steam Cloud, and the bar with status and Stop |
| `achievements.py`, `achievement_list.py`, `account_view.py` | Left panel: the frame, the checklist of a game, the summary of the account |
| `background.py` | Network work of the left panel, in threads of its own |
| `dialog.py`, `settings_dialog.py`, `family_dialog.py` | Questions, Settings, and the QR code for the family library |
| `appearance.py`, `parts.py`, `icons.py`, `art.py` | Colors and styles, small shared controls, line icons, cover art |
| `design.py`, `light.py`, `animation.py`, `entrance.py`, `motion.py` | Glass, the fire behind it, highlights and focus rings, opening animation, reduced motion |

## An idling session

```mermaid
sequenceDiagram
    participant W as Window
    participant E as Engine (thread)
    participant P as Worker (process)
    participant S as Steam
    W->>E: idle to 20 h
    E->>S: current playtime (Web API)
    E->>P: start with AppID and missing minutes
    P->>S: open a session as this AppID
    P-->>E: progress
    E-->>W: progress
    P->>S: close the session
    E->>S: ask until the new playtime shows (Web API)
    E-->>W: confirmed, or not confirmed yet
```

- **One process per session.** Steam ties an AppID to a process, so each session gets its own.
- **Stop** writes `stop` to the worker's input. A worker that does not end within ten seconds is killed.
- **No orphans.** The worker also ends when that input closes, so a session cannot outlive Antlia, even after a crash.
- **Missing minutes are counted from a fresh answer** of the Web API, not from the list on the screen.
- **An old playtime is never taken for a new one.** The Web API is late, so the engine asks for up to three minutes and otherwise says that Steam has not confirmed it yet.

The interface versions in `steam_client.py` are pinned. Methods are called by their number in the C++ interface, and the numbers hold only for these versions. Do not raise a version without checking every number.

## Achievements

Reading and changing are separate:

- **Reading** uses the Web API in threads of its own, so the panel works while a game idles. The account summary asks `GetTopAchievementsForGames` for up to 100 games at once; it returns every achievement unlocked in them.
- **Changing** is an engine task with a worker, like idling. The worker gets the wanted states as one line of JSON on its input, sets them, and waits for Steam's message that they are stored.
- **Only what Steam confirmed is shown as done.** The worker reads every state again after saving. Whatever Steam put back stays marked in the panel.
- **Protected achievements** carry a permission in `appcache/stats/UserGameStatsSchema_<AppID>.bin`. They cannot be marked.
- The answer to a finished change is applied in the window. The Web API can lag behind and would show the old state.

`STEAMUSERSTATS_INTERFACE_VERSION012` is pinned like the other interfaces.

## Family library

`IFamilyGroupsService` refuses a Web API key, so `family.py` logs in with a QR code. These calls are not documented by Valve and may change.

- **The login stays in memory.** It is revoked after reading, and also when the user cancels just after approving it. Errors never contain the address of a request, because the token is part of it.
- **Only the account from Settings** is accepted.
- **A saved playtime can grow old.** Each refresh compares the list with the games played in the last two weeks. After a gap of more than 13 days, a session could have been missed, so `get_playtime()` refuses to idle from the saved value.

## Cloud files

There are two kinds, and they need different ways:

| | Remote Storage | Auto-Cloud |
| :-- | :-- | :-- |
| Written by | The game, through Steam's API | Steam, which copies files from the disk |
| Listed from | Steam, in a worker | `userdata/<account>/<AppID>/remotecache.vdf` |
| Deleted by | A worker, at once | Steam, when the files disappear while the game runs |
| Systems | All | Linux |

Rules for deleting Auto-Cloud files:

- The game has to be started by Steam. Antlia's own session leaves no launch record, and Steam then ignores missing files.
- Every file must be in its place with the SHA-1 that Steam recorded. Links are refused. One file in doubt stops everything.
- If a file cannot be removed, those already removed are put back.
- No copy is kept afterwards. This is the user's decision.

## Making changes

- All text in the window is English. Playtimes are written with `duration()` and `progress()` from `playtime.py`.
- The engine knows nothing about Qt. Its callbacks arrive in the window as queued signals from `tasks.py`.
- `tasks.py` reads some lines of the log, such as `Deleted: 3/3` and `Playtime after idling: … (1200 min)`, and `engine.py` reads `unlocked: NAME` from the worker. Change those lines in both places.
- A button with other corners than 9 px needs an entry in `CORNERS` in `gui/animation.py`, so its highlight and focus ring follow its shape.
- Colors live in `TOKENS` in `gui/appearance.py`. The reasons behind them are in [DESIGN.md](../DESIGN.md).
- Test on made-up data. Added playtime, deleted cloud files and the dates of locked achievements cannot be brought back.
