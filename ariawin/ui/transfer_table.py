"""Transfer queue table showing aria2 downloads and chunked push uploads."""

from __future__ import annotations

from dataclasses import dataclass

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


@dataclass
class TransferRow:
    task_id: str
    kind: str  # "aria2", "upload", "send", "receive"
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


def format_eta(total_bytes: int, done_bytes: int, speed_bps: int) -> str:
    if speed_bps <= 0 or total_bytes <= 0 or done_bytes >= total_bytes:
        return "-"
    secs = max(0, int((total_bytes - done_bytes) / speed_bps))
    if secs < 60:
        return f"{secs}s"
    if secs < 3600:
        return f"{secs // 60}m {secs % 60:02d}s"
    return f"{secs // 3600}h {(secs % 3600) // 60:02d}m"


def _status_color(status: str, kind: str) -> QColor:
    if status in ("complete",):
        return QColor("#4ade80")
    if status in ("error",):
        return QColor("#f87171")
    if status in ("waiting", "hashing"):
        return QColor("#fbbf24")
    if status in ("paused",):
        return QColor("#94a3b8")
    if kind in ("upload", "send"):
        return QColor("#34d399")
    return QColor("#38bdf8")


class TransferTable(QGroupBox):
    pause_requested = pyqtSignal(str)
    resume_requested = pyqtSignal(str)
    cancel_requested = pyqtSignal(str)
    clear_completed_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Transfers & Multi-Chunk Queue", parent)
        self._rows: list[TransferRow] = []
        self._row_ids: list[str] = []

        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        self.summary_label = QLabel("Active: 0  |  Down: 0 B/s  |  Up: 0 B/s")
        self.summary_label.setStyleSheet("color: #94a3b8; font-weight: 500; padding: 2px 2px;")
        layout.addWidget(self.summary_label)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["File", "Type", "Status", "Progress", "Speed", "ETA", "Chunks"]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(34)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(3, 210)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._update_controls)
        layout.addWidget(self.table, stretch=1)

        btn_row = QHBoxLayout()
        self.btn_pause = QPushButton("Pause")
        self.btn_pause.clicked.connect(lambda: self._emit_selected(self.pause_requested, aria2_only=True))
        self.btn_resume = QPushButton("Resume")
        self.btn_resume.clicked.connect(lambda: self._emit_selected(self.resume_requested, aria2_only=True))
        self.btn_cancel = QPushButton("Remove / Cancel")
        self.btn_cancel.setObjectName("DangerBtn")
        self.btn_cancel.clicked.connect(lambda: self._emit_selected(self.cancel_requested, aria2_only=False))
        self.btn_clear_completed = QPushButton("Clear Completed")
        self.btn_clear_completed.clicked.connect(self.clear_completed_requested.emit)
        btn_row.addWidget(self.btn_pause)
        btn_row.addWidget(self.btn_resume)
        btn_row.addWidget(self.btn_cancel)
        btn_row.addStretch(1)
        btn_row.addWidget(self.btn_clear_completed)
        layout.addLayout(btn_row)
        self._update_controls()

    def _make_progress_bar(self, kind: str) -> QProgressBar:
        bar = QProgressBar()
        bar.setRange(0, 1000)
        bar.setTextVisible(True)
        bar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bar.setProperty("transferKind", kind)
        return bar

    def _apply_row_cells(self, idx: int, row: TransferRow) -> None:
        pct = (row.done_bytes / row.total_bytes * 100.0) if row.total_bytes > 0 else (100.0 if row.status == "complete" else 0.0)
        pct = max(0.0, min(100.0, pct))
        speed_text = f"{format_bytes(row.speed_bps)}/s" if row.speed_bps > 0 else "-"
        eta_text = format_eta(row.total_bytes, row.done_bytes, row.speed_bps)

        text_cols = {
            0: row.name,
            1: row.kind.upper(),
            2: row.status,
            4: speed_text,
            5: eta_text,
            6: str(row.connections),
        }
        for col, val in text_cols.items():
            item = self.table.item(idx, col)
            if item is None:
                item = QTableWidgetItem(val)
                self.table.setItem(idx, col, item)
            elif item.text() != val:
                item.setText(val)
            if col == 0:
                item.setData(Qt.ItemDataRole.UserRole, row)
            elif col == 2:
                item.setForeground(_status_color(row.status, row.kind))
            elif col in (1, 4, 5, 6):
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

        bar = self.table.cellWidget(idx, 3)
        if not isinstance(bar, QProgressBar):
            bar = self._make_progress_bar(row.kind)
            self.table.setCellWidget(idx, 3, bar)
        elif bar.property("transferKind") != row.kind:
            bar.setProperty("transferKind", row.kind)
            bar.style().unpolish(bar)
            bar.style().polish(bar)

        bar.setValue(int(round(pct * 10)))
        bar.setFormat(f"{pct:.1f}% ({format_bytes(row.done_bytes)} / {format_bytes(row.total_bytes)})")

    def set_rows(self, rows: list[TransferRow]) -> None:
        self._rows = list(rows)
        new_ids = [r.task_id for r in self._rows]

        if new_ids == self._row_ids:
            for idx, row in enumerate(self._rows):
                self._apply_row_cells(idx, row)
        else:
            selected_id = self.selected_task_id()
            self.table.blockSignals(True)
            self.table.setRowCount(len(self._rows))
            restore_idx = -1
            for idx, row in enumerate(self._rows):
                self._apply_row_cells(idx, row)
                if selected_id and row.task_id == selected_id:
                    restore_idx = idx
            self._row_ids = new_ids
            if restore_idx >= 0:
                self.table.selectRow(restore_idx)
            self.table.blockSignals(False)

        active_rows = [
            r for r in self._rows
            if r.status in ("active", "waiting", "hashing", "sending", "uploading", "receiving")
        ]
        down_bps = sum(r.speed_bps for r in active_rows if r.kind in ("aria2", "receive"))
        up_bps = sum(r.speed_bps for r in active_rows if r.kind in ("upload", "send"))
        self.summary_label.setText(
            f"Active: {len(active_rows)}  |  Down: {format_bytes(down_bps)}/s  |  Up: {format_bytes(up_bps)}/s"
        )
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
        is_removable = row is not None and (is_aria2 or row.status in ("complete", "error"))
        self.btn_pause.setEnabled(is_aria2 and row.status in ("active", "waiting"))
        self.btn_resume.setEnabled(is_aria2 and row.status == "paused")
        self.btn_cancel.setEnabled(is_removable)
        has_completed = any(r.status in ("complete", "error") for r in self._rows)
        self.btn_clear_completed.setEnabled(has_completed)

    def _emit_selected(self, sig: pyqtSignal, aria2_only: bool = True) -> None:
        row = self.selected_row()
        if row is None:
            return
        if aria2_only and row.kind != "aria2":
            return
        sig.emit(row.task_id)
