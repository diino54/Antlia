"""The Steam account: Web API key and SteamID64."""

import re

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLineEdit

from constants import CONFIG_PATH
from .appearance import set_state
from .dialog import Dialog
from .parts import button, icon_button, label

KEY_PAGE = "https://steamcommunity.com/dev/apikey"
ID_PAGE = "https://steamid.io"


class SettingsDialog(Dialog):
    saved = Signal(str, str)
    width_limit = 520

    def __init__(self, window, key, steam_id, reason=""):
        super().__init__(window, "Settings")
        self.body.addWidget(label(
            reason or "Antlia reads your playtimes with your own Steam Web API key.",
            "plain", wrap=True,
        ))
        self.body.addSpacing(20)
        self.body.addWidget(label("Web API key", "sectionTitle"))
        self.body.addSpacing(8)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.key = QLineEdit(key)
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setAccessibleName("Web API key")
        row.addWidget(self.key, 1)
        self.eye = icon_button("eye", "Show the key")
        self.eye.setCheckable(True)
        self.eye.toggled.connect(self._show_key)
        row.addWidget(self.eye)
        self.body.addLayout(row)
        self.body.addSpacing(6)
        self.key_hint = self._help(
            f"Get one at {self._link(KEY_PAGE)}. The domain can be localhost."
        )
        self.body.addSpacing(18)
        self.body.addWidget(label("SteamID64", "sectionTitle"))
        self.body.addSpacing(8)
        self.steam_id = QLineEdit(steam_id)
        self.steam_id.setPlaceholderText("7656119…")
        self.steam_id.setAccessibleName("SteamID64")
        self.body.addWidget(self.steam_id)
        self.body.addSpacing(6)
        self.id_text = f"17 digits. Look it up at {self._link(ID_PAGE)}."
        self.id_hint = self._help(self.id_text)
        self.body.addSpacing(18)
        self._help(
            "In your Steam profile's privacy settings, Game details has to be Public. "
            f"Both values are saved as plain text in {CONFIG_PATH}."
        )
        self.body.addSpacing(22)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch()
        buttons.addWidget(button("Cancel", action=self.dismiss))
        buttons.addWidget(button("Save", "primary", action=self._save))
        self.body.addLayout(buttons)
        for field in (self.key, self.steam_id):
            field.textChanged.connect(self._clear_errors)
            field.returnPressed.connect(self._save)
        self.first = self.steam_id if key and not steam_id else self.key

    def _help(self, text):
        hint = label(text, "meta", wrap=True)
        hint.setOpenExternalLinks(True)
        self.body.addWidget(hint)
        return hint

    @staticmethod
    def _link(address):
        return f'<a href="{address}" style="color:#ffcf9e">{address.removeprefix("https://")}</a>'

    def _show_key(self, on):
        self.key.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password)
        self.eye.setToolTip("Hide the key" if on else "Show the key")

    def _clear_errors(self, *_):
        for field in (self.key, self.steam_id):
            set_state(field, "")
        set_state(self.id_hint, "")
        self.id_hint.setText(self.id_text)

    def _save(self):
        key, steam_id = self.key.text().strip(), self.steam_id.text().strip()
        good_id = re.fullmatch(r"\d{17}", steam_id)
        set_state(self.key, "" if key else "error")
        if not good_id:
            set_state(self.steam_id, "error")
            set_state(self.id_hint, "error")
            self.id_hint.setText("This has to be exactly 17 digits, usually 7656119 and ten more.")
        if not key:
            self.key.setFocus()
        elif not good_id:
            self.steam_id.setFocus()
        else:
            self.saved.emit(key, steam_id)
            self.dismiss()
