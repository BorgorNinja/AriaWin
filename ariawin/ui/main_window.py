"""Main PyQt6 window and async backend coordinator for AriaWin."""

from __future__ import annotations

import asyncio
import threading
import uuid
from concurrent.futures import Future
from pathlib import Path
from typing import Any, Callable

import aiohttp
from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from ariawin.aria2_manager import Aria2Manager
from ariawin.chunk_uploader import ChunkUploader
from ariawin.config import AppConfig
from ariawin.discovery import DiscoveredPeer, LanDiscoveryService
from ariawin.http_server import AriaHttpServer
from ariawin.qr_pairing import build_pairing_uri, get_local_lan_ip
from ariawin.ui.peer_panel import PeerPanel
from ariawin.ui.qr_dialog import PairUriDialog, ShowQrDialog
from ariawin.ui.settings_dialog import SettingsDialog
from ariawin.ui.transfer_table import TransferRow, TransferTable


class _SignalBus(QObject):
    peers_updated = pyqtSignal(list)
    rows_updated = pyqtSignal(list)
    status_message = pyqtSignal(str)
    error_message = pyqtSignal(str, str)


class AsyncBackend:
    """Runs aiohttp server, UDP discovery, and aria2c RPC on a background asyncio thread."""

    def __init__(self, config: AppConfig, bus: _SignalBus) -> None:
        self.config = config
        self.bus = bus
        self.loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._upload_rows: dict[str, TransferRow] = {}
        self.aria2_ready = False

        self.aria2 = Aria2Manager(
            download_dir=Path(config.download_dir),
            rpc_port=config.rpc_port,
            rpc_secret=config.rpc_secret,
            default_splits=config.normalized_chunks(),
        )
        self.http_server = AriaHttpServer(
            device_id=config.device_id,
            device_name=config.device_name,
            download_dir=Path(config.download_dir),
            token=config.pairing_token,
            port=config.http_port,
            require_offer_token=not config.allow_lan_offers,
            on_offer=self._handle_incoming_offer,
            on_upload_complete=self._handle_upload_complete,
        )
        self.discovery = LanDiscoveryService(
            device_id=config.device_id,
            device_name=config.device_name,
            http_port=config.http_port,
            discovery_port=config.discovery_port,
            on_peers_changed=lambda peers: self.bus.peers_updated.emit(peers),
        )
        self.uploader = ChunkUploader(parallel_chunks=config.normalized_chunks())

    def start(self) -> None:
        self._thread.start()
        self.submit(self._startup())

    def stop(self) -> None:
        if self.loop.is_running():
            fut = asyncio.run_coroutine_threadsafe(self._shutdown(), self.loop)
            try:
                fut.result(timeout=5)
            except Exception:
                pass
            self.loop.call_soon_threadsafe(self.loop.stop)
            self._thread.join(timeout=3)

    def submit(self, coro: Any) -> Future[Any]:
        return asyncio.run_coroutine_threadsafe(coro, self.loop)

    def _run_loop(self) -> None:
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    async def _startup(self) -> None:
        try:
            actual_http = await self.http_server.start()
            self.discovery.http_port = actual_http
            await self.discovery.start()
            self.aria2_ready = await self.aria2.start()
            if self.aria2_ready:
                self.bus.status_message.emit(
                    f"Ready | HTTP :{actual_http} | UDP :{self.discovery.discovery_port} | aria2c active"
                )
            else:
                self.bus.status_message.emit(
                    f"HTTP :{actual_http} active | aria2c binary not found (run scripts/fetch_aria2.ps1)"
                )
        except Exception as exc:
            self.bus.error_message.emit("Startup Error", str(exc))

    async def _shutdown(self) -> None:
        await self.discovery.stop()
        await self.http_server.stop()
        await self.aria2.stop()

    async def _handle_upload_complete(self, dest: Path, sha256: str, size: int) -> None:
        self.bus.status_message.emit(f"Received push upload: {dest.name} ({size} bytes)")

    async def _handle_incoming_offer(self, manifest: dict[str, Any]) -> bool:
        if not self.aria2_ready:
            self.bus.error_message.emit(
                "aria2c Unavailable",
                "Incoming transfer rejected because aria2c is not running.",
            )
            return False

        transfer_id = str(manifest.get("transfer_id") or "")
        sender_host = str(manifest.get("sender_host") or "")
        sender_port = int(manifest.get("sender_port") or 53318)
        download_token = str(manifest.get("download_token") or "")
        files = manifest.get("files") or []
        if not transfer_id or not sender_host or not files:
            return False

        headers = {"X-Aria-Token": download_token} if download_token else None
        for file_entry in files:
            idx = int(file_entry.get("index", 0))
            name = str(file_entry.get("name") or f"file_{idx}")
            url = f"http://{sender_host}:{sender_port}/files/{transfer_id}/{idx}"
            await self.aria2.add_uri(
                [url],
                out=name,
                dir_path=self.config.download_dir,
                splits=self.config.normalized_chunks(),
                headers=headers,
            )
        sender_name = str(manifest.get("sender_name") or sender_host)
        self.bus.status_message.emit(f"Queued {len(files)} file(s) from {sender_name} via aria2")
        return True

    async def refresh_transfers(self) -> None:
        rows: list[TransferRow] = []
        if self.aria2_ready:
            try:
                tasks = await self.aria2.list_all_tasks()
                for t in tasks:
                    rows.append(
                        TransferRow(
                            task_id=t.gid,
                            kind="aria2",
                            name=t.filename,
                            status=t.status,
                            total_bytes=t.total_length,
                            done_bytes=t.completed_length,
                            speed_bps=t.download_speed,
                            connections=t.connections,
                        )
                    )
            except Exception:
                pass
        rows.extend(self._upload_rows.values())
        self.bus.rows_updated.emit(rows)

    async def add_url_download(self, url: str, chunks: int) -> None:
        if not self.aria2_ready:
            self.bus.error_message.emit(
                "aria2c Missing",
                "aria2c executable was not found. Run scripts/fetch_aria2.ps1 or install aria2c in PATH.",
            )
            return
        gid = await self.aria2.add_uri([url], dir_path=self.config.download_dir, splits=chunks)
        self.bus.status_message.emit(f"Added download {gid} ({chunks} chunks)")

    async def send_offer_to_peer(self, peer: DiscoveredPeer, file_paths: list[Path]) -> None:
        staged = self.http_server.stage_files(file_paths)
        lan_ip = get_local_lan_ip()
        manifest = {
            "transfer_id": staged.transfer_id,
            "sender_id": self.config.device_id,
            "sender_name": self.config.device_name,
            "sender_host": lan_ip,
            "sender_port": self.http_server.port,
            "download_token": self.config.pairing_token,
            "files": [
                {
                    "index": f.index,
                    "name": f.name,
                    "size": f.size,
                    "sha256": f.sha256,
                }
                for f in staged.files
            ],
        }
        headers = {"X-Aria-Token": peer.token} if peer.token else {}
        url = f"http://{peer.host}:{peer.port}/api/v1/offer"
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
            async with session.post(url, json=manifest, headers=headers) as resp:
                if resp.status >= 400:
                    text = await resp.text()
                    raise RuntimeError(f"Peer rejected offer ({resp.status}): {text}")
        self.bus.status_message.emit(f"Sent offer for {len(file_paths)} file(s) to {peer.name}")

    async def push_upload_to_peer(self, peer: DiscoveredPeer, file_paths: list[Path]) -> None:
        if not peer.token:
            raise RuntimeError("Push upload requires a paired peer token (pair via QR/URI first).")
        base_url = f"http://{peer.host}:{peer.port}"
        chunks = self.config.normalized_chunks()
        for path in file_paths:
            task_id = f"up_{uuid.uuid4().hex[:8]}"
            total_size = path.stat().st_size
            self._upload_rows[task_id] = TransferRow(
                task_id=task_id,
                kind="upload",
                name=path.name,
                status="uploading",
                total_bytes=total_size,
                done_bytes=0,
                speed_bps=0,
                connections=chunks,
            )

            def _progress(sent: int, total: int, workers: int, tid: str = task_id, fname: str = path.name) -> None:
                self._upload_rows[tid] = TransferRow(
                    task_id=tid,
                    kind="upload",
                    name=fname,
                    status="uploading",
                    total_bytes=total,
                    done_bytes=sent,
                    speed_bps=0,
                    connections=workers,
                )

            try:
                await self.uploader.upload_file(
                    path,
                    base_url=base_url,
                    token=peer.token,
                    parallel_chunks=chunks,
                    on_progress=_progress,
                )
                self._upload_rows[task_id] = TransferRow(
                    task_id=task_id,
                    kind="upload",
                    name=path.name,
                    status="complete",
                    total_bytes=total_size,
                    done_bytes=total_size,
                    speed_bps=0,
                    connections=chunks,
                )
                self.bus.status_message.emit(f"Push upload finished: {path.name} -> {peer.name}")
            except Exception as exc:
                self._upload_rows[task_id] = TransferRow(
                    task_id=task_id,
                    kind="upload",
                    name=path.name,
                    status="error",
                    total_bytes=total_size,
                    done_bytes=0,
                    speed_bps=0,
                    connections=0,
                )
                raise exc

    def apply_config(self, cfg: AppConfig) -> None:
        self.config = cfg
        self.aria2.download_dir = Path(cfg.download_dir)
        self.aria2.default_splits = cfg.normalized_chunks()
        self.http_server.device_name = cfg.device_name
        self.http_server.download_dir = Path(cfg.download_dir)
        self.http_server.require_offer_token = not cfg.allow_lan_offers
        self.discovery.device_name = cfg.device_name
        self.uploader.parallel_chunks = cfg.normalized_chunks()


