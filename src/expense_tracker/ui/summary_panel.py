from __future__ import annotations

from datetime import date

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFontMetrics
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from expense_tracker.models import DashboardSummary
from expense_tracker.utils.money import format_cents


class MetricCard(QFrame):
    def __init__(self, title: str, parent=None) -> None:
        super().__init__(parent)
        self.setProperty("metricCard", "true")
        self.setMinimumHeight(88)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(2)

        self.title_label = QLabel(title)
        self.title_label.setProperty("role", "metricLabel")
        self.value_label = QLabel("0.00")
        self.value_label.setProperty("role", "metricValue")
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addStretch(1)

    def set_value(self, amount_cents: int) -> None:
        self.value_label.setText(format_cents(amount_cents))


class CompactInsightRow(QFrame):
    def __init__(self, label: str, value: str, parent=None) -> None:
        super().__init__(parent)
        self.setProperty("insightRow", "true")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(10)

        label_widget = QLabel(label)
        label_widget.setProperty("role", "breakdownName")
        value_widget = QLabel(value)
        value_widget.setProperty("role", "breakdownAmount")
        value_widget.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        layout.addWidget(label_widget, 1)
        layout.addWidget(value_widget)


class CategoryBreakdownCard(QFrame):
    def __init__(self, name: str, amount_text: str, parent=None) -> None:
        super().__init__(parent)
        self.setProperty("breakdownCard", "true")
        self.setMinimumHeight(62)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._name_text = name

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(2)

        self.name_label = QLabel(name)
        self.name_label.setProperty("role", "breakdownName")
        self.name_label.setWordWrap(False)
        self.name_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.name_label.setToolTip(name)

        self.amount_label = QLabel(amount_text)
        self.amount_label.setProperty("role", "breakdownAmount")
        self.amount_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        layout.addWidget(self.name_label)
        layout.addWidget(self.amount_label)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._apply_elided_name()

    def _apply_elided_name(self) -> None:
        metrics = QFontMetrics(self.name_label.font())
        content_width = max(80, self.name_label.width() - 4)
        self.name_label.setText(
            metrics.elidedText(
                self._name_text,
                Qt.TextElideMode.ElideRight,
                content_width,
            )
        )


