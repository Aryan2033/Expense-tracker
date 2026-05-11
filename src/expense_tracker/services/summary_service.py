from __future__ import annotations

from datetime import date, timedelta

from expense_tracker.data import Database
from expense_tracker.models import (
    BudgetItem,
    CategoryBreakdownItem,
    DashboardSummary,
    MonthlyInsights,
    MonthlyTotalItem,
)


class SummaryService:
    TOP_CATEGORY_LIMIT = 24
    MONTH_LIST_LIMIT = 6

    def __init__(self, database: Database) -> None:
        self.database = database

    def get_dashboard(self, today: date, *, month_key: str | None = None) -> DashboardSummary:
        selected_month_start, selected_month_end, selected_month_key = self._month_bounds(
            today=today,
            month_key=month_key,
        )
        previous_month_end = selected_month_start - timedelta(days=1)
        previous_month_start = previous_month_end.replace(day=1)
        last_7_days_start = today - timedelta(days=6)

        with self.database.connect() as connection:
            today_total = self._total_for_period(
                connection,
                start_date=today.isoformat(),
                end_date=today.isoformat(),
            )
            month_total = self._total_for_period(
                connection,
                start_date=selected_month_start.isoformat(),
                end_date=selected_month_end.isoformat(),
            )
            previous_month_total = self._total_for_period(
                connection,
                start_date=previous_month_start.isoformat(),
                end_date=previous_month_end.isoformat(),
            )
            last_7_days_total = self._total_for_period(
                connection,
                start_date=last_7_days_start.isoformat(),
                end_date=today.isoformat(),
            )
            category_rows = connection.execute(
                """
                SELECT category_name_snapshot AS category_name,
                       category_id AS category_id,
                       SUM(amount_cents) AS total_cents
                FROM transactions
                WHERE expense_date BETWEEN ? AND ?
                GROUP BY category_id, category_name_snapshot
                ORDER BY total_cents DESC, category_name_snapshot ASC
                LIMIT ?
                """,
                (
                    selected_month_start.isoformat(),
                    selected_month_end.isoformat(),
                    self.TOP_CATEGORY_LIMIT,
                ),
            ).fetchall()
            payment_rows = connection.execute(
                """
                SELECT payment_method_name_snapshot AS payment_method_name,
                       SUM(amount_cents) AS total_cents
                FROM transactions
                WHERE expense_date BETWEEN ? AND ?
                GROUP BY payment_method_name_snapshot
                ORDER BY total_cents DESC, payment_method_name_snapshot ASC
                LIMIT 6
                """,
                (selected_month_start.isoformat(), selected_month_end.isoformat()),
            ).fetchall()
            monthly_rows = connection.execute(
                """
                SELECT substr(expense_date, 1, 7) AS month_key,
                       SUM(amount_cents) AS total_cents
                FROM transactions
                GROUP BY substr(expense_date, 1, 7)
                ORDER BY month_key DESC
                LIMIT ?
                """,
                (self.MONTH_LIST_LIMIT,),
            ).fetchall()
            budget_rows = connection.execute(
                """
                SELECT category_id, budget_cents
                FROM budgets
                WHERE month_key = ?
                """,
                (selected_month_key,),
            ).fetchall()
            previous_category_rows = connection.execute(
                """
                SELECT category_id AS category_id,
                       category_name_snapshot AS category_name,
                       SUM(amount_cents) AS total_cents
                FROM transactions
                WHERE expense_date BETWEEN ? AND ?
                GROUP BY category_id, category_name_snapshot
                """,
                (previous_month_start.isoformat(), previous_month_end.isoformat()),
            ).fetchall()

        category_breakdown = [
            CategoryBreakdownItem(
                label=row["category_name"],
                total_cents=row["total_cents"],
            )
            for row in category_rows
        ]
        payment_breakdown = [
            CategoryBreakdownItem(
                label=row["payment_method_name"],
                total_cents=row["total_cents"],
            )
            for row in payment_rows
        ]
        monthly_totals = [
            MonthlyTotalItem(
                month_key=row["month_key"],
                month_label=self._render_month_label(row["month_key"]),
                total_cents=row["total_cents"],
            )
            for row in monthly_rows
        ]

        budgets_by_category = {
            int(row["category_id"]): int(row["budget_cents"]) for row in budget_rows
        }
        budget_items = self._build_budget_items(
            month_key=selected_month_key,
            category_rows=category_rows,
            budgets_by_category=budgets_by_category,
        )
        insights = self._build_insights(
            category_rows=category_rows,
            previous_category_rows=previous_category_rows,
            payment_breakdown=payment_breakdown,
            budget_items=budget_items,
        )

        return DashboardSummary(
            today_total_cents=today_total,
            month_total_cents=month_total,
            last_7_days_total_cents=last_7_days_total,
            previous_month_total_cents=previous_month_total,
            selected_month_key=selected_month_key,
            category_breakdown=category_breakdown,
            payment_breakdown=payment_breakdown,
            monthly_totals=monthly_totals,
            budget_items=budget_items,
            insights=insights,
        )

    @staticmethod
    def _total_for_period(connection, start_date: str, end_date: str) -> int:
        row = connection.execute(
            """
            SELECT COALESCE(SUM(amount_cents), 0) AS total_cents
            FROM transactions
            WHERE expense_date BETWEEN ? AND ?
            """,
            (start_date, end_date),
        ).fetchone()
        return int(row["total_cents"])

    @staticmethod
    def _render_month_label(month_key: str) -> str:
        year_text, month_text = month_key.split("-")
        month_names = [
            "Jan",
            "Feb",
            "Mar",
            "Apr",
            "May",
            "Jun",
            "Jul",
            "Aug",
            "Sep",
            "Oct",
            "Nov",
            "Dec",
        ]
        return f"{month_names[int(month_text) - 1]} {year_text}"

    @classmethod
    def _month_bounds(
        cls,
        *,
        today: date,
        month_key: str | None,
    ) -> tuple[date, date, str]:
        if month_key:
            year_text, month_text = month_key.split("-")
            year = int(year_text)
            month = int(month_text)
            start = date(year, month, 1)
        else:
            start = today.replace(day=1)

        if start.month == 12:
            next_month = date(start.year + 1, 1, 1)
        else:
            next_month = date(start.year, start.month + 1, 1)
        end = next_month - timedelta(days=1)
        return start, end, f"{start.year:04d}-{start.month:02d}"

    @staticmethod
    def _build_budget_items(
        *,
        month_key: str,
        category_rows,
        budgets_by_category: dict[int, int],
    ) -> list[BudgetItem]:
        items: list[BudgetItem] = []
        for row in category_rows:
            category_id = int(row["category_id"])
            spent_cents = int(row["total_cents"])
            budget_cents = budgets_by_category.get(category_id)
            delta = (budget_cents - spent_cents) if budget_cents is not None else None
            items.append(
                BudgetItem(
                    category_id=category_id,
                    category_name=str(row["category_name"]),
                    month_key=month_key,
                    budget_cents=budget_cents,
                    spent_cents=spent_cents,
                    delta_cents=delta,
                )
            )

        # Sort: over budget first, then highest spend.
        def sort_key(item: BudgetItem):
            over = item.delta_cents is not None and item.delta_cents < 0
            return (0 if over else 1, -item.spent_cents, item.category_name.casefold())

        return sorted(items, key=sort_key)

    @staticmethod
    def _build_insights(
        *,
        category_rows,
        previous_category_rows,
        payment_breakdown: list[CategoryBreakdownItem],
        budget_items: list[BudgetItem],
    ) -> MonthlyInsights:
        highest_category_name = ""
        highest_category_cents = 0
        if category_rows:
            first = category_rows[0]
            highest_category_name = str(first["category_name"])
            highest_category_cents = int(first["total_cents"])

        top_payment_method_name = ""
        top_payment_method_cents = 0
        if payment_breakdown:
            top_payment_method_name = payment_breakdown[0].label
            top_payment_method_cents = payment_breakdown[0].total_cents

        previous_by_category = {
            int(row["category_id"]): int(row["total_cents"])
            for row in previous_category_rows
        }
        biggest_name = ""
        biggest_increase = 0
        for row in category_rows:
            category_id = int(row["category_id"])
            increase = int(row["total_cents"]) - previous_by_category.get(category_id, 0)
            if increase > biggest_increase:
                biggest_increase = increase
                biggest_name = str(row["category_name"])

        over_budget_count = sum(
            1
            for item in budget_items
            if item.delta_cents is not None and item.delta_cents < 0
        )

        return MonthlyInsights(
            highest_category_name=highest_category_name,
            highest_category_cents=highest_category_cents,
            top_payment_method_name=top_payment_method_name,
            top_payment_method_cents=top_payment_method_cents,
            biggest_increase_category_name=biggest_name,
            biggest_increase_cents=biggest_increase,
            over_budget_count=over_budget_count,
        )
