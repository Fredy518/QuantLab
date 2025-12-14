"""
Configuration path resolution module.

This module provides utilities for resolving configuration file paths,
supporting migration from legacy paths to the new centralized configs/ directory.

Public API:
- ConfigPathResolver: Class for resolving config paths with deprecation support
"""

from pathlib import Path
import warnings
from typing import Optional

from .project_root import PROJECT_ROOT


class ConfigPathResolver:
    """
    Configuration path resolver with migration support.
    
    Supports transition from legacy config locations to centralized configs/ directory.
    Emits deprecation warnings when legacy paths are accessed.
    
    Legacy paths:
    - strategy_lab_hky/configs/ -> configs/strategy/
    - data/schema.yaml -> configs/data/schema.yaml
    
    Example:
        >>> resolver = ConfigPathResolver()
        >>> path = resolver.get_strategy_config_path("multi_index_timing.yaml")
        >>> path.exists()
        True
    """
    
    NEW_CONFIGS_BASE = PROJECT_ROOT / "configs"
    OLD_CONFIGS_BASE = PROJECT_ROOT / "strategy_lab_hky" / "configs"
    
    @classmethod
    def get_strategy_config_path(cls, config_name: str) -> Path:
        """
        Get strategy configuration file path.
        
        Searches for config in new location first, falls back to legacy location
        with deprecation warning.
        
        Args:
            config_name: Name of the config file (e.g., "multi_index_timing.yaml")
        
        Returns:
            Path: Resolved path to the configuration file
        
        Example:
            >>> path = ConfigPathResolver.get_strategy_config_path("my_config.yaml")
            >>> with open(path) as f:
            ...     config = yaml.safe_load(f)
        """
        new_path = cls.NEW_CONFIGS_BASE / "strategy" / config_name
        old_path = cls.OLD_CONFIGS_BASE / config_name
        
        if new_path.exists():
            return new_path
        elif old_path.exists():
            warnings.warn(
                f"Using deprecated config path '{old_path}'. "
                f"Please migrate to '{new_path}'.",
                DeprecationWarning,
                stacklevel=2
            )
            return old_path
        else:
            # Default to new path (for creation)
            return new_path
    
    @classmethod
    def get_data_schema_path(cls) -> Path:
        """
        Get data schema file path.
        
        Searches for schema.yaml in new location first, falls back to legacy
        location with deprecation warning.
        
        Returns:
            Path: Resolved path to schema.yaml
        
        Example:
            >>> path = ConfigPathResolver.get_data_schema_path()
            >>> with open(path) as f:
            ...     schema = yaml.safe_load(f)
        """
        new_path = cls.NEW_CONFIGS_BASE / "data" / "schema.yaml"
        old_path = PROJECT_ROOT / "data" / "schema.yaml"
        
        if new_path.exists():
            return new_path
        elif old_path.exists():
            warnings.warn(
                f"Using legacy schema path '{old_path}'. "
                f"Please migrate to '{new_path}'.",
                DeprecationWarning,
                stacklevel=2
            )
            return old_path
        else:
            # Default to new path (for creation)
            return new_path
    
    @classmethod
    def get_configs_base_path(cls) -> Path:
        """
        Get the base configs directory path.
        
        Returns:
            Path: Path to configs/ directory
        """
        return cls.NEW_CONFIGS_BASE


__all__ = [
    "ConfigPathResolver",
]
