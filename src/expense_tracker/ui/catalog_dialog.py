from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from expense_tracker.models import Category, PaymentMethod, Subcategory
from expense_tracker.services import CatalogService


class CatalogDialog(QDialog):
    catalogs_changed = pyqtSignal()

    def __init__(self, catalog_service: CatalogService, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("CatalogDialog")
        self.catalog_service = catalog_service
        self.setWindowTitle("Manage Categories")
        self.resize(720, 520)

        self.categories: list[Category] = []
        self.subcategories: list[Subcategory] = []
        self.payment_methods: list[PaymentMethod] = []

        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        intro = QLabel("Manage the lists behind quick entry. Archived items stay valid for old transactions.")
        intro.setWordWrap(True)
        intro.setProperty("role", "muted")
        layout.addWidget(intro)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_categories_tab(), "Categories")
        self.tabs.addTab(self._build_subcategories_tab(), "Sub-categories")
        self.tabs.addTab(self._build_payment_methods_tab(), "Payment Methods")
        layout.addWidget(self.tabs)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def _build_categories_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        self.category_list = QListWidget()
        self.category_list.itemSelectionChanged.connect(self._update_category_buttons)
        layout.addWidget(self.category_list)

        button_row = QHBoxLayout()
        self.category_add_button = QPushButton("Add")
        self.category_rename_button = QPushButton("Rename")
        self.category_archive_button = QPushButton("Archive")
        self.category_add_button.clicked.connect(self._add_category)
        self.category_rename_button.clicked.connect(self._rename_category)
        self.category_archive_button.clicked.connect(self._toggle_category_archive)
        button_row.addWidget(self.category_add_button)
        button_row.addWidget(self.category_rename_button)
        button_row.addWidget(self.category_archive_button)
        button_row.addStretch(1)
        layout.addLayout(button_row)
        return tab

    def _build_subcategories_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        picker_row = QHBoxLayout()
        picker_label = QLabel("Category")
        self.subcategory_category_combo = QComboBox()
        self.subcategory_category_combo.currentIndexChanged.connect(
            self._populate_subcategory_list
        )
        picker_row.addWidget(picker_label)
        picker_row.addWidget(self.subcategory_category_combo, 1)
        layout.addLayout(picker_row)

        self.subcategory_list = QListWidget()
        self.subcategory_list.itemSelectionChanged.connect(self._update_subcategory_buttons)
        layout.addWidget(self.subcategory_list)

        button_row = QHBoxLayout()
        self.subcategory_add_button = QPushButton("Add")
        self.subcategory_rename_button = QPushButton("Rename")
        self.subcategory_archive_button = QPushButton("Archive")
        self.subcategory_add_button.clicked.connect(self._add_subcategory)
        self.subcategory_rename_button.clicked.connect(self._rename_subcategory)
        self.subcategory_archive_button.clicked.connect(self._toggle_subcategory_archive)
        button_row.addWidget(self.subcategory_add_button)
        button_row.addWidget(self.subcategory_rename_button)
        button_row.addWidget(self.subcategory_archive_button)
        button_row.addStretch(1)
        layout.addLayout(button_row)
        return tab

    def _build_payment_methods_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        self.payment_method_list = QListWidget()
        self.payment_method_list.itemSelectionChanged.connect(
            self._update_payment_method_buttons
        )
        layout.addWidget(self.payment_method_list)

        button_row = QHBoxLayout()
        self.payment_add_button = QPushButton("Add")
        self.payment_rename_button = QPushButton("Rename")
        self.payment_archive_button = QPushButton("Archive")
        self.payment_add_button.clicked.connect(self._add_payment_method)
        self.payment_rename_button.clicked.connect(self._rename_payment_method)
        self.payment_archive_button.clicked.connect(self._toggle_payment_method_archive)
        button_row.addWidget(self.payment_add_button)
        button_row.addWidget(self.payment_rename_button)
        button_row.addWidget(self.payment_archive_button)
        button_row.addStretch(1)
        layout.addLayout(button_row)
        return tab

    def refresh(
        self,
        *,
        category_id: int | None = None,
        subcategory_id: int | None = None,
        payment_method_id: int | None = None,
    ) -> None:
        self.categories = self.catalog_service.list_categories(include_archived=True)
        self.subcategories = self.catalog_service.list_subcategories(include_archived=True)
        self.payment_methods = self.catalog_service.list_payment_methods(include_archived=True)

        self._populate_category_list(selected_id=category_id)
        self._populate_subcategory_categories(selected_category_id=category_id)
        self._populate_subcategory_list(selected_id=subcategory_id)
        self._populate_payment_method_list(selected_id=payment_method_id)
        self.catalogs_changed.emit()

    def _populate_category_list(self, selected_id: int | None = None) -> None:
        current_id = selected_id or self._selected_id(self.category_list)
        self.category_list.clear()
        for category in self.categories:
            item = QListWidgetItem(self._display_name(category.name, category.is_archived))
            item.setData(Qt.ItemDataRole.UserRole, category)
            self.category_list.addItem(item)
        self._restore_list_selection(self.category_list, current_id)
        self._update_category_buttons()

    def _populate_subcategory_categories(self, selected_category_id: int | None = None) -> None:
        current_id = (
            selected_category_id
            if selected_category_id is not None
            else self.subcategory_category_combo.currentData()
        )
        self.subcategory_category_combo.blockSignals(True)
        self.subcategory_category_combo.clear()
        for category in self.categories:
            self.subcategory_category_combo.addItem(
                self._display_name(category.name, category.is_archived),
                category.id,
            )
        if self.categories:
            index = self._find_combo_index(self.subcategory_category_combo, current_id)
            self.subcategory_category_combo.setCurrentIndex(index if index >= 0 else 0)
        self.subcategory_category_combo.blockSignals(False)

    def _populate_subcategory_list(self, selected_id: int | None = None) -> None:
        current_id = selected_id or self._selected_id(self.subcategory_list)
        self.subcategory_list.clear()
        category_id = self.subcategory_category_combo.currentData()
        if category_id is None:
            self._update_subcategory_buttons()
            return
        for subcategory in self.subcategories:
            if subcategory.category_id != category_id:
                continue
            item = QListWidgetItem(
                self._display_name(subcategory.name, subcategory.is_archived)
            )
            item.setData(Qt.ItemDataRole.UserRole, subcategory)
            self.subcategory_list.addItem(item)
        self._restore_list_selection(self.subcategory_list, current_id)
        self._update_subcategory_buttons()

    def _populate_payment_method_list(self, selected_id: int | None = None) -> None:
        current_id = selected_id or self._selected_id(self.payment_method_list)
        self.payment_method_list.clear()
        for payment_method in self.payment_methods:
            item = QListWidgetItem(
                self._display_name(payment_method.name, payment_method.is_archived)
            )
            item.setData(Qt.ItemDataRole.UserRole, payment_method)
            self.payment_method_list.addItem(item)
        self._restore_list_selection(self.payment_method_list, current_id)
        self._update_payment_method_buttons()

    def _add_category(self) -> None:
        name = self._prompt_name("Add Category", "Category name")
        if name is None:
            return
        self._run_catalog_action(
            lambda: self.catalog_service.save_category(name),
            category_id=None,
        )

    def _rename_category(self) -> None:
        category = self._selected_entity(self.category_list)
        if category is None:
            return
        name = self._prompt_name("Rename Category", "Category name", category.name)
        if name is None:
            return
        self._run_catalog_action(
            lambda: self.catalog_service.save_category(name, category.id),
            category_id=category.id,
        )

    def _toggle_category_archive(self) -> None:
        category = self._selected_entity(self.category_list)
        if category is None:
            return
        self._confirm_and_run(
            title="Archive Category" if not category.is_archived else "Restore Category",
            message=(
                "Archived categories stay available in old transactions."
                if not category.is_archived
                else "Restore this category so it is available for new entries again?"
            ),
            action=lambda: self.catalog_service.archive_category(
                category.id, archived=not category.is_archived
            ),
            category_id=category.id,
        )

    def _add_subcategory(self) -> None:
        category_id = self.subcategory_category_combo.currentData()
        if category_id is None:
            QMessageBox.information(self, "Choose Category", "Choose a category first.")
            return
        name = self._prompt_name("Add Sub-category", "Sub-category name")
        if name is None:
            return
        self._run_catalog_action(
            lambda: self.catalog_service.save_subcategory(category_id, name),
            category_id=category_id,
        )

    def _rename_subcategory(self) -> None:
        subcategory = self._selected_entity(self.subcategory_list)
        category_id = self.subcategory_category_combo.currentData()
        if subcategory is None or category_id is None:
            return
        name = self._prompt_name("Rename Sub-category", "Sub-category name", subcategory.name)
        if name is None:
            return
        self._run_catalog_action(
            lambda: self.catalog_service.save_subcategory(
                category_id,
                name,
                subcategory_id=subcategory.id,
            ),
            category_id=category_id,
            subcategory_id=subcategory.id,
        )

    def _toggle_subcategory_archive(self) -> None:
        subcategory = self._selected_entity(self.subcategory_list)
        category_id = self.subcategory_category_combo.currentData()
        if subcategory is None or category_id is None:
            return
        self._confirm_and_run(
            title=(
                "Archive Sub-category"
                if not subcategory.is_archived
                else "Restore Sub-category"
            ),
            message="Archived sub-categories remain visible on older transactions.",
            action=lambda: self.catalog_service.archive_subcategory(
                subcategory.id,
                archived=not subcategory.is_archived,
            ),
            category_id=category_id,
            subcategory_id=subcategory.id,
        )

    def _add_payment_method(self) -> None:
        name = self._prompt_name("Add Payment Method", "Payment method name")
        if name is None:
            return
        self._run_catalog_action(lambda: self.catalog_service.save_payment_method(name))

    def _rename_payment_method(self) -> None:
        payment_method = self._selected_entity(self.payment_method_list)
        if payment_method is None:
            return
        name = self._prompt_name(
            "Rename Payment Method",
            "Payment method name",
            payment_method.name,
        )
        if name is None:
            return
        self._run_catalog_action(
            lambda: self.catalog_service.save_payment_method(name, payment_method.id),
            payment_method_id=payment_method.id,
        )

    def _toggle_payment_method_archive(self) -> None:
        payment_method = self._selected_entity(self.payment_method_list)
        if payment_method is None:
            return
        self._confirm_and_run(
            title=(
                "Archive Payment Method"
                if not payment_method.is_archived
                else "Restore Payment Method"
            ),
            message="Archived payment methods remain valid on older transactions.",
            action=lambda: self.catalog_service.archive_payment_method(
                payment_method.id,
                archived=not payment_method.is_archived,
            ),
            payment_method_id=payment_method.id,
        )

    def _run_catalog_action(
        self,
        action,
        *,
        category_id: int | None = None,
        subcategory_id: int | None = None,
        payment_method_id: int | None = None,
    ) -> None:
        try:
            action()
        except ValueError as exc:
            QMessageBox.warning(self, "Could Not Save", str(exc))
            return
        self.refresh(
            category_id=category_id,
            subcategory_id=subcategory_id,
            payment_method_id=payment_method_id,
        )

    def _confirm_and_run(
        self,
        *,
        title: str,
        message: str,
        action,
        category_id: int | None = None,
        subcategory_id: int | None = None,
        payment_method_id: int | None = None,
    ) -> None:
        answer = QMessageBox.question(
            self,
            title,
            message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._run_catalog_action(
            action,
            category_id=category_id,
            subcategory_id=subcategory_id,
            payment_method_id=payment_method_id,
        )

    def _update_category_buttons(self) -> None:
        category = self._selected_entity(self.category_list)
        has_selection = category is not None
        self.category_rename_button.setEnabled(has_selection)
        self.category_archive_button.setEnabled(has_selection)
        self.category_archive_button.setText(
            "Restore" if has_selection and category.is_archived else "Archive"
        )

    def _update_subcategory_buttons(self) -> None:
        subcategory = self._selected_entity(self.subcategory_list)
        has_selection = subcategory is not None
        self.subcategory_rename_button.setEnabled(has_selection)
        self.subcategory_archive_button.setEnabled(has_selection)
        self.subcategory_archive_button.setText(
            "Restore" if has_selection and subcategory.is_archived else "Archive"
        )

    def _update_payment_method_buttons(self) -> None:
        payment_method = self._selected_entity(self.payment_method_list)
        has_selection = payment_method is not None
        self.payment_rename_button.setEnabled(has_selection)
        self.payment_archive_button.setEnabled(has_selection)
        self.payment_archive_button.setText(
            "Restore" if has_selection and payment_method.is_archived else "Archive"
        )

    @staticmethod
    def _display_name(name: str, is_archived: bool) -> str:
        return f"{name} (Archived)" if is_archived else name

    def _prompt_name(self, title: str, label: str, initial: str = "") -> str | None:
        value, accepted = QInputDialog.getText(self, title, label, text=initial)
        if not accepted:
            return None
        cleaned = value.strip()
        return cleaned or None

    @staticmethod
    def _selected_entity(list_widget: QListWidget):
        item = list_widget.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    @staticmethod
    def _selected_id(list_widget: QListWidget) -> int | None:
        entity = CatalogDialog._selected_entity(list_widget)
        return getattr(entity, "id", None) if entity else None

    @staticmethod
    def _restore_list_selection(list_widget: QListWidget, entity_id: int | None) -> None:
        if entity_id is None:
            if list_widget.count():
                list_widget.setCurrentRow(0)
            return
        for index in range(list_widget.count()):
            item = list_widget.item(index)
            entity = item.data(Qt.ItemDataRole.UserRole)
            if entity and getattr(entity, "id", None) == entity_id:
                list_widget.setCurrentRow(index)
                return
        if list_widget.count():
            list_widget.setCurrentRow(0)

    @staticmethod
    def _find_combo_index(combo: QComboBox, value: object) -> int:
        for index in range(combo.count()):
            if combo.itemData(index) == value:
                return index
        return -1
