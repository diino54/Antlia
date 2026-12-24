"""Lower right: Steam Cloud files of one AppID. Deleting is offered only after a preview."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QVBoxLayout

from auto_cloud import CAN_DELETE
from .appearance import set_state
from .design import FrostedPanel
from .parts import button, count, label

SHOWN = 2


class CloudPanel(FrostedPanel):
    preview = Signal(int)
    delete = Signal(int, int)  # AppID, number of files
    delete_auto = Signal(int, int)

    def __init__(self, light):
        super().__init__(light)
        self.busy = False
        self.seen = None  # (appid, count) of the last successful preview
        self.auto = False  # those are Auto-Cloud files
        panel = QVBoxLayout(self)
        panel.setContentsMargins(19, 17, 19, 19)
        panel.setSpacing(0)
        panel.addWidget(label("Steam Cloud", "panelTitle"))
        panel.addSpacing(14)
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(label("AppID", "sectionTitle"))
        self.appid = QLineEdit()
        self.appid.setValidator(QIntValidator(1, 2147483647, self))
        self.appid.setPlaceholderText("Select or type")
        self.appid.setAccessibleName("AppID for Steam Cloud")
        self.appid.textChanged.connect(self._changed)
        self.appid.returnPressed.connect(self._preview)
        row.addWidget(self.appid, 1)
        panel.addLayout(row)
        panel.addSpacing(8)
        self.preview_button = button("Preview files", action=self._preview)
        panel.addWidget(self.preview_button)
        panel.addSpacing(12)
        self.result = label("", "meta", wrap=True)
        panel.addWidget(self.result)
        self.names = label("", "meta")
        self.names.setTextFormat(Qt.PlainText)
        panel.addSpacing(6)
        panel.addWidget(self.names)
        panel.addSpacing(10)
        self.delete_button = button("Delete files…", "danger", action=self._delete)
        panel.addWidget(self.delete_button)
        panel.addStretch()
        self._changed()

    def number(self):
        text = self.appid.text().strip()
        return int(text) if text.isdigit() and int(text) > 0 else None

    def set_appid(self, appid):
        if self.number() != appid:
            self.appid.setText("" if appid is None else str(appid))

    def forget(self):
        """Deleting needs a new preview."""
        self.seen = None
        self.names.hide()
        self.delete_button.hide()

    def _changed(self, *_):
        self.forget()
        self.say("Files can be deleted after a preview. Deleted cloud files cannot be restored.")
        self.set_busy(self.busy)

    def set_busy(self, busy):
        self.busy = busy
        self.preview_button.setEnabled(not busy and self.number() is not None)
        self.delete_button.setEnabled(not busy and self.seen is not None)

    def say(self, text, state=""):
        set_state(self.result, state)
        self.result.setText(text)

    def show_files(self, appid, found, auto=None):
        """Both are (count, kilobytes, names); `auto` is what only Steam itself manages."""
        if appid != self.number():
            return  # another AppID was typed meanwhile
        files, kilobytes, names = found
        kind = "file"
        self.auto = bool(not files and auto)
        if self.auto:
            files, kilobytes, names = auto
            kind = "Auto-Cloud file"
        self.seen = (appid, files) if files and (CAN_DELETE or not self.auto) else None
        self.delete_button.setVisible(self.seen is not None)
        self.names.setVisible(bool(names))
        if not files:
            self.say("No files found. If the game uses Auto-Cloud, it has not synced on this "
                     "computer.")
            return
        size = f"{kilobytes:.1f} KB" if kilobytes < 1024 else f"{kilobytes / 1024:.1f} MB"
        note = "" if self.seen else ". Deleting Auto-Cloud files works only on Linux."
        self.say(f"{count(files, kind)}, {size}{note}")
        metrics = self.names.fontMetrics()
        lines = [metrics.elidedText(name, Qt.ElideLeft, 222) for name in names[:SHOWN]]
        if files > SHOWN:
            lines.append(f"and {files - SHOWN} more, listed in Activity")
        self.names.setText("\n".join(lines))
        self.names.setToolTip("\n".join(names))
        self.delete_button.setText(f"Delete {count(files, 'file')}…")
        self.set_busy(self.busy)

    def show_deleted(self, problem=""):
        self.forget()
        self.set_busy(self.busy)
        self.say((problem or "Deleted. ") + "Preview again to check what is left.",
                 "error" if problem else "")

    def _preview(self):
        if self.number() is not None and not self.busy:
            self.preview.emit(self.number())

    def _delete(self):
        if self.seen and not self.busy:
            (self.delete_auto if self.auto else self.delete).emit(*self.seen)