class MainWindow(QMainWindow):
    def __init__(self, config: AppConfig | None = None) -> None:
        super().__init__()
        self.config = config or AppConfig.load()
        self.bus = _SignalBus()
        self.backend = AsyncBackend(self.config, self.bus)

        self.setWindowTitle(f"AriaWin - {self.config.device_name}")
        self.resize(1040, 660)
        self._build_ui()
        self._connect_signals()

        self.backend.start()
        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(lambda: self.backend.submit(self.backend.refresh_transfers()))
        self._refresh_timer.start(500)

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(12, 12, 12, 8)
        main_layout.setSpacing(10)

        # Header bar
        header = QHBoxLayout()
        lan_ip = get_local_lan_ip()
        self.header_label = QLabel(
            f"<b>AriaWin</b>  |  Device: {self.config.device_name}  |  LAN IP: {lan_ip}:{self.config.http_port}"
        )
        header.addWidget(self.header_label, stretch=1)

        self.btn_settings = QPushButton("Settings")
        self.btn_settings.clicked.connect(self._open_settings)
        header.addWidget(self.btn_settings)
        main_layout.addLayout(header)

        # Standalone URL downloader box
        url_group = QGroupBox("IDM-Style URL Downloader")
        url_layout = QHBoxLayout(url_group)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("Paste HTTP/HTTPS URL to download in parallel chunks...")
        self.url_chunks_spin = QSpinBox()
        self.url_chunks_spin.setRange(1, 16)
        self.url_chunks_spin.setValue(self.config.normalized_chunks())
        self.url_chunks_spin.setPrefix("Chunks: ")
        self.btn_download_url = QPushButton("Download")
        self.btn_download_url.setObjectName("PrimaryBtn")
        self.btn_download_url.clicked.connect(self._start_url_download)

        url_layout.addWidget(self.url_input, stretch=1)
        url_layout.addWidget(self.url_chunks_spin)
        url_layout.addWidget(self.btn_download_url)
        main_layout.addWidget(url_group)

        # Splitter: Peers (left) + Transfers (right)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.peer_panel = PeerPanel()
        self.transfer_table = TransferTable()
        splitter.addWidget(self.peer_panel)
        splitter.addWidget(self.transfer_table)
        splitter.setSizes([330, 690])
        main_layout.addWidget(splitter, stretch=1)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Starting services...")

    def _connect_signals(self) -> None:
        self.bus.peers_updated.connect(self.peer_panel.set_peers)
        self.bus.rows_updated.connect(self.transfer_table.set_rows)
        self.bus.status_message.connect(self.status_bar.showMessage)
        self.bus.error_message.connect(lambda title, msg: QMessageBox.warning(self, title, msg))

        self.peer_panel.show_qr_requested.connect(self._show_qr)
        self.peer_panel.pair_uri_requested.connect(self._pair_uri)
        self.peer_panel.send_offer_requested.connect(self._send_offer)
        self.peer_panel.push_upload_requested.connect(self._push_upload)

        self.transfer_table.pause_requested.connect(lambda gid: self.backend.submit(self.backend.aria2.pause(gid)))
        self.transfer_table.resume_requested.connect(lambda gid: self.backend.submit(self.backend.aria2.unpause(gid)))
        self.transfer_table.cancel_requested.connect(lambda gid: self.backend.submit(self.backend.aria2.remove(gid)))

    def _start_url_download(self) -> None:
        url = self.url_input.text().strip()
        if not url.startswith(("http://", "https://")):
            QMessageBox.warning(self, "Invalid URL", "Enter a valid http:// or https:// URL.")
            return
        chunks = int(self.url_chunks_spin.value())
        self.url_input.clear()
        self._run_async_action(self.backend.add_url_download(url, chunks), "URL Download Failed")

    def _show_qr(self) -> None:
        uri = build_pairing_uri(
            host=get_local_lan_ip(),
            port=self.backend.http_server.port,
            token=self.config.pairing_token,
            name=self.config.device_name,
        )
        dlg = ShowQrDialog(uri, self)
        dlg.exec()

    def _pair_uri(self) -> None:
        dlg = PairUriDialog(self)
        if dlg.exec() and dlg.parsed_info is not None:
            info = dlg.parsed_info
            self.backend.discovery.register_paired_peer(info.host, info.port, info.token, info.name)
            self.status_bar.showMessage(f"Paired with {info.name} ({info.host}:{info.port})")

    def _send_offer(self, peer: DiscoveredPeer) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, f"Select files to send to {peer.name}")
        if not files:
            return
        paths = [Path(p) for p in files]
        self._run_async_action(self.backend.send_offer_to_peer(peer, paths), "Send Offer Failed")

    def _push_upload(self, peer: DiscoveredPeer) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, f"Select files to push upload to {peer.name}")
        if not files:
            return
        paths = [Path(p) for p in files]
        self._run_async_action(self.backend.push_upload_to_peer(peer, paths), "Push Upload Failed")

    def _run_async_action(self, coro: Any, error_title: str) -> None:
        fut = self.backend.submit(coro)

        def _done(f: Future[Any]) -> None:
            exc = f.exception()
            if exc is not None:
                self.bus.error_message.emit(error_title, str(exc))

        fut.add_done_callback(_done)

    def _open_settings(self) -> None:
        dlg = SettingsDialog(self.config, self)
        if dlg.exec():
            self.config = dlg.apply_to_config()
            self.backend.apply_config(self.config)
            self.url_chunks_spin.setValue(self.config.normalized_chunks())
            lan_ip = get_local_lan_ip()
            self.header_label.setText(
                f"<b>AriaWin</b>  |  Device: {self.config.device_name}  |  LAN IP: {lan_ip}:{self.backend.http_server.port}"
            )
            self.status_bar.showMessage("Settings saved")

    def closeEvent(self, event: Any) -> None:
        self._refresh_timer.stop()
        self.backend.stop()
        super().closeEvent(event)