class SummaryPanel(QFrame):
    MAX_BREAKDOWN_COLUMNS = 3

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setProperty("card", "true")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._breakdown_items: list[tuple[str, str]] = []
        self._breakdown_limit = 6
        self._selected_month_key = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        header_row = QHBoxLayout()
        header_row.setSpacing(10)
        title = QLabel("Summary")
        title.setProperty("role", "section")
        subtitle = QLabel("Month-based overview with budgets.")
        subtitle.setProperty("role", "muted")
        subtitle.setWordWrap(True)
        title_stack = QVBoxLayout()
        title_stack.setSpacing(4)
        title_stack.addWidget(title)
        title_stack.addWidget(subtitle)
        header_row.addLayout(title_stack, 1)

        self.month_picker = QComboBox()
        self.month_picker.setMinimumHeight(36)
        self._populate_month_picker()
        header_row.addWidget(self.month_picker, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(header_row)

        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(12)
        self.today_card = MetricCard("Today")
        self.month_card = MetricCard("Selected Month")
        self.recent_card = MetricCard("Last 7 Days")
        cards_layout.addWidget(self.today_card, 1)
        cards_layout.addWidget(self.month_card, 1)
        cards_layout.addWidget(self.recent_card, 1)
        layout.addLayout(cards_layout)

        self.month_compare_label = QLabel("")
        self.month_compare_label.setProperty("role", "muted")
        self.month_compare_label.setWordWrap(True)
        layout.addWidget(self.month_compare_label)
        layout.addSpacing(4)

        budgets_title = QLabel("Budgets (Selected Month)")
        budgets_title.setProperty("role", "section")
        self.edit_budgets_button = QPushButton("Edit Budgets…")
        self.edit_budgets_button.setMinimumHeight(32)
        self.edit_budgets_button.setProperty("primary", "true")

        budgets_header = QHBoxLayout()
        budgets_header.addWidget(budgets_title)
        budgets_header.addStretch(1)
        budgets_header.addWidget(self.edit_budgets_button)
        layout.addLayout(budgets_header)

        self.budgets_empty_label = QLabel("No spending for this month yet.")
        self.budgets_empty_label.setProperty("role", "muted")
        self.budgets_empty_label.hide()
        layout.addWidget(self.budgets_empty_label)

        self.budgets_container = QWidget()
        self.budgets_layout = QVBoxLayout(self.budgets_container)
        self.budgets_layout.setContentsMargins(0, 0, 0, 0)
        self.budgets_layout.setSpacing(8)
        self._budget_rows: list[QFrame] = []
        layout.addWidget(self.budgets_container)

        insights_title = QLabel("Monthly Insights")
        insights_title.setProperty("role", "section")
        self.insights_layout = QVBoxLayout()
        self.insights_layout.setContentsMargins(0, 0, 0, 0)
        self.insights_layout.setSpacing(8)
        self._insight_rows: list[QFrame] = []
        layout.addWidget(insights_title)
        layout.addLayout(self.insights_layout)

        breakdown_title = QLabel("Top Categories (Selected Month)")
        breakdown_title.setProperty("role", "section")
        self.breakdown_limit_combo = QComboBox()
        self.breakdown_limit_combo.addItem("Top 6", 6)
        self.breakdown_limit_combo.addItem("Top 12", 12)
        self.breakdown_limit_combo.addItem("Top 24", 24)
        self.breakdown_limit_combo.setCurrentIndex(0)
        self.breakdown_limit_combo.currentIndexChanged.connect(self._handle_breakdown_limit_change)
        self.breakdown_empty_label = QLabel("No spending recorded this month yet.")
        self.breakdown_empty_label.setProperty("role", "muted")
        self.breakdown_empty_label.setWordWrap(True)
        self.breakdown_empty_label.hide()

        self.breakdown_container = QWidget()
        self.breakdown_container.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        self.breakdown_layout = QGridLayout(self.breakdown_container)
        self.breakdown_layout.setContentsMargins(0, 0, 0, 0)
        self.breakdown_layout.setHorizontalSpacing(8)
        self.breakdown_layout.setVerticalSpacing(8)
        self._breakdown_cards: list[QFrame] = []

        breakdown_header = QHBoxLayout()
        breakdown_header.addWidget(breakdown_title)
        breakdown_header.addStretch(1)
        breakdown_header.addWidget(self.breakdown_limit_combo)

        layout.addLayout(breakdown_header)
        layout.addWidget(self.breakdown_empty_label)
        layout.addWidget(self.breakdown_container)

        payment_title = QLabel("Payment Methods This Month")
        payment_title.setProperty("role", "section")
        self.payment_empty_label = QLabel("No payment activity recorded this month yet.")
        self.payment_empty_label.setProperty("role", "muted")
        self.payment_empty_label.hide()
        self.payment_layout = QVBoxLayout()
        self.payment_layout.setContentsMargins(0, 0, 0, 0)
        self.payment_layout.setSpacing(8)
        self._payment_rows: list[QFrame] = []
        layout.addWidget(payment_title)
        layout.addWidget(self.payment_empty_label)
        layout.addLayout(self.payment_layout)

        monthly_title = QLabel("Recent Months")
        monthly_title.setProperty("role", "section")
        self.monthly_empty_label = QLabel("No monthly history yet.")
        self.monthly_empty_label.setProperty("role", "muted")
        self.monthly_empty_label.hide()
        self.monthly_layout = QVBoxLayout()
        self.monthly_layout.setContentsMargins(0, 0, 0, 0)
        self.monthly_layout.setSpacing(8)
        self._monthly_rows: list[QFrame] = []
        layout.addWidget(monthly_title)
        layout.addWidget(self.monthly_empty_label)
        layout.addLayout(self.monthly_layout)

    def set_summary(self, summary: DashboardSummary) -> None:
        self._selected_month_key = summary.selected_month_key or self._selected_month_key
        self._sync_month_picker_to_key(self._selected_month_key)
        self.today_card.set_value(summary.today_total_cents)
        self.month_card.set_value(summary.month_total_cents)
        self.recent_card.set_value(summary.last_7_days_total_cents)
        self.month_compare_label.setText(
            self._render_month_comparison(
                summary.month_total_cents,
                summary.previous_month_total_cents,
            )
        )

        self._set_budget_rows(summary)
        self._set_insights(summary)
        self._breakdown_items = [
            (item.label, format_cents(item.total_cents))
            for item in summary.category_breakdown
        ]
        self.breakdown_empty_label.setVisible(not self._breakdown_items)
        self._rebuild_breakdown_cards()
        self._set_payment_breakdown(summary)
        self._set_monthly_totals(summary)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self._breakdown_items:
            self._rebuild_breakdown_cards()

    def _rebuild_breakdown_cards(self) -> None:
        self._clear_breakdown_rows()
        if not self._breakdown_items:
            return
        columns = self._column_count_for_width()
        for column in range(self.MAX_BREAKDOWN_COLUMNS):
            self.breakdown_layout.setColumnStretch(column, 0)
        for column in range(columns):
            self.breakdown_layout.setColumnStretch(column, 1)

        visible_items = self._breakdown_items[: self._breakdown_limit]
        for index, (name, amount_text) in enumerate(visible_items):
            card = CategoryBreakdownCard(name, amount_text)
            self._breakdown_cards.append(card)
            self.breakdown_layout.addWidget(
                card,
                index // columns,
                index % columns,
            )

    def _column_count_for_width(self) -> int:
        width = self.breakdown_container.width()
        if width < 430:
            return 1
        if width < 730:
            return 2
        return 3

    def _clear_breakdown_rows(self) -> None:
        for card in self._breakdown_cards:
            self.breakdown_layout.removeWidget(card)
            card.deleteLater()
        self._breakdown_cards.clear()

    def _handle_breakdown_limit_change(self) -> None:
        self._breakdown_limit = int(self.breakdown_limit_combo.currentData() or 6)
        self._rebuild_breakdown_cards()

    def _set_payment_breakdown(self, summary: DashboardSummary) -> None:
        for row in self._payment_rows:
            self.payment_layout.removeWidget(row)
            row.deleteLater()
        self._payment_rows.clear()

        if not summary.payment_breakdown:
            self.payment_empty_label.show()
            return

        self.payment_empty_label.hide()
        for item in summary.payment_breakdown:
            row = CompactInsightRow(item.label, format_cents(item.total_cents))
            self._payment_rows.append(row)
            self.payment_layout.addWidget(row)

    def _set_monthly_totals(self, summary: DashboardSummary) -> None:
        for row in self._monthly_rows:
            self.monthly_layout.removeWidget(row)
            row.deleteLater()
        self._monthly_rows.clear()

        if not summary.monthly_totals:
            self.monthly_empty_label.show()
            return

        self.monthly_empty_label.hide()
        for item in summary.monthly_totals:
            row = CompactInsightRow(item.month_label, format_cents(item.total_cents))
            self._monthly_rows.append(row)
            self.monthly_layout.addWidget(row)

    def selected_month_key(self) -> str:
        return self._selected_month_key

    def _populate_month_picker(self) -> None:
        today = date.today()
        base = date(today.year, today.month, 1)
        self.month_picker.clear()
        for offset in range(24):
            year = base.year
            month = base.month - offset
            while month <= 0:
                month += 12
                year -= 1
            month_key = f"{year:04d}-{month:02d}"
            self.month_picker.addItem(month_key, month_key)
        if self.month_picker.count():
            self.month_picker.setCurrentIndex(0)
            self._selected_month_key = str(self.month_picker.currentData() or "")

    def _sync_month_picker_to_key(self, month_key: str) -> None:
        if not month_key:
            return
        index = self.month_picker.findData(month_key)
        if index >= 0 and index != self.month_picker.currentIndex():
            self.month_picker.blockSignals(True)
            self.month_picker.setCurrentIndex(index)
            self.month_picker.blockSignals(False)

    def _set_budget_rows(self, summary: DashboardSummary) -> None:
        for row in self._budget_rows:
            self.budgets_layout.removeWidget(row)
            row.deleteLater()
        self._budget_rows.clear()

        if not summary.budget_items:
            self.budgets_empty_label.show()
            return
        self.budgets_empty_label.hide()

        for item in summary.budget_items:
            row = self._build_budget_row(
                name=item.category_name,
                spent_cents=item.spent_cents,
                budget_cents=item.budget_cents,
                delta_cents=item.delta_cents,
            )
            self._budget_rows.append(row)
            self.budgets_layout.addWidget(row)

    @staticmethod
    def _build_budget_row(
        *,
        name: str,
        spent_cents: int,
        budget_cents: int | None,
        delta_cents: int | None,
    ) -> QFrame:
        frame = QFrame()
        frame.setProperty("breakdownRow", "true")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(10)
        name_label = QLabel(name)
        name_label.setProperty("role", "breakdownName")
        spent_label = QLabel(format_cents(spent_cents))
        spent_label.setProperty("role", "breakdownAmount")
        top.addWidget(name_label, 1)
        top.addWidget(spent_label, 0, Qt.AlignmentFlag.AlignRight)
        layout.addLayout(top)

        progress = QProgressBar()
        progress.setTextVisible(False)
        progress.setMinimumHeight(10)
        progress.setMaximum(200)

        status = QLabel()
        status.setProperty("role", "muted")
        status.setWordWrap(True)

        if budget_cents is None or budget_cents <= 0:
            progress.setValue(0)
            status.setText("No budget set.")
        else:
            ratio = min(2.0, spent_cents / budget_cents) if budget_cents > 0 else 0.0
            progress.setValue(int(ratio * 100))
            if delta_cents is not None and delta_cents < 0:
                status.setText(f"Over by {format_cents(abs(delta_cents))} (budget {format_cents(budget_cents)}).")
            else:
                remaining = format_cents(delta_cents or 0)
                status.setText(f"On track. Remaining {remaining} (budget {format_cents(budget_cents)}).")

        layout.addWidget(progress)
        layout.addWidget(status)
        return frame

    def _set_insights(self, summary: DashboardSummary) -> None:
        for row in self._insight_rows:
            self.insights_layout.removeWidget(row)
            row.deleteLater()
        self._insight_rows.clear()

        insights = summary.insights
        rows = [
            (
                "Highest category",
                self._format_named_amount(
                    insights.highest_category_name,
                    insights.highest_category_cents,
                ),
            ),
            (
                "Top payment",
                self._format_named_amount(
                    insights.top_payment_method_name,
                    insights.top_payment_method_cents,
                ),
            ),
            (
                "Biggest increase",
                self._format_named_amount(
                    insights.biggest_increase_category_name,
                    insights.biggest_increase_cents,
                ),
            ),
            ("Over budget", f"{insights.over_budget_count} categories"),
        ]
        for label, value in rows:
            row = CompactInsightRow(label, value)
            self._insight_rows.append(row)
            self.insights_layout.addWidget(row)

    @staticmethod
    def _format_named_amount(name: str, amount_cents: int) -> str:
        if not name:
            return "No data"
        return f"{name} · {format_cents(amount_cents)}"

    @staticmethod
    def _render_month_comparison(current_month_cents: int, previous_month_cents: int) -> str:
        if previous_month_cents <= 0:
            return "No previous month baseline yet."

        delta = current_month_cents - previous_month_cents
        direction = "up" if delta > 0 else "down" if delta < 0 else "flat"
        return (
            f"Compared with last month: {direction} "
            f"{format_cents(abs(delta))} from {format_cents(previous_month_cents)}."
        )
