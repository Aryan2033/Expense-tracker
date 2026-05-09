from __future__ import annotations

from datetime import datetime
from pathlib import Path

from expense_tracker.data import Database

from .export_service import ExportService


class MaintenanceService:
    def __init__(self, database: Database, export_service: ExportService) -> None:
        self.database = database
        self.export_service = export_service

    def backup_database(self, destination: str | Path) -> Path:
        return self.database.backup_to(destination)

    def restore_database(self, source: str | Path) -> Path:
        return self.database.restore_from(source)

    def backup_live_workbook(self, destination: str | Path) -> Path:
        return self.export_service.backup_live_workbook(destination)

    def rebuild_live_workbook(self) -> Path:
        return self.export_service.rebuild_live_workbook()

    @staticmethod
    def timestamped_backup_name(prefix: str, suffix: str) -> str:
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        return f"{prefix}-{stamp}{suffix}"
