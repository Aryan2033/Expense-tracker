from __future__ import annotations

from datetime import date

from expense_tracker.data import CatalogRepository, TemplateRepository
from expense_tracker.models import ExpenseInput, ExpenseTemplate


class TemplateService:
    def __init__(self, templates: TemplateRepository, catalog: CatalogRepository) -> None:
        self.templates = templates
        self.catalog = catalog

    def list_active(self) -> list[ExpenseTemplate]:
        return self.templates.list_active()

    def save_template(
        self,
        *,
        name: str,
        category_id: int,
        subcategory_id: int | None,
        payment_method_id: int,
        vendor: str,
        amount_cents: int,
        notes: str,
        template_id: int | None = None,
    ) -> ExpenseTemplate:
        if amount_cents <= 0:
            raise ValueError("Template amount must be greater than zero.")
        if self.catalog.get_category(category_id) is None:
            raise ValueError("Choose a valid category.")
        if self.catalog.get_payment_method(payment_method_id) is None:
            raise ValueError("Choose a valid payment method.")
        if subcategory_id is not None:
            subcategory = self.catalog.get_subcategory(subcategory_id)
            if subcategory is None or subcategory.category_id != category_id:
                raise ValueError("Choose a valid subcategory.")

        return self.templates.save(
            name=name,
            category_id=category_id,
            subcategory_id=subcategory_id,
            payment_method_id=payment_method_id,
            vendor=vendor,
            amount_cents=amount_cents,
            notes=notes,
            template_id=template_id,
        )

    def archive_template(self, template_id: int) -> None:
        self.templates.archive(template_id)

    def create_expense_input(self, template_id: int, expense_date: date) -> ExpenseInput:
        template = self.templates.get(template_id)
        if template is None or template.is_archived:
            raise ValueError("Template could not be found.")

        return ExpenseInput(
            expense_date=expense_date,
            amount_cents=template.amount_cents,
            category_id=template.category_id,
            subcategory_id=template.subcategory_id,
            payment_method_id=template.payment_method_id,
            vendor=template.vendor,
            notes=template.notes,
        )

