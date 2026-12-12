"""LAN peer discovery panel and file send controls."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ariawin.discovery import DiscoveredPeer


class PeerPanel(QGroupBox):
    send_offer_requested = pyqtSignal(object)
    push_upload_requested = pyqtSignal(object)
    show_qr_requested = pyqtSignal()
    pair_uri_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("LAN Peers (ShareIt Mode)", parent)
        self._peers: list[DiscoveredPeer] = []

        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        layout.setContentsMargins(10, 12, 10, 10)

        hint = QLabel("Devices on the same Wi-Fi/LAN appear automatically every 2s.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #94a3b8; font-weight: 400; padding-bottom: 2px;")
        layout.addWidget(hint)

        self.peer_list = QListWidget()
        self.peer_list.itemSelectionChanged.connect(self._update_buttons)
        layout.addWidget(self.peer_list, stretch=1)

        send_row = QHBoxLayout()
        self.btn_send_offer = QPushButton("Send (IDM Pull)")
        self.btn_send_offer.setObjectName("PrimaryBtn")
        self.btn_send_offer.setEnabled(False)
        self.btn_send_offer.clicked.connect(self._emit_offer)

        self.btn_push_upload = QPushButton("Push Upload")
        self.btn_push_upload.setEnabled(False)
        self.btn_push_upload.clicked.connect(self._emit_push)

        send_row.addWidget(self.btn_send_offer)
        send_row.addWidget(self.btn_push_upload)
        layout.addLayout(send_row)

        qr_row = QHBoxLayout()
        self.btn_show_qr = QPushButton("Show My QR")
        self.btn_show_qr.clicked.connect(self.show_qr_requested.emit)
        self.btn_pair_uri = QPushButton("Pair via URI")
        self.btn_pair_uri.clicked.connect(self.pair_uri_requested.emit)
        qr_row.addWidget(self.btn_show_qr)
        qr_row.addWidget(self.btn_pair_uri)
        layout.addLayout(qr_row)

    def set_peers(self, peers: list[DiscoveredPeer]) -> None:
        selected = self.selected_peer()
        selected_key = f"{selected.host}:{selected.port}" if selected else None

        self._peers = list(peers)
        self.peer_list.clear()
        restore_row = -1

        for idx, peer in enumerate(self._peers):
            badge = "[PAIRED] " if peer.paired else ""
            label = f"{badge}{peer.name} ({peer.platform})\n{peer.host}:{peer.port}"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, peer)
            self.peer_list.addItem(item)
            if selected_key and f"{peer.host}:{peer.port}" == selected_key:
                restore_row = idx

        if restore_row >= 0:
            self.peer_list.setCurrentRow(restore_row)
        self._update_buttons()

    def selected_peer(self) -> DiscoveredPeer | None:
        item = self.peer_list.currentItem()
        if item is None:
            return None
        return item.data(Qt.ItemDataRole.UserRole)

    def _update_buttons(self) -> None:
        has_sel = self.selected_peer() is not None
        self.btn_send_offer.setEnabled(has_sel)
        self.btn_push_upload.setEnabled(has_sel)

    def _emit_offer(self) -> None:
        peer = self.selected_peer()
        if peer is not None:
            self.send_offer_requested.emit(peer)

    def _emit_push(self) -> None:
        peer = self.selected_peer()
        if peer is not None:
            self.push_upload_requested.emit(peer)
