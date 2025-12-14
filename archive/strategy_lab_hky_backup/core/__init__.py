"""
核心模块：配置管理、数据适配、指标注册、复合指标、策略工厂等

Public API:
- ConfigManager: 统一配置管理器
- ConfigError, ConfigNotFoundError, ConfigValidationError, ConfigParseError, ConfigMergeError: 配置异常
- get_logger, setup_logging: 日志工具
- ExperimentTracker, get_tracker: 实验追踪
- IndicatorRegistry: 指标注册
- CompositeIndicator: 复合指标
- StrategyFactory: 策略工厂
- get_project_root, PROJECT_ROOT: 项目根目录定位
- OutputType, OutputPathResolver, OutputPath: 输出路径管理
"""

# Project root detection
from .project_root import (
    get_project_root,
    PROJECT_ROOT,
)

# Output path management
from .output_paths import (
    OutputType,
    OutputPathResolver,
    OutputPath,
)

# Standardized path migration support
from .standardized_paths import (
    StandardizedPathResolver,
)

# Configuration path resolution
from .config_paths import (
    ConfigPathResolver,
)

# Configuration management (new unified interface)
from .config_manager import ConfigManager
from .exceptions import (
    StrategyLabError,
    ConfigError,
    ConfigNotFoundError,
    ConfigValidationError,
    ConfigParseError,
    ConfigMergeError,
)

# Logging utilities
from .logging import (
    get_logger,
    setup_logging,
    LogConfig,
    StructuredFormatter,
    get_logger_with_context,
    log_execution_time,
    log_function_call,
)

# Experiment tracking
from .experiment_tracker import (
    ExperimentRecord,
    ExperimentTracker,
    get_tracker,
)

# Legacy imports (for backward compatibility)
# Note: These use wildcard imports for compatibility, but new code should
# import directly from submodules
from .data_adapter import *
from .db_kdata_loader import *
from .indicator_registry import *
from .composite_indicator import CompositeIndicator, IndicatorComponent, create_market_temperature
from .strategy_factory import (
    StrategyConfig,
    StrategyFactory,
    create_factory_from_indicator,
    create_optimizer_factory,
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
