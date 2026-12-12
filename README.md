# AriaWin

Windows GUI wrapper for `aria2c` combining IDM-style multi-chunk parallel HTTP/HTTPS downloads with ShareIt-style LAN peer discovery, QR code pairing, and chunked LAN file transfers compatible with **AriaDroid**.

## Features

- **IDM-style multi-chunk downloads**: Wraps `aria2c` JSON-RPC 2.0 (`-x N -s N -k 1M`, 1 to 16 parallel chunks) for both LAN transfers and standalone HTTP/HTTPS URLs.
- **HTTP/1.1 Range server (port 53318)**: Serves staged files with `Accept-Ranges: bytes` and RFC 7233 `206 Partial Content` streaming in 256 KB blocks, guarded by `X-Aria-Token`.
- **Parallel chunked push fallback**: Supports `POST /api/v1/upload/init`, `PUT /api/v1/upload/<id>/chunk/<index>`, and `POST /api/v1/upload/<id>/complete` when a sender cannot accept inbound connections.
- **LAN auto-discovery (UDP 53319)**: Broadcasts and listens for `AriaWin` and `AriaDroid` peers on the local network with 10-second expiry TTL.
- **QR code pairing**: Generates and parses `ariashare://pair?host=<ip>&port=53318&token=<32hex>&name=<device>&v=1` URIs.

## Setup (Windows)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File scripts\fetch_aria2.ps1
python -m ariawin.main
```

## Running Tests

```bash
pytest
```
