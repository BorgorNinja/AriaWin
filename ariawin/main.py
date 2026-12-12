"""Entry point for AriaWin desktop GUI."""

from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from ariawin.ui.main_window import MainWindow
from ariawin.ui.theme import DARK_QSS


def _find_icon_path() -> Path | None:
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        if hasattr(sys, "_MEIPASS"):
            candidates.append(Path(getattr(sys, "_MEIPASS")) / "assets" / "ariawin.ico")
        exe_dir = Path(sys.executable).resolve().parent
        candidates.extend([
            exe_dir / "assets" / "ariawin.ico",
            exe_dir / "_internal" / "assets" / "ariawin.ico",
        ])
    candidates.append(Path(__file__).resolve().parent.parent / "assets" / "ariawin.ico")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("AriaWin")
    app.setStyleSheet(DARK_QSS)
    icon_path = _find_icon_path()
    icon = QIcon(str(icon_path)) if icon_path is not None else None
    if icon is not None:
        app.setWindowIcon(icon)
    window = MainWindow()
    if icon is not None:
        window.setWindowIcon(icon)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
