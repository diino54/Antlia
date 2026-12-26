<p align="center">
  <img src="docs/images/hero.webp" width="100%" alt="Antlia: your playtime, your number. Playtime and cloud files for Steam, beside a game list in which Portal 2 is being idled, 50 minutes of 1 hour 35 minutes.">
</p>

<p align="center">
  <b>Antlia is a small desktop app for your Steam playtimes and cloud files.</b><br>
  Raise a game to the exact playtime you want without installing it,
  and clear out old Steam Cloud saves, all from one window.
</p>

<p align="center">
  <a href="#install"><img src="docs/images/nav-install.svg" height="44" alt="Install"></a>
  <a href="#first-start"><img src="docs/images/nav-start.svg" height="44" alt="First start"></a>
  <a href="#what-you-can-do"><img src="docs/images/nav-features.svg" height="44" alt="Features"></a>
  <a href="#documentation"><img src="docs/images/nav-docs.svg" height="44" alt="Documentation"></a>
</p>

<p align="center">
  <img src="docs/images/main-window.webp" width="100%" alt="Antlia main window: the achievements of Portal 2 on the left, the library with cover art and playtimes in the middle, the selected game and Steam Cloud on the right, and a bar with progress and Stop below">
</p>

<p align="center">
  The fire below the list lights the whole window. It flares up while a game is idling.
</p>

## Install

You need Linux with the Steam client, Python 3.10 or newer and PySide6 6.6 or newer.
On Fedora:

```bash
sudo dnf install python3-pyside6
```

On other systems, use `pip install PySide6`. Then:

```bash
git clone https://github.com/diino54/Antlia.git
cd Antlia
python3 main.py
```

The code also covers Windows and macOS, but nobody has tested it there yet.

## First start

Antlia asks for two things and keeps them on your computer:

1. A **Web API key** from [steamcommunity.com/dev/apikey](https://steamcommunity.com/dev/apikey). The domain can be `localhost`.
2. Your **SteamID64**, 17 digits. Look it up at [steamid.io](https://steamid.io).

> [!IMPORTANT]
> Set **Game details** to **Public** in your Steam profile's privacy settings.
> Otherwise Steam returns no games. Keep Steam running and logged in while you use Antlia.

## What you can do

### <img src="docs/images/icon-playtime.svg" width="32" align="top" alt=""> Raise a game to the playtime you want

<p align="center">
  <img src="docs/images/playtime.webp" width="100%" alt="Portal 2 with 18 h 25 min played and a target of 20h, beside the bar in four states: 12 minutes in, 1 h 11 min in, waiting for Steam, and Steam confirmed 20 h">
</p>

Choose a game, type the total such as `20h` or `50h30m`, and the button tells you how much
will be added. **Stop** ends the session at any time and keeps the minutes so far. At the end
Antlia waits until Steam itself reports the new playtime.

> [!WARNING]
> Added playtime cannot be taken back. Leave games with VAC alone, such as Counter-Strike 2,
> Dota 2 or Team Fortress 2.

### See and change achievements

Select a game to see its achievements, mark the ones to unlock or lock, and save them with
one button. With no game selected, Antlia sums up your whole account: the rarest
achievements you have and the games closest to completion. See [Usage](docs/USAGE.md#achievements).

### <img src="docs/images/icon-cloud.svg" width="32" align="top" alt=""> Clear out Steam Cloud

<p align="center">
  <img src="docs/images/cloud-files.webp" width="100%" alt="Steam Cloud panel listing 3 files, beside the question Delete 3 cloud files? with YES typed in">
</p>

Preview what a game keeps in the cloud, then delete it. Nothing goes without a preview and
a typed **YES**. Antlia keeps no copy, so deleted files are gone for good.

### <img src="docs/images/icon-auto-cloud.svg" width="32" align="top" alt=""> Delete Auto-Cloud saves too

<p align="center">
  <img src="docs/images/auto-cloud.webp" width="100%" alt="The bar in four steps: Start ELDEN RING in Steam, ELDEN RING is loading, keep it open, Now close ELDEN RING, Steam deleted all 3 files from the cloud">
</p>

Some saves are copied to the cloud by Steam itself, which removes them only if they disappear
while the game runs. Start the game when Antlia asks, close it when Antlia says so, and Steam
does the rest. This works on Linux.

### And also

- **Nothing to download:** a game does not have to be installed to gain playtime.
- **Your whole library:** search by name or AppID, sort by playtime, with the covers Steam already has on disk.
- **Your family's games:** load your Steam family's library by scanning a QR code with the Steam app. See [Usage](docs/USAGE.md#family-library).
- **A full record:** **Activity** lists everything Antlia did, ready to copy.

## Update or uninstall

To update, run this in the `Antlia` folder, then restart Antlia:

```bash
git pull
```

To uninstall, delete the folder. Your API key and SteamID64 are in `~/.steam_toolkit.json`, and
the family library is in `~/.steam_toolkit_family.json`, so delete those files too.

## Documentation

| Guide | What's inside |
| --- | --- |
| [Usage](docs/USAGE.md) | Target formats, shortcuts, error messages and the settings file |
| [Architecture](docs/ARCHITECTURE.md) | Modules, sessions and how cloud files are deleted |
| [Visual design](DESIGN.md) | Colors, light, geometry and motion |

## About

This whole app is 100% vibe-coded with AI. I have no damn clue what's going on
in the code, but it runs, it looks good and it does its job for me 👍

## License

Antlia is released under the [MIT License](LICENSE). It belongs to one family with
[Vela](https://github.com/diino54/Vela) and [Lyra](https://github.com/diino54/Lyra), and parts of its
interface are derived from Vela, also [MIT licensed](assets/VELA-LICENSE.txt). Antlia is not
affiliated with Valve.
