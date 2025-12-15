"""
策略模块

包含：
- TimingStrategy: 择时策略基类
- 配置加载器: 从 YAML/JSON 构建策略
"""

from .timing_strategy import (
    TimingStrategy,
    StrategyConfig,
    TradeRecord,
    BacktestResult,
)
from .config_loader import (
    load_strategy_from_config,
    load_strategy_from_yaml,
    load_strategy_from_dict,
    StrategyConfigBuilder,
    generate_example_configs,
)

__all__ = [
    'TimingStrategy',
    'StrategyConfig',
    'TradeRecord',
    'BacktestResult',
    'load_strategy_from_config',
    'load_strategy_from_yaml',
    'load_strategy_from_dict',
    'StrategyConfigBuilder',
    'generate_example_configs',
]
