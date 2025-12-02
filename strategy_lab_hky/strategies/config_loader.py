# -*- coding: utf-8 -*-
"""
策略配置加载器

从 YAML/JSON 配置文件构建策略，实现配置化的择时体系。

使用方式：
1. 编写 YAML 配置文件描述策略
2. 使用 load_strategy_from_config() 加载并构建策略
"""

import json
from pathlib import Path
from typing import Any, Dict, Optional, Union

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False

from .timing_strategy import TimingStrategy
from ..components.signals.sg_indicator import SG_Indicator
from ..components.signals.sg_composite import (
    SG_And, SG_Or, SG_Weighted, SG_Hierarchical, CompositeSignal
)
from ..components.money_managers.mm_position import (
    MM_Fixed, MM_Indicator, MM_MultiThreshold
)
from ..core.indicator_registry import get_default_registry


__all__ = [
    'load_strategy_from_config',
    'load_strategy_from_yaml',
    'load_strategy_from_dict',
    'StrategyConfigBuilder',
]


def load_strategy_from_yaml(yaml_path: str, data_dir: str = 'data') -> TimingStrategy:
    """从 YAML 文件加载策略
    
    Parameters
    ----------
    yaml_path : str
        YAML 配置文件路径
    data_dir : str
        数据目录
    
    Returns
    -------
    TimingStrategy
        构建的策略实例
    
    Example YAML:
    ```yaml
    name: "ERP+MA50 分层策略"
    description: "月度 ERP + 周度 MA50 分层择时"
    
    # 分层信号配置
    signal:
      type: hierarchical
      monthly:
        indicator: HS300_ERP
        buy_threshold: 0.5
        sell_threshold: -0.5
      weekly:
        indicator: MA50_Ratio
        buy_threshold: 0.3
        sell_threshold: 0.7
    
    # 仓位管理配置
    money_manager:
      type: multi_threshold
      indicator: HS300_ERP
      thresholds: [1.0, 0.0, -1.0]
      positions: [0.8, 0.6, 0.4, 0.2]
      signal_type: momentum
    
    # 回测配置
    backtest:
      rebalance_freq: weekly
      commission: 0.001
      initial_capital: 1000000
    ```
    """
    if not HAS_YAML:
        raise ImportError("PyYAML is required: pip install pyyaml")
    
    with open(yaml_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    return load_strategy_from_dict(config, data_dir)


def load_strategy_from_config(config_path: str, data_dir: str = 'data') -> TimingStrategy:
    """从配置文件加载策略（自动检测 YAML/JSON）
    
    Parameters
    ----------
    config_path : str
        配置文件路径（.yaml, .yml, .json）
    data_dir : str
        数据目录
    
    Returns
    -------
    TimingStrategy
        构建的策略实例
    """
    path = Path(config_path)
    
    if path.suffix in ['.yaml', '.yml']:
        return load_strategy_from_yaml(config_path, data_dir)
    elif path.suffix == '.json':
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        return load_strategy_from_dict(config, data_dir)
    else:
        raise ValueError(f"Unsupported config format: {path.suffix}")


def load_strategy_from_dict(config: Dict[str, Any], data_dir: str = 'data') -> TimingStrategy:
    """从字典配置构建策略
    
    Parameters
    ----------
    config : Dict
        策略配置字典
    data_dir : str
        数据目录
    
    Returns
    -------
    TimingStrategy
        构建的策略实例
    """
    builder = StrategyConfigBuilder(data_dir)
    return builder.build(config)


class StrategyConfigBuilder:
    """策略配置构建器
    
    从配置字典构建完整的策略实例。
    """
    
    def __init__(self, data_dir: str = 'data'):
        """
        Parameters
        ----------
        data_dir : str
            数据目录
        """
        self.data_dir = data_dir
        self.registry = get_default_registry()
    
    def build(self, config: Dict[str, Any]) -> TimingStrategy:
        """构建策略
        
        Parameters
        ----------
        config : Dict
            策略配置
        
        Returns
        -------
        TimingStrategy
            策略实例
        """
        name = config.get('name', 'ConfiguredStrategy')
        
        # 构建信号组件
        signal = self._build_signal(config.get('signal', {}))
        
        # 构建仓位管理器
        money_manager = self._build_money_manager(config.get('money_manager', {}))
        
        # 获取回测参数
        backtest_config = config.get('backtest', {})
        
        # 创建策略
        strategy = TimingStrategy(
            name=name,
            signal=signal,
            money_manager=money_manager,
        )
        
        # 附加回测配置作为属性
        strategy.default_rebalance_freq = backtest_config.get('rebalance_freq', 'daily')
        strategy.default_commission = backtest_config.get('commission', 0.001)
        strategy.default_initial_capital = backtest_config.get('initial_capital', 1000000)
        
        return strategy
    
    def _build_signal(self, signal_config: Dict[str, Any]):
        """构建信号组件"""
        signal_type = signal_config.get('type', 'single')
        
        if signal_type == 'single':
            return self._build_single_signal(signal_config)
        
        elif signal_type == 'hierarchical':
            return self._build_hierarchical_signal(signal_config)
        
        elif signal_type == 'and':
            signals = [self._build_single_signal(s) for s in signal_config.get('signals', [])]
            return SG_And(*signals)
        
        elif signal_type == 'or':
            signals = [self._build_single_signal(s) for s in signal_config.get('signals', [])]
            return SG_Or(*signals)
        
        elif signal_type == 'weighted':
            signals = [self._build_single_signal(s) for s in signal_config.get('signals', [])]
            weights = signal_config.get('weights', [1.0] * len(signals))
            return SG_Weighted(
                signals=signals,
                weights=weights,
                buy_threshold=signal_config.get('buy_threshold', 0.5),
                sell_threshold=signal_config.get('sell_threshold', -0.5),
            )
        
        else:
            raise ValueError(f"Unknown signal type: {signal_type}")
    
    def _build_single_signal(self, config: Dict[str, Any]):
        """构建单个信号"""
        indicator_name = config.get('indicator')
        
        # 尝试从注册表获取指标配置
        indicator_config = self.registry.get(indicator_name) if indicator_name else None
        
        if indicator_config:
            # 使用注册表配置
            file_path = str(Path(self.data_dir) / indicator_config.file_path)
            column = config.get('column', indicator_config.standardized_column or indicator_config.column)
            signal_type_val = config.get('signal_type', indicator_config.signal_type)
            buy_threshold = config.get('buy_threshold', indicator_config.buy_threshold or 0.0)
            sell_threshold = config.get('sell_threshold', indicator_config.sell_threshold or 0.0)
        else:
            # 使用配置文件中的参数
            file_path = config.get('file_path', '')
            if file_path and not Path(file_path).is_absolute():
                file_path = str(Path(self.data_dir) / file_path)
            column = config.get('column', '')
            signal_type_val = config.get('signal_type', 'momentum')
            buy_threshold = config.get('buy_threshold', 0.0)
            sell_threshold = config.get('sell_threshold', 0.0)
        
        return SG_Indicator(
            indicator_file=file_path,
            column=column,
            buy_threshold=buy_threshold,
            sell_threshold=sell_threshold,
            signal_type=signal_type_val,
            name=f"SG_{indicator_name or 'Custom'}",
        )
    
    def _build_hierarchical_signal(self, config: Dict[str, Any]):
        """构建分层信号"""
        monthly_config = config.get('monthly')
        weekly_config = config.get('weekly')
        daily_config = config.get('daily')
        
        monthly_signal = self._build_single_signal(monthly_config) if monthly_config else None
        weekly_signal = self._build_single_signal(weekly_config) if weekly_config else None
        daily_signal = self._build_single_signal(daily_config) if daily_config else None
        
        return SG_Hierarchical(
            monthly_signal=monthly_signal,
            weekly_signal=weekly_signal,
            daily_signal=daily_signal,
        )
    
    def _build_money_manager(self, mm_config: Dict[str, Any]):
        """构建仓位管理器"""
        mm_type = mm_config.get('type', 'fixed')
        
        if mm_type == 'fixed':
            return MM_Fixed(
                position_ratio=mm_config.get('position_ratio', 1.0)
            )
        
        elif mm_type == 'indicator':
            indicator_name = mm_config.get('indicator')
            indicator_config = self.registry.get(indicator_name) if indicator_name else None
            
            if indicator_config:
                file_path = str(Path(self.data_dir) / indicator_config.file_path)
                column = mm_config.get('column', indicator_config.standardized_column or indicator_config.column)
            else:
                file_path = mm_config.get('file_path', '')
                if file_path and not Path(file_path).is_absolute():
                    file_path = str(Path(self.data_dir) / file_path)
                column = mm_config.get('column', '')
            
            return MM_Indicator(
                indicator_file=file_path,
                column=column,
                max_position=mm_config.get('max_position', 1.0),
                min_position=mm_config.get('min_position', 0.0),
            )
        
        elif mm_type == 'multi_threshold':
            indicator_name = mm_config.get('indicator')
            indicator_config = self.registry.get(indicator_name) if indicator_name else None
            
            if indicator_config:
                file_path = str(Path(self.data_dir) / indicator_config.file_path)
                column = mm_config.get('column', indicator_config.standardized_column or indicator_config.column)
                thresholds = mm_config.get('thresholds', indicator_config.thresholds or [1.0, 0.0, -1.0])
                positions = mm_config.get('positions', indicator_config.positions or [0.8, 0.6, 0.4, 0.2])
                signal_type_val = mm_config.get('signal_type', indicator_config.signal_type)
            else:
                file_path = mm_config.get('file_path', '')
                if file_path and not Path(file_path).is_absolute():
                    file_path = str(Path(self.data_dir) / file_path)
                column = mm_config.get('column', '')
                thresholds = mm_config.get('thresholds', [1.0, 0.0, -1.0])
                positions = mm_config.get('positions', [0.8, 0.6, 0.4, 0.2])
                signal_type_val = mm_config.get('signal_type', 'momentum')
            
            return MM_MultiThreshold(
                indicator_file=file_path,
                column=column,
                thresholds=thresholds,
                positions=positions,
                signal_type=signal_type_val,
            )
        
        else:
            raise ValueError(f"Unknown money manager type: {mm_type}")


# ============ 示例配置模板 ============

EXAMPLE_CONFIG_SIMPLE = """
# 简单单指标策略配置
name: "ERP择时策略"
description: "基于股权风险溢价的简单择时"

signal:
  type: single
  indicator: HS300_ERP
  buy_threshold: 0.5
  sell_threshold: -0.5

money_manager:
  type: fixed
  position_ratio: 1.0

backtest:
  rebalance_freq: weekly
  commission: 0.001
  initial_capital: 1000000
"""

EXAMPLE_CONFIG_HIERARCHICAL = """
# 分层策略配置
name: "ERP+MA50分层策略"
description: "月度ERP判断环境 + 周度MA50判断时机"

signal:
  type: hierarchical
  monthly:
    indicator: HS300_ERP
    buy_threshold: 0.0
    sell_threshold: -0.5
  weekly:
    indicator: MA50_Ratio
    buy_threshold: 0.3
    sell_threshold: 0.7

money_manager:
  type: multi_threshold
  indicator: HS300_ERP
  thresholds: [1.0, 0.0, -1.0]
  positions: [0.8, 0.6, 0.4, 0.2]
  signal_type: momentum

backtest:
  rebalance_freq: weekly
  commission: 0.001
"""

EXAMPLE_CONFIG_MULTI_SIGNAL = """
# 多信号组合策略配置
name: "多因子择时策略"
description: "ERP + PCR + MA50 加权组合"

signal:
  type: weighted
  signals:
    - indicator: HS300_ERP
      buy_threshold: 0.0
      sell_threshold: 0.0
    - indicator: PCR_OI_Weekly
      buy_threshold: 0.0
      sell_threshold: 0.0
    - indicator: MA50_Ratio
      buy_threshold: 0.5
      sell_threshold: 0.5
  weights: [0.4, 0.3, 0.3]
  buy_threshold: 0.3
  sell_threshold: -0.3

money_manager:
  type: fixed
  position_ratio: 1.0

backtest:
  rebalance_freq: weekly
"""


def generate_example_configs(output_dir: str = 'configs'):
    """生成示例配置文件
    
    Parameters
    ----------
    output_dir : str
        输出目录
    """
    if not HAS_YAML:
        print("Warning: PyYAML not installed, using JSON format")
    
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    configs = {
        'simple_erp.yaml': EXAMPLE_CONFIG_SIMPLE,
        'hierarchical_erp_ma50.yaml': EXAMPLE_CONFIG_HIERARCHICAL,
        'multi_factor.yaml': EXAMPLE_CONFIG_MULTI_SIGNAL,
    }
    
    for filename, content in configs.items():
        filepath = output_path / filename
        filepath.write_text(content, encoding='utf-8')
        print(f"Generated: {filepath}")
    
    print(f"\nExample configs generated in {output_path}")

