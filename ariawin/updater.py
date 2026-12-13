"""Update checks and installer launch for AriaWin, using GitHub Releases.

Pure logic only: no Qt imports, so it can be tested without a display.
"""

from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

RELEASES_LATEST_URL = "https://api.github.com/repos/BorgorNinja/AriaWin/releases/latest"
INSTALLER_ASSET_NAME = "AriaWin-Setup.exe"
USER_AGENT = "AriaWin-Updater"
DOWNLOAD_CHUNK_BYTES = 256 * 1024


@dataclass(frozen=True)
class ReleaseInfo:
    version: str
    tag_name: str
    notes: str
    installer_url: str
    installer_size: int


def compare_semver(current: str, candidate: str) -> int:
    """Return -1, 0, or 1 as candidate is older than, equal to, or newer than current."""

    def parts(raw: str) -> list[int]:
        clean = raw.strip().removeprefix("v").removeprefix("V")
        clean = clean.split("-", 1)[0].split("+", 1)[0]
        if not clean:
            return [0]
        return [int(p) if p.strip().isdigit() else 0 for p in clean.split(".")]

    a, b = parts(current), parts(candidate)
    width = max(len(a), len(b))
    a += [0] * (width - len(a))
    b += [0] * (width - len(b))
    return (a > b) - (a < b)


def parse_latest_release(obj: dict) -> ReleaseInfo | None:
    """Return the release if it is a published, non-prerelease build with an installer asset."""
    if obj.get("draft") or obj.get("prerelease"):
        return None
    tag = str(obj.get("tag_name") or "").strip()
    version = tag.removeprefix("v").removeprefix("V")
    if not version:
        return None
    for asset in obj.get("assets") or []:
        if asset.get("name") != INSTALLER_ASSET_NAME:
            continue
        url = str(asset.get("browser_download_url") or "")
        if not url.startswith("https://"):
            return None
        return ReleaseInfo(
            version=version,
            tag_name=tag,
            notes=str(obj.get("body") or ""),
            installer_url=url,
            installer_size=int(asset.get("size") or 0),
        )
    return None


def is_update_available(current_version: str, release: ReleaseInfo) -> bool:
    return compare_semver(current_version, release.version) < 0


def fetch_latest_release(current_version: str, timeout: float = 10.0) -> ReleaseInfo | None:
    """Query GitHub for the latest release. Raises on network or HTTP errors."""
    request = urllib.request.Request(
        RELEASES_LATEST_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"{USER_AGENT}/{current_version}",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return parse_latest_release(payload)


def download_installer(
    release: ReleaseInfo,
    dest_dir: Path,
    progress: Callable[[int, int], None] | None = None,
) -> Path:
    """Download the installer to dest_dir and verify its size and PE header."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / INSTALLER_ASSET_NAME
    partial = dest_dir / (INSTALLER_ASSET_NAME + ".part")
    request = urllib.request.Request(release.installer_url, headers={"User-Agent": USER_AGENT})

    with urllib.request.urlopen(request, timeout=30) as response, partial.open("wb") as out:
        total = int(response.headers.get("Content-Length") or release.installer_size or 0)
        done = 0
        while True:
            chunk = response.read(DOWNLOAD_CHUNK_BYTES)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if progress is not None:
                progress(done, total)

    written = partial.stat().st_size
    if release.installer_size and written != release.installer_size:
        partial.unlink(missing_ok=True)
        raise OSError(
            f"Installer size mismatch: expected {release.installer_size} bytes, got {written}"
        )
    with partial.open("rb") as check:
        header = check.read(2)
    if header != b"MZ":
        # Delete only after the handle is closed; Windows refuses to unlink an open file.
        partial.unlink(missing_ok=True)
        raise OSError("Downloaded file is not a Windows executable")

    partial.replace(target)
    return target


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def launch_installer(installer: Path) -> None:
    """Start the Inno Setup installer silently. It closes running AriaWin instances itself."""
    args = [
        str(installer),
        "/SILENT",
        "/SUPPRESSMSGBOXES",
        "/NORESTART",
        "/CLOSEAPPLICATIONS",
    ]
    creationflags = 0
    if sys.platform == "win32":
        creationflags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(args, creationflags=creationflags, close_fds=True)
