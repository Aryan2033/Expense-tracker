from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass(slots=True, frozen=True)
class Category:
    id: int
    name: str
    is_archived: bool = False
    sort_order: int = 0


@dataclass(slots=True, frozen=True)
class Subcategory:
    id: int
    category_id: int
    name: str
    is_archived: bool = False
    sort_order: int = 0


@dataclass(slots=True, frozen=True)
class PaymentMethod:
    id: int
    name: str
    is_archived: bool = False
    sort_order: int = 0


@dataclass(slots=True, frozen=True)
class ExpenseInput:
    expense_date: date
    amount_cents: int
    category_id: int
    payment_method_id: int
    vendor: str = ""
    notes: str = ""
    subcategory_id: int | None = None


@dataclass(slots=True, frozen=True)
class TransactionRecord:
    id: int
    expense_date: date
    amount_cents: int
    category_id: int
    category_name: str
    payment_method_id: int
    payment_method_name: str
    created_at: datetime
    updated_at: datetime
    vendor: str = ""
    notes: str = ""
    subcategory_id: int | None = None
    subcategory_name: str | None = None


@dataclass(slots=True, frozen=True)
class ExpenseTemplate:
    id: int
    name: str
    category_id: int
    payment_method_id: int
    amount_cents: int
    vendor: str = ""
    notes: str = ""
    subcategory_id: int | None = None
    is_archived: bool = False


@dataclass(slots=True, frozen=True)
class CategoryBreakdownItem:
    label: str
    total_cents: int


@dataclass(slots=True, frozen=True)
class BudgetItem:
    category_id: int
    category_name: str
    month_key: str
    budget_cents: int | None
    spent_cents: int
    delta_cents: int | None


@dataclass(slots=True, frozen=True)
class MonthlyTotalItem:
    month_key: str
    month_label: str
    total_cents: int


@dataclass(slots=True, frozen=True)
class MonthlyInsights:
    highest_category_name: str = ""
    highest_category_cents: int = 0
    top_payment_method_name: str = ""
    top_payment_method_cents: int = 0
    biggest_increase_category_name: str = ""
    biggest_increase_cents: int = 0
    over_budget_count: int = 0


@dataclass(slots=True, frozen=True)
class DashboardSummary:
    today_total_cents: int
    month_total_cents: int
    last_7_days_total_cents: int
    previous_month_total_cents: int = 0
    selected_month_key: str = ""
    category_breakdown: list[CategoryBreakdownItem] = field(default_factory=list)
    payment_breakdown: list[CategoryBreakdownItem] = field(default_factory=list)
    monthly_totals: list[MonthlyTotalItem] = field(default_factory=list)
    budget_items: list[BudgetItem] = field(default_factory=list)
    insights: MonthlyInsights = field(default_factory=MonthlyInsights)


@dataclass(slots=True, frozen=True)
class AppDefaults:
    category_id: int | None = None
    subcategory_id: int | None = None
    payment_method_id: int | None = None
