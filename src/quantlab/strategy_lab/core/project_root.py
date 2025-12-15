"""
Project root detection module.

This module provides utilities for locating the project root directory,
which is essential for resolving relative paths consistently across
different execution contexts.

Public API:
- get_project_root(): Function to detect project root
- PROJECT_ROOT: Cached constant for project root path
"""

from pathlib import Path
from functools import lru_cache


@lru_cache(maxsize=1)
def get_project_root() -> Path:
    """
    Get the project root directory.
    
    Detection strategy:
    1. Prefer markers: find pyproject.toml or .git by walking upward
    2. Fallback: assume src layout (src/quantlab/strategy_lab/core/ -> QuantLab/)
    
    The root is identified by the presence of pyproject.toml or .git directory.
    
    Returns:
        Path: The absolute path to the project root directory.
    
    Example:
        >>> root = get_project_root()
        >>> (root / "data").exists()
        True
    """
    current = Path(__file__).resolve().parent
    
    # Search upward for project root markers
    for _ in range(10):  # Maximum 10 levels up
        if (current / "pyproject.toml").exists() or (current / ".git").exists():
            return current
        if current.parent == current:  # Reached filesystem root
            break
        current = current.parent
    
    # Fallback: assume src-layout (core -> strategy_lab -> quantlab -> src -> repo root)
    return Path(__file__).resolve().parent.parent.parent.parent


# Export cached project root constant
PROJECT_ROOT = get_project_root()


__all__ = [
    "get_project_root",
    "PROJECT_ROOT",
]
