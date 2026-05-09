from __future__ import annotations

from datetime import date, timedelta

from expense_tracker.data import Database
from expense_tracker.models import CategoryBreakdownItem, DashboardSummary, MonthlyTotalItem


class SummaryService:
    TOP_CATEGORY_LIMIT = 24
    MONTH_LIST_LIMIT = 6

    def __init__(self, database: Database) -> None:
        self.database = database

    def get_dashboard(self, today: date) -> DashboardSummary:
        month_start = today.replace(day=1)
        previous_month_end = month_start - timedelta(days=1)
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
                start_date=month_start.isoformat(),
                end_date=today.isoformat(),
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
                       SUM(amount_cents) AS total_cents
                FROM transactions
                WHERE expense_date BETWEEN ? AND ?
                GROUP BY category_name_snapshot
                ORDER BY total_cents DESC, category_name_snapshot ASC
                LIMIT ?
                """,
                (month_start.isoformat(), today.isoformat(), self.TOP_CATEGORY_LIMIT),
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
                (month_start.isoformat(), today.isoformat()),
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

        return DashboardSummary(
            today_total_cents=today_total,
            month_total_cents=month_total,
            last_7_days_total_cents=last_7_days_total,
            previous_month_total_cents=previous_month_total,
            category_breakdown=category_breakdown,
            payment_breakdown=payment_breakdown,
            monthly_totals=monthly_totals,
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
