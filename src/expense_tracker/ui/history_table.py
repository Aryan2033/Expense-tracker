from __future__ import annotations

from PyQt6.QtCore import QAbstractTableModel, QItemSelectionModel, QModelIndex, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import QAbstractItemView, QHeaderView, QTableView

from expense_tracker.models import TransactionRecord
from expense_tracker.utils.money import format_cents


class HistoryTableModel(QAbstractTableModel):
    HEADERS = [
        "Date",
        "Category",
        "Sub-category",
        "Vendor",
        "Amount",
        "Payment",
        "Notes",
    ]

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.transactions: list[TransactionRecord] = []

    def rowCount(self, parent=QModelIndex()) -> int:  # noqa: N802
        if parent.isValid():
            return 0
        return len(self.transactions)

    def columnCount(self, parent=QModelIndex()) -> int:  # noqa: N802
        if parent.isValid():
            return 0
        return len(self.HEADERS)

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None

        transaction = self.transactions[index.row()]
        column = index.column()

        if role == Qt.ItemDataRole.DisplayRole:
            if column == 0:
                return transaction.expense_date.strftime("%d %b %Y")
            if column == 1:
                return transaction.category_name
            if column == 2:
                return transaction.subcategory_name or ""
            if column == 3:
                return transaction.vendor
            if column == 4:
                return format_cents(transaction.amount_cents)
            if column == 5:
                return transaction.payment_method_name
            if column == 6:
                return transaction.notes

        if role == Qt.ItemDataRole.ToolTipRole and column == 6 and transaction.notes:
            return transaction.notes

        if role == Qt.ItemDataRole.ForegroundRole:
            if column in {0, 2, 5, 6}:
                return QColor("#667066")
            if column == 4:
                return QColor("#16342b")

        if role == Qt.ItemDataRole.FontRole and column == 4:
            font = QFont()
            font.setBold(True)
            return font

        if role == Qt.ItemDataRole.TextAlignmentRole:
            if column == 4:
                return int(
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )
            return int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        return None

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role=Qt.ItemDataRole.DisplayRole,
    ):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return self.HEADERS[section]
        return str(section + 1)

    def set_transactions(self, transactions: list[TransactionRecord]) -> None:
        self.beginResetModel()
        self.transactions = transactions
        self.endResetModel()

    def sort(self, column: int, order: Qt.SortOrder = Qt.SortOrder.AscendingOrder) -> None:
        reverse = order == Qt.SortOrder.DescendingOrder

        def key(transaction: TransactionRecord):
            if column == 0:
                return (transaction.expense_date, transaction.id)
            if column == 1:
                return transaction.category_name.casefold()
            if column == 2:
                return (transaction.subcategory_name or "").casefold()
            if column == 3:
                return transaction.vendor.casefold()
            if column == 4:
                return transaction.amount_cents
            if column == 5:
                return transaction.payment_method_name.casefold()
            if column == 6:
                return transaction.notes.casefold()
            return transaction.id

        self.beginResetModel()
        self.transactions = sorted(self.transactions, key=key, reverse=reverse)
        self.endResetModel()

    def transaction_at(self, row: int) -> TransactionRecord | None:
        if 0 <= row < len(self.transactions):
            return self.transactions[row]
        return None


class HistoryTable(QTableView):
    transaction_selected = pyqtSignal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.model_ref = HistoryTableModel(self)
        self.setModel(self.model_ref)

        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSortingEnabled(True)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(40)
        self.horizontalHeader().setStretchLastSection(False)
        self.horizontalHeader().setMinimumSectionSize(72)
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        self.setColumnWidth(0, 112)
        self.setColumnWidth(1, 96)
        self.setColumnWidth(4, 92)
        self.setColumnWidth(5, 96)
        self.setMinimumHeight(300)
        self.horizontalHeader().setSortIndicator(0, Qt.SortOrder.DescendingOrder)
        self.sortByColumn(0, Qt.SortOrder.DescendingOrder)

        self.selectionModel().selectionChanged.connect(self._emit_selected_transaction)

    def set_transactions(self, transactions: list[TransactionRecord]) -> None:
        self.clearSelection()
        self.model_ref.set_transactions(transactions)
        self.model_ref.sort(
            self.horizontalHeader().sortIndicatorSection(),
            self.horizontalHeader().sortIndicatorOrder(),
        )

    def select_transaction(self, transaction_id: int) -> None:
        for row, transaction in enumerate(self.model_ref.transactions):
            if transaction.id == transaction_id:
                index = self.model_ref.index(row, 0)
                self.selectionModel().select(
                    index,
                    QItemSelectionModel.SelectionFlag.ClearAndSelect
                    | QItemSelectionModel.SelectionFlag.Rows,
                )
                self.scrollTo(index)
                return

    def selected_transaction(self) -> TransactionRecord | None:
        indexes = self.selectionModel().selectedRows()
        if not indexes:
            return None
        return self.model_ref.transaction_at(indexes[0].row())

    def apply_sort(self, column: int, order_name: str) -> None:
        order = (
            Qt.SortOrder.AscendingOrder
            if order_name == "asc"
            else Qt.SortOrder.DescendingOrder
        )
        self.horizontalHeader().setSortIndicator(column, order)
        self.sortByColumn(column, order)

    def current_sort_state(self) -> tuple[int, str]:
        order = (
            "asc"
            if self.horizontalHeader().sortIndicatorOrder() == Qt.SortOrder.AscendingOrder
            else "desc"
        )
        return self.horizontalHeader().sortIndicatorSection(), order

    def _emit_selected_transaction(self, *_args) -> None:
        self.transaction_selected.emit(self.selected_transaction())
