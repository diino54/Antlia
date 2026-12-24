"""Loading the Steam family library: a QR code to scan with the Steam app."""

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QHBoxLayout, QWidget

from qr_code import matrix
from .appearance import set_state
from .dialog import Dialog
from .parts import button, label

BORDER = 4  # light squares every reader expects around a code


class Code(QWidget):
    """The code on white, the only thing in Antlia that is not for human eyes."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(232, 232)
        self.setAccessibleName("QR code for the Steam app")
        self.rows = []

    def show_address(self, address):
        self.rows = matrix(address) if address else []
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#ffffff" if self.rows else "#14ffffff"))
        painter.drawRoundedRect(QRectF(self.rect()), 10, 10)
        if not self.rows:
            return
        painter.setRenderHint(QPainter.Antialiasing, False)
        square = self.width() // (len(self.rows) + 2 * BORDER)
        edge = (self.width() - square * len(self.rows)) // 2
        for y, row in enumerate(self.rows):
            for x, dark in enumerate(row):
                if dark:
                    painter.fillRect(edge + x * square, edge + y * square, square, square,
                                     QColor("#000000"))


class FamilyDialog(Dialog):
    wanted = Signal()  # start, and start again after a failure
    width_limit = 460

    def __init__(self, window):
        super().__init__(window, "Load family library")
        self.body.addWidget(label(
            "Scan the code in the Steam app on your phone, under Steam Guard. Antlia uses this "
            "login once to read the list of games, then ends it.", "plain", wrap=True,
        ))
        self.body.addSpacing(18)
        self.code = Code()
        self.body.addWidget(self.code, 0, Qt.AlignHCenter)
        self.body.addSpacing(12)
        self.state = label("Asking Steam for a code…", "meta", wrap=True)
        self.state.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.state.setFixedHeight(36)  # two lines, so the pane keeps its size
        self.body.addWidget(self.state)
        self.body.addSpacing(12)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch()
        self.cancel = button("Cancel", action=self.dismiss)
        self.again = button("Try again", "primary", action=self._again)
        self.again.setEnabled(False)
        row.addWidget(self.cancel)
        row.addWidget(self.again)
        self.body.addLayout(row)
        self.first = self.cancel

    def show_code(self, address):
        self.code.show_address(address)
        self.say("Waiting for the scan")

    def say(self, text, state=""):
        set_state(self.state, state)
        self.state.setText(text)

    def fail(self, text):
        self.code.show_address("")
        self.say(text, "error")
        self.again.setEnabled(True)

    def _again(self):
        self.again.setEnabled(False)
        self.say("Asking Steam for a code…")
        self.wanted.emit()
