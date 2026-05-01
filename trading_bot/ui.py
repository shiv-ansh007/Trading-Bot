
from __future__ import annotations

from pathlib import Path
from typing import Optional

import streamlit as st

try:
    # Works when run with repo root on sys.path
    from trading_bot.bot.client import BinanceAPIError, BinanceFuturesClient
    from trading_bot.bot.logging_config import setup_logging
    from trading_bot.bot.orders import InsufficientBalanceError, OrderService
    from trading_bot.bot.validators import ValidationError, validate_order_input
except ModuleNotFoundError:
    # Works when Streamlit runs this as a script with `trading_bot/` as cwd
    from bot.client import BinanceAPIError, BinanceFuturesClient  # type: ignore[no-redef]
    from bot.logging_config import setup_logging  # type: ignore[no-redef]
    from bot.orders import InsufficientBalanceError, OrderService  # type: ignore[no-redef]
    from bot.validators import ValidationError, validate_order_input  # type: ignore[no-redef]


def _read_log_tail(log_path: Path, max_lines: int = 200) -> str:
    if not log_path.exists():
        return ""
    try:
        lines = log_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        return "\n".join(lines[-max_lines:])
    except Exception:
        return ""


def main() -> None:
    st.set_page_config(page_title="Binance Futures Testnet Trading Bot", layout="centered")
    setup_logging()

    st.title("Binance Futures Testnet Trading Bot")

    with st.sidebar:
        st.header("Order Inputs")
        symbol = st.text_input("Symbol", value="BTCUSDT")
        side = st.selectbox("Side", options=["BUY", "SELL"])
        order_type = st.selectbox("Order Type", options=["MARKET", "LIMIT"])
        qty = st.number_input("Quantity", min_value=0.0, value=0.001, step=0.001, format="%.6f")
        price: Optional[float] = None
        if order_type == "LIMIT":
            price = st.number_input("Price", min_value=0.0, value=60000.0, step=1.0, format="%.2f")
        dry_run = st.checkbox("Dry Run", value=False)

        submitted = st.button("Place Order", type="primary")

    if dry_run:
        st.info("[DRY RUN] Enabled")

    if not submitted:
        with st.expander("Logs (tail)"):
            st.code(_read_log_tail(Path("logs/trading_bot.log")), language="json")
        return

    # Validate inputs using existing validators (no duplicated business logic)
    try:
        order = validate_order_input(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=float(qty),
            price=price,
            stop_price=None,
        )
    except ValidationError as e:
        st.error(f"Validation error: {e}")
        return

    st.subheader("Order Summary")
    st.json(
        {
            "symbol": order.symbol,
            "side": order.side,
            "type": order.order_type,
            "quantity": order.quantity,
            "price": order.price,
            "dry_run": dry_run,
        }
    )

    client: Optional[BinanceFuturesClient] = None
    try:
        client = BinanceFuturesClient()
        service = OrderService(client)
        result = service.place_order(order, dry_run=dry_run, balance_check=not dry_run)
    except InsufficientBalanceError as e:
        st.error("Insufficient balance for this order.")
        st.json({"available": e.available, "required": e.required})
        return
    except BinanceAPIError as e:
        st.error("Order failed (API error).")
        st.json({"message": str(e), "status_code": getattr(e, "status_code", None), "payload": getattr(e, "payload", None)})
        return
    except Exception as e:
        st.error("Unexpected error placing order.")
        st.code(str(e))
        return
    finally:
        if client is not None:
            client.close()

    if dry_run:
        st.warning("[DRY RUN] Order not executed")
    else:
        st.success("Order placed successfully")

    st.subheader("Payload Sent")
    st.json(result.payload)

    st.subheader("Response")
    st.json(
        {
            "orderId": result.order_id,
            "status": result.status,
            "executedQty": result.executed_qty,
            "avgPrice": result.avg_price,
        }
    )

    with st.expander("Raw Response"):
        st.json(result.raw)

    with st.expander("Logs (tail)"):
        st.code(_read_log_tail(Path("logs/trading_bot.log")), language="json")


if __name__ == "__main__":
    main()

