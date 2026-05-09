from __future__ import annotations

from expense_tracker.data import BudgetRepository, CatalogRepository


class BudgetService:
    def __init__(self, budgets: BudgetRepository, catalog: CatalogRepository) -> None:
        self.budgets = budgets
        self.catalog = catalog

    def list_month(self, month_key: str) -> dict[int, int]:
        return self.budgets.get_for_month(month_key)

    def save_budget(self, *, category_id: int, month_key: str, budget_cents: int) -> None:
        category = self.catalog.get_category(category_id)
        if category is None:
            raise ValueError("Choose a valid category.")
        if budget_cents <= 0:
            self.budgets.delete(category_id=category_id, month_key=month_key)
            return
        self.budgets.upsert(category_id=category_id, month_key=month_key, budget_cents=budget_cents)

