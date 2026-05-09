from __future__ import annotations

from decimal import Decimal, InvalidOperation


_ONE_CENT = Decimal("0.01")


def parse_amount_to_cents(raw_value: str) -> int:
    normalized = raw_value.strip().replace(",", ".")
    if not normalized:
        raise ValueError("Amount is required.")

    try:
        decimal_value = Decimal(normalized)
    except InvalidOperation as exc:
        raise ValueError("Enter a valid amount.") from exc

    if decimal_value <= 0:
        raise ValueError("Amount must be greater than zero.")

    if abs(decimal_value.as_tuple().exponent) > 2:
        raise ValueError("Use at most 2 decimal places.")

    return int((decimal_value.quantize(_ONE_CENT)) * 100)


def format_cents(amount_cents: int) -> str:
    absolute = abs(amount_cents)
    value = Decimal(absolute) / Decimal(100)
    rendered = f"{value:,.2f}"
    return f"-{rendered}" if amount_cents < 0 else rendered


def cents_to_decimal(amount_cents: int) -> float:
    return float(Decimal(amount_cents) / Decimal(100))
