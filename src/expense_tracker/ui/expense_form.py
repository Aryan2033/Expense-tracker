from __future__ import annotations

from PyQt6.QtCore import QDate, QRegularExpression, Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence, QRegularExpressionValidator, QShortcut
from PyQt6.QtWidgets import (
    QComboBox,
    QCompleter,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
)

from expense_tracker.models import Category, ExpenseInput, PaymentMethod, Subcategory, TransactionRecord
from expense_tracker.utils.money import parse_amount_to_cents


class AmountLineEdit(QLineEdit):
    def focusInEvent(self, event) -> None:  # noqa: N802
        super().focusInEvent(event)
        self.selectAll()


class ExpenseForm(QFrame):
    save_requested = pyqtSignal()
    delete_requested = pyqtSignal()
    cancel_requested = pyqtSignal()
    category_changed = pyqtSignal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setProperty("card", "true")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)

        self.editing_transaction_id: int | None = None
        self._build_ui()
        self._wire_shortcuts()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 24)
        layout.setSpacing(16)

        self.title_label = QLabel("Add Expense")
        self.title_label.setProperty("role", "title")
        self.subtitle_label = QLabel("Enter the details below and save the expense.")
        self.subtitle_label.setProperty("role", "muted")
        self.subtitle_label.setWordWrap(True)
        self.mode_badge = QLabel("New Entry")
        self.mode_badge.setProperty("role", "modeBadge")
        self.mode_badge.setProperty("mode", "create")
        self.mode_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)

        heading_layout = QVBoxLayout()
        heading_layout.setSpacing(4)
        heading_layout.addWidget(self.title_label)
        heading_layout.addWidget(self.subtitle_label)

        header_row = QHBoxLayout()
        header_row.setSpacing(12)
        header_row.addLayout(heading_layout, 1)
        header_row.addWidget(self.mode_badge, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(header_row)

        self.date_edit = QDateEdit()
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(QDate.currentDate())

        self.category_combo = self._build_combo_box()
        self.subcategory_combo = self._build_combo_box()
        self.payment_method_combo = self._build_combo_box()

        self.vendor_edit = QLineEdit()
        self.vendor_edit.setPlaceholderText("Optional vendor or store")
        self.vendor_edit.setClearButtonEnabled(True)
        self.vendor_completer = QCompleter([], self)
        self.vendor_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.vendor_completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.vendor_edit.setCompleter(self.vendor_completer)

        self.amount_edit = AmountLineEdit()
        self.amount_edit.setPlaceholderText("0.00")
        self.amount_edit.setProperty("amountField", "true")
        self.amount_edit.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        amount_validator = QRegularExpressionValidator(
            QRegularExpression(r"^\d*([.,]\d{0,2})?$")
        )
        self.amount_edit.setValidator(amount_validator)

        self.notes_edit = QLineEdit()
        self.notes_edit.setPlaceholderText("Optional note")
        self.notes_edit.setClearButtonEnabled(True)

        for widget in (
            self.date_edit,
            self.category_combo,
            self.subcategory_combo,
            self.payment_method_combo,
            self.vendor_edit,
            self.notes_edit,
        ):
            widget.setMinimumHeight(42)
        self.amount_edit.setMinimumHeight(46)

        field_stack = QVBoxLayout()
        field_stack.setContentsMargins(0, 0, 0, 0)
        field_stack.setSpacing(10)
        self._add_field_block(field_stack, "Date", self.date_edit)
        self._add_field_block(field_stack, "Category", self.category_combo)
        self._add_field_block(field_stack, "Sub-category", self.subcategory_combo)
        self._add_field_block(field_stack, "Amount", self.amount_edit)
        self._add_field_block(field_stack, "Payment", self.payment_method_combo)
        self._add_field_block(field_stack, "Vendor", self.vendor_edit)
        self._add_field_block(field_stack, "Notes", self.notes_edit)
        layout.addLayout(field_stack)

        self.hint_label = QLabel("Press Enter to save from text fields. Ctrl+Enter also saves.")
        self.hint_label.setProperty("role", "hint")
        self.hint_label.setWordWrap(True)
        layout.addWidget(self.hint_label)

        button_row = QHBoxLayout()
        button_row.setSpacing(10)

        self.save_button = QPushButton("Add Expense")
        self.save_button.setProperty("primary", "true")
        self.save_button.setMinimumWidth(150)
        self.cancel_button = QPushButton("Cancel")
        self.delete_button = QPushButton("Delete")
        self.delete_button.setProperty("danger", "true")
        self.delete_button.hide()

        button_row.addWidget(self.save_button)
        button_row.addWidget(self.cancel_button)
        button_row.addWidget(self.delete_button)
        button_row.addStretch(1)
        layout.addLayout(button_row)

        self.setTabOrder(self.date_edit, self.category_combo)
        self.setTabOrder(self.category_combo, self.subcategory_combo)
        self.setTabOrder(self.subcategory_combo, self.amount_edit)
        self.setTabOrder(self.amount_edit, self.payment_method_combo)
        self.setTabOrder(self.payment_method_combo, self.vendor_edit)
        self.setTabOrder(self.vendor_edit, self.notes_edit)
        self.setTabOrder(self.notes_edit, self.save_button)

        self.category_combo.currentIndexChanged.connect(self._emit_category_changed)
        self.vendor_edit.returnPressed.connect(self.save_requested.emit)
        self.amount_edit.returnPressed.connect(self.save_requested.emit)
        self.notes_edit.returnPressed.connect(self.save_requested.emit)
        self.save_button.clicked.connect(self.save_requested.emit)
        self.cancel_button.clicked.connect(self.cancel_requested.emit)
        self.delete_button.clicked.connect(self.delete_requested.emit)

    def _wire_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.save_requested.emit)
        QShortcut(QKeySequence("Ctrl+Enter"), self, activated=self.save_requested.emit)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.save_requested.emit)
        QShortcut(QKeySequence("Esc"), self, activated=self.cancel_requested.emit)

    @classmethod
    def _add_field_block(cls, parent_layout: QVBoxLayout, label_text: str, field_widget) -> None:
        row_layout = QVBoxLayout()
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(5)
        row_layout.addWidget(cls._build_form_label(label_text))
        row_layout.addWidget(field_widget)
        parent_layout.addLayout(row_layout)

    @staticmethod
    def _build_form_label(label_text: str) -> QLabel:
        label = QLabel(label_text)
        label.setProperty("role", "fieldLabel")
        label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        return label

    @staticmethod
    def _build_combo_box() -> QComboBox:
        combo = QComboBox()
        combo.setMaxVisibleItems(12)
        combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        combo.setMinimumContentsLength(14)
        return combo

    def set_categories(
        self,
        categories: list[Category],
        selected_id: int | None = None,
    ) -> None:
        current_id = selected_id if selected_id is not None else self.current_category_id()
        self.category_combo.blockSignals(True)
        self.category_combo.clear()
        for category in categories:
            self.category_combo.addItem(category.name, category.id)
        if categories:
            index = self._find_index_by_data(self.category_combo, current_id)
            self.category_combo.setCurrentIndex(index if index >= 0 else 0)
        self.category_combo.blockSignals(False)
        self._emit_category_changed()

    def set_subcategories(
        self,
        subcategories: list[Subcategory],
        selected_id: int | None = None,
    ) -> None:
        current_id = selected_id if selected_id is not None else self.current_subcategory_id()
        self.subcategory_combo.blockSignals(True)
        self.subcategory_combo.clear()
        self.subcategory_combo.addItem("No sub-category", None)
        for subcategory in subcategories:
            self.subcategory_combo.addItem(subcategory.name, subcategory.id)
        index = self._find_index_by_data(self.subcategory_combo, current_id)
        self.subcategory_combo.setCurrentIndex(index if index >= 0 else 0)
        self.subcategory_combo.blockSignals(False)

    def set_payment_methods(
        self,
        payment_methods: list[PaymentMethod],
        selected_id: int | None = None,
    ) -> None:
        current_id = (
            selected_id if selected_id is not None else self.current_payment_method_id()
        )
        self.payment_method_combo.blockSignals(True)
        self.payment_method_combo.clear()
        for payment_method in payment_methods:
            self.payment_method_combo.addItem(payment_method.name, payment_method.id)
        if payment_methods:
            index = self._find_index_by_data(self.payment_method_combo, current_id)
            self.payment_method_combo.setCurrentIndex(index if index >= 0 else 0)
        self.payment_method_combo.blockSignals(False)

    def to_expense_input(self) -> ExpenseInput:
        category_id = self.current_category_id()
        payment_method_id = self.current_payment_method_id()
        if category_id is None:
            raise ValueError("Choose a category.")
        if payment_method_id is None:
            raise ValueError("Choose a payment method.")

        return ExpenseInput(
            expense_date=self.date_edit.date().toPyDate(),
            amount_cents=parse_amount_to_cents(self.amount_edit.text()),
            category_id=category_id,
            subcategory_id=self.current_subcategory_id(),
            payment_method_id=payment_method_id,
            vendor=self.vendor_edit.text().strip(),
            notes=self.notes_edit.text().strip(),
        )

    def populate_from_transaction(self, transaction: TransactionRecord) -> None:
        self.editing_transaction_id = transaction.id
        self.title_label.setText("Edit Expense")
        self.subtitle_label.setText("Update the selected entry or remove it.")
        self.mode_badge.setText("Editing")
        self.mode_badge.setProperty("mode", "edit")
        self.mode_badge.style().unpolish(self.mode_badge)
        self.mode_badge.style().polish(self.mode_badge)
        self.save_button.setText("Save Changes")
        self.cancel_button.setText("Done")
        self.delete_button.show()

        self.date_edit.setDate(QDate(transaction.expense_date.year, transaction.expense_date.month, transaction.expense_date.day))
        self._set_combo_to_data(self.category_combo, transaction.category_id)
        self._set_combo_to_data(self.subcategory_combo, transaction.subcategory_id)
        self._set_combo_to_data(self.payment_method_combo, transaction.payment_method_id)
        self.vendor_edit.setText(transaction.vendor)
        self.amount_edit.setText(f"{transaction.amount_cents / 100:.2f}")
        self.notes_edit.setText(transaction.notes)
        self.amount_edit.setFocus()

    def populate_from_expense_input(self, expense: ExpenseInput) -> None:
        self.date_edit.setDate(
            QDate(expense.expense_date.year, expense.expense_date.month, expense.expense_date.day)
        )
        self._set_combo_to_data(self.category_combo, expense.category_id)
        self._set_combo_to_data(self.subcategory_combo, expense.subcategory_id)
        self._set_combo_to_data(self.payment_method_combo, expense.payment_method_id)
        self.vendor_edit.setText(expense.vendor)
        self.amount_edit.setText(f"{expense.amount_cents / 100:.2f}")
        self.notes_edit.setText(expense.notes)
        self.amount_edit.setFocus()

    def enter_create_mode(
        self,
        *,
        keep_date: QDate | None = None,
        keep_category_id: int | None = None,
        keep_subcategory_id: int | None = None,
        keep_payment_method_id: int | None = None,
        keep_vendor: str | None = None,
    ) -> None:
        self.editing_transaction_id = None
        self.title_label.setText("Add Expense")
        self.subtitle_label.setText("Enter the details below and save the expense.")
        self.mode_badge.setText("New Entry")
        self.mode_badge.setProperty("mode", "create")
        self.mode_badge.style().unpolish(self.mode_badge)
        self.mode_badge.style().polish(self.mode_badge)
        self.save_button.setText("Add Expense")
        self.cancel_button.setText("Clear")
        self.delete_button.hide()

        if keep_date is not None:
            self.date_edit.setDate(keep_date)
        self.amount_edit.clear()
        self.notes_edit.clear()
        self.vendor_edit.setText(keep_vendor or "")

        if keep_category_id is not None:
            self._set_combo_to_data(self.category_combo, keep_category_id)
        if keep_payment_method_id is not None:
            self._set_combo_to_data(self.payment_method_combo, keep_payment_method_id)
        self._set_combo_to_data(self.subcategory_combo, keep_subcategory_id)
        self.amount_edit.setFocus()

    def set_focus_for_first_use(self, use_amount: bool) -> None:
        if use_amount:
            self.amount_edit.setFocus()
        else:
            self.category_combo.setFocus()

    def set_vendor_suggestions(self, vendors: list[str]) -> None:
        self.vendor_completer.model().setStringList(vendors)

    def current_category_id(self) -> int | None:
        return self.category_combo.currentData()

    def current_subcategory_id(self) -> int | None:
        return self.subcategory_combo.currentData()

    def current_payment_method_id(self) -> int | None:
        return self.payment_method_combo.currentData()

    def current_entry_state(
        self,
    ) -> tuple[QDate, int | None, int | None, int | None, str]:
        return (
            self.date_edit.date(),
            self.current_category_id(),
            self.current_subcategory_id(),
            self.current_payment_method_id(),
            self.vendor_edit.text().strip(),
        )

    def _emit_category_changed(self) -> None:
        self.category_changed.emit(self.current_category_id())

    @staticmethod
    def _find_index_by_data(combo: QComboBox, value: object) -> int:
        for index in range(combo.count()):
            if combo.itemData(index) == value:
                return index
        return -1

    @classmethod
    def _set_combo_to_data(cls, combo: QComboBox, value: object) -> None:
        index = cls._find_index_by_data(combo, value)
        combo.setCurrentIndex(index if index >= 0 else 0)
