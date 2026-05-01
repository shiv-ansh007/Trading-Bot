from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

import yaml


@dataclass(frozen=True)
class BotConfig:
    default_symbol: str = "BTCUSDT"
    default_quantity: float = 0.001


def load_config(config_path: Optional[Path] = None) -> BotConfig:
    """
    Load config from `trading_bot/config.yaml`.
    CLI flags should override this config in `cli.py`.
    """
    if config_path is None:
        # trading_bot/bot/config.py -> parents[1] == trading_bot/
        config_path = Path(__file__).resolve().parents[1] / "config.yaml"

    if not config_path.exists():
        return BotConfig()

    raw = config_path.read_text(encoding="utf-8", errors="ignore")
    data = yaml.safe_load(raw) or {}
    if not isinstance(data, dict):
        return BotConfig()

    d: Dict[str, Any] = data
    symbol = str(d.get("default_symbol", BotConfig.default_symbol)).strip() or BotConfig.default_symbol
    try:
        qty = float(d.get("default_quantity", BotConfig.default_quantity))
    except (TypeError, ValueError):
        qty = BotConfig.default_quantity

    return BotConfig(default_symbol=symbol, default_quantity=qty)

