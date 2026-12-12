import re
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def check_date(value, name):
    if value in (None, ""):
        return None
    if not _DATE.match(value):
        raise HTTPException(400, f"Fecha inválida en '{name}' (use AAAA-MM-DD)")
    return value


def to_dec(x):
    return Decimal(str(x if x is not None else 0))


def cents(x):
    return int((to_dec(x) * 100).to_integral_value(rounding=ROUND_HALF_UP))


def from_cents(c):
    return (Decimal(c) / Decimal(100)).quantize(Decimal("0.01"))
