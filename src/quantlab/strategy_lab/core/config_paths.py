"""
Configuration path resolution module.

This module provides utilities for resolving configuration file paths,
using the centralized `configs/` directory.

Public API:
- ConfigPathResolver: Class for resolving config paths
"""

from pathlib import Path

from quantlab.core.paths import PathManager


class ConfigPathResolver:
    """
    Configuration path resolver with migration support.
    
    约定：以 `configs/` 为唯一配置入口，不再支持旧路径兼容。
    
    Example:
        >>> resolver = ConfigPathResolver()
        >>> path = resolver.get_strategy_config_path("multi_index_timing.yaml")
        >>> path.exists()
        True
    """
    
    NEW_CONFIGS_BASE = PathManager.CONFIGS_DIR
    
    @classmethod
    def get_strategy_config_path(cls, config_name: str) -> Path:
        """
        Get strategy configuration file path.
        
        Args:
            config_name: Name of the config file (e.g., "multi_index_timing.yaml")
        
        Returns:
            Path: Resolved path to the configuration file
        
        Example:
            >>> path = ConfigPathResolver.get_strategy_config_path("my_config.yaml")
            >>> with open(path) as f:
            ...     config = yaml.safe_load(f)
        """
        return cls.NEW_CONFIGS_BASE / "strategy" / config_name
    
    @classmethod
    def get_data_schema_path(cls) -> Path:
        """
        Get data schema file path.
        
        Returns:
            Path: Resolved path to schema.yaml
        
        Example:
            >>> path = ConfigPathResolver.get_data_schema_path()
            >>> with open(path) as f:
            ...     schema = yaml.safe_load(f)
        """
        return cls.NEW_CONFIGS_BASE / "data" / "schema.yaml"
    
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
