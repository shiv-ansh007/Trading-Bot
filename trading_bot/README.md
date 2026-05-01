# Binance Futures Testnet CLI Trading Bot (USDT-M)

Production-quality Python CLI bot that places **MARKET**, **LIMIT** (and bonus **STOP_LIMIT**) orders on **Binance Futures Testnet (USDT-M)** using signed REST requests.

Base URL used: `https://testnet.binancefuture.com`

If you are using **Futures Demo** keys (demo mode), set the base URL to:

- `https://demo-fapi.binance.com`

## Features (Upgraded)

- Clean architecture with separation of concerns:
  - `client.py`: REST + signing + request/response logging
  - `orders.py`: business logic for placing orders
  - `validators.py`: input validation and normalization
  - `config.py`: loads `config.yaml` defaults
  - `logging_config.py`: logging setup to `logs/trading_bot.log`
- CLI with **Typer**
- **Dry run mode** (`--dry-run`) prints payload and returns a mock response
- **Pre-trade balance check** using `/fapi/v2/balance` (USDT available vs required notional)
- **Retries** on timeouts/connection errors (3 attempts, exponential backoff 1s/2s/4s)
- **JSON structured logs** (readable + machine-parseable)
- **Interactive mode** (`interactive`) using `questionary` prompts
- Validates:
  - side ∈ {BUY, SELL}
  - type ∈ {MARKET, LIMIT, STOP_LIMIT}
  - quantity > 0
  - price required for LIMIT and STOP_LIMIT
  - stop_price required for STOP_LIMIT
  - symbol uppercased
- Logs **all API requests and responses** (and errors) to file
- Handles:
  - invalid CLI input
  - missing required params
  - API errors (non-2xx responses)
  - network failures / timeouts

## Setup

### 1) Create a Binance Futures Testnet account

- Create a Binance account if you don't already have one.
- Enable Futures testnet and generate **API key** and **secret** for Futures Testnet.
  - You can find Binance Futures Testnet at: `https://testnet.binancefuture.com`

### 2) Create a virtual environment and install dependencies

From the folder that contains `trading_bot/`:

```bash
python -m venv .venv
```

Activate it:

```bash
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Install requirements:

```bash
pip install -r trading_bot/requirements.txt
```

### 3) Configure environment variables

Create a `.env` file next to `trading_bot/cli.py` (i.e. in `trading_bot/.env`):

```ini
BINANCE_API_KEY=your_testnet_key
BINANCE_API_SECRET=your_testnet_secret
BINANCE_FUTURES_BASE_URL=https://testnet.binancefuture.com
```

For **Futures Demo** mode:

```ini
BINANCE_FUTURES_BASE_URL=https://demo-fapi.binance.com
```

## How to run

You can run the CLI as a script:

```bash
python trading_bot/cli.py --symbol BTCUSDT --side BUY --type LIMIT --qty 0.01 --price 60000
```

Or as a module:

```bash
python -m trading_bot.cli --symbol BTCUSDT --side BUY --type MARKET --qty 0.01
```

### Examples

Subcommand style (recommended):

```bash
python trading_bot/cli.py place-order --symbol BTCUSDT --side BUY --type MARKET --qty 0.01
```

MARKET order:

```bash
python trading_bot/cli.py --symbol BTCUSDT --side BUY --type MARKET --qty 0.01
```

LIMIT order:

```bash
python trading_bot/cli.py --symbol BTCUSDT --side BUY --type LIMIT --qty 0.01 --price 60000
```

Bonus STOP_LIMIT order:

```bash
python trading_bot/cli.py --symbol BTCUSDT --side SELL --type STOP_LIMIT --qty 0.01 --price 59000 --stop-price 59500
```

Dry run:

```bash
python trading_bot/cli.py place-order --symbol BTCUSDT --side BUY --type LIMIT --qty 0.01 --price 60000 --dry-run
```

Interactive:

```bash
python trading_bot/cli.py interactive
```

You can also override the base URL per command:

```bash
python trading_bot/cli.py --base-url https://demo-fapi.binance.com --symbol BTCUSDT --side BUY --type MARKET --qty 0.01
```

## Output format

The CLI prints:

- Order request summary
- Response fields:
  - `orderId`
  - `status`
  - `executedQty`
  - `avgPrice` (if present; otherwise `0.0`)

Example:

```text
=== ORDER REQUEST ===
Symbol: BTCUSDT
Side: BUY
Type: LIMIT
Qty: 0.01
Price: 60000

=== RESPONSE ===
Order ID: 123456
Status: NEW
Executed Qty: 0.0
Avg Price: 0.0

Order placed successfully
```

## Logs

Logs are saved to:

- `logs/trading_bot.log`

Example log entries:

```text
{"timestamp":"2026-05-01T14:10:01","level":"INFO","module":"orders","message":"balance check","event":"BALANCE_CHECK","symbol":"BTCUSDT","available":25.0,"required":0.6}
{"timestamp":"2026-05-01T14:10:02","level":"INFO","module":"client","message":"api request","event":"API_REQUEST","method":"POST","url":"https://demo-fapi.binance.com/fapi/v1/order","path":"/fapi/v1/order","params":{"symbol":"BTCUSDT","side":"BUY","type":"LIMIT","quantity":"0.01","price":"60000","timeInForce":"GTC","timestamp":1714567210123,"signature":"***"}}
{"timestamp":"2026-05-01T14:10:02","level":"INFO","module":"client","message":"api response","event":"API_RESPONSE","method":"POST","url":"https://demo-fapi.binance.com/fapi/v1/order","path":"/fapi/v1/order","status_code":200,"body":{"orderId":123456,"status":"NEW","executedQty":"0.0","avgPrice":"0.0"}}
```

Balance validation failure example (CLI):

```text
Order failed.
Insufficient USDT balance. Available=1.0 Required=600.0
```

Dry run output example:

```text
=== RESPONSE ===
Order ID: 0
Status: DRY_RUN
Executed Qty: 0.0
Avg Price: 0.0

[DRY RUN] Order not executed
Payload: {'symbol': 'BTCUSDT', 'side': 'BUY', 'type': 'LIMIT', 'quantity': '0.01', 'price': '60000', 'timeInForce': 'GTC'}
```

## Assumptions

- This bot targets **USDT-M Futures Testnet** only.
- Your API key has permissions to trade on Futures Testnet.
- Quantity/price precision and `minQty`/`tickSize` constraints are enforced by Binance; this CLI validates only the generic rules requested.
- Default `timeInForce` for LIMIT/STOP_LIMIT is `GTC`.

