"""Utility helpers for fully deterministic experiment setup."""

from __future__ import annotations

import os
import random
from typing import Any, Dict, Optional

import numpy as np


def _ensure_int(value: Any) -> Optional[int]:
    return value if isinstance(value, int) else None


def _set_torch_seed(seed: int) -> None:
    try:
        import torch  # type: ignore
    except Exception:
        return

    torch.manual_seed(seed)
    if torch.cuda.is_available():  # pragma: no cover - hardware dependent
        torch.cuda.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
    # Make CuDNN deterministic when possible
    if hasattr(torch.backends, "cudnn"):
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False


def set_global_seeds(seed_config: Optional[Any]) -> int:
    """Apply seeds for random, numpy and torch.

    Parameters
    ----------
    seed_config : Union[int, Dict[str, int], None]
        * int -> single value applied everywhere
        * dict -> per-module seeds (global/python/numpy/torch/random)

    Returns
    -------
    int
        The effective base seed applied (useful for logging)
    """

    if isinstance(seed_config, int):
        config: Dict[str, int] = {"global": seed_config}
    elif isinstance(seed_config, dict):
        config = seed_config
    else:
        config = {}

    base_seed = _ensure_int(config.get("global")) or 42

    python_seed = _ensure_int(config.get("python")) or _ensure_int(config.get("random")) or base_seed
    numpy_seed = _ensure_int(config.get("numpy")) or base_seed
    torch_seed = _ensure_int(config.get("torch")) or base_seed

    random.seed(python_seed)
    os.environ["PYTHONHASHSEED"] = str(python_seed)
    np.random.seed(numpy_seed)
    _set_torch_seed(torch_seed)

    return base_seed


__all__ = ["set_global_seeds"]
