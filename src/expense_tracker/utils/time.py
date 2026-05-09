from __future__ import annotations

from datetime import date, datetime


def utcnow_local() -> datetime:
    return datetime.now().astimezone().replace(microsecond=0)


def today_local() -> date:
    return utcnow_local().date()


def parse_date(raw_value: str) -> date:
    return date.fromisoformat(raw_value)


def parse_timestamp(raw_value: str) -> datetime:
    return datetime.fromisoformat(raw_value)
