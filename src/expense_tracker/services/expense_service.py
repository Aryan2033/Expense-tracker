from __future__ import annotations

from expense_tracker.data import CatalogRepository, TransactionRepository
from expense_tracker.models import ExpenseInput, TransactionRecord


class ExpenseService:
    def __init__(
        self,
        transactions: TransactionRepository,
        catalog: CatalogRepository,
    ) -> None:
        self.transactions = transactions
        self.catalog = catalog

    def create(self, data: ExpenseInput) -> TransactionRecord:
        category_name, subcategory_name, payment_method_name = self._resolve_names(data)
        return self.transactions.create(
            expense=data,
            category_name=category_name,
            subcategory_name=subcategory_name,
            payment_method_name=payment_method_name,
        )

    def update(self, transaction_id: int, data: ExpenseInput) -> TransactionRecord:
        existing = self.transactions.get(transaction_id)
        if existing is None:
            raise ValueError("Expense could not be found.")

        category_name, subcategory_name, payment_method_name = self._resolve_names(
            data,
            existing_record=existing,
        )
        if data.category_id == existing.category_id:
            category_name = existing.category_name
        if data.payment_method_id == existing.payment_method_id:
            payment_method_name = existing.payment_method_name
        if data.subcategory_id == existing.subcategory_id:
            subcategory_name = existing.subcategory_name
        return self.transactions.update(
            transaction_id=transaction_id,
            expense=data,
            category_name=category_name,
            subcategory_name=subcategory_name,
            payment_method_name=payment_method_name,
        )

    def delete(self, transaction_id: int) -> None:
        self.transactions.delete(transaction_id)

    def get(self, transaction_id: int) -> TransactionRecord | None:
        return self.transactions.get(transaction_id)

    def list_recent(self, limit: int | None = 200) -> list[TransactionRecord]:
        return self.transactions.list_recent(limit=limit)

    def recent_vendors(
        self,
        *,
        category_id: int | None = None,
        limit: int = 8,
    ) -> list[str]:
        return self.transactions.recent_vendors(category_id=category_id, limit=limit)

    def last_details_for_vendor(
        self,
        *,
        vendor: str,
        category_id: int | None = None,
    ) -> TransactionRecord | None:
        return self.transactions.last_details_for_vendor(
            vendor=vendor,
            category_id=category_id,
        )

    def recreate(self, transaction: TransactionRecord) -> TransactionRecord:
        return self.create(
            ExpenseInput(
                expense_date=transaction.expense_date,
                amount_cents=transaction.amount_cents,
                category_id=transaction.category_id,
                subcategory_id=transaction.subcategory_id,
                payment_method_id=transaction.payment_method_id,
                vendor=transaction.vendor,
                notes=transaction.notes,
            )
        )

    def _resolve_names(
        self,
        data: ExpenseInput,
        *,
        existing_record: TransactionRecord | None = None,
    ) -> tuple[str, str | None, str]:
        if data.amount_cents <= 0:
            raise ValueError("Amount must be greater than zero.")

        category = self.catalog.get_category(data.category_id)
        if category is None:
            raise ValueError("Choose a valid category.")
        if category.is_archived and (
            existing_record is None or existing_record.category_id != category.id
        ):
            raise ValueError("Archived categories cannot be used for new expenses.")

        payment_method = self.catalog.get_payment_method(data.payment_method_id)
        if payment_method is None:
            raise ValueError("Choose a valid payment method.")
        if payment_method.is_archived and (
            existing_record is None
            or existing_record.payment_method_id != payment_method.id
        ):
            raise ValueError("Archived payment methods cannot be used for new expenses.")

        subcategory_name: str | None = None
        if data.subcategory_id is not None:
            subcategory = self.catalog.get_subcategory(data.subcategory_id)
            if subcategory is None or subcategory.category_id != data.category_id:
                raise ValueError("Choose a valid subcategory.")
            if subcategory.is_archived and (
                existing_record is None
                or existing_record.subcategory_id != subcategory.id
            ):
                raise ValueError("Archived subcategories cannot be used for new expenses.")
            subcategory_name = subcategory.name

        return category.name, subcategory_name, payment_method.name
