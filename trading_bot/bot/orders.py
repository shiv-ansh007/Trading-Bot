from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

import logging

from .client import BinanceFuturesClient
from .validators import OrderInput


logger = logging.getLogger(__name__)


class InsufficientBalanceError(RuntimeError):
    def __init__(self, *, available: float, required: float):
        super().__init__(f"Insufficient USDT balance. Available={available} Required={required}")
        self.available = available
        self.required = required


@dataclass(frozen=True)
class OrderResult:
    order_id: Optional[int]
    status: Optional[str]
    executed_qty: float
    avg_price: float
    payload: Dict[str, Any]
    raw: Dict[str, Any]


class OrderService:
    def __init__(self, client: BinanceFuturesClient) -> None:
        self._client = client

    def place_order(self, order: OrderInput, *, dry_run: bool = False, balance_check: bool = True) -> OrderResult:
        params: Dict[str, Any] = {
            "symbol": order.symbol,
            "side": order.side,
            "type": "MARKET" if order.order_type == "MARKET" else ("LIMIT" if order.order_type == "LIMIT" else "STOP"),
            "quantity": self._fmt(order.quantity),
        }

        if order.order_type in ("LIMIT", "STOP_LIMIT"):
            params["price"] = self._fmt(order.price)
            params["timeInForce"] = "GTC"

        if order.order_type == "STOP_LIMIT":
            params["stopPrice"] = self._fmt(order.stop_price)

        if dry_run:
            return OrderResult(
                order_id=0,
                status="DRY_RUN",
                executed_qty=0.0,
                avg_price=0.0,
                payload=params,
                raw={"dryRun": True},
            )

        if balance_check:
            available, required = self._balance_check(order)
            if available < required:
                raise InsufficientBalanceError(available=available, required=required)

        raw = self._client.create_order(params=params)

        order_id = raw.get("orderId")
        status = raw.get("status")

        executed_qty_str = raw.get("executedQty") or "0"
        avg_price_str = raw.get("avgPrice") or raw.get("avgFillPrice") or "0"

        return OrderResult(
            order_id=int(order_id) if order_id is not None else None,
            status=str(status) if status is not None else None,
            executed_qty=float(executed_qty_str),
            avg_price=float(avg_price_str),
            payload=params,
            raw=raw,
        )

    def _balance_check(self, order: OrderInput) -> tuple[float, float]:
        balances = self._client.get_balances()
        available = 0.0
        if isinstance(balances, list):
            for row in balances:
                if not isinstance(row, dict):
                    continue
                if str(row.get("asset", "")).upper() == "USDT":
                    # Prefer availableBalance; fallback to balance
                    try:
                        available = float(row.get("availableBalance") or row.get("balance") or 0.0)
                    except (TypeError, ValueError):
                        available = 0.0
                    break

        price = order.price
        if price is None:
            # For MARKET orders, estimate from mark price.
            idx = self._client.get_premium_index(symbol=order.symbol)
            try:
                price = float(idx.get("markPrice") or 0.0)
            except (TypeError, ValueError):
                price = 0.0

        required = float(order.quantity) * float(price or 0.0)
        logger.info(
            "balance check",
            extra={"event": "BALANCE_CHECK", "symbol": order.symbol, "available": available, "required": required},
        )
        return available, required

    @staticmethod
    def _fmt(x: Optional[float]) -> str:
        if x is None:
            return ""
        return format(float(x), "f").rstrip("0").rstrip(".") if "." in format(float(x), "f") else str(x)

