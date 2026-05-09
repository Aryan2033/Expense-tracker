from __future__ import annotations


def build_stylesheet() -> str:
    return """
    QWidget {
        color: #1f2933;
        font-family: "Segoe UI";
        font-size: 10pt;
    }
    QMainWindow, QWidget#AppRoot {
        background: #f3f5f7;
    }
    QDialog {
        background: #f3f5f7;
    }
    QDialog#CatalogDialog {
        background: #f3f5f7;
    }
    QWidget#RightPanel {
        background: transparent;
    }
    QLabel {
        background: transparent;
    }
    QMenuBar {
        background: #f3f5f7;
        border-bottom: 1px solid #d8dee6;
        padding: 4px 8px;
    }
    QMenuBar::item {
        background: transparent;
        border-radius: 6px;
        padding: 6px 10px;
        color: #46525e;
    }
    QMenuBar::item:selected {
        background: #e8edf3;
        color: #1f2933;
    }
    QMenu {
        background: #ffffff;
        border: 1px solid #d8dee6;
        padding: 6px;
        color: #1f2933;
    }
    QMenu::item {
        border-radius: 6px;
        padding: 7px 12px;
    }
    QMenu::item:selected {
        background: #e8edf3;
        color: #1f2933;
    }
    QToolBar {
        background: transparent;
        border: none;
        spacing: 8px;
        padding: 8px 12px 4px 12px;
    }
    QToolButton {
        background: #ffffff;
        border: 1px solid #d5dbe3;
        border-radius: 8px;
        min-height: 22px;
        padding: 8px 14px;
        color: #33414d;
    }
    QToolButton:hover {
        background: #f5f8fb;
    }
    QToolButton:pressed {
        background: #e9eef4;
    }
    QLabel[role="eyebrow"] {
        color: #5d6974;
        font-size: 8.6pt;
        font-weight: 700;
    }
    QLabel[role="title"] {
        font-size: 17pt;
        font-weight: 700;
        color: #16202a;
    }
    QLabel[role="section"] {
        font-size: 10.5pt;
        font-weight: 700;
        color: #21303c;
    }
    QLabel[role="fieldLabel"] {
        color: #51606d;
        font-size: 9.2pt;
        font-weight: 600;
        padding-left: 2px;
    }
    QLabel[role="metricValue"] {
        font-size: 15pt;
        font-weight: 700;
        color: #16202a;
    }
    QLabel[role="metricLabel"] {
        color: #697582;
        font-size: 9pt;
        font-weight: 600;
    }
    QLabel[role="breakdownName"] {
        color: #5a6876;
        font-size: 8.8pt;
        font-weight: 600;
    }
    QLabel[role="breakdownAmount"] {
        color: #1a2a39;
        font-size: 10.5pt;
        font-weight: 700;
    }
    QLabel[role="muted"] {
        color: #67727e;
    }
    QLabel[role="chip"] {
        color: #5c6773;
        padding: 1px 0px 0px 0px;
        font-size: 9pt;
        font-weight: 600;
    }
    QLabel[role="countChip"], QLabel[role="modeBadge"] {
        background: #eef2f6;
        border: 1px solid #d6dde6;
        border-radius: 999px;
        color: #50606d;
        padding: 4px 10px;
        font-size: 8.5pt;
        font-weight: 700;
    }
    QLabel[mode="edit"] {
        background: #fff1ea;
        border: 1px solid #f1d3c5;
        color: #9b5a3d;
    }
    QLabel[role="hint"] {
        color: #6a7580;
        font-size: 8.8pt;
    }
    QFrame[card="true"] {
        background: #ffffff;
        border: 1px solid #d9e0e7;
        border-radius: 14px;
    }
    QFrame[metricCard="true"] {
        background: #f9fbfc;
        border: 1px solid #dde4ea;
        border-radius: 12px;
    }
    QFrame[metricCardAccent="true"] {
        background: #f9fbfc;
        border: 1px solid #dde4ea;
    }
    QFrame[fieldGroup="true"] {
        background: transparent;
        border: none;
    }
    QFrame[breakdownRow="true"] {
        background: #f6f9fc;
        border: 1px solid #dfe7ef;
        border-radius: 10px;
    }
    QFrame[breakdownCard="true"] {
        background: #f7fafc;
        border: 1px solid #dde6ef;
        border-radius: 10px;
    }
    QTabWidget::pane {
        background: #ffffff;
        border: 1px solid #cfd7e1;
        border-radius: 10px;
        top: -1px;
    }
    QTabBar::tab {
        background: #e9eef4;
        color: #45525f;
        border: 1px solid #cfd7e1;
        border-bottom: none;
        border-top-left-radius: 8px;
        border-top-right-radius: 8px;
        padding: 8px 12px;
        min-height: 20px;
        margin-right: 2px;
    }
    QTabBar::tab:selected {
        background: #ffffff;
        color: #1f2933;
    }
    QTabBar::tab:!selected:hover {
        background: #dee6ee;
    }
    QListWidget {
        background: #ffffff;
        color: #1f2933;
        border: 1px solid #cfd7e1;
        border-radius: 8px;
        outline: none;
    }
    QListWidget::item {
        color: #1f2933;
        padding: 6px 10px;
        min-height: 24px;
    }
    QListWidget::item:selected {
        background: #e3edf8;
        color: #16202a;
    }
    QAbstractItemView {
        selection-background-color: #e3edf8;
        selection-color: #16202a;
    }
    QListView {
        background: #ffffff;
        color: #1f2933;
    }
    QLineEdit, QComboBox, QDateEdit {
        background: #ffffff;
        border: 1px solid #ccd5de;
        border-radius: 8px;
        min-height: 24px;
        selection-background-color: #dbe8f6;
        selection-color: #1f2933;
        color: #1f2933;
    }
    QLineEdit {
        padding: 0 12px;
    }
    QComboBox, QDateEdit {
        padding: 0 30px 0 12px;
    }
    QComboBox QAbstractItemView {
        background: #ffffff;
        color: #1f2933;
        border: 1px solid #ccd5de;
        selection-background-color: #dbe8f6;
        selection-color: #16202a;
        outline: none;
    }
    QComboBox QAbstractItemView::item {
        min-height: 28px;
        padding: 6px 10px;
        color: #1f2933;
    }
    QComboBox QAbstractItemView::item:selected {
        background: #dbe8f6;
        color: #16202a;
    }
    QComboBox QAbstractItemView::item:hover {
        background: #eef4fb;
        color: #16202a;
    }
    QComboBox:on {
        background: #ffffff;
        color: #1f2933;
    }
    QToolTip {
        background: #16202a;
        color: #ffffff;
        border: 1px solid #16202a;
        padding: 6px 8px;
        border-radius: 6px;
    }
    QLineEdit:hover, QComboBox:hover, QDateEdit:hover {
        border: 1px solid #bec8d3;
    }
    QLineEdit:focus, QComboBox:focus, QDateEdit:focus {
        border: 1px solid #4d84c4;
    }
    QLineEdit[amountField="true"] {
        background: #ffffff;
        border: 1px solid #a8bed7;
        border-radius: 8px;
        font-size: 14pt;
        font-weight: 700;
        min-height: 32px;
        padding: 0 14px;
        color: #16202a;
    }
    QComboBox::drop-down, QDateEdit::drop-down {
        background: transparent;
        border: none;
        width: 28px;
    }
    QComboBox::down-arrow, QDateEdit::down-arrow {
        width: 10px;
        height: 10px;
    }
    QPushButton {
        background: #ffffff;
        border: 1px solid #cfd7e1;
        border-radius: 8px;
        min-height: 22px;
        padding: 0 15px;
        color: #33414d;
        font-weight: 600;
    }
    QPushButton:hover {
        background: #f4f8fb;
    }
    QPushButton:pressed {
        background: #e9eef4;
    }
    QPushButton[primary="true"] {
        background: #3f79b8;
        border: 1px solid #3f79b8;
        color: #ffffff;
        padding: 0 18px;
    }
    QPushButton[primary="true"]:hover {
        background: #366da9;
    }
    QPushButton[danger="true"] {
        background: #fff5f1;
        border: 1px solid #ebd2c8;
        color: #a15a43;
    }
    QPushButton[filterChip="true"] {
        background: #f7fafd;
        border: 1px solid #d5deea;
        color: #435668;
        padding: 0 12px;
        border-radius: 14px;
        font-size: 8.8pt;
        font-weight: 600;
    }
    QPushButton[filterChip="true"]:hover {
        background: #eef4fb;
    }
    QPushButton[filterChip="true"]:checked {
        background: #3f79b8;
        border: 1px solid #3f79b8;
        color: #ffffff;
    }
    QHeaderView::section {
        background: #f3f6f9;
        border: none;
        border-bottom: 1px solid #d8dee6;
        padding: 10px 12px;
        font-size: 8.8pt;
        font-weight: 700;
        color: #5b6874;
    }
    QTableView {
        background: #ffffff;
        border: 1px solid #dbe2e9;
        border-radius: 10px;
        alternate-background-color: #f8fafc;
        gridline-color: transparent;
        outline: none;
        padding: 0px;
        color: #1f2933;
    }
    QTableView:hover {
        border: 1px solid #d1d9e2;
    }
    QTableView:focus {
        border: 1px solid #4d84c4;
    }
    QTableView::item {
        padding: 8px 10px;
        border-bottom: 1px solid #eef2f6;
    }
    QTableView::item:selected {
        background: #e3edf8;
        color: #16202a;
    }
    QScrollBar:vertical {
        background: transparent;
        width: 10px;
        margin: 6px 0 6px 0;
    }
    QScrollBar::handle:vertical {
        background: #c8d0d9;
        border-radius: 5px;
        min-height: 30px;
    }
    QScrollBar::handle:vertical:hover {
        background: #b9c3cd;
    }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
        height: 0px;
    }
    QProgressBar {
        background: #eef2f6;
        border: 1px solid #d6dde6;
        border-radius: 6px;
    }
    QProgressBar::chunk {
        background: #3f79b8;
        border-radius: 6px;
    }
    QStatusBar {
        background: #ffffff;
        border-top: 1px solid #d8dee6;
        color: #5c6773;
    }
    """
