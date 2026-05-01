from __future__ import annotations

import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Dict


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "timestamp": self.formatTime(record, datefmt="%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "module": record.module,
            "message": record.getMessage(),
        }

        # Standardize optional structured fields via `extra={...}`
        for key in (
            "event",
            "symbol",
            "side",
            "order_type",
            "status",
            "order_id",
            "url",
            "method",
            "path",
            "params",
            "body",
            "status_code",
            "attempt",
            "max_attempts",
            "backoff_s",
            "available",
            "required",
            "dry_run",
        ):
            if hasattr(record, key):
                payload[key] = getattr(record, key)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False)


def setup_logging(log_file: str = "logs/trading_bot.log") -> None:
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    formatter = JsonFormatter()

    root = logging.getLogger()
    root.setLevel(logging.INFO)

    if any(isinstance(h, RotatingFileHandler) for h in root.handlers):
        return

    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.INFO)
    # If an old plain-text log exists, roll over so the active file is JSON-only.
    try:
        if log_path.exists():
            first = log_path.read_text(encoding="utf-8", errors="ignore")[:1]
            if first and first != "{":
                file_handler.doRollover()
    except Exception:
        pass

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    stream_handler.setLevel(logging.WARNING)

    root.addHandler(file_handler)
    root.addHandler(stream_handler)

    # Reduce noise from httpx/httpcore internal logging.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

