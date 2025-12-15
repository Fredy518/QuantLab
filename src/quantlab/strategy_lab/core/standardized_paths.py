"""
Standardized path resolution module.

This module provides utilities for standardized feature data paths.

Canonical location: `data/feature_store/standardized/`

Public API:
- StandardizedPathResolver: Class for resolving standardized data paths

Requirements: 2.1, 2.3, 2.4
"""

from pathlib import Path

from .project_root import PROJECT_ROOT


class StandardizedPathResolver:
    """
    Standardized data path resolver.

    QuantLab 以 `data/feature_store/` 为准，不再支持旧路径兼容。
    """
    
    NEW_PATH: Path = PROJECT_ROOT / "data" / "feature_store" / "standardized"
    
    @classmethod
    def get_path(cls) -> Path:
        """
        Get the standardized data directory path.

        Returns:
            Path: Canonical standardized data path (`data/feature_store/standardized/`).
        """
        return cls.NEW_PATH
    
    @classmethod
    def is_migration_complete(cls) -> bool:
        """
        Deprecated: kept for API stability.

        Returns:
            bool: True when canonical path exists.
        """
        return cls.NEW_PATH.exists()
    
    @classmethod
    def get_new_path(cls) -> Path:
        """
        Returns:
            Path: The standardized data path (`data/feature_store/standardized/`).
        """
        return cls.NEW_PATH
    
    @classmethod
    def get_subpath(cls, *parts: str) -> Path:
        """
        Get a subpath within the standardized data directory.
        
        Resolves the base path using `get_path()` and appends the
        specified path parts.
        
        Args:
            *parts: Path components to append to the base path.
        
        Returns:
            Path: The full path to the specified subdirectory or file.
        
        Example:
            >>> path = StandardizedPathResolver.get_subpath("monthly", "data.csv")
            >>> path.name
            'data.csv'
        """
        base = cls.get_path()
        return base.joinpath(*parts)


__all__ = [
    "StandardizedPathResolver",
]
