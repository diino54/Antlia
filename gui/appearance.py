"""Antlia's palette and control styling.

Derived from diino54/Vela, MIT licensed. See assets/VELA-LICENSE.txt.

Neutral fills are white or black at low alpha, so every control takes the light
behind its glass (light.py, design.py). One copper marks what is switched on,
selected or primary. Vela's accent is blue and Lyra's violet; copper is Antlia's.
"""

from pathlib import Path

from PySide6.QtGui import QColor, QFont, QPalette

ASSETS = Path(__file__).resolve().parent.parent / "assets"
TOKENS = {
    "TEXT": "#f8f3ee",
    "BODY": "#ebe4dc",
    "QUIET": "#c8bcb0",
    "OFF": "#9d9186",
    "ACCENT": "#b45c0d",  # white text on it stays above 4.5:1
    "ACCENT_EDGE": "#ec9a50",
    "ACCENT_DOWN": "#8f4708",
    "FOCUS": "#ffc488",
    "ACTIVE": "#ffcf9e",
    "ERROR": "#ffa3a3",
    "DANGER": "#b8383d",
    "DANGER_EDGE": "#e2777b",
    "DANGER_DOWN": "#8f2a2e",
    "SURFACE": "#221a15",  # opaque tooltips and menus
    "POPUP_EDGE": "#55453a",
    "WELL": "rgba(8, 5, 3, 118)",
    "WELL_HOVER": "rgba(8, 5, 3, 78)",
    "RAISED": "rgba(255, 255, 255, 24)",
    "FAINT": "rgba(255, 255, 255, 12)",
    "EDGE": "rgba(255, 255, 255, 34)",
    "EDGE_HOVER": "rgba(255, 255, 255, 70)",
    "THUMB": "rgba(255, 255, 255, 46)",
}


def apply_appearance(window):
    palette = window.palette()
    for role, color in (
        (QPalette.Window, "#110d0b"),
        (QPalette.Base, TOKENS["SURFACE"]),
        (QPalette.Button, TOKENS["SURFACE"]),
        (QPalette.Text, TOKENS["TEXT"]),
        (QPalette.WindowText, TOKENS["TEXT"]),
        (QPalette.ButtonText, TOKENS["TEXT"]),
        (QPalette.PlaceholderText, TOKENS["QUIET"]),
        (QPalette.Highlight, TOKENS["ACCENT"]),
        (QPalette.HighlightedText, "#ffffff"),
        (QPalette.Link, TOKENS["ACTIVE"]),
        (QPalette.Light, "#66564a"),
        (QPalette.Mid, "#463a31"),
        (QPalette.Dark, "#0a0807"),
    ):
        palette.setColor(role, QColor(color))
    window.setPalette(palette)
    font = QFont("Noto Sans", 10)
    # Colored glyph fringes would fight the light, and differ between live
    # widgets and the transparent images used while something moves.
    font.setStyleStrategy(QFont.StyleStrategy.NoSubpixelAntialias)
    window.setFont(font)
    window.setObjectName("AntliaWindow")
    stylesheet = QSS
    # Longer names first, so names that start alike stay intact.
    for name in sorted(TOKENS, key=len, reverse=True):
        stylesheet = stylesheet.replace(f"@{name}@", TOKENS[name])
    window.setStyleSheet(stylesheet)


def set_state(widget, state):
    """Change a stylesheet state without rebuilding the sheet."""
    if widget.property("state") != state:
        widget.setProperty("state", state)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


