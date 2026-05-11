from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Qt, QUrl, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QAction, QCloseEvent, QDesktopServices, QFontMetrics
from PyQt6.QtWidgets import (
    QBoxLayout,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from expense_tracker.models import TransactionRecord
from expense_tracker.services import (
    BudgetService,
    CatalogService,
    ExpenseService,
    ExportService,
    MaintenanceService,
    SettingsService,
    SummaryService,
    TemplateService,
)
from expense_tracker.ui.catalog_dialog import CatalogDialog
from expense_tracker.ui.budgets_dialog import BudgetsDialog
from expense_tracker.ui.expense_form import ExpenseForm
from expense_tracker.ui.history_table import HistoryTable
from expense_tracker.ui.summary_panel import SummaryPanel
from expense_tracker.ui.templates_dialog import TemplatesDialog
from expense_tracker.utils.time import today_local, utcnow_local


class ExportWorkerSignals(QObject):
    finished = pyqtSignal(str)
    failed = pyqtSignal(str)


class ExportWorker(QRunnable):
    def __init__(self, export_service: ExportService, file_path: str) -> None:
        super().__init__()
        self.export_service = export_service
        self.file_path = file_path
        self.signals = ExportWorkerSignals()

    @pyqtSlot()
    def run(self) -> None:
        try:
            exported_path = self.export_service.export_xlsx(self.file_path)
        except Exception as exc:  # noqa: BLE001
            self.signals.failed.emit(str(exc))
            return
        self.signals.finished.emit(str(exported_path))


class LiveWorkbookSyncWorker(QRunnable):
    def __init__(self, export_service: ExportService) -> None:
        super().__init__()
        self.export_service = export_service
        self.signals = ExportWorkerSignals()

    @pyqtSlot()
    def run(self) -> None:
        try:
            exported_path = self.export_service.sync_live_workbook()
        except Exception as exc:  # noqa: BLE001
            self.signals.failed.emit(str(exc))
            return
        self.signals.finished.emit(str(exported_path))


class MainWindow(QMainWindow):
    DESKTOP_STACK_BREAKPOINT = 1180

    def __init__(
        self,
        *,
        catalog_service: CatalogService,
        budget_service: BudgetService,
        template_service: TemplateService,
        expense_service: ExpenseService,
        summary_service: SummaryService,
        export_service: ExportService,
        maintenance_service: MaintenanceService,
        settings_service: SettingsService,
        startup_notice: str | None = None,
    ) -> None:
        super().__init__()
        self.catalog_service = catalog_service
        self.budget_service = budget_service
        self.template_service = template_service
        self.expense_service = expense_service
        self.summary_service = summary_service
        self.export_service = export_service
        self.maintenance_service = maintenance_service
        self.settings_service = settings_service
        self.defaults = self.settings_service.get_entry_defaults()
        self.ui_state = self.settings_service.get_ui_state()
        self.workbook_sync_state = self.settings_service.get_workbook_sync_state()
        self.thread_pool = QThreadPool.globalInstance()
        self.live_sync_in_progress = False
        self.live_sync_pending = False
        self.live_workbook_path = self.export_service.get_live_workbook_path()
        self.startup_notice = startup_notice
        self._all_transactions: list[TransactionRecord] = []
        self._history_scope = "all"
        self._last_deleted_transaction: TransactionRecord | None = None
        self._summary_month_key = str(self.ui_state.get("summary_month_key", "") or "")

        self.setWindowTitle("Expense Tracker")
        self.resize(
            int(self.ui_state.get("window_width", 1280)),
            int(self.ui_state.get("window_height", 820)),
        )
        self.setMinimumSize(980, 660)

        self._build_ui()
        self._build_actions()
        self._bind_events()
        self._refresh_templates()
        self._switch_to_new_entry(
            keep_category_id=self.defaults.category_id,
            keep_subcategory_id=self.defaults.subcategory_id,
            keep_payment_method_id=self.defaults.payment_method_id,
        )
        self._apply_saved_ui_state()
        self._refresh_history()
        self._refresh_summary()
        self.statusBar().showMessage(
            self.startup_notice or "Ready for the next expense.",
            8000 if self.startup_notice else 4000,
        )
        self._update_live_workbook_chip()
        self._update_sync_status_strip()
        if bool(self.ui_state.get("window_maximized", False)):
            self.setWindowState(self.windowState() | Qt.WindowState.WindowMaximized)
        QTimer.singleShot(0, self._focus_initial_field)
        QTimer.singleShot(0, self._queue_live_sync)

    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("AppRoot")
        self.setCentralWidget(central)

        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(14, 12, 14, 12)
        root_layout.setSpacing(12)

        top_card = QFrame()
        top_card.setProperty("card", "true")
        top_row = QHBoxLayout(top_card)
        top_row.setContentsMargins(16, 12, 16, 12)
        top_row.setSpacing(10)
        title = QLabel("Expense Tracker")
        title.setProperty("role", "title")
        subtitle = QLabel("Fast offline expense capture with live Excel sync.")
        subtitle.setProperty("role", "muted")
        subtitle.setWordWrap(True)
        self.live_workbook_chip = QLabel("")
        self.live_workbook_chip.setProperty("role", "chip")
        self.live_workbook_chip.setWordWrap(False)
        self.live_workbook_chip.setMaximumWidth(320)
        self.live_workbook_chip.setSizePolicy(
            QSizePolicy.Policy.Maximum,
            QSizePolicy.Policy.Fixed,
        )

        title_stack = QVBoxLayout()
        title_stack.setSpacing(3)
        title_stack.addWidget(title)
        title_stack.addWidget(subtitle)
        top_row.addLayout(title_stack, 1)
        top_row.addWidget(self.live_workbook_chip, 0, Qt.AlignmentFlag.AlignVCenter)
        root_layout.addWidget(top_card)

        self.page_tabs = QTabWidget()
        self.page_tabs.setDocumentMode(True)
        root_layout.addWidget(self.page_tabs, 1)

        self._build_entry_page()
        self._build_transactions_page()
        self._build_summary_page()

    def _build_entry_page(self) -> None:
        entry_page = QWidget()
        entry_layout = QVBoxLayout(entry_page)
        entry_layout.setContentsMargins(0, 0, 0, 0)
        entry_layout.setSpacing(10)

        self.form = ExpenseForm()
        self.form.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        template_card = QFrame()
        template_card.setProperty("card", "true")
        template_layout = QHBoxLayout(template_card)
        template_layout.setContentsMargins(16, 12, 16, 12)
        template_layout.setSpacing(8)
        template_label = QLabel("Templates")
        template_label.setProperty("role", "section")
        self.template_combo = QComboBox()
        self.template_combo.setMinimumHeight(34)
        self.use_template_button = QPushButton("Use")
        self.save_template_button = QPushButton("Save Current")
        self.manage_templates_button = QPushButton("Manage")
        template_layout.addWidget(template_label)
        template_layout.addWidget(self.template_combo, 1)
        template_layout.addWidget(self.use_template_button)
        template_layout.addWidget(self.save_template_button)
        template_layout.addWidget(self.manage_templates_button)

        form_scroll = QScrollArea()
        form_scroll.setWidgetResizable(True)
        form_scroll.setFrameShape(QFrame.Shape.NoFrame)
        form_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        form_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        form_scroll.setWidget(self.form)

        entry_layout.addWidget(template_card)
        entry_layout.addWidget(form_scroll, 1)
        self.page_tabs.addTab(entry_page, "Entry")

    def _build_transactions_page(self) -> None:
        transactions_page = QWidget()
        page_layout = QVBoxLayout(transactions_page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(10)

        self.history_count_label = QLabel("0 entries")
        self.history_count_label.setProperty("role", "countChip")
        history_title = QLabel("Live Transactions")
        history_title.setProperty("role", "section")
        history_subtitle = QLabel("Recent entries update instantly. Select a row to edit or delete.")
        history_subtitle.setProperty("role", "muted")
        history_subtitle.setWordWrap(True)

        history_title_stack = QVBoxLayout()
        history_title_stack.setSpacing(2)
        history_title_stack.addWidget(history_title)
        history_title_stack.addWidget(history_subtitle)

        history_header = QHBoxLayout()
        history_header.addLayout(history_title_stack)
        history_header.addStretch(1)
        history_header.addWidget(self.history_count_label)

        self.history_filter_edit = QLineEdit()
        self.history_filter_edit.setPlaceholderText(
            "Filter: date, category, vendor, payment, notes"
        )
        self.history_filter_edit.setClearButtonEnabled(True)
        self.history_filter_edit.setMinimumHeight(36)

        self.history_category_filter = QComboBox()
        self.history_category_filter.setMinimumHeight(36)
        self.history_payment_filter = QComboBox()
        self.history_payment_filter.setMinimumHeight(36)
        self.history_has_notes_button = QPushButton("Has Notes")
        self.history_has_notes_button.setProperty("filterChip", "true")
        self.history_has_notes_button.setCheckable(True)
        self.history_has_notes_button.setMinimumHeight(30)

        structured_filter_row = QHBoxLayout()
        structured_filter_row.setSpacing(8)
        structured_filter_row.addWidget(self.history_category_filter, 1)
        structured_filter_row.addWidget(self.history_payment_filter, 1)
        structured_filter_row.addWidget(self.history_has_notes_button, 0)

        scope_row = QHBoxLayout()
        scope_row.setSpacing(8)
        self.scope_today_button = QPushButton("Today")
        self.scope_month_button = QPushButton("This Month")
        self.scope_all_button = QPushButton("All")
        for button in (
            self.scope_today_button,
            self.scope_month_button,
            self.scope_all_button,
        ):
            button.setProperty("filterChip", "true")
            button.setCheckable(True)
            button.setMinimumHeight(30)
            scope_row.addWidget(button)
        scope_row.addStretch(1)

        self.history_table = HistoryTable()
        self._set_history_scope("all")

        history_card = QFrame()
        history_card.setProperty("card", "true")
        history_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        history_layout = QVBoxLayout(history_card)
        history_layout.setContentsMargins(20, 20, 20, 20)
        history_layout.setSpacing(10)
        history_layout.addLayout(history_header)
        history_layout.addWidget(self.history_filter_edit)
        history_layout.addLayout(structured_filter_row)
        history_layout.addLayout(scope_row)
        history_layout.addWidget(self.history_table)

        page_layout.addWidget(history_card, 1)
        self.page_tabs.addTab(transactions_page, "Transactions")

    def _build_summary_page(self) -> None:
        summary_page = QWidget()
        summary_layout = QVBoxLayout(summary_page)
        summary_layout.setContentsMargins(0, 0, 0, 0)
        summary_layout.setSpacing(10)

        summary_title = QLabel("Summary & Top Categories")
        summary_title.setProperty("role", "section")
        summary_note = QLabel("Monthly overview and category performance.")
        summary_note.setProperty("role", "muted")
        summary_note.setWordWrap(True)
        header = QVBoxLayout()
        header.setSpacing(2)
        header.addWidget(summary_title)
        header.addWidget(summary_note)
        summary_layout.addLayout(header)

        self.summary_panel = SummaryPanel()
        if self._summary_month_key:
            # Sync selection without firing signals.
            self.summary_panel._sync_month_picker_to_key(self._summary_month_key)
        summary_scroll = QScrollArea()
        summary_scroll.setWidgetResizable(True)
        summary_scroll.setFrameShape(QFrame.Shape.NoFrame)
        summary_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        summary_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        summary_scroll.setWidget(self.summary_panel)
        summary_layout.addWidget(summary_scroll, 1)
        self.page_tabs.addTab(summary_page, "Summary")
        self._update_layout_direction()

    def _build_actions(self) -> None:
        self.export_action = QAction("Export Excel", self)
        self.export_action.setShortcut("Ctrl+E")
        self.export_action.triggered.connect(self._start_export)

        self.open_workbook_action = QAction("Open Live Excel", self)
        self.open_workbook_action.setShortcut("Ctrl+O")
        self.open_workbook_action.triggered.connect(self._open_live_workbook)

        self.choose_workbook_action = QAction("Choose Live Excel File", self)
        self.choose_workbook_action.setShortcut("Ctrl+Shift+O")
        self.choose_workbook_action.triggered.connect(self._choose_live_workbook)

        self.manage_catalogs_action = QAction("Manage Lists", self)
        self.manage_catalogs_action.setShortcut("Ctrl+L")
        self.manage_catalogs_action.triggered.connect(self._open_catalog_manager)

        self.backup_database_action = QAction("Backup Database", self)
        self.backup_database_action.triggered.connect(self._backup_database)

        self.backup_workbook_action = QAction("Create Workbook Backup", self)
        self.backup_workbook_action.triggered.connect(self._backup_workbook)

        self.rebuild_workbook_action = QAction("Rebuild Live Workbook", self)
        self.rebuild_workbook_action.triggered.connect(self._rebuild_live_workbook)

        self.open_workbook_folder_action = QAction("Open Workbook Folder", self)
        self.open_workbook_folder_action.triggered.connect(self._open_workbook_folder)

        self.new_entry_action = QAction("New Entry", self)
        self.new_entry_action.setShortcut("Ctrl+N")
        self.new_entry_action.triggered.connect(self._handle_cancel)

        self.entry_page_action = QAction("Entry Page", self)
        self.entry_page_action.setShortcut("Alt+1")
        self.entry_page_action.triggered.connect(lambda: self.page_tabs.setCurrentIndex(0))

        self.transactions_page_action = QAction("Transactions Page", self)
        self.transactions_page_action.setShortcut("Alt+2")
        self.transactions_page_action.triggered.connect(lambda: self.page_tabs.setCurrentIndex(1))

        self.summary_page_action = QAction("Summary Page", self)
        self.summary_page_action.setShortcut("Alt+3")
        self.summary_page_action.triggered.connect(lambda: self.page_tabs.setCurrentIndex(2))

        self.focus_filter_action = QAction("Focus Search", self)
        self.focus_filter_action.setShortcut("Ctrl+F")
        self.focus_filter_action.triggered.connect(self.history_filter_edit.setFocus)

        self.duplicate_action = QAction("Duplicate Selected", self)
        self.duplicate_action.setShortcut("Ctrl+Shift+D")
        self.duplicate_action.triggered.connect(self._duplicate_selected_transaction)

        self.undo_delete_action = QAction("Undo Delete", self)
        self.undo_delete_action.setShortcut("Ctrl+Z")
        self.undo_delete_action.setEnabled(False)
        self.undo_delete_action.triggered.connect(self._undo_last_delete)

        file_menu = self.menuBar().addMenu("&File")
        file_menu.addAction(self.open_workbook_action)
        file_menu.addAction(self.open_workbook_folder_action)
        file_menu.addAction(self.choose_workbook_action)
        file_menu.addAction(self.rebuild_workbook_action)
        file_menu.addAction(self.backup_workbook_action)
        file_menu.addAction(self.backup_database_action)
        file_menu.addSeparator()
        file_menu.addAction(self.export_action)
        file_menu.addSeparator()
        file_menu.addAction(self.focus_filter_action)
        file_menu.addAction(self.duplicate_action)
        file_menu.addAction(self.undo_delete_action)
        file_menu.addSeparator()
        file_menu.addAction(self.new_entry_action)
        file_menu.addSeparator()
        file_menu.addAction("Quit", self.close)

        manage_menu = self.menuBar().addMenu("&Manage")
        manage_menu.addAction(self.manage_catalogs_action)
        view_menu = self.menuBar().addMenu("&View")
        view_menu.addAction(self.entry_page_action)
        view_menu.addAction(self.transactions_page_action)
        view_menu.addAction(self.summary_page_action)

        toolbar = QToolBar("Quick Actions", self)
        toolbar.setMovable(False)
        toolbar.addAction(self.new_entry_action)
        toolbar.addAction(self.entry_page_action)
        toolbar.addAction(self.transactions_page_action)
        toolbar.addAction(self.summary_page_action)
        toolbar.addAction(self.open_workbook_action)
        toolbar.addAction(self.manage_catalogs_action)
        toolbar.addAction(self.backup_database_action)
        toolbar.addAction(self.duplicate_action)
        toolbar.addAction(self.export_action)
        self.addToolBar(toolbar)

    def _bind_events(self) -> None:
        self.form.save_requested.connect(self._save_expense)
        self.form.cancel_requested.connect(self._handle_cancel)
        self.form.delete_requested.connect(self._delete_expense)
        self.form.category_changed.connect(self._handle_category_change)
        self.form.vendor_edit.editingFinished.connect(self._apply_smart_suggestion)
        self.use_template_button.clicked.connect(self._use_selected_template)
        self.save_template_button.clicked.connect(self._save_current_as_template)
        self.manage_templates_button.clicked.connect(self._open_templates_dialog)
        self.history_table.transaction_selected.connect(self._load_transaction_for_edit)
        self.history_filter_edit.textChanged.connect(self._apply_history_filter)
        self.history_category_filter.currentIndexChanged.connect(self._apply_history_filter)
        self.history_payment_filter.currentIndexChanged.connect(self._apply_history_filter)
        self.history_has_notes_button.clicked.connect(self._apply_history_filter)
        self.scope_today_button.clicked.connect(lambda: self._set_history_scope("today"))
        self.scope_month_button.clicked.connect(lambda: self._set_history_scope("month"))
        self.scope_all_button.clicked.connect(lambda: self._set_history_scope("all"))
        self.history_table.horizontalHeader().sortIndicatorChanged.connect(
            self._handle_history_sort_changed
        )
        self.page_tabs.currentChanged.connect(self._save_ui_state_snapshot)
        self.summary_panel.month_picker.currentIndexChanged.connect(self._handle_summary_month_changed)
        self.summary_panel.edit_budgets_button.clicked.connect(self._open_budgets_dialog)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._update_live_workbook_chip()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        self._save_ui_state_snapshot()
        super().closeEvent(event)

    def _update_layout_direction(self) -> None:
        # Layout is tab-based now; no responsive reflow required here.
        return

    def _focus_initial_field(self) -> None:
        use_amount = bool(self.defaults.category_id and self.defaults.payment_method_id)
        self.form.set_focus_for_first_use(use_amount=use_amount)

    def _load_catalogs(
        self,
        *,
        include_archived: bool,
        selected_category_id: int | None = None,
        selected_subcategory_id: int | None = None,
        selected_payment_method_id: int | None = None,
    ) -> None:
        categories = self.catalog_service.list_categories(include_archived=include_archived)
        payment_methods = self.catalog_service.list_payment_methods(
            include_archived=include_archived
        )
        self.form.set_categories(categories, selected_id=selected_category_id)
        self.form.set_payment_methods(
            payment_methods,
            selected_id=selected_payment_method_id,
        )
        self._set_subcategories(
            self.form.current_category_id(),
            include_archived=include_archived,
            selected_subcategory_id=selected_subcategory_id,
        )
        self._populate_history_filter_catalogs()

    def _set_subcategories(
        self,
        category_id: int | None,
        *,
        include_archived: bool,
        selected_subcategory_id: int | None = None,
    ) -> None:
        if category_id is None:
            self.form.set_subcategories([], selected_id=None)
            return
        subcategories = self.catalog_service.list_subcategories(
            category_id=category_id,
            include_archived=include_archived,
        )
        self.form.set_subcategories(subcategories, selected_id=selected_subcategory_id)

    def _switch_to_new_entry(
        self,
        *,
        keep_date=None,
        keep_category_id: int | None = None,
        keep_subcategory_id: int | None = None,
        keep_payment_method_id: int | None = None,
        keep_vendor: str | None = None,
    ) -> None:
        keep_date = keep_date or self.form.date_edit.date()
        self._load_catalogs(
            include_archived=False,
            selected_category_id=keep_category_id,
            selected_subcategory_id=keep_subcategory_id,
            selected_payment_method_id=keep_payment_method_id,
        )
        self.history_table.clearSelection()
        self.form.enter_create_mode(
            keep_date=keep_date,
            keep_category_id=self.form.current_category_id(),
            keep_subcategory_id=self.form.current_subcategory_id(),
            keep_payment_method_id=self.form.current_payment_method_id(),
            keep_vendor=keep_vendor,
        )
        self._refresh_vendor_suggestions(self.form.current_category_id())
        self._persist_current_defaults()

    def _persist_current_defaults(self) -> None:
        self.settings_service.save_entry_defaults(
            self.form.current_category_id(),
            self.form.current_subcategory_id(),
            self.form.current_payment_method_id(),
        )
        self.defaults = self.settings_service.get_entry_defaults()

    def _save_expense(self) -> None:
        keep_date, keep_category_id, keep_subcategory_id, keep_payment_method_id, keep_vendor = (
            self.form.current_entry_state()
        )
        try:
            payload = self.form.to_expense_input()
            if self.form.editing_transaction_id is None:
                self.expense_service.create(payload)
                message = "Expense saved."
            else:
                self.expense_service.update(self.form.editing_transaction_id, payload)
                message = "Expense updated."
        except ValueError as exc:
            self.statusBar().showMessage(str(exc), 5000)
            return

        self._switch_to_new_entry(
            keep_date=keep_date,
            keep_category_id=keep_category_id,
            keep_subcategory_id=keep_subcategory_id,
            keep_payment_method_id=keep_payment_method_id,
            keep_vendor=keep_vendor,
        )
        self._refresh_history()
        self._refresh_summary()
        self._queue_live_sync()
        self.statusBar().showMessage(message, 3500)

    def _handle_cancel(self) -> None:
        if self.form.editing_transaction_id is None:
            keep_date, keep_category_id, keep_subcategory_id, keep_payment_method_id, keep_vendor = (
                self.form.current_entry_state()
            )
            self.form.enter_create_mode(
                keep_date=keep_date,
                keep_category_id=keep_category_id,
                keep_subcategory_id=keep_subcategory_id,
                keep_payment_method_id=keep_payment_method_id,
                keep_vendor=keep_vendor,
            )
            self.statusBar().showMessage("Entry cleared.", 2500)
            return

        self._switch_to_new_entry(
            keep_date=self.form.date_edit.date(),
            keep_category_id=self.defaults.category_id,
            keep_subcategory_id=self.defaults.subcategory_id,
            keep_payment_method_id=self.defaults.payment_method_id,
        )
        self.statusBar().showMessage("Edit mode closed.", 2500)

    def _delete_expense(self) -> None:
        transaction_id = self.form.editing_transaction_id
        if transaction_id is None:
            return
        transaction = self.expense_service.get(transaction_id)
        if transaction is None:
            self.statusBar().showMessage("Expense could not be found.", 3000)
            return

        answer = QMessageBox.question(
            self,
            "Delete Expense",
            "Delete this expense permanently?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        self.expense_service.delete(transaction_id)
        self._last_deleted_transaction = transaction
        self._switch_to_new_entry(
            keep_date=self.form.date_edit.date(),
            keep_category_id=self.defaults.category_id,
            keep_subcategory_id=self.defaults.subcategory_id,
            keep_payment_method_id=self.defaults.payment_method_id,
        )
        self._refresh_history()
        self._refresh_summary()
        self._queue_live_sync()
        self.undo_delete_action.setEnabled(self._last_deleted_transaction is not None)
        self.statusBar().showMessage("Expense deleted. Ctrl+Z restores it.", 5000)

    def _load_transaction_for_edit(self, transaction) -> None:
        if transaction is None:
            return
        if self.form.editing_transaction_id == transaction.id:
            return
        self.page_tabs.setCurrentIndex(0)

        self._load_catalogs(
            include_archived=True,
            selected_category_id=transaction.category_id,
            selected_subcategory_id=transaction.subcategory_id,
            selected_payment_method_id=transaction.payment_method_id,
        )
        self.form.populate_from_transaction(transaction)
        self._refresh_vendor_suggestions(transaction.category_id)
        self.statusBar().showMessage("Editing selected expense.", 2500)

    def _handle_category_change(self, category_id: int | None) -> None:
        self._set_subcategories(
            category_id,
            include_archived=self.form.editing_transaction_id is not None,
            selected_subcategory_id=self.form.current_subcategory_id(),
        )
        self._refresh_vendor_suggestions(category_id)

    def _refresh_history(self) -> None:
        self._all_transactions = self.expense_service.list_recent(limit=None)
        self._apply_history_filter()

    def _apply_history_filter(self) -> None:
        if not hasattr(self, "history_table"):
            return
        query = self.history_filter_edit.text().strip().lower()
        scope = self._history_scope
        category_id = self.history_category_filter.currentData()
        payment_method_id = self.history_payment_filter.currentData()
        has_notes_only = self.history_has_notes_button.isChecked()
        if not query:
            filtered_transactions = [
                item
                for item in self._all_transactions
                if self._matches_scope(item, scope)
                and self._matches_structured_filters(
                    item,
                    category_id=category_id,
                    payment_method_id=payment_method_id,
                    has_notes_only=has_notes_only,
                )
            ]
        else:
            filtered_transactions = []
            for transaction in self._all_transactions:
                if not self._matches_scope(transaction, scope):
                    continue
                if not self._matches_structured_filters(
                    transaction,
                    category_id=category_id,
                    payment_method_id=payment_method_id,
                    has_notes_only=has_notes_only,
                ):
                    continue
                haystack = " ".join(
                    (
                        transaction.expense_date.strftime("%Y-%m-%d"),
                        transaction.category_name,
                        transaction.subcategory_name or "",
                        transaction.vendor,
                        transaction.payment_method_name,
                        transaction.notes,
                    )
                ).lower()
                if query in haystack:
                    filtered_transactions.append(transaction)

        self.history_table.set_transactions(filtered_transactions)
        total = len(self._all_transactions)
        visible = len(filtered_transactions)
        if query:
            self.history_count_label.setText(f"{visible} of {total} entries")
        else:
            entry_label = "entry" if visible == 1 else "entries"
            scope_label = {"today": "today", "month": "this month", "all": "all"}[scope]
            self.history_count_label.setText(f"{visible} {entry_label} ({scope_label})")

    def _set_history_scope(self, scope: str) -> None:
        self._history_scope = scope
        self.scope_today_button.setChecked(scope == "today")
        self.scope_month_button.setChecked(scope == "month")
        self.scope_all_button.setChecked(scope == "all")
        self._apply_history_filter()

    @staticmethod
    def _matches_structured_filters(
        transaction: TransactionRecord,
        *,
        category_id: int | None,
        payment_method_id: int | None,
        has_notes_only: bool,
    ) -> bool:
        if category_id is not None and transaction.category_id != category_id:
            return False
        if payment_method_id is not None and transaction.payment_method_id != payment_method_id:
            return False
        if has_notes_only and not transaction.notes.strip():
            return False
        return True

    @staticmethod
    def _matches_scope(transaction: TransactionRecord, scope: str) -> bool:
        if scope == "all":
            return True
        today = today_local()
        if scope == "today":
            return transaction.expense_date == today
        month_start = today.replace(day=1)
        return month_start <= transaction.expense_date <= today

    def _duplicate_selected_transaction(self) -> None:
        selected = self.history_table.selected_transaction()
        if selected is None:
            self.statusBar().showMessage("Select a transaction to duplicate.", 3000)
            return

        self.page_tabs.setCurrentIndex(0)
        self._switch_to_new_entry(
            keep_date=self.form.date_edit.date(),
            keep_category_id=selected.category_id,
            keep_subcategory_id=selected.subcategory_id,
            keep_payment_method_id=selected.payment_method_id,
            keep_vendor=selected.vendor,
        )
        self.form.amount_edit.setText(f"{selected.amount_cents / 100:.2f}")
        self.form.notes_edit.setText(selected.notes)
        self.form.amount_edit.setFocus()
        self.form.amount_edit.selectAll()
        self.statusBar().showMessage("Transaction duplicated into new entry.", 3500)

    def _refresh_summary(self) -> None:
        month_key = self._summary_month_key or str(self.summary_panel.month_picker.currentData() or "")
        self._summary_month_key = month_key
        self.summary_panel.set_summary(
            self.summary_service.get_dashboard(today_local(), month_key=month_key)
        )

    def _refresh_templates(self) -> None:
        selected_id = self.template_combo.currentData() if hasattr(self, "template_combo") else None
        self.template_combo.blockSignals(True)
        self.template_combo.clear()
        templates = self.template_service.list_active()
        if not templates:
            self.template_combo.addItem("No templates yet", None)
        else:
            for template in templates:
                self.template_combo.addItem(template.name, template.id)
        self._set_combo_to_data(self.template_combo, selected_id)
        self.template_combo.blockSignals(False)

    def _use_selected_template(self) -> None:
        template_id = self.template_combo.currentData()
        if template_id is None:
            self.statusBar().showMessage("Create a template first.", 3000)
            return
        try:
            expense = self.template_service.create_expense_input(
                int(template_id),
                self.form.date_edit.date().toPyDate(),
            )
        except ValueError as exc:
            QMessageBox.warning(self, "Template", str(exc))
            return

        self._load_catalogs(
            include_archived=False,
            selected_category_id=expense.category_id,
            selected_subcategory_id=expense.subcategory_id,
            selected_payment_method_id=expense.payment_method_id,
        )
        self.form.populate_from_expense_input(expense)
        self.statusBar().showMessage("Template loaded into entry form.", 3000)

    def _save_current_as_template(self) -> None:
        try:
            payload = self.form.to_expense_input()
        except ValueError as exc:
            self.statusBar().showMessage(str(exc), 5000)
            return

        vendor = payload.vendor or self.form.category_combo.currentText()
        name = vendor.strip() or "Expense Template"
        try:
            template = self.template_service.save_template(
                name=name,
                category_id=payload.category_id,
                subcategory_id=payload.subcategory_id,
                payment_method_id=payload.payment_method_id,
                vendor=payload.vendor,
                amount_cents=payload.amount_cents,
                notes=payload.notes,
            )
        except ValueError as exc:
            QMessageBox.warning(self, "Template", str(exc))
            return

        self._refresh_templates()
        self._set_combo_to_data(self.template_combo, template.id)
        self.statusBar().showMessage("Template saved.", 3000)

    def _open_templates_dialog(self) -> None:
        dialog = TemplatesDialog(self.template_service, self)
        dialog.templates_changed.connect(self._refresh_templates)
        dialog.exec()
        self._refresh_templates()

    def _apply_smart_suggestion(self) -> None:
        vendor = self.form.vendor_edit.text().strip()
        if not vendor:
            return
        details = self.expense_service.last_details_for_vendor(
            vendor=vendor,
            category_id=self.form.current_category_id(),
        )
        if details is None:
            details = self.expense_service.last_details_for_vendor(vendor=vendor)
        if details is None:
            return
        if not self.form.amount_edit.text().strip():
            self.form.amount_edit.setText(f"{details.amount_cents / 100:.2f}")
        if self.form.current_payment_method_id() is None:
            self._set_combo_to_data(self.form.payment_method_combo, details.payment_method_id)

    def _undo_last_delete(self) -> None:
        if self._last_deleted_transaction is None:
            self.statusBar().showMessage("Nothing to restore.", 2500)
            return

        try:
            restored = self.expense_service.recreate(self._last_deleted_transaction)
        except ValueError as exc:
            QMessageBox.warning(self, "Undo Delete Failed", str(exc))
            return

        self._last_deleted_transaction = None
        self.undo_delete_action.setEnabled(False)
        self._refresh_history()
        self._refresh_summary()
        self.history_table.select_transaction(restored.id)
        self._queue_live_sync()
        self.statusBar().showMessage("Deleted expense restored.", 3500)

    def _open_catalog_manager(self) -> None:
        dialog = CatalogDialog(self.catalog_service, self)
        dialog.catalogs_changed.connect(self._reload_form_catalogs)
        dialog.exec()

    def _reload_form_catalogs(self) -> None:
        if self.form.editing_transaction_id is not None:
            transaction = self.expense_service.get(self.form.editing_transaction_id)
            if transaction is not None:
                self._load_catalogs(
                    include_archived=True,
                    selected_category_id=transaction.category_id,
                    selected_subcategory_id=transaction.subcategory_id,
                    selected_payment_method_id=transaction.payment_method_id,
                )
                self.form.populate_from_transaction(transaction)
                return

        keep_date, keep_category_id, keep_subcategory_id, keep_payment_method_id, keep_vendor = (
            self.form.current_entry_state()
        )
        self._switch_to_new_entry(
            keep_date=keep_date,
            keep_category_id=keep_category_id,
            keep_subcategory_id=keep_subcategory_id,
            keep_payment_method_id=keep_payment_method_id,
            keep_vendor=keep_vendor,
        )
        self._populate_history_filter_catalogs()

    def _start_export(self) -> None:
        default_path = self.live_workbook_path.parent / (
            f"expense-tracker-{today_local().isoformat()}.xlsx"
        )
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export to Excel",
            str(default_path),
            "Excel Workbook (*.xlsx)",
        )
        if not file_path:
            return

        self.export_action.setEnabled(False)
        self.statusBar().showMessage("Exporting to Excel...", 0)

        worker = ExportWorker(self.export_service, file_path)
        worker.signals.finished.connect(self._finish_export)
        worker.signals.failed.connect(self._fail_export)
        self.thread_pool.start(worker)

    def _finish_export(self, file_path: str) -> None:
        self.export_action.setEnabled(True)
        self.statusBar().showMessage(f"Exported to {file_path}", 5000)
        QDesktopServices.openUrl(QUrl.fromLocalFile(file_path))

    def _fail_export(self, message: str) -> None:
        self.export_action.setEnabled(True)
        self.statusBar().showMessage("Export failed.", 5000)
        QMessageBox.warning(self, "Export Failed", message)

    def _open_live_workbook(self) -> None:
        if not self.live_workbook_path.exists():
            self.statusBar().showMessage(
                f"Live workbook not found: {self.live_workbook_path}",
                5000,
            )
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.live_workbook_path)))

    def _open_workbook_folder(self) -> None:
        folder = self.live_workbook_path.parent
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def _choose_live_workbook(self) -> None:
        default_path = self.live_workbook_path
        selected_path, _ = QFileDialog.getSaveFileName(
            self,
            "Choose Live Excel File",
            str(default_path),
            "Excel Workbook (*.xlsx)",
        )
        if not selected_path:
            return

        new_path = Path(selected_path)
        if new_path.suffix.lower() != ".xlsx":
            new_path = new_path.with_suffix(".xlsx")

        if new_path == self.live_workbook_path:
            self.statusBar().showMessage("Live Excel file unchanged.", 3000)
            return

        self.live_workbook_path = self.export_service.set_live_workbook_path(new_path)
        self.settings_service.save_workbook_sync_state(
            path=str(self.live_workbook_path),
            last_sync_status="idle",
            last_error="",
        )
        self.workbook_sync_state = self.settings_service.get_workbook_sync_state()
        self._update_live_workbook_chip()
        self._update_sync_status_strip()
        self.statusBar().showMessage(
            f"Live Excel file set to {self.live_workbook_path.name}. Syncing...",
            5000,
        )
        self._queue_live_sync()

    def _queue_live_sync(self) -> None:
        if self.live_sync_in_progress:
            self.live_sync_pending = True
            self._save_sync_state(status="queued")
            return

        self.live_sync_in_progress = True
        self._save_sync_state(status="syncing")
        worker = LiveWorkbookSyncWorker(self.export_service)
        worker.signals.finished.connect(self._finish_live_sync)
        worker.signals.failed.connect(self._fail_live_sync)
        self.thread_pool.start(worker)

    def _finish_live_sync(self, file_path: str) -> None:
        self.live_sync_in_progress = False
        self.live_workbook_path = Path(file_path)
        self._save_sync_state(status="synced", error_message="")
        self._update_live_workbook_chip()
        if self.live_sync_pending:
            self.live_sync_pending = False
            self._queue_live_sync()

    def _update_live_workbook_chip(self) -> None:
        workbook_name = self.live_workbook_path.name if self.live_workbook_path else "No workbook"
        full_text = f"Excel: {workbook_name}"
        metrics = QFontMetrics(self.live_workbook_chip.font())
        elided_text = metrics.elidedText(
            full_text,
            Qt.TextElideMode.ElideMiddle,
            max(180, self.live_workbook_chip.maximumWidth() - 8),
        )
        self.live_workbook_chip.setText(elided_text)
        if self.live_workbook_path:
            self.live_workbook_chip.setToolTip(str(self.live_workbook_path))

    def _fail_live_sync(self, message: str) -> None:
        self.live_sync_in_progress = False
        pending = self.live_sync_pending
        self.live_sync_pending = False
        self._save_sync_state(status="error", error_message=message)
        self.statusBar().showMessage(
            f"Excel sync failed. Close the workbook if it is open and try again.",
            7000,
        )
        QMessageBox.warning(
            self,
            "Live Excel Sync Failed",
            (
                "The transaction was saved in the app, but the live Excel workbook could not be updated.\n\n"
                f"Workbook: {self.live_workbook_path}\n\n"
                f"Details: {message}"
            ),
        )
        if pending:
            self._queue_live_sync()

    def _backup_database(self) -> None:
        default_path = self.live_workbook_path.parent / self.maintenance_service.timestamped_backup_name(
            "expense-tracker-db-backup",
            ".sqlite3",
        )
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Backup Database",
            str(default_path),
            "SQLite Database (*.sqlite3 *.db)",
        )
        if not file_path:
            return

        backup_path = self.maintenance_service.backup_database(file_path)
        self.statusBar().showMessage(f"Database backup created: {backup_path.name}", 5000)

    def _backup_workbook(self) -> None:
        default_path = self.live_workbook_path.parent / self.maintenance_service.timestamped_backup_name(
            self.live_workbook_path.stem,
            self.live_workbook_path.suffix,
        )
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Backup Live Workbook",
            str(default_path),
            "Excel Workbook (*.xlsx)",
        )
        if not file_path:
            return

        backup_path = self.maintenance_service.backup_live_workbook(file_path)
        self.statusBar().showMessage(f"Workbook backup created: {backup_path.name}", 5000)

    def _rebuild_live_workbook(self) -> None:
        answer = QMessageBox.question(
            self,
            "Rebuild Live Workbook",
            (
                "Rebuild the linked Excel workbook from the app database?\n\n"
                "This keeps the app data safe and rewrites the workbook in the app format."
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        rebuilt_path = self.maintenance_service.rebuild_live_workbook()
        self.live_workbook_path = rebuilt_path
        self._save_sync_state(status="synced", error_message="")
        self.statusBar().showMessage("Live workbook rebuilt from the database.", 5000)

    def _populate_history_filter_catalogs(self) -> None:
        selected_category_id = (
            self.history_category_filter.currentData()
            if hasattr(self, "history_category_filter")
            else self.ui_state.get("history_category_id")
        )
        selected_payment_method_id = (
            self.history_payment_filter.currentData()
            if hasattr(self, "history_payment_filter")
            else self.ui_state.get("history_payment_method_id")
        )
        categories = self.catalog_service.list_categories(include_archived=True)
        payment_methods = self.catalog_service.list_payment_methods(include_archived=True)

        self.history_category_filter.blockSignals(True)
        self.history_category_filter.clear()
        self.history_category_filter.addItem("All Categories", None)
        for category in categories:
            self.history_category_filter.addItem(category.name, category.id)
        self._set_combo_to_data(self.history_category_filter, selected_category_id)
        self.history_category_filter.blockSignals(False)

        self.history_payment_filter.blockSignals(True)
        self.history_payment_filter.clear()
        self.history_payment_filter.addItem("All Payments", None)
        for payment_method in payment_methods:
            self.history_payment_filter.addItem(payment_method.name, payment_method.id)
        self._set_combo_to_data(self.history_payment_filter, selected_payment_method_id)
        self.history_payment_filter.blockSignals(False)

    def _refresh_vendor_suggestions(self, category_id: int | None) -> None:
        self.form.set_vendor_suggestions(
            self.expense_service.recent_vendors(category_id=category_id, limit=10)
        )

    def _apply_saved_ui_state(self) -> None:
        self.history_filter_edit.setText(str(self.ui_state.get("history_filter", "")))
        self._set_history_scope(str(self.ui_state.get("history_scope", "all")))
        self._set_combo_to_data(
            self.history_category_filter,
            self.ui_state.get("history_category_id"),
        )
        self._set_combo_to_data(
            self.history_payment_filter,
            self.ui_state.get("history_payment_method_id"),
        )
        self.history_has_notes_button.setChecked(
            bool(self.ui_state.get("history_has_notes", False))
        )
        self.page_tabs.setCurrentIndex(int(self.ui_state.get("active_page", 0)))
        self.history_table.apply_sort(
            int(self.ui_state.get("sort_column", 0)),
            str(self.ui_state.get("sort_order", "desc")),
        )

    def _save_ui_state_snapshot(self, *_args) -> None:
        sort_column, sort_order = self.history_table.current_sort_state()
        self.settings_service.save_ui_state(
            active_page=self.page_tabs.currentIndex(),
            history_filter=self.history_filter_edit.text().strip(),
            history_scope=self._history_scope,
            history_category_id=self.history_category_filter.currentData(),
            history_payment_method_id=self.history_payment_filter.currentData(),
            history_has_notes=self.history_has_notes_button.isChecked(),
            summary_month_key=self._summary_month_key,
            window_width=self.width(),
            window_height=self.height(),
            window_maximized=self.isMaximized(),
            sort_column=sort_column,
            sort_order=sort_order,
        )

    def _handle_summary_month_changed(self) -> None:
        self._summary_month_key = str(self.summary_panel.month_picker.currentData() or "")
        self._refresh_summary()
        self._save_ui_state_snapshot()

    def _open_budgets_dialog(self) -> None:
        month_key = self._summary_month_key or str(self.summary_panel.month_picker.currentData() or "")
        dialog = BudgetsDialog(
            catalog_service=self.catalog_service,
            budget_service=self.budget_service,
            month_key=month_key,
            parent=self,
        )
        dialog.budgets_changed.connect(self._handle_budgets_changed)
        dialog.exec()

    def _handle_budgets_changed(self, month_key: str) -> None:
        self._summary_month_key = month_key
        self._refresh_summary()
        self._save_ui_state_snapshot()

    def _handle_history_sort_changed(self, *_args) -> None:
        self._save_ui_state_snapshot()

    def _save_sync_state(self, *, status: str, error_message: str | None = None) -> None:
        self.settings_service.save_workbook_sync_state(
            path=str(self.live_workbook_path),
            last_sync_at=utcnow_local().isoformat(),
            last_sync_status=status,
            last_error=error_message if error_message is not None else "",
        )
        self.workbook_sync_state = self.settings_service.get_workbook_sync_state()
        self._update_sync_status_strip()

    def _update_sync_status_strip(self) -> None:
        status = str(self.workbook_sync_state.get("last_sync_status", "idle"))
        last_sync_at = str(self.workbook_sync_state.get("last_sync_at") or "")
        last_error = str(self.workbook_sync_state.get("last_error") or "")

        if status == "synced" and last_sync_at:
            self.statusBar().showMessage(f"Workbook sync OK. Last update: {last_sync_at}.", 8000)
        elif status == "syncing":
            self.statusBar().showMessage("Workbook sync in progress...", 3000)
        elif status == "queued":
            self.statusBar().showMessage("Workbook sync queued after the current update.", 3000)
        elif status == "error":
            self.statusBar().showMessage(
                f"Workbook sync error: {last_error or 'Unknown error'}",
                9000,
            )
        else:
            self.statusBar().showMessage("Workbook sync ready.", 2500)

    @staticmethod
    def _set_combo_to_data(combo: QComboBox, value: object) -> None:
        for index in range(combo.count()):
            if combo.itemData(index) == value:
                combo.setCurrentIndex(index)
                return
        combo.setCurrentIndex(0)
