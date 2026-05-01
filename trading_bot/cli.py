from __future__ import annotations

from typing import Optional

import typer

try:
    # Works when run as a module: `python -m trading_bot.cli ...`
    from trading_bot.bot.client import BinanceAPIError, BinanceFuturesClient
    from trading_bot.bot.config import load_config
    from trading_bot.bot.logging_config import setup_logging
    from trading_bot.bot.orders import OrderService
    from trading_bot.bot.validators import ValidationError, validate_order_input
except ModuleNotFoundError:
    # Works when run as a script: `python trading_bot/cli.py ...`
    from bot.client import BinanceAPIError, BinanceFuturesClient  # type: ignore[no-redef]
    from bot.config import load_config  # type: ignore[no-redef]
    from bot.logging_config import setup_logging  # type: ignore[no-redef]
    from bot.orders import OrderService  # type: ignore[no-redef]
    from bot.validators import ValidationError, validate_order_input  # type: ignore[no-redef]

app = typer.Typer(add_completion=False, help="Binance Futures trading bot (Testnet/Demo).")


def _print_request(
    *,
    symbol: str,
    side: str,
    order_type: str,
    qty: float,
    price: Optional[float],
    stop_price: Optional[float],
) -> None:
    typer.echo("=== ORDER REQUEST ===")
    typer.echo(f"Symbol: {symbol}")
    typer.echo(f"Side: {side}")
    typer.echo(f"Type: {order_type}")
    typer.echo(f"Qty: {qty}")
    if price is not None:
        typer.echo(f"Price: {price}")
    if stop_price is not None:
        typer.echo(f"Stop Price: {stop_price}")
    typer.echo("")


def _print_response(*, order_id: Optional[int], status: Optional[str], executed_qty: float, avg_price: float) -> None:
    typer.echo("=== RESPONSE ===")
    typer.echo(f"Order ID: {order_id if order_id is not None else ''}")
    typer.echo(f"Status: {status if status is not None else ''}")
    typer.echo(f"Executed Qty: {executed_qty}")
    typer.echo(f"Avg Price: {avg_price}")
    typer.echo("")

def _place_order_impl(
    *,
    symbol: str,
    side: str,
    order_type: str,
    qty: float,
    price: Optional[float],
    stop_price: Optional[float],
    base_url: Optional[str],
    dry_run: bool,
) -> None:
    setup_logging()

    try:
        order = validate_order_input(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=qty,
            price=price,
            stop_price=stop_price,
        )
    except ValidationError as e:
        typer.echo(f"Input error: {e}", err=True)
        raise typer.Exit(code=1)

    _print_request(
        symbol=order.symbol,
        side=order.side,
        order_type=order.order_type,
        qty=order.quantity,
        price=order.price,
        stop_price=order.stop_price,
    )

    client: Optional[BinanceFuturesClient] = None
    try:
        client = BinanceFuturesClient(base_url=base_url)
        service = OrderService(client)
        result = service.place_order(order, dry_run=dry_run, balance_check=not dry_run)
    except BinanceAPIError as e:
        typer.echo("Order failed.", err=True)
        if getattr(e, "status_code", None) is not None:
            typer.echo(f"HTTP Status: {e.status_code}", err=True)
        typer.echo(str(e), err=True)
        raise typer.Exit(code=1)
    except Exception as e:
        typer.echo("Unexpected error placing order.", err=True)
        typer.echo(str(e), err=True)
        raise typer.Exit(code=1)
    finally:
        if client is not None:
            client.close()

    _print_response(
        order_id=result.order_id,
        status=result.status,
        executed_qty=result.executed_qty,
        avg_price=result.avg_price,
    )

    if dry_run:
        typer.echo("[DRY RUN] Order not executed")
        typer.echo(f"Payload: {result.payload}")
        raise typer.Exit(code=0)

    typer.echo("Order placed successfully")
    raise typer.Exit(code=0)


