"""Transfer queue table showing aria2 downloads and chunked push uploads."""

from __future__ import annotations

from dataclasses import dataclass

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


@dataclass
class TransferRow:
    task_id: str
    kind: str  # "aria2" or "upload"
    name: str
    status: str
    total_bytes: int
    done_bytes: int
    speed_bps: int
    connections: int


def format_bytes(size: int) -> str:
    if size <= 0:
        return "0 B"
    units = ("B", "KB", "MB", "GB", "TB")
    val = float(size)
    for unit in units:
        if val < 1024.0 or unit == units[-1]:
            return f"{val:.1f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024.0
    return f"{size} B"


class TransferTable(QGroupBox):
    pause_requested = pyqtSignal(str)
    resume_requested = pyqtSignal(str)
    cancel_requested = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Transfers & Multi-Chunk Queue", parent)
        self._rows: list[TransferRow] = []

        layout = QVBoxLayout(self)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["File", "Type", "Status", "Progress", "Speed", "Chunks"]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in range(1, 6):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._update_controls)
        layout.addWidget(self.table, stretch=1)

        btn_row = QHBoxLayout()
        self.btn_pause = QPushButton("Pause")
        self.btn_pause.clicked.connect(lambda: self._emit_selected(self.pause_requested))
        self.btn_resume = QPushButton("Resume")
        self.btn_resume.clicked.connect(lambda: self._emit_selected(self.resume_requested))
        self.btn_cancel = QPushButton("Remove / Cancel")
        self.btn_cancel.setObjectName("DangerBtn")
        self.btn_cancel.clicked.connect(lambda: self._emit_selected(self.cancel_requested))
        btn_row.addWidget(self.btn_pause)
        btn_row.addWidget(self.btn_resume)
        btn_row.addWidget(self.btn_cancel)
        btn_row.addStretch(1)
        layout.addLayout(btn_row)
        self._update_controls()

    def set_rows(self, rows: list[TransferRow]) -> None:
        selected_id = self.selected_task_id()
        self._rows = list(rows)
        self.table.setRowCount(len(self._rows))
        restore_idx = -1

        for idx, row in enumerate(self._rows):
            pct = (row.done_bytes / row.total_bytes * 100.0) if row.total_bytes > 0 else 0.0
            progress_text = f"{pct:.1f}% ({format_bytes(row.done_bytes)} / {format_bytes(row.total_bytes)})"
            speed_text = f"{format_bytes(row.speed_bps)}/s" if row.speed_bps > 0 else "-"

            values = [
                row.name,
                row.kind.upper(),
                row.status,
                progress_text,
                speed_text,
                str(row.connections),
            ]
            for col, val in enumerate(values):
                item = QTableWidgetItem(val)
                if col == 0:
                    item.setData(Qt.ItemDataRole.UserRole, row)
                self.table.setItem(idx, col, item)
            if selected_id and row.task_id == selected_id:
                restore_idx = idx

        if restore_idx >= 0:
            self.table.selectRow(restore_idx)
        self._update_controls()

    def selected_row(self) -> TransferRow | None:
        row_idx = self.table.currentRow()
        if row_idx < 0:
            return None
        item = self.table.item(row_idx, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def selected_task_id(self) -> str | None:
        row = self.selected_row()
        return row.task_id if row else None

    def _update_controls(self) -> None:
        row = self.selected_row()
        is_aria2 = row is not None and row.kind == "aria2"
        self.btn_pause.setEnabled(is_aria2 and row.status in ("active", "waiting"))
        self.btn_resume.setEnabled(is_aria2 and row.status == "paused")
        self.btn_cancel.setEnabled(is_aria2)

    def _emit_selected(self, sig: pyqtSignal) -> None:
        row = self.selected_row()
        if row is not None and row.kind == "aria2":
            sig.emit(row.task_id)
