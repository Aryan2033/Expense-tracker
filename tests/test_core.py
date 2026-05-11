from __future__ import annotations

import importlib.util
import sys
import unittest
from datetime import date
from pathlib import Path
from uuid import uuid4


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_PATH = PROJECT_ROOT / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from expense_tracker.data import CatalogRepository, Database, SettingsRepository, TransactionRepository
from expense_tracker.data import BudgetRepository, TemplateRepository
from expense_tracker.models import ExpenseInput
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


class ExpenseTrackerCoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.export_destination = PROJECT_ROOT / "test-export.xlsx"
        self.live_export_destination = PROJECT_ROOT / "test-live-export.xlsx"
        self.import_workbook_destination = PROJECT_ROOT / "import-source.xlsx"
        self.backup_destination = PROJECT_ROOT / f"test-backup-{uuid4().hex}.sqlite3"
        self.database = Database(":memory:")
        self.database.initialize()

        self.catalog_repository = CatalogRepository(self.database)
        self.budget_repository = BudgetRepository(self.database)
        self.template_repository = TemplateRepository(self.database)
        self.transaction_repository = TransactionRepository(self.database)
        self.settings_repository = SettingsRepository(self.database)

        self.catalog_service = CatalogService(self.catalog_repository)
        self.budget_service = BudgetService(self.budget_repository, self.catalog_repository)
        self.template_service = TemplateService(self.template_repository, self.catalog_repository)
        self.expense_service = ExpenseService(
            self.transaction_repository,
            self.catalog_repository,
        )
        self.summary_service = SummaryService(self.database)
        self.settings_service = SettingsService(self.settings_repository)
        self.export_service = ExportService(
            self.transaction_repository,
            self.catalog_repository,
            live_export_path=self.live_export_destination,
        )
        self.maintenance_service = MaintenanceService(self.database, self.export_service)

    def tearDown(self) -> None:
        self.database.close()
        if self.export_destination.exists():
            self.export_destination.unlink()
        if self.live_export_destination.exists():
            self.live_export_destination.unlink()
        if self.import_workbook_destination.exists():
            self.import_workbook_destination.unlink()
        if self.backup_destination.exists():
            try:
                self.backup_destination.unlink()
            except PermissionError:
                pass

    def test_create_update_delete_and_summary(self) -> None:
        expense_date = date(2026, 4, 16)
        transaction = self.expense_service.create(
            ExpenseInput(
                expense_date=expense_date,
                amount_cents=2599,
                category_id=self._category_id("Food"),
                subcategory_id=self._subcategory_id("Food", "Groceries"),
                payment_method_id=self._payment_method_id("Debit Card"),
                notes="Weekly groceries",
            )
        )

        history = self.expense_service.list_recent(limit=None)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0].notes, "Weekly groceries")
        self.assertEqual(history[0].category_name, "Food")

        updated = self.expense_service.update(
            transaction.id,
            ExpenseInput(
                expense_date=expense_date,
                amount_cents=3199,
                category_id=self._category_id("Food"),
                subcategory_id=self._subcategory_id("Food", "Dining Out"),
                payment_method_id=self._payment_method_id("Credit Card"),
                vendor="Edeka",
                notes="Groceries and lunch",
            ),
        )
        self.assertEqual(updated.amount_cents, 3199)
        self.assertEqual(updated.subcategory_name, "Dining Out")
        self.assertEqual(updated.payment_method_name, "Credit Card")
        self.assertEqual(updated.vendor, "Edeka")

        summary = self.summary_service.get_dashboard(expense_date, month_key="2026-04")
        self.assertEqual(summary.today_total_cents, 3199)
        self.assertEqual(summary.month_total_cents, 3199)
        self.assertEqual(summary.last_7_days_total_cents, 3199)
        self.assertEqual(summary.category_breakdown[0].label, "Food")
        self.assertEqual(summary.payment_breakdown[0].label, "Credit Card")
        self.assertEqual(summary.monthly_totals[0].month_label, "Apr 2026")
        self.assertEqual(summary.selected_month_key, "2026-04")

        self.expense_service.delete(transaction.id)
        self.assertEqual(self.expense_service.list_recent(limit=None), [])
        empty_summary = self.summary_service.get_dashboard(expense_date, month_key="2026-04")
        self.assertEqual(empty_summary.today_total_cents, 0)

    def test_budget_upsert_and_delete(self) -> None:
        category_id = self._category_id("Food")
        self.budget_service.save_budget(category_id=category_id, month_key="2026-05", budget_cents=5000)
        budgets = self.budget_service.list_month("2026-05")
        self.assertEqual(budgets[category_id], 5000)

        # Upsert overwrite
        self.budget_service.save_budget(category_id=category_id, month_key="2026-05", budget_cents=6500)
        budgets = self.budget_service.list_month("2026-05")
        self.assertEqual(budgets[category_id], 6500)

        # Delete by zero
        self.budget_service.save_budget(category_id=category_id, month_key="2026-05", budget_cents=0)
        budgets = self.budget_service.list_month("2026-05")
        self.assertNotIn(category_id, budgets)

    def test_summary_month_key_switches_totals(self) -> None:
        food = self._category_id("Food")
        cash = self._payment_method_id("Cash")

        self.expense_service.create(
            ExpenseInput(
                expense_date=date(2026, 4, 10),
                amount_cents=1000,
                category_id=food,
                payment_method_id=cash,
                notes="Apr expense",
            )
        )
        self.expense_service.create(
            ExpenseInput(
                expense_date=date(2026, 5, 10),
                amount_cents=2000,
                category_id=food,
                payment_method_id=cash,
                notes="May expense",
            )
        )

        april = self.summary_service.get_dashboard(date(2026, 5, 11), month_key="2026-04")
        may = self.summary_service.get_dashboard(date(2026, 5, 11), month_key="2026-05")
        self.assertEqual(april.month_total_cents, 1000)
        self.assertEqual(may.month_total_cents, 2000)

    def test_budget_status_over_and_on_track(self) -> None:
        food = self._category_id("Food")
        cash = self._payment_method_id("Cash")

        # Spent 30.00 in May
        self.expense_service.create(
            ExpenseInput(
                expense_date=date(2026, 5, 2),
                amount_cents=3000,
                category_id=food,
                payment_method_id=cash,
                notes="May spending",
            )
        )

        # Budget 20.00 => over by 10.00
        self.budget_service.save_budget(category_id=food, month_key="2026-05", budget_cents=2000)
        summary = self.summary_service.get_dashboard(date(2026, 5, 3), month_key="2026-05")
        item = next(row for row in summary.budget_items if row.category_id == food)
        self.assertEqual(item.spent_cents, 3000)
        self.assertEqual(item.budget_cents, 2000)
        self.assertEqual(item.delta_cents, -1000)

        # Budget 50.00 => on track remaining 20.00
        self.budget_service.save_budget(category_id=food, month_key="2026-05", budget_cents=5000)
        summary = self.summary_service.get_dashboard(date(2026, 5, 3), month_key="2026-05")
        item = next(row for row in summary.budget_items if row.category_id == food)
        self.assertEqual(item.delta_cents, 2000)

    def test_template_create_use_and_archive(self) -> None:
        template = self.template_service.save_template(
            name="Coffee run",
            category_id=self._category_id("Food"),
            subcategory_id=self._subcategory_id("Food", "Coffee"),
            payment_method_id=self._payment_method_id("Cash"),
            vendor="Cafe",
            amount_cents=450,
            notes="Flat white",
        )

        self.assertEqual(len(self.template_service.list_active()), 1)
        payload = self.template_service.create_expense_input(template.id, date(2026, 5, 9))
        self.assertEqual(payload.expense_date, date(2026, 5, 9))
        self.assertEqual(payload.amount_cents, 450)
        self.assertEqual(payload.vendor, "Cafe")

        self.template_service.archive_template(template.id)
        self.assertEqual(self.template_service.list_active(), [])

    def test_suggestion_last_details_for_vendor(self) -> None:
        self.expense_service.create(
            ExpenseInput(
                expense_date=date(2026, 5, 1),
                amount_cents=300,
                category_id=self._category_id("Food"),
                subcategory_id=self._subcategory_id("Food", "Coffee"),
                payment_method_id=self._payment_method_id("Cash"),
                vendor="Cafe",
            )
        )
        latest = self.expense_service.create(
            ExpenseInput(
                expense_date=date(2026, 5, 3),
                amount_cents=550,
                category_id=self._category_id("Food"),
                subcategory_id=self._subcategory_id("Food", "Coffee"),
                payment_method_id=self._payment_method_id("Credit Card"),
                vendor="Cafe",
            )
        )

        details = self.expense_service.last_details_for_vendor(
            vendor="Cafe",
            category_id=self._category_id("Food"),
        )
        self.assertIsNotNone(details)
        self.assertEqual(details.id, latest.id)
        self.assertEqual(details.amount_cents, 550)
        self.assertEqual(details.payment_method_name, "Credit Card")

    def test_monthly_insights(self) -> None:
        food = self._category_id("Food")
        bills = self._category_id("Bills")
        cash = self._payment_method_id("Cash")
        card = self._payment_method_id("Credit Card")

        self.expense_service.create(
            ExpenseInput(
                expense_date=date(2026, 4, 1),
                amount_cents=1000,
                category_id=food,
                payment_method_id=cash,
            )
        )
        self.expense_service.create(
            ExpenseInput(
                expense_date=date(2026, 5, 1),
                amount_cents=3000,
                category_id=food,
                payment_method_id=card,
            )
        )
        self.expense_service.create(
            ExpenseInput(
                expense_date=date(2026, 5, 2),
                amount_cents=2500,
                category_id=bills,
                payment_method_id=card,
            )
        )
        self.budget_service.save_budget(category_id=food, month_key="2026-05", budget_cents=2500)

        summary = self.summary_service.get_dashboard(date(2026, 5, 3), month_key="2026-05")
        self.assertEqual(summary.insights.highest_category_name, "Food")
        self.assertEqual(summary.insights.highest_category_cents, 3000)
        self.assertEqual(summary.insights.top_payment_method_name, "Credit Card")
        self.assertEqual(summary.insights.top_payment_method_cents, 5500)
        self.assertEqual(summary.insights.biggest_increase_category_name, "Bills")
        self.assertEqual(summary.insights.biggest_increase_cents, 2500)
        self.assertEqual(summary.insights.over_budget_count, 1)

    def test_snapshot_stays_stable_after_catalog_changes(self) -> None:
        expense_date = date(2026, 4, 16)
        category_id = self._category_id("Food")
        subcategory_id = self._subcategory_id("Food", "Groceries")
        payment_method_id = self._payment_method_id("Debit Card")

        transaction = self.expense_service.create(
            ExpenseInput(
                expense_date=expense_date,
                amount_cents=1599,
                category_id=category_id,
                subcategory_id=subcategory_id,
                payment_method_id=payment_method_id,
                notes="Original snapshot",
            )
        )

        self.catalog_service.save_category("Food & Dining", category_id)
        self.catalog_service.save_subcategory(category_id, "Market", subcategory_id)
        self.catalog_service.save_payment_method("Everyday Card", payment_method_id)
        self.catalog_service.archive_category(category_id, archived=True)
        self.catalog_service.archive_subcategory(subcategory_id, archived=True)
        self.catalog_service.archive_payment_method(payment_method_id, archived=True)

        updated = self.expense_service.update(
            transaction.id,
            ExpenseInput(
                expense_date=expense_date,
                amount_cents=1599,
                category_id=category_id,
                subcategory_id=subcategory_id,
                payment_method_id=payment_method_id,
                notes="Edited note only",
            ),
        )

        self.assertEqual(updated.category_name, "Food")
        self.assertEqual(updated.subcategory_name, "Groceries")
        self.assertEqual(updated.payment_method_name, "Debit Card")
        self.assertEqual(updated.notes, "Edited note only")

    def test_settings_defaults_round_trip(self) -> None:
        self.settings_service.save_entry_defaults(
            category_id=self._category_id("Transport"),
            subcategory_id=self._subcategory_id("Transport", "Taxi"),
            payment_method_id=self._payment_method_id("Cash"),
        )

        defaults = self.settings_service.get_entry_defaults()
        self.assertEqual(defaults.category_id, self._category_id("Transport"))
        self.assertEqual(defaults.subcategory_id, self._subcategory_id("Transport", "Taxi"))
        self.assertEqual(defaults.payment_method_id, self._payment_method_id("Cash"))

    def test_workbook_sync_path_round_trip(self) -> None:
        workbook_path = str(PROJECT_ROOT / "custom-live-workbook.xlsx")
        self.settings_service.save_workbook_sync_state(
            path=workbook_path,
            last_sync_status="synced",
            last_sync_at="2026-05-06T08:00:00+02:00",
            last_error="",
        )

        state = self.settings_service.get_workbook_sync_state()
        self.assertEqual(state["path"], workbook_path)
        self.assertEqual(state["last_sync_status"], "synced")
        self.assertEqual(self.settings_service.get_live_workbook_path(), workbook_path)

    def test_ui_state_round_trip(self) -> None:
        self.settings_service.save_ui_state(
            active_page=1,
            history_filter="coffee",
            history_scope="month",
            history_category_id=5,
            history_payment_method_id=3,
            history_has_notes=True,
            sort_column=4,
            sort_order="asc",
        )

        state = self.settings_service.get_ui_state()
        self.assertEqual(state["active_page"], 1)
        self.assertEqual(state["history_filter"], "coffee")
        self.assertEqual(state["history_scope"], "month")
        self.assertEqual(state["history_category_id"], 5)
        self.assertTrue(state["history_has_notes"])
        self.assertEqual(state["sort_order"], "asc")

    def test_delete_and_recreate_restores_transaction(self) -> None:
        original = self.expense_service.create(
            ExpenseInput(
                expense_date=date(2026, 4, 16),
                amount_cents=1250,
                category_id=self._category_id("Food"),
                subcategory_id=self._subcategory_id("Food", "Coffee"),
                payment_method_id=self._payment_method_id("Cash"),
                vendor="Cafe",
                notes="Latte",
            )
        )

        self.expense_service.delete(original.id)
        restored = self.expense_service.recreate(original)

        self.assertNotEqual(restored.id, original.id)
        self.assertEqual(restored.amount_cents, original.amount_cents)
        self.assertEqual(restored.vendor, "Cafe")
        self.assertEqual(len(self.expense_service.list_recent(limit=None)), 1)

    def test_database_backup_and_restore_round_trip(self) -> None:
        backup_path = self.backup_destination
        if backup_path.exists():
            backup_path.unlink()

        self.expense_service.create(
            ExpenseInput(
                expense_date=date(2026, 4, 16),
                amount_cents=999,
                category_id=self._category_id("Food"),
                subcategory_id=self._subcategory_id("Food", "Coffee"),
                payment_method_id=self._payment_method_id("Cash"),
                notes="Backup test",
            )
        )

        self.maintenance_service.backup_database(backup_path)
        self.expense_service.delete(self.expense_service.list_recent(limit=None)[0].id)
        self.assertEqual(len(self.expense_service.list_recent(limit=None)), 0)

        self.maintenance_service.restore_database(backup_path)
        restored_history = self.expense_service.list_recent(limit=None)
        self.assertEqual(len(restored_history), 1)
        self.assertEqual(restored_history[0].notes, "Backup test")

    @unittest.skipUnless(
        importlib.util.find_spec("openpyxl") is not None,
        "openpyxl is not installed",
    )
    def test_export_writes_expected_headers(self) -> None:
        self.expense_service.create(
            ExpenseInput(
                expense_date=date(2026, 4, 16),
                amount_cents=4200,
                category_id=self._category_id("Shopping"),
                subcategory_id=self._subcategory_id("Shopping", "Home"),
                payment_method_id=self._payment_method_id("Bank Transfer"),
                vendor="Ikea",
                notes="Desk lamp",
            )
        )

        exported_path = self.export_service.export_xlsx(self.export_destination)

        from openpyxl import load_workbook

        workbook = load_workbook(exported_path)
        sheet = workbook["Transactions"]
        self.assertEqual(
            [cell.value for cell in sheet[1]],
            [
                "Date",
                "Month",
                "Year",
                "Main Category",
                "Sub-Category",
                "Vendor",
                "Payment Method",
                "AmountEUR",
                "Notes",
                "Column1",
                "bank",
            ],
        )
        self.assertEqual(sheet["D2"].value, "Shopping")
        self.assertEqual(sheet["E2"].value, "Home")
        self.assertEqual(sheet["F2"].value, "Ikea")
        self.assertEqual(sheet["G2"].value, "Bank Transfer")
        self.assertEqual(sheet["H2"].value, 42)
        workbook.close()

    @unittest.skipUnless(
        importlib.util.find_spec("openpyxl") is not None,
        "openpyxl is not installed",
    )
    def test_live_workbook_stays_in_sync_after_delete(self) -> None:
        first = self.expense_service.create(
            ExpenseInput(
                expense_date=date(2026, 4, 16),
                amount_cents=1200,
                category_id=self._category_id("Food"),
                subcategory_id=self._subcategory_id("Food", "Coffee"),
                payment_method_id=self._payment_method_id("Cash"),
                vendor="Cafe",
                notes="Coffee",
            )
        )
        self.expense_service.create(
            ExpenseInput(
                expense_date=date(2026, 4, 16),
                amount_cents=3400,
                category_id=self._category_id("Bills"),
                subcategory_id=self._subcategory_id("Bills", "Phone"),
                payment_method_id=self._payment_method_id("Bank Transfer"),
                vendor="Vodafone",
                notes="Phone bill",
            )
        )

        exported_path = self.export_service.sync_live_workbook()

        from openpyxl import load_workbook

        workbook = load_workbook(exported_path)
        sheet = workbook["Transactions"]
        self.assertEqual(sheet.max_row, 3)
        workbook.close()

        self.expense_service.delete(first.id)
        self.export_service.sync_live_workbook()

        workbook = load_workbook(exported_path)
        sheet = workbook["Transactions"]
        rows = list(sheet.iter_rows(values_only=True))
        self.assertEqual(sheet.max_row, 2)
        self.assertEqual(rows[1][3], "Bills")
        self.assertEqual(rows[1][5], "Vodafone")
        self.assertEqual(rows[1][6], "Bank Transfer")
        workbook.close()

    @unittest.skipUnless(
        importlib.util.find_spec("openpyxl") is not None,
        "openpyxl is not installed",
    )
    def test_existing_workbook_is_imported_into_database(self) -> None:
        from openpyxl import Workbook

        workbook_path = self.import_workbook_destination
        workbook = Workbook()
        setup = workbook.active
        setup.title = "Setup"
        setup["A1"] = "Main Category"
        setup["D1"] = "Main Category"
        setup["E1"] = "Sub-Category"
        setup["G1"] = "Payment Method"
        setup["A2"] = "Food"
        setup["A3"] = "Travel"
        setup["D2"] = "Food"
        setup["E2"] = "Bakery"
        setup["D3"] = "Travel"
        setup["E3"] = "Train"
        setup["G2"] = "Cash"
        setup["G3"] = "Card"

        transactions = workbook.create_sheet("Transactions")
        transactions.append(
            [
                "Date",
                "Month",
                "Year",
                "Main Category",
                "Sub-Category",
                "Vendor",
                "Payment Method",
                "AmountEUR",
                "Notes",
                "Column1",
                "bank",
            ]
        )
        transactions.append(
            [
                date(2026, 4, 1),
                '=IF(A2="","",MONTH(A2))',
                '=IF(A2="","",YEAR(A2))',
                "Food",
                "Bakery",
                "Aldi",
                "Cash",
                3.50,
                "Bread",
                None,
                None,
            ]
        )
        transactions.append(
            [
                date(2026, 4, 2),
                '=IF(A3="","",MONTH(A3))',
                '=IF(A3="","",YEAR(A3))',
                "Travel",
                "Train",
                "DB",
                "Card",
                12.40,
                "Regional ticket",
                2000,
                None,
            ]
        )
        workbook.save(workbook_path)
        workbook.close()

        import_database = Database(":memory:")
        import_database.initialize()
        import_catalog_repository = CatalogRepository(import_database)
        import_transaction_repository = TransactionRepository(import_database)
        import_settings_repository = SettingsRepository(import_database)

        import_catalog_service = CatalogService(import_catalog_repository)
        import_expense_service = ExpenseService(
            import_transaction_repository,
            import_catalog_repository,
        )
        import_settings_service = SettingsService(import_settings_repository)
        import_export_service = ExportService(
            import_transaction_repository,
            import_catalog_repository,
            live_export_path=workbook_path,
        )

        result = import_export_service.maybe_bootstrap_from_live_workbook(
            catalog_service=import_catalog_service,
            expense_service=import_expense_service,
            settings_service=import_settings_service,
        )

        self.assertTrue(result["imported"])
        self.assertEqual(result["rows"], 2)

        history = import_expense_service.list_recent(limit=None)
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0].vendor, "DB")
        self.assertEqual(history[1].vendor, "Aldi")
        category_names = {
            category.name for category in import_catalog_service.list_categories()
        }
        payment_method_names = {
            method.name for method in import_catalog_service.list_payment_methods()
        }
        self.assertIn("Food", category_names)
        self.assertIn("Travel", category_names)
        self.assertIn("Cash", payment_method_names)
        self.assertIn("Card", payment_method_names)

        import_database.close()

    @unittest.skipUnless(
        importlib.util.find_spec("openpyxl") is not None,
        "openpyxl is not installed",
    )
    def test_import_rejects_unexpected_transaction_headers(self) -> None:
        from openpyxl import Workbook

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Transactions"
        sheet.append(["Wrong", "Headers"])
        workbook.save(self.import_workbook_destination)
        workbook.close()

        with self.assertRaisesRegex(ValueError, "unexpected transaction headers"):
            self.export_service.import_workbook(
                self.import_workbook_destination,
                catalog_service=self.catalog_service,
                expense_service=self.expense_service,
            )

    def _category_id(self, name: str) -> int:
        categories = {category.name: category.id for category in self.catalog_service.list_categories(include_archived=True)}
        return categories[name]

    def _subcategory_id(self, category_name: str, subcategory_name: str) -> int:
        category_id = self._category_id(category_name)
        subcategories = {
            subcategory.name: subcategory.id
            for subcategory in self.catalog_service.list_subcategories(
                category_id=category_id,
                include_archived=True,
            )
        }
        return subcategories[subcategory_name]

    def _payment_method_id(self, name: str) -> int:
        payment_methods = {
            method.name: method.id
            for method in self.catalog_service.list_payment_methods(include_archived=True)
        }
        return payment_methods[name]


if __name__ == "__main__":
    unittest.main()
