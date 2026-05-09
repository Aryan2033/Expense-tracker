from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFontMetrics
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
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

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("Summary")
        title.setProperty("role", "section")
        subtitle = QLabel("Quick totals for today, this month, and recent activity.")
        subtitle.setProperty("role", "muted")
        subtitle.setWordWrap(True)

        header_layout = QVBoxLayout()
        header_layout.setSpacing(4)
        header_layout.addWidget(title)
        header_layout.addWidget(subtitle)
        layout.addLayout(header_layout)

        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(12)
        self.today_card = MetricCard("Today")
        self.month_card = MetricCard("This Month")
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

        breakdown_title = QLabel("Top Categories This Month")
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
        self.today_card.set_value(summary.today_total_cents)
        self.month_card.set_value(summary.month_total_cents)
        self.recent_card.set_value(summary.last_7_days_total_cents)
        self.month_compare_label.setText(
            self._render_month_comparison(
                summary.month_total_cents,
                summary.previous_month_total_cents,
            )
        )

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
