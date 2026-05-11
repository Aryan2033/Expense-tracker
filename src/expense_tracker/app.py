from __future__ import annotations

import sys

from pathlib import Path

from PyQt6.QtWidgets import QApplication

from expense_tracker.data import CatalogRepository, Database, SettingsRepository, TransactionRepository
from expense_tracker.data import BudgetRepository, TemplateRepository
from expense_tracker.services import (
    BudgetService,
    CatalogService,
    ExpenseService,
    ExportService,
    MaintenanceService,
    SettingsService,
    SummaryService,
    TemplateService,
)
from expense_tracker.ui import MainWindow
from expense_tracker.ui.theme import build_stylesheet
from expense_tracker.utils.paths import get_database_path


def main() -> int:
    application = QApplication(sys.argv)
    application.setApplicationName("Expense Tracker")
    application.setOrganizationName("LocalFirstApps")
    application.setStyle("Fusion")
    application.setStyleSheet(build_stylesheet())

    database = Database(get_database_path())
    database.initialize()

    catalog_repository = CatalogRepository(database)
    budget_repository = BudgetRepository(database)
    template_repository = TemplateRepository(database)
    transaction_repository = TransactionRepository(database)
    settings_repository = SettingsRepository(database)
    catalog_service = CatalogService(catalog_repository)
    budget_service = BudgetService(budget_repository, catalog_repository)
    template_service = TemplateService(template_repository, catalog_repository)
    expense_service = ExpenseService(transaction_repository, catalog_repository)
    settings_service = SettingsService(settings_repository)
    configured_workbook_path = settings_service.get_live_workbook_path()
    export_service = ExportService(
        transaction_repository,
        catalog_repository,
        live_export_path=Path(configured_workbook_path) if configured_workbook_path else None,
    )
    maintenance_service = MaintenanceService(database, export_service)
    bootstrap_result = export_service.maybe_bootstrap_from_live_workbook(
        catalog_service=catalog_service,
        expense_service=expense_service,
        settings_service=settings_service,
    )

    startup_notice = None
    if bootstrap_result["imported"]:
        startup_notice = (
            f"Imported {bootstrap_result['rows']} transactions from "
            f"{export_service.get_live_workbook_path().name}."
        )

    window = MainWindow(
        catalog_service=catalog_service,
        budget_service=budget_service,
        template_service=template_service,
        expense_service=expense_service,
        summary_service=SummaryService(database),
        export_service=export_service,
        maintenance_service=maintenance_service,
        settings_service=settings_service,
        startup_notice=startup_notice,
    )
    window.show()
    return application.exec()
