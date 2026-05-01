from __future__ import annotations

import hmac
import logging
import os
import time
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any, Dict, Mapping, Optional
from urllib.parse import urlencode

import httpx
from dotenv import load_dotenv


logger = logging.getLogger(__name__)


class BinanceAPIError(RuntimeError):
    def __init__(self, message: str, *, status_code: Optional[int] = None, payload: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload


@dataclass(frozen=True)
class BinanceCredentials:
    api_key: str
    api_secret: str


def _mask_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "***"
    return f"{key[:4]}***{key[-4:]}"


def _load_env_robust(dotenv_path: Path) -> None:
    """
    Load KEY=VALUE pairs from `.env`.

    Why: Windows Notepad sometimes saves `.env` as UTF-16; python-dotenv expects UTF-8
    in many setups and may silently fail. This loader handles common BOMs and sets
    os.environ without logging secrets.
    """
    if not dotenv_path.exists():
        return

    raw = dotenv_path.read_bytes()
    text: str

    # Common BOM handling
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        # UTF-16 (LE/BE) with BOM
        try:
            text = raw.decode("utf-16")
        except UnicodeDecodeError:
            return
    elif raw.startswith(b"\xef\xbb\xbf"):
        # UTF-8 with BOM
        text = raw.decode("utf-8-sig", errors="ignore")
    else:
        text = raw.decode("utf-8", errors="ignore")

    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        key = k.strip()
        val = v.strip().strip("'").strip('"')
        if not key:
            continue
        os.environ[key] = val


class BinanceFuturesClient:
    def __init__(
        self,
        *,
        base_url: Optional[str] = None,
        timeout_s: float = 10.0,
        credentials: Optional[BinanceCredentials] = None,
    ) -> None:
        # Always load `trading_bot/.env` regardless of working directory.
        dotenv_path = Path(__file__).resolve().parents[1] / ".env"
        # Use a robust loader first (handles UTF-16 `.env`), then python-dotenv.
        _load_env_robust(dotenv_path)
        # `override=True` so an empty/incorrect system env var won't block local `.env`.
        load_dotenv(dotenv_path=dotenv_path, override=True)

        effective_base_url = (base_url or os.getenv("BINANCE_FUTURES_BASE_URL", "")).strip() or "https://testnet.binancefuture.com"

        if credentials is None:
            api_key = os.getenv("BINANCE_API_KEY", "").strip()
            api_secret = os.getenv("BINANCE_API_SECRET", "").strip()
            credentials = BinanceCredentials(api_key=api_key, api_secret=api_secret)

        if not credentials.api_key or not credentials.api_secret:
            raise BinanceAPIError(
                "Missing BINANCE_API_KEY/BINANCE_API_SECRET. Create trading_bot/.env with those values."
            )

        self._base_url = effective_base_url.rstrip("/")
        self._creds = credentials
        self._http = httpx.Client(
            base_url=self._base_url,
            timeout=httpx.Timeout(timeout_s),
            headers={"X-MBX-APIKEY": self._creds.api_key},
        )

        logger.info(
            "client initialized base_url=%s api_key=%s",
            self._base_url,
            _mask_key(self._creds.api_key),
        )

    def close(self) -> None:
        self._http.close()

    def _sign(self, params: Mapping[str, Any]) -> str:
        query_string = urlencode([(k, str(v)) for k, v in params.items()])
        signature = hmac.new(self._creds.api_secret.encode("utf-8"), query_string.encode("utf-8"), sha256).hexdigest()
        return signature

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = False,
    ) -> Any:
        p: Dict[str, Any] = dict(params or {})

        if signed:
            p.setdefault("timestamp", int(time.time() * 1000))
            p.setdefault("recvWindow", 5000)
            p["signature"] = self._sign(p)

        to_log = dict(p)
        if "signature" in to_log:
            to_log["signature"] = "***"

        url = f"{self._base_url}{path}"
        logger.info(
            "api request",
            extra={"event": "API_REQUEST", "method": method.upper(), "url": url, "path": path, "params": to_log},
        )

        max_attempts = 3
        for attempt in range(1, max_attempts + 1):
            try:
                resp = self._http.request(method=method, url=path, params=p)
                break
            except (httpx.TimeoutException, httpx.RequestError) as e:
                if attempt >= max_attempts:
                    logger.exception(
                        "api request failed after retries",
                        extra={"event": "API_RETRY_EXHAUSTED", "url": url, "attempt": attempt, "max_attempts": max_attempts},
                    )
                    if isinstance(e, httpx.TimeoutException):
                        raise BinanceAPIError("Network timeout while calling Binance API") from e
                    raise BinanceAPIError("Network error while calling Binance API") from e

                backoff_s = 2 ** (attempt - 1)
                logger.warning(
                    "api request retrying",
                    extra={
                        "event": "API_RETRY",
                        "url": url,
                        "attempt": attempt,
                        "max_attempts": max_attempts,
                        "backoff_s": backoff_s,
                    },
                )
                time.sleep(backoff_s)

        content_type = resp.headers.get("content-type", "")
        body: Any
        if "application/json" in content_type:
            try:
                body = resp.json()
            except ValueError:
                body = resp.text
        else:
            body = resp.text

        logger.info(
            "api response",
            extra={
                "event": "API_RESPONSE",
                "method": method.upper(),
                "url": url,
                "path": path,
                "status_code": resp.status_code,
                "body": body,
            },
        )

        if resp.status_code < 200 or resp.status_code >= 300:
            msg = "Binance API error"
            if isinstance(body, dict):
                code = body.get("code")
                m = body.get("msg")
                if code is not None or m is not None:
                    msg = f"Binance API error code={code} msg={m}"
            raise BinanceAPIError(msg, status_code=resp.status_code, payload=body)

        # Binance endpoints may return dict or list (e.g. /fapi/v2/balance returns a list).
        if isinstance(body, (dict, list)):
            return body
        raise BinanceAPIError("Unexpected response from Binance API", status_code=resp.status_code, payload=body)

    def create_order(self, *, params: Mapping[str, Any]) -> Dict[str, Any]:
        data = self._request("POST", "/fapi/v1/order", params=dict(params), signed=True)
        if not isinstance(data, dict):
            raise BinanceAPIError("Unexpected response from Binance API", status_code=200, payload=data)
        return data

    def get_balances(self) -> Any:
        return self._request("GET", "/fapi/v2/balance", params={}, signed=True)

    def get_premium_index(self, *, symbol: str) -> Dict[str, Any]:
        # Public endpoint; no signature required.
        return self._request("GET", "/fapi/v1/premiumIndex", params={"symbol": symbol}, signed=False)

