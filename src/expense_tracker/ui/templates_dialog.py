from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from expense_tracker.services import TemplateService


class TemplatesDialog(QDialog):
    templates_changed = pyqtSignal()

    def __init__(self, template_service: TemplateService, parent=None) -> None:
        super().__init__(parent)
        self.template_service = template_service
        self.setWindowTitle("Manage Templates")
        self.setMinimumSize(420, 360)
        self._build_ui()
        self._refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        title = QLabel("Expense Templates")
        title.setProperty("role", "section")
        root.addWidget(title)

        self.template_list = QListWidget()
        root.addWidget(self.template_list, 1)

        button_row = QHBoxLayout()
        self.archive_button = QPushButton("Archive Selected")
        self.close_button = QPushButton("Close")
        button_row.addWidget(self.archive_button)
        button_row.addStretch(1)
        button_row.addWidget(self.close_button)
        root.addLayout(button_row)

        self.archive_button.clicked.connect(self._archive_selected)
        self.close_button.clicked.connect(self.accept)

    def _refresh(self) -> None:
        self.template_list.clear()
        for template in self.template_service.list_active():
            item = QListWidgetItem(f"{template.name} - {template.amount_cents / 100:.2f}")
            item.setData(256, template.id)
            self.template_list.addItem(item)

    def _archive_selected(self) -> None:
        item = self.template_list.currentItem()
        if item is None:
            return
        self.template_service.archive_template(int(item.data(256)))
        self.templates_changed.emit()
        self._refresh()