@app.command("place-order")
def place_order(
    symbol: Optional[str] = typer.Option(None, "--symbol", help="Trading symbol, e.g. BTCUSDT"),
    side: str = typer.Option(..., "--side", help="BUY or SELL"),
    order_type: str = typer.Option(..., "--type", help="MARKET or LIMIT (bonus: STOP_LIMIT)"),
    qty: Optional[float] = typer.Option(None, "--qty", help="Order quantity (must be > 0)"),
    price: Optional[float] = typer.Option(None, "--price", help="Required for LIMIT/STOP_LIMIT"),
    stop_price: Optional[float] = typer.Option(None, "--stop-price", help="Required for STOP_LIMIT"),
    base_url: Optional[str] = typer.Option(None, "--base-url", help="Override base URL (e.g. https://demo-fapi.binance.com)"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Dry run: do not send API request, print payload and mock response."),
) -> None:
    """
    Place an order (CLI args override config.yaml defaults).
    """
    cfg = load_config()
    effective_symbol = symbol or cfg.default_symbol
    effective_qty = cfg.default_quantity if qty is None else qty
    _place_order_impl(
        symbol=effective_symbol,
        side=side,
        order_type=order_type,
        qty=effective_qty,
        price=price,
        stop_price=stop_price,
        base_url=base_url,
        dry_run=dry_run,
    )


@app.callback(invoke_without_command=True)
def _default(
    ctx: typer.Context,
    symbol: Optional[str] = typer.Option(None, "--symbol", help="Trading symbol, e.g. BTCUSDT"),
    side: Optional[str] = typer.Option(None, "--side", help="BUY or SELL"),
    order_type: Optional[str] = typer.Option(None, "--type", help="MARKET or LIMIT (bonus: STOP_LIMIT)"),
    qty: Optional[float] = typer.Option(None, "--qty", help="Order quantity (must be > 0)"),
    price: Optional[float] = typer.Option(None, "--price", help="Required for LIMIT/STOP_LIMIT"),
    stop_price: Optional[float] = typer.Option(None, "--stop-price", help="Required for STOP_LIMIT"),
    base_url: Optional[str] = typer.Option(None, "--base-url", help="Override base URL (e.g. https://demo-fapi.binance.com)"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Dry run: do not send API request, print payload and mock response."),
) -> None:
    """
    Backward compatibility:
    - `python trading_bot/cli.py --symbol ... --side ...` behaves like `place-order`
    """
    if ctx.invoked_subcommand is not None:
        return

    if side is None or order_type is None:
        typer.echo(ctx.get_help())
        raise typer.Exit(code=1)

    cfg = load_config()
    effective_symbol = symbol or cfg.default_symbol
    effective_qty = cfg.default_quantity if qty is None else qty

    _place_order_impl(
        symbol=effective_symbol,
        side=side,
        order_type=order_type,
        qty=effective_qty,
        price=price,
        stop_price=stop_price,
        base_url=base_url,
        dry_run=dry_run,
    )


@app.command("interactive")
def interactive(
    base_url: Optional[str] = typer.Option(None, "--base-url", help="Override base URL (e.g. https://demo-fapi.binance.com)"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Dry run: do not send API request, print payload and mock response."),
) -> None:
    """
    Interactive mode (prompts for symbol/side/type/qty/price).
    """
    try:
        import questionary
    except Exception:
        questionary = None  # type: ignore[assignment]

    cfg = load_config()

    if questionary is None:
        symbol = (input(f"Symbol [{cfg.default_symbol}]: ").strip() or cfg.default_symbol)
        side = input("Side (BUY/SELL): ").strip()
        order_type = input("Type (MARKET/LIMIT/STOP_LIMIT): ").strip()
        qty_raw = input(f"Quantity [{cfg.default_quantity}]: ").strip()
        qty = float(qty_raw) if qty_raw else cfg.default_quantity
        price = None
        stop_price = None
        if order_type.strip().upper() in ("LIMIT", "STOP_LIMIT"):
            price = float(input("Price: ").strip())
        if order_type.strip().upper() == "STOP_LIMIT":
            stop_price = float(input("Stop Price: ").strip())
    else:
        symbol = questionary.text("Symbol:", default=cfg.default_symbol).ask() or cfg.default_symbol
        side = questionary.select("Side:", choices=["BUY", "SELL"]).ask() or "BUY"
        order_type = questionary.select("Type:", choices=["MARKET", "LIMIT", "STOP_LIMIT"]).ask() or "MARKET"
        qty_str = questionary.text("Quantity:", default=str(cfg.default_quantity)).ask() or str(cfg.default_quantity)
        qty = float(qty_str)
        price = None
        stop_price = None
        if order_type in ("LIMIT", "STOP_LIMIT"):
            price = float(questionary.text("Price:", validate=lambda t: True if t and float(t) > 0 else "Enter price > 0").ask())  # type: ignore[arg-type]
        if order_type == "STOP_LIMIT":
            stop_price = float(questionary.text("Stop Price:", validate=lambda t: True if t and float(t) > 0 else "Enter stop price > 0").ask())  # type: ignore[arg-type]

    _place_order_impl(
        symbol=symbol,
        side=side,
        order_type=order_type,
        qty=qty,
        price=price,
        stop_price=stop_price,
        base_url=base_url,
        dry_run=dry_run,
    )


if __name__ == "__main__":
    app()

