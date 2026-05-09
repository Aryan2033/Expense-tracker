from __future__ import annotations

from expense_tracker.data import SettingsRepository
from expense_tracker.models import AppDefaults


class SettingsService:
    DEFAULTS_KEY = "entry_defaults"
    WORKBOOK_SYNC_KEY = "workbook_sync"
    UI_STATE_KEY = "ui_state"

    def __init__(self, repository: SettingsRepository) -> None:
        self.repository = repository

    def get_entry_defaults(self) -> AppDefaults:
        raw_defaults = self.repository.get_json(self.DEFAULTS_KEY, default={}) or {}
        return AppDefaults(
            category_id=raw_defaults.get("category_id"),
            subcategory_id=raw_defaults.get("subcategory_id"),
            payment_method_id=raw_defaults.get("payment_method_id"),
        )

    def save_entry_defaults(
        self,
        category_id: int | None,
        subcategory_id: int | None,
        payment_method_id: int | None,
    ) -> None:
        self.repository.set_json(
            self.DEFAULTS_KEY,
            {
                "category_id": category_id,
                "subcategory_id": subcategory_id,
                "payment_method_id": payment_method_id,
            },
        )

    def get_workbook_sync_state(self) -> dict[str, object]:
        raw_state = self.repository.get_json(self.WORKBOOK_SYNC_KEY, default={}) or {}
        return {
            "path": raw_state.get("path"),
            "import_completed": bool(raw_state.get("import_completed", False)),
            "imported_rows": int(raw_state.get("imported_rows", 0) or 0),
            "last_sync_at": raw_state.get("last_sync_at"),
            "last_sync_status": raw_state.get("last_sync_status") or "idle",
            "last_error": raw_state.get("last_error") or "",
        }

    def get_live_workbook_path(self) -> str | None:
        path = self.get_workbook_sync_state().get("path")
        return str(path) if path else None

    def save_workbook_sync_state(
        self,
        *,
        path: str | None = None,
        import_completed: bool | None = None,
        imported_rows: int | None = None,
        last_sync_at: str | None = None,
        last_sync_status: str | None = None,
        last_error: str | None = None,
    ) -> None:
        state = self.get_workbook_sync_state()
        if path is not None:
            state["path"] = path
        if import_completed is not None:
            state["import_completed"] = import_completed
        if imported_rows is not None:
            state["imported_rows"] = imported_rows
        if last_sync_at is not None:
            state["last_sync_at"] = last_sync_at
        if last_sync_status is not None:
            state["last_sync_status"] = last_sync_status
        if last_error is not None:
            state["last_error"] = last_error
        self.repository.set_json(self.WORKBOOK_SYNC_KEY, state)

    def get_ui_state(self) -> dict[str, object]:
        raw_state = self.repository.get_json(self.UI_STATE_KEY, default={}) or {}
        return {
            "active_page": int(raw_state.get("active_page", 0) or 0),
            "history_filter": str(raw_state.get("history_filter", "") or ""),
            "history_scope": str(raw_state.get("history_scope", "all") or "all"),
            "history_category_id": raw_state.get("history_category_id"),
            "history_payment_method_id": raw_state.get("history_payment_method_id"),
            "history_has_notes": bool(raw_state.get("history_has_notes", False)),
            "summary_month_key": str(raw_state.get("summary_month_key", "") or ""),
            "window_width": int(raw_state.get("window_width", 1280) or 1280),
            "window_height": int(raw_state.get("window_height", 820) or 820),
            "window_maximized": bool(raw_state.get("window_maximized", False)),
            "sort_column": int(raw_state.get("sort_column", 0) or 0),
            "sort_order": str(raw_state.get("sort_order", "desc") or "desc"),
        }

    def save_ui_state(self, **state: object) -> None:
        current_state = self.get_ui_state()
        current_state.update(state)
        self.repository.set_json(self.UI_STATE_KEY, current_state)