QSS = """
    QWidget { font-family: 'Noto Sans'; font-size: 13px; color: @BODY@; }
    QWidget#AntliaWindow, QWidget#clear { background: transparent; }
    QLabel { background: transparent; }
    QToolTip { background: @SURFACE@; color: @TEXT@; border: 1px solid @POPUP_EDGE@; padding: 6px 8px; }

    QLabel#panelTitle { color: @TEXT@; font-size: 16px; font-weight: 600; }
    QLabel#dialogTitle { color: @TEXT@; font-size: 18px; font-weight: 600; }
    QLabel#sectionTitle { color: @QUIET@; font-size: 12px; font-weight: 600; }
    QLabel#gameName, QLabel#stateTitle { color: @TEXT@; font-size: 15px; font-weight: 600; }
    QLabel#fact { color: @QUIET@; }
    QLabel#value { color: @TEXT@; font-weight: 600; }
    QLabel#meta { color: @QUIET@; font-size: 12px; }
    QLabel#meta[state="error"] { color: @ERROR@; font-size: 12px; }

    QPushButton { min-height: 34px; padding: 0 12px; border-radius: 9px;
        background: @RAISED@; border: 1px solid @EDGE@; color: @TEXT@; outline: none; }
    QPushButton:pressed { background: @FAINT@; }
    QPushButton:disabled { background: @FAINT@; border-color: transparent; color: @OFF@; }
    QPushButton#primary { background: @ACCENT@; border-color: @ACCENT_EDGE@; color: #ffffff; font-weight: 600; }
    QPushButton#primary:pressed { background: @ACCENT_DOWN@; border-color: @ACCENT_DOWN@; }
    QPushButton#danger { background: @DANGER@; border-color: @DANGER_EDGE@; color: #ffffff; font-weight: 600; }
    QPushButton#danger:pressed { background: @DANGER_DOWN@; border-color: @DANGER_DOWN@; }
    QPushButton#primary:disabled, QPushButton#danger:disabled { background: @FAINT@;
        border-color: transparent; color: @OFF@; font-weight: 400; }
    QPushButton#iconButton { padding: 0; }
    QPushButton#quiet { min-height: 0; padding: 0; background: transparent; border: none; border-radius: 8px; }
    QPushButton#dockTool { min-height: 0; padding: 0; background: transparent; border: none; border-radius: 20px; }
    QPushButton#dockTool:checked { background: @RAISED@; }
    QPushButton#dockStop { min-height: 38px; padding: 0 18px 0 14px; border-radius: 20px; }
    QPushButton#columnHead { min-height: 0; padding: 0 10px; text-align: left; border: none; border-radius: 6px; background: transparent;
        color: @QUIET@; font-size: 12px; font-weight: 600; }
    QPushButton#columnHead:hover, QPushButton#columnHead:checked { color: @TEXT@; }
    QPushButton#filter { min-height: 28px; padding: 0 10px; border: none; border-radius: 8px; background: transparent;
        color: @QUIET@; font-size: 12px; font-weight: 600; }
    QPushButton#filter:hover { color: @TEXT@; }
    QPushButton#filter:checked { color: @TEXT@; background: @RAISED@; }

    QLineEdit { background: @WELL@; color: @TEXT@; min-height: 34px;
        border: 1px solid @EDGE@; border-radius: 9px; padding: 0 11px;
        selection-background-color: @ACCENT@; selection-color: #ffffff; }
    QLineEdit#search { padding-left: 3px; }  /* Qt adds room around the icon */
    QLineEdit:hover { background: @WELL_HOVER@; border-color: @EDGE_HOVER@; }
    QLineEdit:focus { border-color: @FOCUS@; }
    QLineEdit[state="error"] { border-color: @DANGER_EDGE@; }
    QLineEdit:disabled { background: @FAINT@; border-color: transparent; color: @OFF@; }

    QScrollArea, QListView, QPlainTextEdit { border: none; background: transparent; outline: none; }
    QPlainTextEdit { selection-background-color: @ACCENT@; selection-color: #ffffff; }
    QScrollBar:vertical { width: 10px; margin: 2px 2px 2px 2px; background: transparent; }
    QScrollBar::handle:vertical { min-height: 36px; border-radius: 3px; background: @THUMB@; }
    QScrollBar::handle:vertical:hover { background: @EDGE_HOVER@; }
    QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
    QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

    /* The right-click menu of text fields. */
    QMenu { background: @SURFACE@; color: @TEXT@; border: 1px solid @POPUP_EDGE@; padding: 5px; }
    QMenu::item { padding: 6px 14px; border-radius: 6px; }
    QMenu::item:selected { background: #453529; }
    QMenu::item:disabled { color: @OFF@; }
"""
