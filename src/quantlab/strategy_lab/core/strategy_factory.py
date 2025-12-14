# -*- coding: utf-8 -*-
"""
策略工厂

统一策略构造方式，供 runner/optimizer 共同使用。

使用方式：
1. 从 IndicatorRegistry 获取指标配置
2. 使用 StrategyConfig 定义策略参数
3. 使用 StrategyFactory 构造策略实例
"""

from dataclasses import dataclass, field, asdict
from typing import Any, Callable, Dict, List, Optional, Union
from pathlib import Path
import copy

from .indicator_registry import IndicatorConfig, IndicatorRegistry, get_default_registry


@dataclass
class StrategyConfig:
    """策略配置
    
    标准化的策略参数定义，支持序列化/反序列化。
    """
    # 基本信息
    name: str
    description: str = ''
    
    # 信号配置
    signal_type: str = 'single'  # 'single', 'hierarchical', 'composite'
    signal_config: Dict[str, Any] = field(default_factory=dict)
    
    # 仓位管理配置
    mm_type: str = 'fixed'  # 'fixed', 'indicator', 'multi_threshold'
    mm_config: Dict[str, Any] = field(default_factory=dict)
    
    # 回测默认参数
    rebalance_freq: str = 'weekly'
    commission: float = 0.001
    initial_capital: float = 1000000.0
    
    # 数据目录
    data_dir: str = 'data'
    
    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> 'StrategyConfig':
        """从字典创建配置"""
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)
    
    def copy(self, **updates) -> 'StrategyConfig':
        """复制并更新部分参数"""
        d = self.to_dict()
        d.update(updates)
        return self.from_dict(d)
    
    @classmethod
    def from_indicator(
        cls,
        indicator_name: str,
        registry: IndicatorRegistry = None,
        mm_type: str = 'multi_threshold',
        **overrides
    ) -> 'StrategyConfig':
        """从指标注册表创建配置
        
        Parameters
        ----------
        indicator_name : str
            指标名称
        registry : IndicatorRegistry, optional
            指标注册表
        mm_type : str
            仓位管理类型
        **overrides
            覆盖默认参数
        
        Returns
        -------
        StrategyConfig
        """
        if registry is None:
            registry = get_default_registry()
        
        indicator = registry.get(indicator_name)
        if indicator is None:
            raise ValueError(f"Indicator '{indicator_name}' not found in registry")
        
        # 构建信号配置
        signal_config = {
            'indicator': indicator_name,
            'file_path': indicator.file_path,
            'column': indicator.standardized_column or indicator.column,
            'signal_type': indicator.signal_type,
            'buy_threshold': indicator.buy_threshold or 0.0,
            'sell_threshold': indicator.sell_threshold or 0.0,
        }
        
        # 构建仓位管理配置
        mm_config = {
            'position_ratio': 1.0,
        }
        
        if mm_type == 'multi_threshold' and indicator.thresholds:
            mm_config = {
                'indicator': indicator_name,
                'file_path': indicator.file_path,
                'column': indicator.standardized_column or indicator.column,
                'thresholds': indicator.thresholds,
                'positions': indicator.positions,
                'signal_type': indicator.signal_type,
            }
        
        config = cls(
            name=f"{indicator_name}_Strategy",
            description=indicator.description,
            signal_type='single',
            signal_config=signal_config,
            mm_type=mm_type,
            mm_config=mm_config,
            rebalance_freq='weekly' if indicator.frequency == 'weekly' else 'monthly',
        )
        
        # 应用覆盖
        for key, value in overrides.items():
            if hasattr(config, key):
                setattr(config, key, value)
            elif key in config.signal_config:
                config.signal_config[key] = value
            elif key in config.mm_config:
                config.mm_config[key] = value
        
        return config


