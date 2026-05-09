from __future__ import annotations

from expense_tracker.data import CatalogRepository
from expense_tracker.models import Category, PaymentMethod, Subcategory


class CatalogService:
    def __init__(self, repository: CatalogRepository) -> None:
        self.repository = repository

    def list_categories(self, include_archived: bool = False) -> list[Category]:
        return self.repository.list_categories(include_archived=include_archived)

    def list_subcategories(
        self,
        category_id: int | None = None,
        include_archived: bool = False,
    ) -> list[Subcategory]:
        return self.repository.list_subcategories(
            category_id=category_id,
            include_archived=include_archived,
        )

    def list_payment_methods(
        self,
        include_archived: bool = False,
    ) -> list[PaymentMethod]:
        return self.repository.list_payment_methods(include_archived=include_archived)

    def save_category(self, name: str, category_id: int | None = None) -> Category:
        return self.repository.save_category(name=name, category_id=category_id)

    def archive_category(self, category_id: int, archived: bool = True) -> None:
        self.repository.archive_category(category_id, archived=archived)

    def save_subcategory(
        self,
        category_id: int,
        name: str,
        subcategory_id: int | None = None,
    ) -> Subcategory:
        return self.repository.save_subcategory(
            category_id=category_id,
            name=name,
            subcategory_id=subcategory_id,
        )

    def archive_subcategory(self, subcategory_id: int, archived: bool = True) -> None:
        self.repository.archive_subcategory(subcategory_id, archived=archived)

    def save_payment_method(
        self,
        name: str,
        payment_method_id: int | None = None,
    ) -> PaymentMethod:
        return self.repository.save_payment_method(
            name=name,
            payment_method_id=payment_method_id,
        )

    def archive_payment_method(
        self,
        payment_method_id: int,
        archived: bool = True,
    ) -> None:
        self.repository.archive_payment_method(
            payment_method_id=payment_method_id,
            archived=archived,
        )
