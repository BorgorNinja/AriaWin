"""Entry point for AriaWin desktop GUI."""

from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from ariawin.ui.main_window import MainWindow
from ariawin.ui.theme import DARK_QSS


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("AriaWin")
    app.setStyleSheet(DARK_QSS)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
