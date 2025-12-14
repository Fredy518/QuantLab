# -*- coding: utf-8 -*-
"""
Core exceptions for strategy_lab_hky.

This module defines custom exception classes for configuration management
and other core functionality.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional


class StrategyLabError(Exception):
    """Base exception for all strategy_lab_hky errors."""
    pass


class ConfigError(StrategyLabError):
    """Base exception for configuration-related errors."""
    pass


class ConfigNotFoundError(ConfigError):
    """Raised when a configuration file cannot be found.
    
    Attributes
    ----------
    config_path : str
        The path to the configuration file that was not found.
    """
    
    def __init__(self, config_path: str, message: Optional[str] = None):
        self.config_path = config_path
        if message is None:
            message = f"Configuration file not found: {config_path}"
        super().__init__(message)


class ConfigValidationError(ConfigError):
    """Raised when configuration validation fails.
    
    Attributes
    ----------
    errors : List[str]
        List of validation error messages.
    config_path : Optional[str]
        The path to the configuration file that failed validation.
    """
    
    def __init__(
        self,
        errors: List[str],
        config_path: Optional[str] = None,
        message: Optional[str] = None,
    ):
        self.errors = errors
        self.config_path = config_path
        if message is None:
            error_details = "; ".join(errors)
            if config_path:
                message = f"Configuration validation failed for '{config_path}': {error_details}"
            else:
                message = f"Configuration validation failed: {error_details}"
        super().__init__(message)


class ConfigParseError(ConfigError):
    """Raised when a configuration file cannot be parsed.
    
    Attributes
    ----------
    config_path : str
        The path to the configuration file that failed to parse.
    parse_error : Optional[Exception]
        The underlying parse error, if available.
    """
    
    def __init__(
        self,
        config_path: str,
        parse_error: Optional[Exception] = None,
        message: Optional[str] = None,
    ):
        self.config_path = config_path
        self.parse_error = parse_error
        if message is None:
            if parse_error:
                message = f"Failed to parse configuration file '{config_path}': {parse_error}"
            else:
                message = f"Failed to parse configuration file '{config_path}'"
        super().__init__(message)


class ConfigMergeError(ConfigError):
    """Raised when configuration merge fails.
    
    Attributes
    ----------
    conflict_keys : List[str]
        List of keys that caused merge conflicts.
    """
    
    def __init__(
        self,
        conflict_keys: List[str],
        message: Optional[str] = None,
    ):
        self.conflict_keys = conflict_keys
        if message is None:
            message = f"Configuration merge failed due to conflicts in keys: {conflict_keys}"
        super().__init__(message)


__all__ = [
    "StrategyLabError",
    "ConfigError",
    "ConfigNotFoundError",
    "ConfigValidationError",
    "ConfigParseError",
    "ConfigMergeError",
]
