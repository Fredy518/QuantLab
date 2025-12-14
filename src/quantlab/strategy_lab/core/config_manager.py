# -*- coding: utf-8 -*-
"""
Unified configuration management for strategy_lab_hky.

This module provides a centralized ConfigManager class for loading, validating,
and merging configuration files. It supports both YAML and Python configuration
formats.

Example
-------
>>> from quantlab.strategy_lab.core.config_manager import ConfigManager
>>> config = ConfigManager.load_config("configs/global.yaml")
>>> validated = ConfigManager.validate_config(config, schema)
>>> merged = ConfigManager.merge_configs(base_config, override_config)
"""

from __future__ import annotations

import importlib.util
import logging
from copy import deepcopy
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union

from .exceptions import (
    ConfigNotFoundError,
    ConfigParseError,
    ConfigValidationError,
)
from .config_paths import ConfigPathResolver
from .project_root import PROJECT_ROOT

try:
    import yaml
except ImportError as exc:
    raise ImportError("PyYAML is required for configuration management") from exc


logger = logging.getLogger(__name__)


class ConfigManager:
    """Unified configuration manager for loading, validating, and merging configs.
    
    This class provides static methods for configuration management, ensuring
    consistent behavior across all modules in strategy_lab_hky.
    
    Methods
    -------
    load_config(config_path, config_type='auto')
        Load a configuration file (YAML or Python).
    validate_config(config, schema)
        Validate a configuration dictionary against a schema.
    merge_configs(base, override, deep=True)
        Merge two configuration dictionaries.
    """
    
    @staticmethod
    def load_config(
        config_path: Union[str, Path],
        config_type: str = "auto",
    ) -> Dict[str, Any]:
        """Load a configuration file.
        
        Parameters
        ----------
        config_path : Union[str, Path]
            Path to the configuration file. Can be:
            - Absolute path
            - Relative path from project root
            - Path starting with 'configs/' (will use ConfigPathResolver)
        config_type : str, optional
            Type of configuration file: 'yaml', 'python', or 'auto' (default).
            If 'auto', the type is inferred from the file extension.
        
        Returns
        -------
        Dict[str, Any]
            The loaded configuration dictionary.
        
        Raises
        ------
        ConfigNotFoundError
            If the configuration file does not exist.
        ConfigParseError
            If the configuration file cannot be parsed.
        ValueError
            If the config_type is not supported.
        """
        path = ConfigManager._resolve_config_path(config_path)
        
        if not path.exists():
            raise ConfigNotFoundError(str(config_path))
        
        # Determine config type
        if config_type == "auto":
            suffix = path.suffix.lower()
            if suffix in (".yaml", ".yml"):
                config_type = "yaml"
            elif suffix == ".py":
                config_type = "python"
            else:
                raise ValueError(
                    f"Cannot infer config type from extension '{suffix}'. "
                    "Supported extensions: .yaml, .yml, .py"
                )
        
        # Load based on type
        if config_type == "yaml":
            return ConfigManager._load_yaml(path)
        elif config_type == "python":
            return ConfigManager._load_python(path)
        else:
            raise ValueError(
                f"Unsupported config_type: '{config_type}'. "
                "Supported types: 'yaml', 'python', 'auto'"
            )
    
    @staticmethod
    def _resolve_config_path(config_path: Union[str, Path]) -> Path:
        """Resolve configuration file path with migration support.
        
        Parameters
        ----------
        config_path : Union[str, Path]
            Path to the configuration file.
        
        Returns
        -------
        Path
            Resolved absolute path to the configuration file.
        """
        path = Path(config_path)
        
        # If absolute path, use as-is
        if path.is_absolute():
            return path
        
        # If path starts with 'configs/strategy/', use ConfigPathResolver
        path_str = str(path).replace('\\', '/')
        if path_str.startswith('configs/strategy/'):
            # Extract the config name after 'configs/strategy/'
            config_name = path_str[len('configs/strategy/'):]
            return ConfigPathResolver.get_strategy_config_path(config_name)
        
        # If path starts with 'configs/data/', handle data configs
        if path_str.startswith('configs/data/schema.yaml'):
            return ConfigPathResolver.get_data_schema_path()
        
        # Otherwise, resolve relative to project root
        resolved = PROJECT_ROOT / path
        if resolved.exists():
            return resolved
        
        # Fallback: return original path (will fail later if doesn't exist)
        return path
    
    @staticmethod
    def _load_yaml(path: Path) -> Dict[str, Any]:
        """Load a YAML configuration file.
        
        Parameters
        ----------
        path : Path
            Path to the YAML file.
        
        Returns
        -------
        Dict[str, Any]
            The loaded configuration dictionary.
        
        Raises
        ------
        ConfigParseError
            If the YAML file cannot be parsed.
        """
        try:
            with path.open("r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ConfigParseError(str(path), parse_error=e)
        
        if data is None:
            return {}
        
        if not isinstance(data, dict):
            raise ConfigParseError(
                str(path),
                message=f"Configuration must be a mapping, got {type(data).__name__}",
            )
        
        logger.debug(f"Loaded YAML config from {path}")
        return data
    
    @staticmethod
    def _load_python(path: Path) -> Dict[str, Any]:
        """Load a Python configuration file.
        
        The Python file should define a `CONFIG` dictionary or a `get_config()`
        function that returns a dictionary.
        
        Parameters
        ----------
        path : Path
            Path to the Python file.
        
        Returns
        -------
        Dict[str, Any]
            The loaded configuration dictionary.
        
        Raises
        ------
        ConfigParseError
            If the Python file cannot be loaded or doesn't contain valid config.
        """
        try:
            spec = importlib.util.spec_from_file_location("config_module", path)
            if spec is None or spec.loader is None:
                raise ConfigParseError(
                    str(path),
                    message="Failed to create module spec",
                )
            
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except Exception as e:
            raise ConfigParseError(str(path), parse_error=e)
        
        # Try to get config from module
        if hasattr(module, "get_config") and callable(module.get_config):
            config = module.get_config()
        elif hasattr(module, "CONFIG"):
            config = module.CONFIG
        else:
            raise ConfigParseError(
                str(path),
                message="Python config must define 'CONFIG' dict or 'get_config()' function",
            )
        
        if not isinstance(config, dict):
            raise ConfigParseError(
                str(path),
                message=f"Configuration must be a mapping, got {type(config).__name__}",
            )
        
        logger.debug(f"Loaded Python config from {path}")
        return config

    
    @staticmethod
    def validate_config(
        config: Dict[str, Any],
        schema: Dict[str, Any],
        strict: bool = False,
    ) -> Dict[str, Any]:
        """Validate a configuration dictionary against a schema.
        
        The schema defines required fields, types, and optional validators.
        
        Parameters
        ----------
        config : Dict[str, Any]
            The configuration dictionary to validate.
        schema : Dict[str, Any]
            The schema to validate against. Schema format:
            {
                'field_name': {
                    'type': type or tuple of types,
                    'required': bool (default False),
                    'default': default value if not required,
                    'validator': callable(value) -> bool (optional),
                    'choices': list of valid values (optional),
                    'nested': nested schema dict (optional, for dict fields),
                }
            }
        strict : bool, optional
            If True, raise error for unknown fields not in schema.
            Default is False.
        
        Returns
        -------
        Dict[str, Any]
            The validated configuration with defaults applied.
        
        Raises
        ------
        ConfigValidationError
            If validation fails.
        """
        errors: List[str] = []
        validated = deepcopy(config)
        
        # Check required fields and apply defaults
        for field_name, field_schema in schema.items():
            required = field_schema.get("required", False)
            has_default = "default" in field_schema
            
            if field_name not in validated:
                if required:
                    errors.append(f"Missing required field: '{field_name}'")
                elif has_default:
                    validated[field_name] = deepcopy(field_schema["default"])
                continue
            
            value = validated[field_name]
            
            # Type check
            if "type" in field_schema:
                expected_type = field_schema["type"]
                if not isinstance(value, expected_type):
                    errors.append(
                        f"Field '{field_name}' has invalid type: "
                        f"expected {expected_type}, got {type(value).__name__}"
                    )
                    continue
            
            # Choices check
            if "choices" in field_schema:
                choices = field_schema["choices"]
                if value not in choices:
                    errors.append(
                        f"Field '{field_name}' has invalid value: "
                        f"'{value}' not in {choices}"
                    )
            
            # Custom validator
            if "validator" in field_schema:
                validator = field_schema["validator"]
                try:
                    if not validator(value):
                        errors.append(
                            f"Field '{field_name}' failed custom validation"
                        )
                except Exception as e:
                    errors.append(
                        f"Field '{field_name}' validator raised error: {e}"
                    )
            
            # Nested schema validation
            if "nested" in field_schema and isinstance(value, dict):
                try:
                    validated[field_name] = ConfigManager.validate_config(
                        value,
                        field_schema["nested"],
                        strict=strict,
                    )
                except ConfigValidationError as e:
                    for err in e.errors:
                        errors.append(f"{field_name}.{err}")
        
        # Check for unknown fields in strict mode
        if strict:
            unknown_fields = set(validated.keys()) - set(schema.keys())
            for field in unknown_fields:
                errors.append(f"Unknown field: '{field}'")
        
        if errors:
            raise ConfigValidationError(errors)
        
        return validated
    
    @staticmethod
    def merge_configs(
        base: Dict[str, Any],
        override: Dict[str, Any],
        deep: bool = True,
    ) -> Dict[str, Any]:
        """Merge two configuration dictionaries.
        
        The override dictionary takes precedence over the base dictionary.
        
        Parameters
        ----------
        base : Dict[str, Any]
            The base configuration dictionary.
        override : Dict[str, Any]
            The override configuration dictionary (higher priority).
        deep : bool, optional
            If True, perform deep merge for nested dictionaries.
            If False, override replaces entire nested dicts.
            Default is True.
        
        Returns
        -------
        Dict[str, Any]
            The merged configuration dictionary.
        
        Notes
        -----
        - Lists are replaced, not merged.
        - None values in override will replace base values.
        - The merge process is logged for debugging.
        """
        result = deepcopy(base)
        
        for key, override_value in override.items():
            if key not in result:
                # New key from override
                result[key] = deepcopy(override_value)
                logger.debug(f"Config merge: added new key '{key}'")
            elif deep and isinstance(result[key], dict) and isinstance(override_value, dict):
                # Deep merge nested dicts
                result[key] = ConfigManager.merge_configs(
                    result[key],
                    override_value,
                    deep=True,
                )
            else:
                # Override value
                old_value = result[key]
                result[key] = deepcopy(override_value)
                logger.debug(
                    f"Config merge: key '{key}' overridden "
                    f"({type(old_value).__name__} -> {type(override_value).__name__})"
                )
        
        return result
    
    @staticmethod
    def get_nested_value(
        config: Dict[str, Any],
        path: str,
        default: Optional[Any] = None,
    ) -> Any:
        """Get a nested value from a configuration dictionary using dot notation.
        
        Parameters
        ----------
        config : Dict[str, Any]
            The configuration dictionary.
        path : str
            Dot-separated path to the value (e.g., "model.hyperparams.learning_rate").
        default : Any, optional
            Value to return if the path doesn't exist.
        
        Returns
        -------
        Any
            The value at the specified path, or default if not found.
        """
        current = config
        for part in path.split("."):
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return default
        return current
    
    @staticmethod
    def set_nested_value(
        config: Dict[str, Any],
        path: str,
        value: Any,
    ) -> Dict[str, Any]:
        """Set a nested value in a configuration dictionary using dot notation.
        
        Parameters
        ----------
        config : Dict[str, Any]
            The configuration dictionary (will be modified in place).
        path : str
            Dot-separated path to the value (e.g., "model.hyperparams.learning_rate").
        value : Any
            The value to set.
        
        Returns
        -------
        Dict[str, Any]
            The modified configuration dictionary.
        """
        parts = path.split(".")
        current = config
        
        for part in parts[:-1]:
            if part not in current:
                current[part] = {}
            elif not isinstance(current[part], dict):
                current[part] = {}
            current = current[part]
        
        current[parts[-1]] = value
        return config


    @staticmethod
    def load_strategy_config(config_name: str) -> Dict[str, Any]:
        """Load a strategy configuration file from configs/strategy/.
        
        This is a convenience method that wraps load_config() with
        ConfigPathResolver for strategy configs.
        
        Parameters
        ----------
        config_name : str
            Name of the strategy config file (e.g., "multi_index_timing/config.yaml")
        
        Returns
        -------
        Dict[str, Any]
            The loaded configuration dictionary.
        
        Example
        -------
        >>> config = ConfigManager.load_strategy_config("multi_index_timing/config.yaml")
        """
        config_path = ConfigPathResolver.get_strategy_config_path(config_name)
        return ConfigManager.load_config(config_path)
    
    @staticmethod
    def load_data_schema() -> Dict[str, Any]:
        """Load the data schema configuration.
        
        This is a convenience method that wraps load_config() with
        ConfigPathResolver for the data schema.
        
        Returns
        -------
        Dict[str, Any]
            The loaded schema dictionary.
        
        Example
        -------
        >>> schema = ConfigManager.load_data_schema()
        """
        schema_path = ConfigPathResolver.get_data_schema_path()
        return ConfigManager.load_config(schema_path)


__all__ = ["ConfigManager"]
