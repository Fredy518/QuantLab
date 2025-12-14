"""
Standardized path resolution module.

This module provides utilities for managing the migration of standardized
feature data from the legacy `standardized/` directory to the new
`data/standardized/` location within the Feature Store.

Public API:
- StandardizedPathResolver: Class for resolving standardized data paths
  with migration compatibility support

Requirements: 2.1, 2.3, 2.4
"""

from pathlib import Path
import warnings
from typing import Optional

from .project_root import PROJECT_ROOT


class StandardizedPathResolver:
    """
    Standardized path migration compatibility layer.
    
    Provides methods to resolve standardized data paths, prioritizing
    the new location (`data/standardized/`) while maintaining backward
    compatibility with the legacy location (`standardized/`).
    
    When the legacy path is used, a DeprecationWarning is emitted to
    encourage migration to the new path.
    
    Example:
        >>> path = StandardizedPathResolver.get_path()
        >>> path.name
        'standardized'
        >>> path.parent.name  # After migration
        'data'
        
        >>> StandardizedPathResolver.is_migration_complete()
        True  # When new path exists and old path is removed
    """
    
    NEW_PATH: Path = PROJECT_ROOT / "data" / "standardized"
    OLD_PATH: Path = PROJECT_ROOT / "standardized"
    
    @classmethod
    def get_path(cls) -> Path:
        """
        Get the standardized data path, prioritizing the new location.
        
        Resolution order:
        1. If new path (`data/standardized/`) exists, return it
        2. If old path (`standardized/`) exists, emit DeprecationWarning and return it
        3. If neither exists, return new path (for creation)
        
        Returns:
            Path: The path to the standardized data directory.
        
        Warns:
            DeprecationWarning: When using the legacy path.
        
        Example:
            >>> path = StandardizedPathResolver.get_path()
            >>> # If using legacy path, warning is emitted:
            >>> # DeprecationWarning: Using legacy path '...standardized'. 
            >>> # Please migrate to '...data/standardized'.
        """
        if cls.NEW_PATH.exists():
            return cls.NEW_PATH
        elif cls.OLD_PATH.exists():
            warnings.warn(
                f"Using legacy path '{cls.OLD_PATH}'. "
                f"Please migrate to '{cls.NEW_PATH}'.",
                DeprecationWarning,
                stacklevel=2
            )
            return cls.OLD_PATH
        else:
            # Default to new path (for creation)
            return cls.NEW_PATH
    
    @classmethod
    def is_migration_complete(cls) -> bool:
        """
        Check if the migration is complete.
        
        Migration is considered complete when:
        - The new path (`data/standardized/`) exists, AND
        - The old path (`standardized/`) has been removed
        
        Returns:
            bool: True if migration is complete, False otherwise.
        
        Example:
            >>> StandardizedPathResolver.is_migration_complete()
            False  # During migration (both paths exist)
            >>> # After removing old path:
            >>> StandardizedPathResolver.is_migration_complete()
            True
        """
        return cls.NEW_PATH.exists() and not cls.OLD_PATH.exists()
    
    @classmethod
    def get_new_path(cls) -> Path:
        """
        Get the new standardized data path directly.
        
        This method always returns the new path without checking existence
        or emitting warnings. Useful for migration scripts.
        
        Returns:
            Path: The new standardized data path (`data/standardized/`).
        """
        return cls.NEW_PATH
    
    @classmethod
    def get_old_path(cls) -> Path:
        """
        Get the old standardized data path directly.
        
        This method always returns the old path without checking existence
        or emitting warnings. Useful for migration scripts.
        
        Returns:
            Path: The old standardized data path (`standardized/`).
        """
        return cls.OLD_PATH
    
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
