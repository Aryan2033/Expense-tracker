from __future__ import annotations

from datetime import date

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QVBoxLayout,
)

from expense_tracker.services import BudgetService, CatalogService
from expense_tracker.utils.money import parse_amount_to_cents


class BudgetsDialog(QDialog):
    budgets_changed = pyqtSignal(str)

    def __init__(
        self,
        *,
        catalog_service: CatalogService,
        budget_service: BudgetService,
        month_key: str,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("BudgetsDialog")
        self.setWindowTitle("Edit Budgets")
        self.setMinimumWidth(520)

        self.catalog_service = catalog_service
        self.budget_service = budget_service
        self.month_key = month_key

        self._build_ui()
        self._load_month(month_key)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        header = QLabel("Monthly Budgets")
        header.setProperty("role", "section")
        note = QLabel("Set a monthly budget per category. Use 0/empty to clear.")
        note.setProperty("role", "muted")
        note.setWordWrap(True)
        root.addWidget(header)
        root.addWidget(note)

        month_row = QHBoxLayout()
        month_row.setSpacing(10)
        month_label = QLabel("Month")
        month_label.setProperty("role", "fieldLabel")
        self.month_combo = QComboBox()
        self.month_combo.setMinimumHeight(36)
        self._populate_months(self.month_combo)
        month_row.addWidget(month_label)
        month_row.addWidget(self.month_combo, 1)
        root.addLayout(month_row)

        self.form_frame = QFrame()
        self.form_frame.setProperty("card", "true")
        self.form_frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        form_layout = QGridLayout(self.form_frame)
        form_layout.setContentsMargins(16, 14, 16, 14)
        form_layout.setHorizontalSpacing(12)
        form_layout.setVerticalSpacing(10)
        root.addWidget(self.form_frame, 1)

        self._grid = form_layout
        self._budget_edits: dict[int, QLineEdit] = {}

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._handle_save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self.month_combo.currentIndexChanged.connect(self._handle_month_changed)

    @staticmethod
    def _populate_months(combo: QComboBox) -> None:
        today = date.today()
        base = date(today.year, today.month, 1)
        combo.clear()
        for offset in range(24):
            year = base.year
            month = base.month - offset
            while month <= 0:
                month += 12
                year -= 1
            month_key = f"{year:04d}-{month:02d}"
            combo.addItem(month_key, month_key)

    def _handle_month_changed(self) -> None:
        key = str(self.month_combo.currentData() or "")
        if not key:
            return
        self._load_month(key)

    def _load_month(self, month_key: str) -> None:
        self.month_key = month_key
        index = self.month_combo.findData(month_key)
        if index >= 0 and index != self.month_combo.currentIndex():
            self.month_combo.setCurrentIndex(index)

        for edit in self._budget_edits.values():
            edit.deleteLater()
        self._budget_edits.clear()
        while self._grid.count():
            item = self._grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        budgets = self.budget_service.list_month(month_key)
        categories = self.catalog_service.list_categories(include_archived=True)

        self._grid.addWidget(QLabel("Category"), 0, 0)
        self._grid.addWidget(QLabel("Budget"), 0, 1)
        for col in (0, 1):
            header_widget = self._grid.itemAtPosition(0, col).widget()
            if isinstance(header_widget, QLabel):
                header_widget.setProperty("role", "fieldLabel")

        for row_index, category in enumerate(categories, start=1):
            name_label = QLabel(category.name)
            name_label.setProperty("role", "muted" if category.is_archived else "breakdownName")
            edit = QLineEdit()
            edit.setMinimumHeight(34)
            edit.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            cents = budgets.get(category.id)
            edit.setText("" if cents is None else f"{cents / 100:.2f}")
            edit.setPlaceholderText("0.00")
            self._budget_edits[category.id] = edit

            self._grid.addWidget(name_label, row_index, 0)
            self._grid.addWidget(edit, row_index, 1)

        self._grid.setColumnStretch(0, 3)
        self._grid.setColumnStretch(1, 1)

    def _handle_save(self) -> None:
        month_key = self.month_key
        for category_id, edit in self._budget_edits.items():
            text = edit.text().strip()
            if not text:
                self.budget_service.save_budget(
                    category_id=category_id,
                    month_key=month_key,
                    budget_cents=0,
                )
                continue
            cents = parse_amount_to_cents(text)
            self.budget_service.save_budget(
                category_id=category_id,
                month_key=month_key,
                budget_cents=cents,
            )

        self.budgets_changed.emit(month_key)
        self.accept()

