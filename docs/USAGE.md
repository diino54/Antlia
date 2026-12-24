# Usage

Everything the [README](../README.md) leaves out: what you can type, shortcuts, messages and the settings file.

## Target playtime

Type the total the game should show, not the time to add.

| You type | Antlia reads |
| :-- | :-- |
| `90` or `90m` | 90 minutes |
| `17h` | 17 hours |
| `50h30m` | 50 hours 30 minutes |

## Family library

With a Web API key alone, Steam names only your own games and those you played in the last two weeks. To see every game your Steam family shares with you:

1. Press **Load family library**, the last button above the list.
2. Scan the code in the Steam app on your phone, under Steam Guard, and confirm. Use the account from Settings.

Antlia uses this login once, ends it, and never writes it to disk. Only the list of games is kept. Load it again when your family gets new games.

A family game can be idled only while a copy of it is free. If Antlia has not been opened for about two weeks, it asks you to load the library again before it idles a family game you have not played lately, because its playtime may have changed.

## Achievements

The left panel shows the achievements of the selected game. Click a row to mark it, or use the box above the list to mark everything shown. Nothing changes until you press the button below, which says how many it will unlock or lock.

- **Unlocking** sets the date to today. Friends may see it in their activity.
- **Locking** makes Steam forget when you earned the achievement. Antlia asks first, because the date cannot be brought back.
- **A padlock** means that only the game's own server can change this one. Antlia knows this once Steam has saved the game's list on your computer; otherwise Steam refuses the change and Antlia tells you.
- While Antlia saves, Steam shows you in the game for a few seconds. The game does not have to be installed.
- Percentages are the share of all players who have the achievement.

With no game selected, the panel sums up your whole account. To deselect a game, click it again, press <kbd>Esc</kbd> in the list, or use the cross next to **Selected game**.

In a window narrower than 1160 pixels, the panel opens from the trophy button in the bar.

## Shortcuts

| Shortcut | Action |
| :-- | :-- |
| <kbd>Ctrl</kbd>+<kbd>F</kbd> | Search |
| <kbd>F5</kbd> | Refresh playtimes |
| <kbd>Enter</kbd> in a field | Start idling, or preview files |
| <kbd>Space</kbd> | Mark an achievement |
| <kbd>Esc</kbd> | Close a dialog, or deselect the game |
| <kbd>Ctrl</kbd>+<kbd>Q</kbd> | Quit |

## Troubleshooting

**Activity**, the first button in the bar below the list, shows everything Antlia did, with a button to copy it.

| Message | What to do |
| :-- | :-- |
| Can't connect to Steam. Is it running? | Start Steam and log in. |
| Steam refused the connection | Check that the game is on your account. A game borrowed from your Steam family appears to be refused while every copy is in use. |
| The API rejected the key | Check the Web API key in Settings. |
| The API returned no game list | Check the SteamID64, and make **Game details** public in your Steam privacy settings. |
| Couldn't find a working steamclient | Start Steam once so it finishes installing. For an unusual install, see `lib` below. |
| Steam doesn't show the current playtime of this family game | Try again. If it stays, load the family library again. |
| The login could not be ended | In Steam's settings, under Security, remove the device named Antlia. |
| Steam did not show your achievements | Make **Game details** public in your Steam privacy settings. |
| Steam changed only some achievements | The others can be changed only by the game itself. They stay marked. |
| No files found | The game keeps nothing in the cloud, or it uses Auto-Cloud and has not synced on this computer. |

## Settings file

Settings are in `~/.steam_toolkit.json`, as plain text that only your user can read. Treat the file like a password, because it holds your API key.

| Key | Meaning |
| :-- | :-- |
| `api_key` | Steam Web API key |
| `steam_id` | SteamID64 |
| `lib` | Optional path to Steam's own library (`steamclient.so`), if Antlia cannot find it. There is no field for it in the window. |

The family library is in `~/.steam_toolkit_family.json`: names, AppIDs and playtimes, no login.

Other keys in the settings file are left over from older versions and ignored.
