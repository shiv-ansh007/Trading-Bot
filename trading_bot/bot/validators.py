from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional


Side = Literal["BUY", "SELL"]
OrderType = Literal["MARKET", "LIMIT", "STOP_LIMIT"]


class ValidationError(ValueError):
    pass


@dataclass(frozen=True)
class OrderInput:
    symbol: str
    side: Side
    order_type: OrderType
    quantity: float
    price: Optional[float] = None
    stop_price: Optional[float] = None


def normalize_symbol(symbol: str) -> str:
    if not symbol or not symbol.strip():
        raise ValidationError("symbol is required")
    return symbol.strip().upper()


def validate_side(side: str) -> Side:
    if not side:
        raise ValidationError("side is required")
    s = side.strip().upper()
    if s not in ("BUY", "SELL"):
        raise ValidationError("side must be BUY or SELL")
    return s  # type: ignore[return-value]


def validate_order_type(order_type: str) -> OrderType:
    if not order_type:
        raise ValidationError("type is required")
    t = order_type.strip().upper()
    if t not in ("MARKET", "LIMIT", "STOP_LIMIT"):
        raise ValidationError("type must be MARKET or LIMIT (or STOP_LIMIT)")
    return t  # type: ignore[return-value]


def validate_quantity(quantity: float) -> float:
    try:
        q = float(quantity)
    except (TypeError, ValueError) as e:
        raise ValidationError("quantity must be a number") from e
    if q <= 0:
        raise ValidationError("quantity must be > 0")
    return q


def validate_price(price: Optional[float], *, required: bool) -> Optional[float]:
    if price is None:
        if required:
            raise ValidationError("price is required for this order type")
        return None
    try:
        p = float(price)
    except (TypeError, ValueError) as e:
        raise ValidationError("price must be a number") from e
    if p <= 0:
        raise ValidationError("price must be > 0")
    return p


def validate_stop_price(stop_price: Optional[float], *, required: bool) -> Optional[float]:
    if stop_price is None:
        if required:
            raise ValidationError("stop_price is required for STOP_LIMIT")
        return None
    try:
        sp = float(stop_price)
    except (TypeError, ValueError) as e:
        raise ValidationError("stop_price must be a number") from e
    if sp <= 0:
        raise ValidationError("stop_price must be > 0")
    return sp


def validate_order_input(
    *,
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float] = None,
    stop_price: Optional[float] = None,
) -> OrderInput:
    sym = normalize_symbol(symbol)
    s = validate_side(side)
    t = validate_order_type(order_type)
    q = validate_quantity(quantity)

    price_required = t in ("LIMIT", "STOP_LIMIT")
    stop_required = t == "STOP_LIMIT"

    p = validate_price(price, required=price_required)
    sp = validate_stop_price(stop_price, required=stop_required)

    return OrderInput(
        symbol=sym,
        side=s,
        order_type=t,
        quantity=q,
        price=p,
        stop_price=sp,
    )

