"""
核心模块：配置管理、数据适配、指标注册、复合指标、策略工厂等

说明
----
本包历史上在 `__init__.py` 中做了大量 eager 导入（包含 hikyuu 相关适配器），
这会导致仅仅 `import quantlab.strategy_lab.core` 就触发重依赖与副作用。

为保证上层（如 `quantlab.eval`）的轻量导入体验，本模块改为惰性导入：
- 显式 API（`__all__`）通过 `__getattr__` 延迟加载
- 兼容历史 wildcard 导出的少量模块（data_adapter/db_kdata_loader/indicator_registry）
  在访问其符号时再加载
"""

from __future__ import annotations

from typing import Any

import importlib


_EXPORTS: dict[str, tuple[str, str]] = {
    # Project root
    "get_project_root": ("quantlab.strategy_lab.core.project_root", "get_project_root"),
    "PROJECT_ROOT": ("quantlab.strategy_lab.core.project_root", "PROJECT_ROOT"),
    # Output paths
    "OutputType": ("quantlab.strategy_lab.core.output_paths", "OutputType"),
    "OutputPathResolver": ("quantlab.strategy_lab.core.output_paths", "OutputPathResolver"),
    "OutputPath": ("quantlab.strategy_lab.core.output_paths", "OutputPath"),
    # Standardized paths
    "StandardizedPathResolver": ("quantlab.strategy_lab.core.standardized_paths", "StandardizedPathResolver"),
    # Configuration paths
    "ConfigPathResolver": ("quantlab.strategy_lab.core.config_paths", "ConfigPathResolver"),
    # Configuration management
    "ConfigManager": ("quantlab.strategy_lab.core.config_manager", "ConfigManager"),
    "StrategyLabError": ("quantlab.strategy_lab.core.exceptions", "StrategyLabError"),
    "ConfigError": ("quantlab.strategy_lab.core.exceptions", "ConfigError"),
    "ConfigNotFoundError": ("quantlab.strategy_lab.core.exceptions", "ConfigNotFoundError"),
    "ConfigValidationError": ("quantlab.strategy_lab.core.exceptions", "ConfigValidationError"),
    "ConfigParseError": ("quantlab.strategy_lab.core.exceptions", "ConfigParseError"),
    "ConfigMergeError": ("quantlab.strategy_lab.core.exceptions", "ConfigMergeError"),
    # Logging
    "get_logger": ("quantlab.strategy_lab.core.logging", "get_logger"),
    "setup_logging": ("quantlab.strategy_lab.core.logging", "setup_logging"),
    "LogConfig": ("quantlab.strategy_lab.core.logging", "LogConfig"),
    "StructuredFormatter": ("quantlab.strategy_lab.core.logging", "StructuredFormatter"),
    "get_logger_with_context": ("quantlab.strategy_lab.core.logging", "get_logger_with_context"),
    "log_execution_time": ("quantlab.strategy_lab.core.logging", "log_execution_time"),
    "log_function_call": ("quantlab.strategy_lab.core.logging", "log_function_call"),
    # Experiment tracking
    "ExperimentRecord": ("quantlab.strategy_lab.core.experiment_tracker", "ExperimentRecord"),
    "ExperimentTracker": ("quantlab.strategy_lab.core.experiment_tracker", "ExperimentTracker"),
    "get_tracker": ("quantlab.strategy_lab.core.experiment_tracker", "get_tracker"),
    # Composite indicator
    "CompositeIndicator": ("quantlab.strategy_lab.core.composite_indicator", "CompositeIndicator"),
    "IndicatorComponent": ("quantlab.strategy_lab.core.composite_indicator", "IndicatorComponent"),
    "create_market_temperature": ("quantlab.strategy_lab.core.composite_indicator", "create_market_temperature"),
    # Strategy factory
    "StrategyConfig": ("quantlab.strategy_lab.core.strategy_factory", "StrategyConfig"),
    "StrategyFactory": ("quantlab.strategy_lab.core.strategy_factory", "StrategyFactory"),
    "create_factory_from_indicator": ("quantlab.strategy_lab.core.strategy_factory", "create_factory_from_indicator"),
    "create_optimizer_factory": ("quantlab.strategy_lab.core.strategy_factory", "create_optimizer_factory"),
}

_LEGACY_EXPORT_MODULES: tuple[str, ...] = (
    "quantlab.strategy_lab.core.data_adapter",
    "quantlab.strategy_lab.core.db_kdata_loader",
    "quantlab.strategy_lab.core.indicator_registry",
)

# Explicit public API
__all__ = [
    # Project root
    "get_project_root",
    "PROJECT_ROOT",
    # Output paths
    "OutputType",
    "OutputPathResolver",
    "OutputPath",
    # Standardized paths
    "StandardizedPathResolver",
    # Configuration paths
    "ConfigPathResolver",
    # Configuration management
    "ConfigManager",
    "StrategyLabError",
    "ConfigError",
    "ConfigNotFoundError",
    "ConfigValidationError",
    "ConfigParseError",
    "ConfigMergeError",
    # Logging
    "get_logger",
    "setup_logging",
    "LogConfig",
    "StructuredFormatter",
    "get_logger_with_context",
    "log_execution_time",
    "log_function_call",
    # Experiment tracking
    "ExperimentRecord",
    "ExperimentTracker",
    "get_tracker",
    # Composite indicator
    "CompositeIndicator",
    "IndicatorComponent",
    "create_market_temperature",
    # Strategy factory
    "StrategyConfig",
    "StrategyFactory",
    "create_factory_from_indicator",
    "create_optimizer_factory",
]


def __getattr__(name: str) -> Any:
    if name in _EXPORTS:
        module_name, attr_name = _EXPORTS[name]
        module = importlib.import_module(module_name)
        value = getattr(module, attr_name)
        globals()[name] = value
        return value

    # Backward compatibility: try legacy wildcard-exported modules on demand.
    for module_name in _LEGACY_EXPORT_MODULES:
        module = importlib.import_module(module_name)
        if hasattr(module, name):
            value = getattr(module, name)
            globals()[name] = value
            return value

    raise AttributeError(name)


def __dir__() -> list[str]:
    return sorted(set(globals().keys()) | set(__all__))
