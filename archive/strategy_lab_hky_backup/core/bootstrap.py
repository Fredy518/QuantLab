"""One-shot runtime bootstrap (config + randomness)."""

from __future__ import annotations

from typing import Dict, Any

from .global_config import load_global_config
from .randomness import set_global_seeds

_BOOTSTRAPPED = False
_CACHED_CONFIG: Dict[str, Any] | None = None


def bootstrap_runtime() -> Dict[str, Any]:
    """Load config once and apply global seeds."""
    global _BOOTSTRAPPED, _CACHED_CONFIG

    if _BOOTSTRAPPED and _CACHED_CONFIG is not None:
        return _CACHED_CONFIG

    config = load_global_config()
    set_global_seeds(config.get("random_seed"))

    _BOOTSTRAPPED = True
    _CACHED_CONFIG = config
    return config


__all__ = ["bootstrap_runtime"]
