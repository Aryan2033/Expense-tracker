from __future__ import annotations

import os
import tempfile
from collections import defaultdict, deque
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from shutil import copy2
from typing import TYPE_CHECKING

from openpyxl import Workbook, load_workbook
from openpyxl.utils.cell import range_boundaries
from openpyxl.worksheet.table import Table, TableStyleInfo

from expense_tracker.data import CatalogRepository, TransactionRepository
from expense_tracker.models import ExpenseInput, TransactionRecord
from expense_tracker.utils.money import cents_to_decimal
from expense_tracker.utils.paths import get_live_export_path

if TYPE_CHECKING:
    from expense_tracker.services.catalog_service import CatalogService
    from expense_tracker.services.expense_service import ExpenseService
    from expense_tracker.services.settings_service import SettingsService


class ExportService:
    TRANSACTIONS_SHEET_NAME = "Transactions"
    SETUP_SHEET_NAME = "Setup"
    TRANSACTIONS_TABLE_NAME = "tblTransactions"
    TRANSACTION_HEADERS = [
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

    def __init__(
        self,
        transactions: TransactionRepository,
        catalog_repository: CatalogRepository,
        *,
        live_export_path: str | Path | None = None,
    ) -> None:
        self.transactions = transactions
        self.catalog_repository = catalog_repository
        self.live_export_path = (
            Path(live_export_path) if live_export_path else get_live_export_path()
        )

    def export_xlsx(self, file_path: str | Path) -> Path:
        destination = Path(file_path)
        destination.parent.mkdir(parents=True, exist_ok=True)

        workbook = self._load_or_create_workbook(destination)
        try:
            extras_map = self._collect_existing_transaction_extras(
                workbook[self.TRANSACTIONS_SHEET_NAME]
                if self.TRANSACTIONS_SHEET_NAME in workbook.sheetnames
                else None
            )
            self._write_transactions_sheet(workbook, extras_map)
            self._write_setup_sheet(workbook)
            self._save_atomically(workbook, destination)
        finally:
            workbook.close()
        return destination

    def sync_live_workbook(self) -> Path:
        return self.export_xlsx(self.live_export_path)

    def rebuild_live_workbook(self) -> Path:
        return self.export_xlsx(self.live_export_path)

    def backup_live_workbook(self, destination: str | Path) -> Path:
        source = self.live_export_path
        if not source.exists():
            raise FileNotFoundError(source)

        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        copy2(source, target)
        return target

    def get_live_workbook_path(self) -> Path:
        return self.live_export_path

    def set_live_workbook_path(self, file_path: str | Path) -> Path:
        self.live_export_path = Path(file_path)
        return self.live_export_path

    def maybe_bootstrap_from_live_workbook(
        self,
        *,
        catalog_service: CatalogService,
        expense_service: ExpenseService,
        settings_service: SettingsService,
    ) -> dict[str, object]:
        workbook_path = self.live_export_path
        settings_service.save_workbook_sync_state(path=str(workbook_path))

        if not workbook_path.exists():
            return {"imported": False, "reason": "missing_workbook", "rows": 0}

        if self.transactions.count() > 0:
            return {"imported": False, "reason": "database_not_empty", "rows": 0}

        state = settings_service.get_workbook_sync_state()
        if state.get("import_completed") and state.get("path") == str(workbook_path):
            return {"imported": False, "reason": "already_imported", "rows": 0}

        imported_rows = self.import_workbook(
            workbook_path,
            catalog_service=catalog_service,
            expense_service=expense_service,
        )
        settings_service.save_workbook_sync_state(
            path=str(workbook_path),
            import_completed=True,
            imported_rows=imported_rows,
        )
        return {
            "imported": imported_rows > 0,
            "reason": "imported" if imported_rows > 0 else "no_rows_found",
            "rows": imported_rows,
        }

    def import_workbook(
        self,
        workbook_path: str | Path,
        *,
        catalog_service: CatalogService,
        expense_service: ExpenseService,
    ) -> int:
        source = Path(workbook_path)
        workbook = load_workbook(source, read_only=True, data_only=True)
        try:
            caches = self._build_catalog_caches(catalog_service)
            if self.SETUP_SHEET_NAME in workbook.sheetnames:
                self._import_setup_sheet(
                    workbook[self.SETUP_SHEET_NAME],
                    catalog_service=catalog_service,
                    caches=caches,
                )
            if self.TRANSACTIONS_SHEET_NAME not in workbook.sheetnames:
                return 0
            self._validate_transaction_headers(workbook[self.TRANSACTIONS_SHEET_NAME])
            return self._import_transactions_sheet(
                workbook[self.TRANSACTIONS_SHEET_NAME],
                expense_service=expense_service,
                catalog_service=catalog_service,
                caches=caches,
            )
        finally:
            workbook.close()

    def _load_or_create_workbook(self, destination: Path):
        if destination.exists():
            return load_workbook(destination)

        workbook = Workbook()
        default_sheet = workbook.active
        workbook.remove(default_sheet)
        workbook.create_sheet(self.SETUP_SHEET_NAME)
        workbook.create_sheet(self.TRANSACTIONS_SHEET_NAME)
        return workbook

    def _write_transactions_sheet(self, workbook, extras_map) -> None:
        if self.TRANSACTIONS_SHEET_NAME in workbook.sheetnames:
            sheet = workbook[self.TRANSACTIONS_SHEET_NAME]
        else:
            sheet = workbook.create_sheet(self.TRANSACTIONS_SHEET_NAME)

        self._clear_sheet(sheet)
        sheet.append(self.TRANSACTION_HEADERS)

        transactions = list(reversed(self.transactions.list_all()))
        for row_index, transaction in enumerate(transactions, start=2):
            extra_value_1, extra_value_2 = self._consume_existing_extras(
                extras_map,
                transaction,
            )
            sheet.append(
                [
                    transaction.expense_date,
                    self._month_formula(row_index),
                    self._year_formula(row_index),
                    transaction.category_name,
                    transaction.subcategory_name or "",
                    transaction.vendor,
                    transaction.payment_method_name,
                    cents_to_decimal(transaction.amount_cents),
                    transaction.notes,
                    extra_value_1,
                    extra_value_2,
                ]
            )

        self._apply_transaction_sheet_formatting(sheet)
        self._rebuild_transactions_table(sheet, len(transactions) + 1)

    def _write_setup_sheet(self, workbook) -> None:
        if self.SETUP_SHEET_NAME in workbook.sheetnames:
            sheet = workbook[self.SETUP_SHEET_NAME]
        else:
            sheet = workbook.create_sheet(self.SETUP_SHEET_NAME, 0)

        categories = self.catalog_repository.list_categories(include_archived=False)
        subcategories = self.catalog_repository.list_subcategories(include_archived=False)
        payment_methods = self.catalog_repository.list_payment_methods(
            include_archived=False
        )

        self._ensure_setup_headers(sheet)

        max_row = max(
            sheet.max_row,
            len(categories) + 5,
            len(subcategories) + 5,
            len(payment_methods) + 5,
            10,
        )
        for row in range(2, max_row + 1):
            sheet.cell(row=row, column=1).value = None
            sheet.cell(row=row, column=4).value = None
            sheet.cell(row=row, column=5).value = None
            sheet.cell(row=row, column=7).value = None

        for row_index, category in enumerate(categories, start=2):
            sheet.cell(row=row_index, column=1).value = category.name

        category_lookup = {category.id: category.name for category in categories}
        for row_index, subcategory in enumerate(subcategories, start=2):
            sheet.cell(row=row_index, column=4).value = category_lookup.get(
                subcategory.category_id,
                "",
            )
            sheet.cell(row=row_index, column=5).value = subcategory.name

        for row_index, payment_method in enumerate(payment_methods, start=2):
            sheet.cell(row=row_index, column=7).value = payment_method.name

        if not sheet.cell(row=1, column=9).value:
            sheet.cell(row=1, column=9).value = "Currency"
        if not sheet.cell(row=1, column=10).value:
            sheet.cell(row=1, column=10).value = "Rate_to_EUR"
        if not sheet.cell(row=2, column=9).value:
            sheet.cell(row=2, column=9).value = "EUR"
        if not sheet.cell(row=2, column=10).value:
            sheet.cell(row=2, column=10).value = 1

        sheet.column_dimensions["A"].width = 20
        sheet.column_dimensions["D"].width = 20
        sheet.column_dimensions["E"].width = 24
        sheet.column_dimensions["G"].width = 18
        sheet.column_dimensions["I"].width = 12
        sheet.column_dimensions["J"].width = 12

    def _ensure_setup_headers(self, sheet) -> None:
        sheet.cell(row=1, column=1).value = "Main Category"
        sheet.cell(row=1, column=4).value = "Main Category"
        sheet.cell(row=1, column=5).value = "Sub-Category"
        sheet.cell(row=1, column=7).value = "Payment Method"

    def _apply_transaction_sheet_formatting(self, sheet) -> None:
        sheet.freeze_panes = "A2"
        sheet.column_dimensions["A"].width = 14
        sheet.column_dimensions["B"].width = 10
        sheet.column_dimensions["C"].width = 10
        sheet.column_dimensions["D"].width = 18
        sheet.column_dimensions["E"].width = 18
        sheet.column_dimensions["F"].width = 20
        sheet.column_dimensions["G"].width = 18
        sheet.column_dimensions["H"].width = 12
        sheet.column_dimensions["I"].width = 32
        sheet.column_dimensions["J"].width = 12
        sheet.column_dimensions["K"].width = 14

        for cell in sheet["A"][1:]:
            cell.number_format = "dd-mm-yyyy"
        for cell in sheet["H"][1:]:
            cell.number_format = "0.00"

    def _rebuild_transactions_table(self, sheet, last_row: int) -> None:
        for table_name in list(sheet.tables.keys()):
            del sheet.tables[table_name]

        if last_row < 2:
            last_row = 2

        table = Table(
            displayName=self.TRANSACTIONS_TABLE_NAME,
            ref=f"A1:K{last_row}",
        )
        table.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2",
            showRowStripes=True,
            showFirstColumn=False,
            showLastColumn=False,
            showColumnStripes=False,
        )
        sheet.add_table(table)

    def _clear_sheet(self, sheet) -> None:
        if sheet.max_row:
            sheet.delete_rows(1, sheet.max_row)

    def _collect_existing_transaction_extras(self, sheet) -> dict[tuple, deque[tuple]]:
        extras: dict[tuple, deque[tuple]] = defaultdict(deque)
        if sheet is None:
            return extras

        last_row = self._detect_last_data_row(sheet)
        for row_number in range(2, last_row + 1):
            row = [sheet.cell(row=row_number, column=column).value for column in range(1, 12)]
            key = self._row_identity_key(
                expense_date=row[0],
                category=row[3],
                subcategory=row[4],
                vendor=row[5],
                payment_method=row[6],
                amount=row[7],
                notes=row[8],
            )
            if key is not None:
                extras[key].append((row[9], row[10]))
        return extras

    def _detect_last_data_row(self, sheet) -> int:
        if sheet.tables:
            first_table = next(iter(sheet.tables.values()))
            _, _, _, max_row = range_boundaries(first_table.ref)
            return max_row

        min_col, min_row, max_col, max_row = range_boundaries(sheet.calculate_dimension())
        return max(max_row, 1)

    def _consume_existing_extras(
        self,
        extras_map: dict[tuple, deque[tuple]],
        transaction: TransactionRecord,
    ) -> tuple[object | None, object | None]:
        key = self._transaction_identity_key(transaction)
        queue = extras_map.get(key)
        if not queue:
            return None, None
        return queue.popleft()

    def _build_catalog_caches(self, catalog_service: CatalogService) -> dict[str, dict]:
        categories = {
            category.name.casefold(): category
            for category in catalog_service.list_categories(include_archived=True)
        }
        payment_methods = {
            method.name.casefold(): method
            for method in catalog_service.list_payment_methods(include_archived=True)
        }
        subcategories = {
            (subcategory.category_id, subcategory.name.casefold()): subcategory
            for subcategory in catalog_service.list_subcategories(include_archived=True)
        }
        return {
            "categories": categories,
            "payment_methods": payment_methods,
            "subcategories": subcategories,
        }

    def _import_setup_sheet(self, sheet, *, catalog_service: CatalogService, caches: dict) -> None:
        blank_streak = 0
        for row in sheet.iter_rows(min_row=2, values_only=True):
            category_name = self._as_text(row[0] if len(row) > 0 else None)
            subcategory_parent = self._as_text(row[3] if len(row) > 3 else None)
            subcategory_name = self._as_text(row[4] if len(row) > 4 else None)
            payment_method_name = self._as_text(row[6] if len(row) > 6 else None)

            if not any([category_name, subcategory_parent, subcategory_name, payment_method_name]):
                blank_streak += 1
                if blank_streak >= 20:
                    break
                continue

            blank_streak = 0
            if category_name:
                self._ensure_category(category_name, catalog_service, caches)
            if subcategory_parent and subcategory_name:
                category = self._ensure_category(subcategory_parent, catalog_service, caches)
                self._ensure_subcategory(
                    category.id,
                    subcategory_name,
                    catalog_service,
                    caches,
                )
            if payment_method_name:
                self._ensure_payment_method(payment_method_name, catalog_service, caches)

    def _import_transactions_sheet(
        self,
        sheet,
        *,
        expense_service: ExpenseService,
        catalog_service: CatalogService,
        caches: dict,
    ) -> int:
        imported_rows = 0
        blank_streak = 0

        for row in sheet.iter_rows(min_row=2, values_only=True):
            values = list(row[:11])
            meaningful = any(value not in (None, "") for value in values[:9])
            if not meaningful:
                blank_streak += 1
                if imported_rows and blank_streak >= 20:
                    break
                continue

            blank_streak = 0
            expense_date = self._coerce_excel_date(values[0])
            category_name = self._as_text(values[3])
            subcategory_name = self._as_text(values[4])
            vendor_name = self._as_text(values[5])
            payment_method_name = self._as_text(values[6])
            amount_cents = self._coerce_amount_to_cents(values[7])
            notes = self._as_text(values[8])

            if (
                expense_date is None
                or not category_name
                or not payment_method_name
                or amount_cents is None
            ):
                continue

            category = self._ensure_category(category_name, catalog_service, caches)
            payment_method = self._ensure_payment_method(
                payment_method_name,
                catalog_service,
                caches,
            )
            subcategory_id = None
            if subcategory_name:
                subcategory = self._ensure_subcategory(
                    category.id,
                    subcategory_name,
                    catalog_service,
                    caches,
                )
                subcategory_id = subcategory.id

            expense_service.create(
                ExpenseInput(
                    expense_date=expense_date,
                    amount_cents=amount_cents,
                    category_id=category.id,
                    subcategory_id=subcategory_id,
                    payment_method_id=payment_method.id,
                    vendor=vendor_name,
                    notes=notes,
                )
            )
            imported_rows += 1

        return imported_rows

    def _validate_transaction_headers(self, sheet) -> None:
        header_values = [
            self._as_text(sheet.cell(row=1, column=index).value)
            for index in range(1, len(self.TRANSACTION_HEADERS) + 1)
        ]
        expected = self.TRANSACTION_HEADERS
        if header_values != expected:
            raise ValueError(
                "The linked Excel file has unexpected transaction headers. "
                "Use Rebuild Live Workbook to recreate it in the app format."
            )

    def _ensure_category(self, name: str, catalog_service: CatalogService, caches: dict):
        key = name.casefold()
        category = caches["categories"].get(key)
        if category is not None:
            return category
        category = catalog_service.save_category(name)
        caches["categories"][key] = category
        return category

    def _ensure_payment_method(
        self,
        name: str,
        catalog_service: CatalogService,
        caches: dict,
    ):
        key = name.casefold()
        payment_method = caches["payment_methods"].get(key)
        if payment_method is not None:
            return payment_method
        payment_method = catalog_service.save_payment_method(name)
        caches["payment_methods"][key] = payment_method
        return payment_method

    def _ensure_subcategory(
        self,
        category_id: int,
        name: str,
        catalog_service: CatalogService,
        caches: dict,
    ):
        key = (category_id, name.casefold())
        subcategory = caches["subcategories"].get(key)
        if subcategory is not None:
            return subcategory
        subcategory = catalog_service.save_subcategory(category_id, name)
        caches["subcategories"][key] = subcategory
        return subcategory

    def _save_atomically(self, workbook, destination: Path) -> None:
        temp_file = None
        try:
            with tempfile.NamedTemporaryFile(
                suffix=".xlsx",
                prefix="expense-tracker-",
                dir=destination.parent,
                delete=False,
            ) as handle:
                temp_file = Path(handle.name)

            workbook.save(temp_file)
            os.replace(temp_file, destination)
        finally:
            if temp_file and temp_file.exists():
                temp_file.unlink(missing_ok=True)

    @staticmethod
    def _month_formula(row_index: int) -> str:
        return f'=IF(A{row_index}="","",MONTH(A{row_index}))'

    @staticmethod
    def _year_formula(row_index: int) -> str:
        return f'=IF(A{row_index}="","",YEAR(A{row_index}))'

    @staticmethod
    def _coerce_excel_date(value) -> date | None:
        if value in (None, ""):
            return None
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if isinstance(value, str):
            for format_string in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y"):
                try:
                    return datetime.strptime(value.strip(), format_string).date()
                except ValueError:
                    continue
        return None

    @staticmethod
    def _coerce_amount_to_cents(value) -> int | None:
        if value in (None, ""):
            return None
        if isinstance(value, (int, float, Decimal)):
            decimal_value = Decimal(str(value))
        else:
            try:
                decimal_value = Decimal(str(value).strip().replace(",", "."))
            except InvalidOperation:
                return None

        if decimal_value <= 0:
            return None
        return int((decimal_value * 100).quantize(Decimal("1")))

    @staticmethod
    def _as_text(value) -> str:
        if value in (None, ""):
            return ""
        return str(value).strip()

    def _transaction_identity_key(self, transaction: TransactionRecord) -> tuple:
        return (
            transaction.expense_date.isoformat(),
            transaction.category_name.strip().casefold(),
            (transaction.subcategory_name or "").strip().casefold(),
            transaction.vendor.strip().casefold(),
            transaction.payment_method_name.strip().casefold(),
            transaction.amount_cents,
            transaction.notes.strip(),
        )

    def _row_identity_key(
        self,
        *,
        expense_date,
        category,
        subcategory,
        vendor,
        payment_method,
        amount,
        notes,
    ) -> tuple | None:
        parsed_date = self._coerce_excel_date(expense_date)
        amount_cents = self._coerce_amount_to_cents(amount)
        category_name = self._as_text(category)
        payment_method_name = self._as_text(payment_method)
        if parsed_date is None or amount_cents is None or not category_name or not payment_method_name:
            return None
        return (
            parsed_date.isoformat(),
            category_name.casefold(),
            self._as_text(subcategory).casefold(),
            self._as_text(vendor).casefold(),
            payment_method_name.casefold(),
            amount_cents,
            self._as_text(notes),
        )
