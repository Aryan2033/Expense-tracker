from __future__ import annotations

import json
import sqlite3

from expense_tracker.models import (
    BudgetItem,
    Category,
    ExpenseInput,
    ExpenseTemplate,
    PaymentMethod,
    Subcategory,
    TransactionRecord,
)
from expense_tracker.utils.time import parse_date, parse_timestamp, utcnow_local

from .database import Database


def _require_name(name: str, label: str) -> str:
    cleaned = name.strip()
    if not cleaned:
        raise ValueError(f"{label} name is required.")
    return cleaned


def _next_sort_order(
    connection: sqlite3.Connection,
    table: str,
    column: str = "sort_order",
    where_clause: str = "",
    params: tuple[object, ...] = (),
) -> int:
    query = f"SELECT COALESCE(MAX({column}), 0) + 1 AS next_value FROM {table} {where_clause}"
    return int(connection.execute(query, params).fetchone()["next_value"])


def _row_to_category(row: sqlite3.Row) -> Category:
    return Category(
        id=row["id"],
        name=row["name"],
        is_archived=bool(row["is_archived"]),
        sort_order=row["sort_order"],
    )


def _row_to_subcategory(row: sqlite3.Row) -> Subcategory:
    return Subcategory(
        id=row["id"],
        category_id=row["category_id"],
        name=row["name"],
        is_archived=bool(row["is_archived"]),
        sort_order=row["sort_order"],
    )


def _row_to_payment_method(row: sqlite3.Row) -> PaymentMethod:
    return PaymentMethod(
        id=row["id"],
        name=row["name"],
        is_archived=bool(row["is_archived"]),
        sort_order=row["sort_order"],
    )


def _row_to_transaction(row: sqlite3.Row) -> TransactionRecord:
    return TransactionRecord(
        id=row["id"],
        expense_date=parse_date(row["expense_date"]),
        amount_cents=row["amount_cents"],
        category_id=row["category_id"],
        category_name=row["category_name_snapshot"],
        subcategory_id=row["subcategory_id"],
        subcategory_name=row["subcategory_name_snapshot"],
        payment_method_id=row["payment_method_id"],
        payment_method_name=row["payment_method_name_snapshot"],
        vendor=row["vendor"] or "",
        notes=row["notes"] or "",
        created_at=parse_timestamp(row["created_at"]),
        updated_at=parse_timestamp(row["updated_at"]),
    )


def _row_to_template(row: sqlite3.Row) -> ExpenseTemplate:
    return ExpenseTemplate(
        id=row["id"],
        name=row["name"],
        category_id=row["category_id"],
        subcategory_id=row["subcategory_id"],
        payment_method_id=row["payment_method_id"],
        vendor=row["vendor"] or "",
        amount_cents=row["amount_cents"],
        notes=row["notes"] or "",
        is_archived=bool(row["is_archived"]),
    )


class CatalogRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def list_categories(self, include_archived: bool = False) -> list[Category]:
        query = "SELECT * FROM categories"
        if not include_archived:
            query += " WHERE is_archived = 0"
        query += " ORDER BY is_archived ASC, sort_order ASC, name COLLATE NOCASE ASC"
        with self.database.connect() as connection:
            rows = connection.execute(query).fetchall()
        return [_row_to_category(row) for row in rows]

    def get_category(self, category_id: int) -> Category | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM categories WHERE id = ?",
                (category_id,),
            ).fetchone()
        return _row_to_category(row) if row else None

    def save_category(self, name: str, category_id: int | None = None) -> Category:
        cleaned_name = _require_name(name, "Category")
        timestamp = utcnow_local().isoformat()

        try:
            with self.database.connect() as connection:
                if category_id is None:
                    sort_order = _next_sort_order(connection, "categories")
                    cursor = connection.execute(
                        """
                        INSERT INTO categories (name, sort_order, created_at, updated_at)
                        VALUES (?, ?, ?, ?)
                        """,
                        (cleaned_name, sort_order, timestamp, timestamp),
                    )
                    category_id = int(cursor.lastrowid)
                else:
                    connection.execute(
                        "UPDATE categories SET name = ?, updated_at = ? WHERE id = ?",
                        (cleaned_name, timestamp, category_id),
                    )

                row = connection.execute(
                    "SELECT * FROM categories WHERE id = ?",
                    (category_id,),
                ).fetchone()
        except sqlite3.IntegrityError as exc:
            raise ValueError("Category name already exists.") from exc

        if row is None:
            raise ValueError("Category could not be saved.")
        return _row_to_category(row)

    def archive_category(self, category_id: int, archived: bool = True) -> None:
        with self.database.connect() as connection:
            connection.execute(
                "UPDATE categories SET is_archived = ?, updated_at = ? WHERE id = ?",
                (1 if archived else 0, utcnow_local().isoformat(), category_id),
            )

    def list_subcategories(
        self,
        category_id: int | None = None,
        include_archived: bool = False,
    ) -> list[Subcategory]:
        clauses: list[str] = []
        params: list[object] = []
        if category_id is not None:
            clauses.append("category_id = ?")
            params.append(category_id)
        if not include_archived:
            clauses.append("is_archived = 0")

        query = "SELECT * FROM subcategories"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY is_archived ASC, sort_order ASC, name COLLATE NOCASE ASC"

        with self.database.connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return [_row_to_subcategory(row) for row in rows]

    def get_subcategory(self, subcategory_id: int) -> Subcategory | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM subcategories WHERE id = ?",
                (subcategory_id,),
            ).fetchone()
        return _row_to_subcategory(row) if row else None

    def save_subcategory(
        self,
        category_id: int,
        name: str,
        subcategory_id: int | None = None,
    ) -> Subcategory:
        cleaned_name = _require_name(name, "Subcategory")
        timestamp = utcnow_local().isoformat()

        try:
            with self.database.connect() as connection:
                category = connection.execute(
                    "SELECT id FROM categories WHERE id = ?",
                    (category_id,),
                ).fetchone()
                if category is None:
                    raise ValueError("Choose a valid category first.")

                if subcategory_id is None:
                    sort_order = _next_sort_order(
                        connection,
                        "subcategories",
                        where_clause="WHERE category_id = ?",
                        params=(category_id,),
                    )
                    cursor = connection.execute(
                        """
                        INSERT INTO subcategories
                            (category_id, name, sort_order, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (category_id, cleaned_name, sort_order, timestamp, timestamp),
                    )
                    subcategory_id = int(cursor.lastrowid)
                else:
                    connection.execute(
                        """
                        UPDATE subcategories
                        SET category_id = ?, name = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (category_id, cleaned_name, timestamp, subcategory_id),
                    )

                row = connection.execute(
                    "SELECT * FROM subcategories WHERE id = ?",
                    (subcategory_id,),
                ).fetchone()
        except sqlite3.IntegrityError as exc:
            raise ValueError("Subcategory name already exists in this category.") from exc

        if row is None:
            raise ValueError("Subcategory could not be saved.")
        return _row_to_subcategory(row)

    def archive_subcategory(self, subcategory_id: int, archived: bool = True) -> None:
        with self.database.connect() as connection:
            connection.execute(
                "UPDATE subcategories SET is_archived = ?, updated_at = ? WHERE id = ?",
                (1 if archived else 0, utcnow_local().isoformat(), subcategory_id),
            )

    def list_payment_methods(
        self,
        include_archived: bool = False,
    ) -> list[PaymentMethod]:
        query = "SELECT * FROM payment_methods"
        if not include_archived:
            query += " WHERE is_archived = 0"
        query += " ORDER BY is_archived ASC, sort_order ASC, name COLLATE NOCASE ASC"
        with self.database.connect() as connection:
            rows = connection.execute(query).fetchall()
        return [_row_to_payment_method(row) for row in rows]

    def get_payment_method(self, payment_method_id: int) -> PaymentMethod | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM payment_methods WHERE id = ?",
                (payment_method_id,),
            ).fetchone()
        return _row_to_payment_method(row) if row else None

    def save_payment_method(
        self,
        name: str,
        payment_method_id: int | None = None,
    ) -> PaymentMethod:
        cleaned_name = _require_name(name, "Payment method")
        timestamp = utcnow_local().isoformat()

        try:
            with self.database.connect() as connection:
                if payment_method_id is None:
                    sort_order = _next_sort_order(connection, "payment_methods")
                    cursor = connection.execute(
                        """
                        INSERT INTO payment_methods (name, sort_order, created_at, updated_at)
                        VALUES (?, ?, ?, ?)
                        """,
                        (cleaned_name, sort_order, timestamp, timestamp),
                    )
                    payment_method_id = int(cursor.lastrowid)
                else:
                    connection.execute(
                        """
                        UPDATE payment_methods
                        SET name = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (cleaned_name, timestamp, payment_method_id),
                    )

                row = connection.execute(
                    "SELECT * FROM payment_methods WHERE id = ?",
                    (payment_method_id,),
                ).fetchone()
        except sqlite3.IntegrityError as exc:
            raise ValueError("Payment method name already exists.") from exc

        if row is None:
            raise ValueError("Payment method could not be saved.")
        return _row_to_payment_method(row)

    def archive_payment_method(
        self,
        payment_method_id: int,
        archived: bool = True,
    ) -> None:
        with self.database.connect() as connection:
            connection.execute(
                """
                UPDATE payment_methods
                SET is_archived = ?, updated_at = ?
                WHERE id = ?
                """,
                (1 if archived else 0, utcnow_local().isoformat(), payment_method_id),
            )


class TransactionRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def create(
        self,
        expense: ExpenseInput,
        category_name: str,
        subcategory_name: str | None,
        payment_method_name: str,
    ) -> TransactionRecord:
        timestamp = utcnow_local().isoformat()
        with self.database.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO transactions (
                    expense_date,
                    amount_cents,
                    category_id,
                    category_name_snapshot,
                    subcategory_id,
                    subcategory_name_snapshot,
                    payment_method_id,
                    payment_method_name_snapshot,
                    vendor,
                    notes,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    expense.expense_date.isoformat(),
                    expense.amount_cents,
                    expense.category_id,
                    category_name,
                    expense.subcategory_id,
                    subcategory_name,
                    expense.payment_method_id,
                    payment_method_name,
                    expense.vendor.strip(),
                    expense.notes.strip(),
                    timestamp,
                    timestamp,
                ),
            )
            transaction_id = int(cursor.lastrowid)
            row = connection.execute(
                "SELECT * FROM transactions WHERE id = ?",
                (transaction_id,),
            ).fetchone()

        if row is None:
            raise ValueError("Transaction could not be created.")
        return _row_to_transaction(row)

    def update(
        self,
        transaction_id: int,
        expense: ExpenseInput,
        category_name: str,
        subcategory_name: str | None,
        payment_method_name: str,
    ) -> TransactionRecord:
        timestamp = utcnow_local().isoformat()
        with self.database.connect() as connection:
            connection.execute(
                """
                UPDATE transactions
                SET expense_date = ?,
                    amount_cents = ?,
                    category_id = ?,
                    category_name_snapshot = ?,
                    subcategory_id = ?,
                    subcategory_name_snapshot = ?,
                    payment_method_id = ?,
                    payment_method_name_snapshot = ?,
                    vendor = ?,
                    notes = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    expense.expense_date.isoformat(),
                    expense.amount_cents,
                    expense.category_id,
                    category_name,
                    expense.subcategory_id,
                    subcategory_name,
                    expense.payment_method_id,
                    payment_method_name,
                    expense.vendor.strip(),
                    expense.notes.strip(),
                    timestamp,
                    transaction_id,
                ),
            )
            row = connection.execute(
                "SELECT * FROM transactions WHERE id = ?",
                (transaction_id,),
            ).fetchone()

        if row is None:
            raise ValueError("Transaction could not be updated.")
        return _row_to_transaction(row)

    def delete(self, transaction_id: int) -> None:
        with self.database.connect() as connection:
            connection.execute("DELETE FROM transactions WHERE id = ?", (transaction_id,))

    def get(self, transaction_id: int) -> TransactionRecord | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM transactions WHERE id = ?",
                (transaction_id,),
            ).fetchone()
        return _row_to_transaction(row) if row else None

    def list_recent(self, limit: int | None = 200) -> list[TransactionRecord]:
        query = """
            SELECT * FROM transactions
            ORDER BY expense_date DESC, id DESC
        """
        params: tuple[object, ...] = ()
        if limit is not None:
            query += "\nLIMIT ?"
            params = (limit,)

        with self.database.connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return [_row_to_transaction(row) for row in rows]

    def list_all(self) -> list[TransactionRecord]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM transactions
                ORDER BY expense_date DESC, id DESC
                """
            ).fetchall()
        return [_row_to_transaction(row) for row in rows]

    def count(self) -> int:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS row_count FROM transactions"
            ).fetchone()
        return int(row["row_count"])

    def recent_vendors(
        self,
        *,
        category_id: int | None = None,
        limit: int = 8,
    ) -> list[str]:
        clauses = ["vendor <> ''"]
        params: list[object] = []
        if category_id is not None:
            clauses.append("category_id = ?")
            params.append(category_id)
        params.append(limit)

        with self.database.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT vendor
                FROM transactions
                WHERE {' AND '.join(clauses)}
                GROUP BY vendor
                ORDER BY MAX(expense_date) DESC, MAX(id) DESC
                LIMIT ?
                """,
                params,
            ).fetchall()
        return [str(row["vendor"]) for row in rows]

    def last_details_for_vendor(
        self,
        *,
        vendor: str,
        category_id: int | None = None,
    ) -> TransactionRecord | None:
        cleaned_vendor = vendor.strip()
        if not cleaned_vendor:
            return None

        clauses = ["vendor = ?"]
        params: list[object] = [cleaned_vendor]
        if category_id is not None:
            clauses.append("category_id = ?")
            params.append(category_id)

        with self.database.connect() as connection:
            row = connection.execute(
                f"""
                SELECT *
                FROM transactions
                WHERE {' AND '.join(clauses)}
                ORDER BY expense_date DESC, id DESC
                LIMIT 1
                """,
                params,
            ).fetchone()
        return _row_to_transaction(row) if row else None


class BudgetRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def get_for_month(self, month_key: str) -> dict[int, int]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT category_id, budget_cents
                FROM budgets
                WHERE month_key = ?
                """,
                (month_key,),
            ).fetchall()
        return {int(row["category_id"]): int(row["budget_cents"]) for row in rows}

    def upsert(self, *, category_id: int, month_key: str, budget_cents: int) -> None:
        timestamp = utcnow_local().isoformat()
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO budgets (category_id, month_key, budget_cents, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(category_id, month_key) DO UPDATE SET
                    budget_cents = excluded.budget_cents,
                    updated_at = excluded.updated_at
                """,
                (category_id, month_key, budget_cents, timestamp, timestamp),
            )

    def delete(self, *, category_id: int, month_key: str) -> None:
        with self.database.connect() as connection:
            connection.execute(
                "DELETE FROM budgets WHERE category_id = ? AND month_key = ?",
                (category_id, month_key),
            )


class TemplateRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def list_active(self) -> list[ExpenseTemplate]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM expense_templates
                WHERE is_archived = 0
                ORDER BY name COLLATE NOCASE ASC, id ASC
                """
            ).fetchall()
        return [_row_to_template(row) for row in rows]

    def get(self, template_id: int) -> ExpenseTemplate | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM expense_templates WHERE id = ?",
                (template_id,),
            ).fetchone()
        return _row_to_template(row) if row else None

    def save(
        self,
        *,
        name: str,
        category_id: int,
        subcategory_id: int | None,
        payment_method_id: int,
        vendor: str,
        amount_cents: int,
        notes: str,
        template_id: int | None = None,
    ) -> ExpenseTemplate:
        cleaned_name = _require_name(name, "Template")
        timestamp = utcnow_local().isoformat()

        with self.database.connect() as connection:
            if template_id is None:
                cursor = connection.execute(
                    """
                    INSERT INTO expense_templates (
                        name, category_id, subcategory_id, payment_method_id,
                        vendor, amount_cents, notes, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cleaned_name,
                        category_id,
                        subcategory_id,
                        payment_method_id,
                        vendor.strip(),
                        amount_cents,
                        notes.strip(),
                        timestamp,
                        timestamp,
                    ),
                )
                template_id = int(cursor.lastrowid)
            else:
                connection.execute(
                    """
                    UPDATE expense_templates
                    SET name = ?,
                        category_id = ?,
                        subcategory_id = ?,
                        payment_method_id = ?,
                        vendor = ?,
                        amount_cents = ?,
                        notes = ?,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        cleaned_name,
                        category_id,
                        subcategory_id,
                        payment_method_id,
                        vendor.strip(),
                        amount_cents,
                        notes.strip(),
                        timestamp,
                        template_id,
                    ),
                )

            row = connection.execute(
                "SELECT * FROM expense_templates WHERE id = ?",
                (template_id,),
            ).fetchone()

        if row is None:
            raise ValueError("Template could not be saved.")
        return _row_to_template(row)

    def archive(self, template_id: int) -> None:
        with self.database.connect() as connection:
            connection.execute(
                "UPDATE expense_templates SET is_archived = 1, updated_at = ? WHERE id = ?",
                (utcnow_local().isoformat(), template_id),
            )

class SettingsRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def get_json(self, key: str, default: object | None = None) -> object | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT value_json FROM settings WHERE key = ?",
                (key,),
            ).fetchone()
        if row is None:
            return default
        return json.loads(row["value_json"])

    def set_json(self, key: str, value: object) -> None:
        timestamp = utcnow_local().isoformat()
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO settings (key, value_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value_json = excluded.value_json,
                    updated_at = excluded.updated_at
                """,
                (key, json.dumps(value), timestamp),
            )
