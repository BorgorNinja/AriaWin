"""QR code pairing URI utilities and image generation."""

from __future__ import annotations

import io
import re
import socket
from dataclasses import dataclass
from urllib.parse import parse_qs, quote, unquote, urlparse

import qrcode

from ariawin import DEFAULT_HTTP_PORT, PROTOCOL_VERSION

_HEX_32_RE = re.compile(r"^[0-9a-fA-F]{32}$")


@dataclass(frozen=True)
class PairingInfo:
    host: str
    port: int
    token: str
    name: str
    v: int = PROTOCOL_VERSION


def get_local_lan_ip() -> str:
    """Detect primary outbound LAN IPv4 address without transmitting packets."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.0.2.1", 80))
        ip = sock.getsockname()[0]
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass
    finally:
        sock.close()

    try:
        hostname_ip = socket.gethostbyname(socket.gethostname())
        if hostname_ip and not hostname_ip.startswith("127."):
            return hostname_ip
    except OSError:
        pass
    return "127.0.0.1"


def build_pairing_uri(
    host: str,
    port: int = DEFAULT_HTTP_PORT,
    token: str = "",
    name: str = "AriaWin",
    v: int = PROTOCOL_VERSION,
) -> str:
    if not host or not host.strip():
        raise ValueError("host must not be empty")
    if not (1 <= int(port) <= 65535):
        raise ValueError("port must be between 1 and 65535")
    if not _HEX_32_RE.match(token):
        raise ValueError("token must be a 32-character hex string")
    if int(v) != PROTOCOL_VERSION:
        raise ValueError(f"unsupported protocol version: {v}")

    encoded_name = quote(name.strip() or "AriaWin", safe="")
    encoded_host = quote(host.strip(), safe=".:[]")
    return (
        f"ariashare://pair?host={encoded_host}"
        f"&port={int(port)}&token={token.lower()}&name={encoded_name}&v={int(v)}"
    )


def parse_pairing_uri(uri: str) -> PairingInfo:
    parsed = urlparse(uri.strip())
    if parsed.scheme != "ariashare" or parsed.netloc != "pair":
        raise ValueError("invalid pairing URI scheme or authority")

    qs = parse_qs(parsed.query, keep_blank_values=False)

    def _one(key: str) -> str:
        vals = qs.get(key)
        if not vals or not vals[0].strip():
            raise ValueError(f"missing required parameter: {key}")
        return vals[0].strip()

    host = unquote(_one("host"))
    port_raw = _one("port")
    try:
        port = int(port_raw)
    except ValueError as exc:
        raise ValueError("invalid port") from exc
    if not (1 <= port <= 65535):
        raise ValueError("port out of range")

    token = _one("token").lower()
    if not _HEX_32_RE.match(token):
        raise ValueError("token must be 32 hex chars")

    v_raw = _one("v")
    try:
        v = int(v_raw)
    except ValueError as exc:
        raise ValueError("invalid protocol version") from exc
    if v != PROTOCOL_VERSION:
        raise ValueError(f"unsupported protocol version: {v}")

    name_vals = qs.get("name")
    name = unquote(name_vals[0]).strip() if name_vals and name_vals[0].strip() else host
    return PairingInfo(host=host, port=port, token=token, name=name, v=v)


def generate_qr_png_bytes(uri: str, box_size: int = 8, border: int = 2) -> bytes:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
