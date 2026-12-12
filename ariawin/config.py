"""Configuration management for AriaWin."""

from __future__ import annotations

import json
import secrets
import socket
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

from ariawin import DEFAULT_DISCOVERY_PORT, DEFAULT_HTTP_PORT, DEFAULT_RPC_PORT


def default_download_dir() -> Path:
    downloads = Path.home() / "Downloads" / "AriaWin"
    return downloads


def default_config_path() -> Path:
    return Path.home() / ".ariawin" / "config.json"


@dataclass
class AppConfig:
    device_id: str
    device_name: str
    download_dir: str
    http_port: int = DEFAULT_HTTP_PORT
    discovery_port: int = DEFAULT_DISCOVERY_PORT
    rpc_port: int = DEFAULT_RPC_PORT
    chunk_count: int = 8
    pairing_token: str = ""
    rpc_secret: str = ""
    allow_lan_offers: bool = True

    @classmethod
    def create_default(cls) -> "AppConfig":
        return cls(
            device_id=uuid.uuid4().hex[:16],
            device_name=socket.gethostname() or "AriaWin-PC",
            download_dir=str(default_download_dir()),
            http_port=DEFAULT_HTTP_PORT,
            discovery_port=DEFAULT_DISCOVERY_PORT,
            rpc_port=DEFAULT_RPC_PORT,
            chunk_count=8,
            pairing_token=secrets.token_hex(16),
            rpc_secret=secrets.token_hex(16),
            allow_lan_offers=True,
        )

    def normalized_chunks(self) -> int:
        return max(1, min(16, int(self.chunk_count)))

    def save(self, path: Path | None = None) -> None:
        target = path or default_config_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path | None = None) -> "AppConfig":
        target = path or default_config_path()
        if not target.exists():
            cfg = cls.create_default()
            cfg.save(target)
            return cfg
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
            defaults = cls.create_default()
            return cls(
                device_id=str(raw.get("device_id") or defaults.device_id),
                device_name=str(raw.get("device_name") or defaults.device_name),
                download_dir=str(raw.get("download_dir") or defaults.download_dir),
                http_port=int(raw.get("http_port") or DEFAULT_HTTP_PORT),
                discovery_port=int(raw.get("discovery_port") or DEFAULT_DISCOVERY_PORT),
                rpc_port=int(raw.get("rpc_port") or DEFAULT_RPC_PORT),
                chunk_count=max(1, min(16, int(raw.get("chunk_count") or 8))),
                pairing_token=str(raw.get("pairing_token") or defaults.pairing_token),
                rpc_secret=str(raw.get("rpc_secret") or defaults.rpc_secret),
                allow_lan_offers=bool(raw.get("allow_lan_offers", True)),
            )
        except Exception:
            cfg = cls.create_default()
            cfg.save(target)
            return cfg
