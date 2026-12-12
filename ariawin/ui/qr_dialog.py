"""QR pairing display and URI input dialogs."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ariawin.qr_pairing import PairingInfo, generate_qr_png_bytes, parse_pairing_uri


class ShowQrDialog(QDialog):
    def __init__(self, pairing_uri: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("AriaWin QR Pairing")
        self.setMinimumWidth(380)
        self._uri = pairing_uri

        layout = QVBoxLayout(self)

        info = QLabel("Scan this QR code in AriaDroid to pair over LAN:")
        info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(info)

        qr_label = QLabel()
        qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pixmap = QPixmap()
        pixmap.loadFromData(generate_qr_png_bytes(pairing_uri, box_size=7, border=2))
        qr_label.setPixmap(pixmap.scaled(260, 260, Qt.AspectRatioMode.KeepAspectRatio))
        layout.addWidget(qr_label)

        uri_row = QHBoxLayout()
        uri_edit = QLineEdit(pairing_uri)
        uri_edit.setReadOnly(True)
        btn_copy = QPushButton("Copy URI")
        btn_copy.clicked.connect(self._copy_uri)
        uri_row.addWidget(uri_edit, stretch=1)
        uri_row.addWidget(btn_copy)
        layout.addLayout(uri_row)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)

    def _copy_uri(self) -> None:
        QApplication.clipboard().setText(self._uri)


class PairUriDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Pair via AriaShare URI")
        self.setMinimumWidth(440)
        self.parsed_info: PairingInfo | None = None

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Paste an ariashare://pair?... URI from AriaDroid:"))

        self.uri_input = QLineEdit()
        self.uri_input.setPlaceholderText("ariashare://pair?host=192.168.1.50&port=53318&token=...&name=Pixel&v=1")
        layout.addWidget(self.uri_input)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _validate_and_accept(self) -> None:
        try:
            self.parsed_info = parse_pairing_uri(self.uri_input.text())
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Pairing URI", str(exc))
            return
        self.accept()
