"""Compose the README images from Antlia's real panels, lit by Antlia's own fire.

The games, playtimes and unlocked achievements are made up, and your settings are not read.
The cover art comes from the Steam client on this computer. The names and pictures of the
achievements are public and come from Steam's servers, without an account. Run from the
project folder:
QT_QPA_PLATFORM=offscreen python3 -B docs/images/source/compose.py

Adapted from diino54/Vela, MIT licensed. See assets/VELA-LICENSE.txt.
"""

import os
import sys
import tempfile
import time
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
sys.path.insert(0, str(ROOT))
os.environ["QT_SCALE_FACTOR"] = "2"  # the panels are captured at twice their size

from PySide6.QtCore import QPointF, QRectF, QSettings, QSize, Qt
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

from achievements import API, Achievement
from gui.entrance import snapshot
from gui.icons import SHAPES
from gui.light import pale, render_light
from gui.window import AntliaWindow
from web_api import _api_get

OUT = SOURCE.parent
WIDTH = 1200  # canvas units; GitHub shows about 900 px
SCALE = 1.5
TEXT, BODY, LINK = "#f8f3ee", "#ebe4dc", "#ffcf9e"
GAMES = {
    1086940: ("Baldur's Gate 3", 7825), 268910: ("Cuphead", 790), 1091500: ("Cyberpunk 2077", 5230),
    548430: ("Deep Rock Galactic", 3300), 1245620: ("ELDEN RING", 12262), 220: ("Half-Life 2", 845),
    367520: ("Hollow Knight", 2410), 550: ("Left 4 Dead 2", 3940), 620: ("Portal 2", 1105),
    1174180: ("Red Dead Redemption 2", 6480), 413150: ("Stardew Valley", 4275),
    105600: ("Terraria", 7360), 292030: ("The Witcher 3: Wild Hunt", 9000), 892970: ("Valheim", 1860),
}
PORTAL, ELDEN = 620, 1245620


# ---- the app ----
def settle(seconds=0.6):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        QApplication.processEvents()


def open_window(size, games):
    """The real window with made-up games. Without an account it never goes online."""
    store = os.path.join(tempfile.mkdtemp(), "window.ini")
    window = AntliaWindow(cfg={}, settings=QSettings(store, QSettings.IniFormat))
    window.setMinimumSize(1, 1)  # zero would bring back the minimum of the layout
    window.resize(*size)
    window.show()
    window._loaded({appid: GAMES[appid] for appid in games})
    settle(1.4)  # the opening animation
    window.dock.status.say("Playtimes are up to date")
    return window


def choose(window, appid, target=""):
    window.center.list.setCurrentIndex(window.games.index_of(appid))
    window.game.target.setText(target)
    settle()


def achieve(window, appid, count):
    """Show the game's real achievements, with the most common ones unlocked."""
    known = _api_get(f"{API}IPlayerService/GetGameAchievements/v1/?appid={appid}&language=english")
    known = sorted(known["response"]["achievements"],
                   key=lambda one: -float(one["player_percent_unlocked"]))
    panel = window.achievements
    panel.creds = ("made", "up")  # nothing is asked, because the answer is already here
    panel.games[appid] = [
        Achievement(appid, one["internal_name"], one["localized_name"], one["localized_desc"],
                    float(one["player_percent_unlocked"]), at < count, count - at if at < count else 0,
                    one["icon"], one["icon_gray"])
        for at, one in enumerate(known)
    ]


def idle(window, appid, added, total):
    """Show a session without starting one."""
    window.tasks.kind = "idle"
    window._set_busy(True)
    window._idling(appid, added, total)
    window._progress(100 * added / total)
    settle(1.2)


def rest(window, text):
    window.games.set_running(None)
    window.tasks.kind = None
    window._set_busy(False)
    window.dock.status.set_progress(None)
    window.dock.status.say(text)
    window._show_game()
    settle(1.2)


def pane(widget):
    """A panel on transparency, so it takes the light of the picture it is put in."""
    return snapshot(widget).toImage()


# ---- the pictures ----
def rounded(rect, radius):
    path = QPainterPath()
    path.addRoundedRect(QRectF(rect), radius, radius)
    return path


def tint(color, alpha):
    color = QColor(color)
    color.setAlpha(alpha)
    return color


