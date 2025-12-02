"""
核心模块：数据适配、指标注册、复合指标、策略工厂等
"""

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
from .logging import (
    get_logger,
    setup_logging,
    LogConfig,
    StructuredFormatter,
    get_logger_with_context,
    log_execution_time,
    log_function_call,
)
from .experiment_tracker import (
    ExperimentRecord,
    ExperimentTracker,
    get_tracker,
)
