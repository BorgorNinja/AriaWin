"""Tests for AriaWin update checks: version comparison, release parsing, and download checks."""

from __future__ import annotations

from pathlib import Path

import pytest

from ariawin import updater
from ariawin.updater import (
    INSTALLER_ASSET_NAME,
    ReleaseInfo,
    compare_semver,
    download_installer,
    is_update_available,
    parse_latest_release,
)


def _release_json(**overrides) -> dict:
    base = {
        "tag_name": "v1.0.3",
        "draft": False,
        "prerelease": False,
        "body": "notes",
        "assets": [
            {
                "name": INSTALLER_ASSET_NAME,
                "browser_download_url": "https://github.com/BorgorNinja/AriaWin/releases/download/v1.0.3/AriaWin-Setup.exe",
                "size": 1234,
            }
        ],
    }
    base.update(overrides)
    return base


def test_compare_semver_orders_versions() -> None:
    assert compare_semver("1.0.2", "1.0.3") < 0
    assert compare_semver("v1.0.2", "v1.1.0") < 0
    assert compare_semver("1.0.3", "2.0.0") < 0
    assert compare_semver("1.0.3", "1.0.3") == 0
    assert compare_semver("1.2", "1.2.0") == 0
    assert compare_semver("1.0.3", "1.0.2") > 0


def test_parse_latest_release_returns_installer_info() -> None:
    info = parse_latest_release(_release_json())
    assert info is not None
    assert info.version == "1.0.3"
    assert info.installer_size == 1234
    assert info.installer_url.endswith("/AriaWin-Setup.exe")


def test_parse_latest_release_skips_drafts_and_prereleases() -> None:
    assert parse_latest_release(_release_json(draft=True)) is None
    assert parse_latest_release(_release_json(prerelease=True)) is None


def test_parse_latest_release_requires_installer_asset_over_https() -> None:
    no_installer = _release_json(assets=[{"name": "AriaWin.exe", "browser_download_url": "https://x/y", "size": 1}])
    assert parse_latest_release(no_installer) is None
    insecure = _release_json(
        assets=[{"name": INSTALLER_ASSET_NAME, "browser_download_url": "http://x/y", "size": 1}]
    )
    assert parse_latest_release(insecure) is None


def test_is_update_available_uses_semver() -> None:
    info = parse_latest_release(_release_json())
    assert info is not None
    assert is_update_available("1.0.2", info)
    assert not is_update_available("1.0.3", info)


class _FakeResponse:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload
        self._pos = 0
        self.headers = {"Content-Length": str(len(payload))}

    def read(self, size: int = -1) -> bytes:
        if size < 0:
            size = len(self._payload)
        chunk = self._payload[self._pos : self._pos + size]
        self._pos += len(chunk)
        return chunk

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *exc) -> None:
        return None


def _release_for(size: int) -> ReleaseInfo:
    return ReleaseInfo(
        version="1.0.3",
        tag_name="v1.0.3",
        notes="",
        installer_url="https://example.invalid/AriaWin-Setup.exe",
        installer_size=size,
    )


def test_download_installer_accepts_matching_size(tmp_path: Path, monkeypatch) -> None:
    payload = b"MZ" + b"\x00" * 1000
    monkeypatch.setattr(updater.urllib.request, "urlopen", lambda *a, **k: _FakeResponse(payload))
    target = download_installer(_release_for(len(payload)), tmp_path)
    assert target.name == INSTALLER_ASSET_NAME
    assert target.read_bytes() == payload


def test_download_installer_rejects_size_mismatch(tmp_path: Path, monkeypatch) -> None:
    payload = b"MZ" + b"\x00" * 100
    monkeypatch.setattr(updater.urllib.request, "urlopen", lambda *a, **k: _FakeResponse(payload))
    with pytest.raises(OSError, match="size mismatch"):
        download_installer(_release_for(len(payload) + 5), tmp_path)
    assert not (tmp_path / INSTALLER_ASSET_NAME).exists()


def test_download_installer_rejects_non_executable(tmp_path: Path, monkeypatch) -> None:
    payload = b"<html>not an exe</html>"
    monkeypatch.setattr(updater.urllib.request, "urlopen", lambda *a, **k: _FakeResponse(payload))
    with pytest.raises(OSError, match="not a Windows executable"):
        download_installer(_release_for(len(payload)), tmp_path)