class Room:
    """One canvas in the light of the fire below `stage`."""

    def __init__(self, height, stage):
        self.height = height
        self.image = QImage(round(WIDTH * SCALE), round(height * SCALE), QImage.Format_ARGB32)
        self.image.fill(Qt.transparent)
        self.painter = painter = QPainter(self.image)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        painter.scale(SCALE, SCALE)
        painter.setClipPath(rounded(QRectF(0, 0, WIDTH, height), 22))
        stage = QRectF(stage)
        lamp = QPointF(stage.center().x(), stage.top() + stage.height() * 0.96)
        painter.drawPixmap(0, 0, render_light(True, QSize(WIDTH, height), stage, lamp, SCALE))

    def put(self, image, x, y, width):
        """Place a captured panel; returns the y below it."""
        height = image.height() * width / image.width()
        size = (QRectF(0, 0, width, height).size() * SCALE).toSize()
        part = image.scaled(size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        part.setDevicePixelRatio(1)
        self.painter.drawImage(QRectF(x, y, width, height), part)
        return y + height

    def text(self, x, baseline, text, size, color=TEXT, weight=QFont.DemiBold, spacing=0.0):
        font = QFont("Noto Sans")
        font.setPixelSize(size)
        font.setWeight(weight)
        font.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
        path = QPainterPath()
        path.addText(QPointF(x, baseline), font, text)
        self.painter.fillPath(path, QColor(color))

    def save(self, name):
        fade = QLinearGradient(0, 0, 0, self.height)
        fade.setColorAt(0, tint(pale(True), 60))
        fade.setColorAt(1, tint(pale(True), 110))
        self.painter.setPen(QPen(fade, 1))
        self.painter.setBrush(Qt.NoBrush)
        self.painter.drawPath(rounded(QRectF(0.5, 0.5, WIDTH - 1, self.height - 1), 22))
        self.painter.end()
        publish(self.image, name)


def publish(image, name):
    path = OUT / f"{name}.webp"
    assert image.save(str(path), "webp", 90), path
    print(name, f"{image.width()}x{image.height()}", path.stat().st_size // 1024, "KiB")


def hero(window):
    choose(window, PORTAL)
    idle(window, PORTAL, 50, 95)
    center, dock = pane(window.center), pane(window.dock)
    room = Room(500, QRectF(500, 34, 660, 432))
    logo = QSvgRenderer(str(ROOT / "assets/antlia.svg"))
    logo.render(room.painter, QRectF(60, 84, 74, 74))
    room.text(55, 262, "Antlia", 104, weight=QFont.Bold, spacing=-2.5)
    room.text(60, 324, "Your playtime,", 34, BODY)
    room.text(60, 368, "your number.", 34, BODY)
    room.text(60, 420, "Playtime and cloud files for Steam", 20, LINK, QFont.Normal)
    below = room.put(center, 500, 32, 660)
    room.put(dock, 500, below + 16, 660)
    room.save("hero")
    rest(window, "Ready")


def main_window():
    window = open_window((1400, 780), GAMES)
    achieve(window, PORTAL, 7)
    choose(window, PORTAL, "20h")
    settle(3)  # the pictures of the achievements
    idle(window, PORTAL, 50, 95)
    image = window.grab().toImage().scaledToWidth(1800, Qt.SmoothTransformation)
    result = QImage(image.size(), QImage.Format_ARGB32)
    result.setDevicePixelRatio(1)
    image.setDevicePixelRatio(1)
    result.fill(Qt.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setClipPath(rounded(QRectF(result.rect()), 24))
    painter.drawImage(0, 0, image)
    painter.end()
    publish(result, "main-window")
    rest(window, "Ready")
    window.hide()


def playtime(window):
    choose(window, PORTAL, "20h")
    panel = pane(window.game)
    pills = []
    for added in (12, 71, 95):
        idle(window, PORTAL, added, 95)
        pills.append(pane(window.dock))
    rest(window, "Steam confirmed 20\u00a0h")
    pills.append(pane(window.dock))
    width = 300
    height = panel.height() * width / panel.width()
    room = Room(round(height) + 56, QRectF(356, 28, 816, height))
    room.put(panel, 28, 28, width)
    tall = pills[0].height() * 816 / pills[0].width()
    gap = (height - 4 * tall) / 3
    for index, pill in enumerate(pills):
        room.put(pill, 356, 28 + index * (tall + gap), 816)
    room.save("playtime")


def cloud(window):
    choose(window, PORTAL)
    names = ["save/autosave.sav", "save/chapter_5.sav", "cfg/settings.cfg"]
    window.cloud.show_files(PORTAL, (3, 412.5, names))
    settle()
    panel = pane(window.cloud).copy(0, 0, window.cloud.width() * 2, window.cloud.height() * 2)
    window.ask_delete(PORTAL, 3)
    settle(0.8)
    dialog = window.dialog
    dialog.answer.setText("YES")
    dialog.setFocus()
    settle(0.3)
    sheet = pane(dialog.pane)
    dialog.dismiss()
    settle(0.6)
    height = 380
    left = panel.width() * height / panel.height()
    room = Room(height + 56, QRectF(28 + left, 28, 1144 - left, height))
    room.put(panel, 28, 28, left)
    wide = 620
    tall = sheet.height() * wide / sheet.width()
    space = 1200 - 28 - left
    room.put(sheet, 28 + left + (space - wide) / 2, 28 + (height - tall) / 2, wide)
    room.save("cloud-files")


def auto_cloud(window):
    window.tasks.kind = "auto"
    window._set_busy(True)
    pills = []
    for text in ("Start ELDEN RING in Steam", "ELDEN RING is loading, keep it open",
                 "Now close ELDEN RING"):
        window.dock.status.say(text)
        settle(0.2)
        pills.append(pane(window.dock))
    rest(window, "Steam deleted all 3 files from the cloud")
    pills.append(pane(window.dock))
    tall = pills[0].height() * 562 / pills[0].width()
    room = Room(round(2 * tall + 20 + 56), QRectF(28, 0, 1144, 2 * tall + 40))
    for index, pill in enumerate(pills):
        room.put(pill, 28 + index % 2 * 582, 28 + index // 2 * (tall + 20), 562)
    room.save("auto-cloud")


# ---- buttons and icons ----
GLASS = """<defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="{0}"/><stop offset="1" stop-color="{1}"/></linearGradient>
<linearGradient id="e" x2="0" y2="1"><stop stop-color="{2}"/><stop offset="1" stop-color="{3}"/></linearGradient></defs>"""
DARK = ("#352a22", "#1a1410", "#8d7a69", "#4a3d33")
COPPER = ("#bd620f", "#a5530a", "#f0a663", "#cf7a2c")
DRAWN = {
    "download": '<path d="M12 4v11m-4-4 4 4 4-4M4 19h16"/>',
    "key": '<circle cx="8" cy="15.5" r="4"/><path d="m11 12.5 8-8M15.5 8l3 3"/>',
    "clock": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3.5 2"/>',
    "cloud": '<path d="M7 18.5a4.5 4.5 0 0 1-.6-8.95A6 6 0 0 1 18 8.6a5 5 0 0 1-.5 9.9Z"/>',
    "sync": '<path d="M20 11a8 8 0 0 0-14-4L4 9m0-5v5h5M4 13a8 8 0 0 0 14 4l2-2m0 5v-5h-5"/>',
    "page": '<path d="M6 3.5h8l4 4v13H6ZM14 3.5v4h4M9 12h6M9 16h6"/>',
}


def line(name, x, y, side):
    shape = DRAWN.get(name) or SHAPES[name]
    return (
        f'<svg x="{x}" y="{y}" width="{side}" height="{side}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{TEXT}" stroke-width="{36 / side:.2f}" stroke-linecap="round" '
        f'stroke-linejoin="round">{shape}</svg>'
    )


def outline(path):
    """Text as shapes, so a button looks the same without the font."""
    data, index = [], 0
    while index < path.elementCount():
        item = path.elementAt(index)
        if item.isMoveTo() or item.isLineTo():
            data.append(f"{'M' if item.isMoveTo() else 'L'}{item.x:.1f} {item.y:.1f}")
            index += 1
        else:
            points = [path.elementAt(index + step) for step in range(3)]
            data.append("C" + " ".join(f"{point.x:.1f} {point.y:.1f}" for point in points))
            index += 3
    return "".join(data)


def vector(name, title, width, height, radius, colors, body):
    (OUT / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img"><title>{title}</title>{GLASS.format(*colors)}'
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="{radius}" '
        f'fill="url(#g)" stroke="url(#e)"/>{body}</svg>\n'
    )


def button(name, title, icon, colors=DARK):
    font = QFont("Noto Sans")
    font.setPixelSize(16)
    font.setWeight(QFont.DemiBold)
    path = QPainterPath()
    path.addText(QPointF(46, 27.5), font, title)
    width = round(path.boundingRect().right() + 22)
    body = f'{line(icon, 18, 12, 20)}<path fill="#fff" d="{outline(path)}"/>'
    vector(name, title, width, 44, 21.5, colors, body)


def tile(name, title, icon):
    vector(name, title, 40, 40, 10, DARK, line(icon, 9, 9, 22))


if __name__ == "__main__":
    app = QApplication([])
    app.setStyle("Fusion")
    small = open_window((906, 424), (268910, ELDEN, 367520, PORTAL))
    hero(small)
    small.resize(1046, 700)
    settle()
    playtime(small)
    cloud(small)
    small.resize(860, 700)
    settle()
    auto_cloud(small)
    small.hide()
    main_window()
    button("nav-install", "Install", "download", COPPER)
    button("nav-start", "First start", "key")
    button("nav-features", "Features", "game")
    button("nav-docs", "Documentation", "page")
    tile("icon-playtime", "Playtime", "clock")
    tile("icon-cloud", "Cloud files", "cloud")
    tile("icon-auto-cloud", "Auto-Cloud", "sync")
    sys.stdout.flush()
    os._exit(0)  # nothing to save or to wait for
