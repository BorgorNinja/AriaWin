"""Settings dialog for AriaWin."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ariawin.config import AppConfig


class SettingsDialog(QDialog):
    def __init__(self, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("AriaWin Settings")
        self.setMinimumWidth(460)
        self._config = config

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.device_name_edit = QLineEdit(config.device_name)
        form.addRow("Device Name:", self.device_name_edit)

        dir_row = QHBoxLayout()
        self.download_dir_edit = QLineEdit(config.download_dir)
        btn_browse = QPushButton("Browse")
        btn_browse.clicked.connect(self._browse_dir)
        dir_row.addWidget(self.download_dir_edit, stretch=1)
        dir_row.addWidget(btn_browse)
        form.addRow("Save Folder:", dir_row)

        self.chunk_spin = QSpinBox()
        self.chunk_spin.setRange(1, 16)
        self.chunk_spin.setValue(config.normalized_chunks())
        form.addRow("Default Chunks (1-16):", self.chunk_spin)

        self.http_port_spin = QSpinBox()
        self.http_port_spin.setRange(1024, 65535)
        self.http_port_spin.setValue(config.http_port)
        form.addRow("HTTP Server Port:", self.http_port_spin)

        self.allow_lan_check = QCheckBox("Allow offers from discovered LAN peers without QR token")
        self.allow_lan_check.setChecked(config.allow_lan_offers)
        form.addRow("", self.allow_lan_check)

        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _browse_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Select Download Folder", self.download_dir_edit.text())
        if chosen:
            self.download_dir_edit.setText(chosen)

    def apply_to_config(self) -> AppConfig:
        self._config.device_name = self.device_name_edit.text().strip() or self._config.device_name
        self._config.download_dir = self.download_dir_edit.text().strip() or self._config.download_dir
        self._config.chunk_count = int(self.chunk_spin.value())
        self._config.http_port = int(self.http_port_spin.value())
        self._config.allow_lan_offers = bool(self.allow_lan_check.isChecked())
        self._config.save()
        return self._config
