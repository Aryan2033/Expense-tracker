from __future__ import annotations

from pathlib import Path


APP_DIR_NAME = "ExpenseTracker"
DB_FILE_NAME = "expense_tracker.db"
LIVE_EXPORT_FILE_NAME = "expense-tracker-live.xlsx"
LEGACY_WORKBOOK_NAME = "Expense_Tracker.xlsx"


def get_app_data_dir() -> Path:
    location: str | None = None
    try:
        from PyQt6.QtCore import QStandardPaths

        location = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppDataLocation
        )
    except ImportError:
        location = None

    if location:
        app_dir = Path(location)
    else:
        app_dir = Path.home() / APP_DIR_NAME

    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


def get_database_path() -> Path:
    return get_app_data_dir() / DB_FILE_NAME


def get_documents_dir() -> Path:
    location: str | None = None
    try:
        from PyQt6.QtCore import QStandardPaths

        location = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DocumentsLocation
        )
    except ImportError:
        location = None

    if location:
        documents_dir = Path(location)
    else:
        documents_dir = Path.home() / "Documents"

    documents_dir.mkdir(parents=True, exist_ok=True)
    return documents_dir


def get_live_export_path() -> Path:
    existing_workbook = find_existing_legacy_workbook()
    if existing_workbook is not None:
        return existing_workbook

    export_dir = get_documents_dir() / APP_DIR_NAME
    export_dir.mkdir(parents=True, exist_ok=True)
    return export_dir / LIVE_EXPORT_FILE_NAME


def find_existing_legacy_workbook() -> Path | None:
    home = Path.home()
    candidates = [
        home / "OneDrive" / "Desktop" / LEGACY_WORKBOOK_NAME,
        home / "Desktop" / LEGACY_WORKBOOK_NAME,
        home / "OneDrive" / "Documents" / LEGACY_WORKBOOK_NAME,
        home / "Documents" / LEGACY_WORKBOOK_NAME,
    ]

    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None
