"""Global configuration loader.

Provides a single place to load project-level settings (data paths, seeds, etc.)
from ``configs/global.yaml``. The loader caches results to avoid repeated disk
access and keeps the dependency lightweight (PyYAML is already used elsewhere).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional

try:
    import yaml
except ImportError as exc:  # pragma: no cover
    raise ImportError("PyYAML is required to load global configuration") from exc


BASE_DIR = Path(__file__).resolve().parents[1]
GLOBAL_CONFIG_PATH = BASE_DIR / "configs" / "global.yaml"


def _read_yaml(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Global config must be a mapping, got {type(data)!r}")
    return data


@lru_cache(maxsize=1)
def load_global_config() -> Dict[str, Any]:
    """Load and cache the global configuration."""
    return _read_yaml(GLOBAL_CONFIG_PATH)


def get_config_value(path: str, default: Optional[Any] = None) -> Any:
    """Fetch a config value using dot-separated keys.

    Parameters
    ----------
    path : str
        Dot separated path, e.g. ``"random_seed.global"``
    default : Any, optional
        Value to return when the key is missing
    """

    current: Any = load_global_config()
    for part in path.split('.'):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return default
    return current


__all__ = ["load_global_config", "get_config_value", "GLOBAL_CONFIG_PATH"]
