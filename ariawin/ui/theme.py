"""Dark UI stylesheet for AriaWin."""

DARK_QSS = """
QMainWindow, QDialog {
    background-color: #0f141c;
    color: #e6edf3;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}
QWidget {
    color: #e6edf3;
}
QGroupBox {
    background-color: #161d27;
    border: 1px solid #263140;
    border-radius: 8px;
    margin-top: 10px;
    padding: 12px 10px 10px 10px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #7dd3fc;
}
QLineEdit, QSpinBox, QComboBox, QPlainTextEdit {
    background-color: #0b1017;
    border: 1px solid #2b384a;
    border-radius: 6px;
    padding: 6px 9px;
    color: #e6edf3;
    selection-background-color: #0284c7;
}
QLineEdit:focus, QSpinBox:focus, QPlainTextEdit:focus {
    border-color: #38bdf8;
}
QPushButton {
    background-color: #1f2a38;
    border: 1px solid #304055;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #283649;
    border-color: #38bdf8;
}
QPushButton:pressed {
    background-color: #16202c;
}
QPushButton:disabled {
    color: #6b7280;
    background-color: #141a22;
    border-color: #1f2733;
}
QPushButton#PrimaryBtn {
    background-color: #0284c7;
    border-color: #0ea5e9;
    color: #ffffff;
}
QPushButton#PrimaryBtn:hover {
    background-color: #0ea5e9;
}
QPushButton#DangerBtn {
    background-color: #7f1d1d;
    border-color: #b91c1c;
    color: #fee2e2;
}
QListWidget, QTableWidget {
    background-color: #0b1017;
    border: 1px solid #263140;
    border-radius: 6px;
    gridline-color: #1c2532;
    alternate-background-color: #111822;
}
QHeaderView::section {
    background-color: #161d27;
    color: #94a3b8;
    border: none;
    border-bottom: 1px solid #263140;
    padding: 6px 8px;
    font-weight: 600;
}
QListWidget::item {
    padding: 8px;
    border-bottom: 1px solid #17202c;
}
QListWidget::item:selected, QTableWidget::item:selected {
    background-color: #16324a;
    color: #f8fafc;
}
QProgressBar {
    background-color: #0b1017;
    border: 1px solid #263140;
    border-radius: 5px;
    color: #f8fafc;
    font-size: 11px;
    font-weight: 600;
    min-height: 20px;
    max-height: 22px;
    text-align: center;
}
QProgressBar::chunk {
    background-color: #0284c7;
    border-radius: 4px;
}
QProgressBar[transferKind="upload"]::chunk,
QProgressBar[transferKind="send"]::chunk {
    background-color: #10b981;
}
QProgressBar[transferKind="receive"]::chunk {
    background-color: #0ea5e9;
}
QStatusBar {
    background-color: #0b1017;
    border-top: 1px solid #222c3a;
    color: #94a3b8;
}
"""
