"""Tests for AriaWin Inno Setup packaging, version sync, and frozen aria2c lookup."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import ariawin
from ariawin.aria2_manager import find_aria2_binary


def test_version_sync_between_init_and_pyproject() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    pyproject_text = (repo_root / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', pyproject_text, re.MULTILINE)
    assert match is not None
    assert match.group(1) == ariawin.__version__


def test_inno_setup_script_has_required_directives() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    iss = (repo_root / "installer" / "AriaWin.iss").read_text(encoding="utf-8")
    assert "AppId={{8E9A7C41-3B5F-4D8E-9C12-6F0A4B7D2E19}" in iss
    assert "OutputBaseFilename=AriaWin-Setup" in iss
    assert "PrivilegesRequired=admin" in iss
    assert "PrivilegesRequiredOverridesAllowed=dialog" in iss
    assert "UninstallDisplayIcon={app}\\AriaWin.exe" in iss
    assert r'Source: "..\dist\AriaWin\*"; DestDir: "{app}"' in iss


def test_find_aria2_binary_in_onedir_and_sibling_bin(tmp_path: Path, monkeypatch) -> None:
    app_dir = tmp_path / "AriaWin"
    internal_bin = app_dir / "_internal" / "bin"
    internal_bin.mkdir(parents=True)
    exe_path = app_dir / "AriaWin.exe"
    exe_path.write_bytes(b"")
    aria_bin = internal_bin / "aria2c.exe"
    aria_bin.write_bytes(b"")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_path))
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)

    assert find_aria2_binary() == str(aria_bin)