class StrategyFactory:
    """策略工厂
    
    根据 StrategyConfig 构造策略实例。
    
    Examples
    --------
    >>> # 从指标创建
    >>> config = StrategyConfig.from_indicator('HS300_ERP')
    >>> factory = StrategyFactory(config)
    >>> strategy = factory.create()
    >>> 
    >>> # 带参数覆盖
    >>> strategy = factory.create(buy_threshold=0.8)
    >>> 
    >>> # 用于优化器
    >>> def strategy_factory_fn(params):
    ...     return factory.create(**params)
    >>> optimizer = GridSearchOptimizer(strategy_factory=strategy_factory_fn, ...)
    """
    
    def __init__(
        self,
        config: StrategyConfig,
        registry: IndicatorRegistry = None,
    ):
        """
        Parameters
        ----------
        config : StrategyConfig
            策略配置
        registry : IndicatorRegistry, optional
            指标注册表
        """
        self.config = config
        self.registry = registry or get_default_registry()
    
    def create(self, **param_overrides) -> 'TimingStrategy':
        """创建策略实例
        
        Parameters
        ----------
        **param_overrides
            参数覆盖，支持：
            - buy_threshold, sell_threshold: 信号阈值
            - thresholds, positions: 仓位管理阈值
            - position_ratio: 固定仓位比例
        
        Returns
        -------
        TimingStrategy
        """
        from ..strategies.timing_strategy import TimingStrategy
        from ..components.signals.sg_indicator import SG_Indicator
        from ..components.money_managers.mm_position import (
            MM_Fixed, MM_Indicator, MM_MultiThreshold
        )
        
        # 合并参数
        config = self.config
        signal_config = copy.deepcopy(config.signal_config)
        mm_config = copy.deepcopy(config.mm_config)
        
        # 应用参数覆盖
        for key, value in param_overrides.items():
            if key in ['buy_threshold', 'sell_threshold', 'signal_type']:
                signal_config[key] = value
            elif key in ['thresholds', 'positions', 'position_ratio']:
                mm_config[key] = value
        
        # 构建信号组件
        signal = self._build_signal(signal_config)
        
        # 构建仓位管理器
        money_manager = self._build_money_manager(mm_config)
        
        # 构建策略
        strategy = TimingStrategy(
            name=config.name,
            signal=signal,
            money_manager=money_manager,
        )
        
        # 附加默认回测参数
        strategy.default_rebalance_freq = config.rebalance_freq
        strategy.default_commission = config.commission
        strategy.default_initial_capital = config.initial_capital
        
        return strategy
    
    def _resolve_file_path(self, file_path: str) -> str:
        """解析文件路径"""
        if not file_path:
            return ''
        
        path = Path(file_path)
        if path.is_absolute():
            return str(path)
        
        # 尝试 standardized 目录
        standardized_path = Path(self.config.data_dir).parent / 'standardized' / file_path
        if standardized_path.exists():
            return str(standardized_path)
        
        # 回退到 data 目录
        data_path = Path(self.config.data_dir) / file_path
        return str(data_path)
    
    def _build_signal(self, signal_config: Dict[str, Any]):
        """构建信号组件"""
        from ..components.signals.sg_indicator import SG_Indicator
        
        file_path = self._resolve_file_path(signal_config.get('file_path', ''))
        
        return SG_Indicator(
            indicator_file=file_path,
            column=signal_config.get('column', ''),
            buy_threshold=signal_config.get('buy_threshold', 0.0),
            sell_threshold=signal_config.get('sell_threshold', 0.0),
            signal_type=signal_config.get('signal_type', 'momentum'),
            name=f"SG_{signal_config.get('indicator', 'Custom')}",
        )
    
    def _build_money_manager(self, mm_config: Dict[str, Any]):
        """构建仓位管理器"""
        from ..components.money_managers.mm_position import (
            MM_Fixed, MM_Indicator, MM_MultiThreshold
        )
        
        mm_type = self.config.mm_type
        
        if mm_type == 'fixed':
            return MM_Fixed(
                position_ratio=mm_config.get('position_ratio', 1.0)
            )
        
        elif mm_type == 'indicator':
            file_path = self._resolve_file_path(mm_config.get('file_path', ''))
            return MM_Indicator(
                indicator_file=file_path,
                column=mm_config.get('column', ''),
                max_position=mm_config.get('max_position', 1.0),
                min_position=mm_config.get('min_position', 0.0),
            )
        
        elif mm_type == 'multi_threshold':
            file_path = self._resolve_file_path(mm_config.get('file_path', ''))
            return MM_MultiThreshold(
                indicator_file=file_path,
                column=mm_config.get('column', ''),
                thresholds=mm_config.get('thresholds', [1.0, 0.0, -1.0]),
                positions=mm_config.get('positions', [0.8, 0.6, 0.4, 0.2]),
                signal_type=mm_config.get('signal_type', 'momentum'),
            )
        
        else:
            raise ValueError(f"Unknown money manager type: {mm_type}")
    
    def get_param_space(self) -> Dict[str, List]:
        """获取默认参数空间（用于优化）
        
        Returns
        -------
        Dict[str, List]
            参数名到可选值列表的映射
        """
        # 从指标配置获取合理的参数范围
        indicator_name = self.config.signal_config.get('indicator')
        indicator = self.registry.get(indicator_name) if indicator_name else None
        
        if indicator and indicator.thresholds:
            # 基于现有阈值生成参数空间
            base_thresholds = indicator.thresholds
            return {
                'buy_threshold': [t for t in base_thresholds],
                'sell_threshold': [t for t in base_thresholds],
            }
        
        # 默认参数空间
        return {
            'buy_threshold': [-1.0, -0.5, 0.0, 0.5, 1.0],
            'sell_threshold': [-1.0, -0.5, 0.0, 0.5, 1.0],
        }


def create_factory_from_indicator(
    indicator_name: str,
    registry: IndicatorRegistry = None,
    **config_overrides
) -> StrategyFactory:
    """便捷函数：从指标创建策略工厂
    
    Parameters
    ----------
    indicator_name : str
        指标名称
    registry : IndicatorRegistry, optional
        指标注册表
    **config_overrides
        配置覆盖
    
    Returns
    -------
    StrategyFactory
    
    Examples
    --------
    >>> factory = create_factory_from_indicator('HS300_ERP')
    >>> strategy = factory.create(buy_threshold=0.5)
    """
    if registry is None:
        registry = get_default_registry()
    
    config = StrategyConfig.from_indicator(
        indicator_name,
        registry=registry,
        **config_overrides
    )
    
    return StrategyFactory(config, registry)


def create_optimizer_factory(
    config: StrategyConfig,
    registry: IndicatorRegistry = None,
) -> Callable[[Dict[str, Any]], 'TimingStrategy']:
    """创建用于优化器的策略工厂函数
    
    Parameters
    ----------
    config : StrategyConfig
        策略配置
    registry : IndicatorRegistry, optional
        指标注册表
    
    Returns
    -------
    Callable
        接受参数字典、返回策略实例的函数
    
    Examples
    --------
    >>> config = StrategyConfig.from_indicator('HS300_ERP')
    >>> factory_fn = create_optimizer_factory(config)
    >>> optimizer = GridSearchOptimizer(
    ...     strategy_factory=factory_fn,
    ...     param_grid={'buy_threshold': [0.0, 0.5, 1.0]}
    ... )
    """
    factory = StrategyFactory(config, registry)
    return factory.create

