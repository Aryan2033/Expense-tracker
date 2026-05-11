from __future__ import annotations

import sqlite3

from expense_tracker.utils.time import utcnow_local


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS app_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    is_archived INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS subcategories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL,
    name TEXT NOT NULL COLLATE NOCASE,
    is_archived INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(category_id, name),
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS payment_methods (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    is_archived INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    expense_date TEXT NOT NULL,
    amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
    category_id INTEGER NOT NULL,
    category_name_snapshot TEXT NOT NULL,
    subcategory_id INTEGER,
    subcategory_name_snapshot TEXT,
    payment_method_id INTEGER NOT NULL,
    payment_method_name_snapshot TEXT NOT NULL,
    vendor TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT,
    FOREIGN KEY (subcategory_id) REFERENCES subcategories(id) ON DELETE RESTRICT,
    FOREIGN KEY (payment_method_id) REFERENCES payment_methods(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS budgets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL,
    month_key TEXT NOT NULL,
    budget_cents INTEGER NOT NULL CHECK(budget_cents >= 0),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(category_id, month_key),
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS expense_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL COLLATE NOCASE,
    category_id INTEGER NOT NULL,
    subcategory_id INTEGER,
    payment_method_id INTEGER NOT NULL,
    vendor TEXT NOT NULL DEFAULT '',
    amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
    notes TEXT NOT NULL DEFAULT '',
    is_archived INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT,
    FOREIGN KEY (subcategory_id) REFERENCES subcategories(id) ON DELETE RESTRICT,
    FOREIGN KEY (payment_method_id) REFERENCES payment_methods(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_transactions_expense_date
    ON transactions(expense_date DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_transactions_created_at
    ON transactions(created_at DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_transactions_category_date
    ON transactions(category_id, expense_date DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_budgets_month
    ON budgets(month_key);

CREATE INDEX IF NOT EXISTS idx_budgets_category_month
    ON budgets(category_id, month_key);

CREATE INDEX IF NOT EXISTS idx_expense_templates_active
    ON expense_templates(is_archived, name);
"""

SCHEMA_VERSION = "4"


DEFAULT_CATEGORIES = [
    "Food",
    "Transport",
    "Shopping",
    "Bills",
    "Health",
    "Entertainment",
]

DEFAULT_SUBCATEGORIES = {
    "Food": ["Groceries", "Dining Out", "Coffee"],
    "Transport": ["Fuel", "Public Transit", "Taxi"],
    "Shopping": ["Home", "Clothing", "Electronics"],
    "Bills": ["Utilities", "Phone", "Subscriptions"],
}

DEFAULT_PAYMENT_METHODS = [
    "Cash",
    "Debit Card",
    "Credit Card",
    "Bank Transfer",
    "Digital Wallet",
]


def apply_migrations(connection: sqlite3.Connection) -> None:
    connection.executescript(SCHEMA_SQL)
    _ensure_transaction_vendor_column(connection)
    connection.execute(
        """
        INSERT INTO app_meta (key, value)
        VALUES ('schema_version', ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """,
        (SCHEMA_VERSION,),
    )


def _ensure_transaction_vendor_column(connection: sqlite3.Connection) -> None:
    columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(transactions)").fetchall()
    }
    if "vendor" in columns:
        return

    connection.execute(
        "ALTER TABLE transactions ADD COLUMN vendor TEXT NOT NULL DEFAULT ''"
    )


def seed_defaults(connection: sqlite3.Connection) -> None:
    timestamp = utcnow_local().isoformat()

    for sort_order, category_name in enumerate(DEFAULT_CATEGORIES, start=1):
        connection.execute(
            """
            INSERT OR IGNORE INTO categories (name, sort_order, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            """,
            (category_name, sort_order, timestamp, timestamp),
        )

    category_rows = connection.execute(
        "SELECT id, name FROM categories"
    ).fetchall()
    category_map = {row["name"]: row["id"] for row in category_rows}

    for category_name, names in DEFAULT_SUBCATEGORIES.items():
        category_id = category_map.get(category_name)
        if category_id is None:
            continue
        for sort_order, subcategory_name in enumerate(names, start=1):
            connection.execute(
                """
                INSERT OR IGNORE INTO subcategories
                    (category_id, name, sort_order, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (category_id, subcategory_name, sort_order, timestamp, timestamp),
            )

    for sort_order, method_name in enumerate(DEFAULT_PAYMENT_METHODS, start=1):
        connection.execute(
            """
            INSERT OR IGNORE INTO payment_methods (name, sort_order, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            """,
            (method_name, sort_order, timestamp, timestamp),
        )
