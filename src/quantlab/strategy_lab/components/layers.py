# -*- coding: utf-8 -*-
"""
轻量 Layer 抽象

在现有 Composite/Weighted/HierarchicalSignal 之上，
添加简单的 Layer 抽象，便于按层配置/禁用/寻优/替换。

设计原则：
- 轻量：不引入复杂的 DSL
- 兼容：与现有 SG_Hierarchical 配合使用
- 可配置：支持按层禁用/替换
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union
from pathlib import Path

from ..core.indicator_registry import IndicatorConfig, get_default_registry


@dataclass
class Layer:
    """层配置
    
    描述策略中的一个层（月度/周度/日度），
    包含该层的指标、角色、组合方式等。
    
    Attributes
    ----------
    name : str
        层名称
    freq : str
        频率: 'monthly', 'weekly', 'daily'
    role : str
        角色: 'env' (环境), 'cond' (条件), 'signal' (信号)
    indicators : List[str]
        指标名称列表（从 Registry 获取）
    combination : str
        组合方式: 'and', 'or', 'weighted'
    weights : List[float], optional
        权重列表（combination='weighted' 时需要）
    enabled : bool
        是否启用该层
    params : Dict
        该层的参数（阈值等）
    """
    name: str
    freq: str = 'daily'
    role: str = 'signal'  # 'env', 'cond', 'signal'
    indicators: List[str] = field(default_factory=list)
    combination: str = 'and'
    weights: List[float] = field(default_factory=list)
    enabled: bool = True
    params: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        # 验证
        if self.freq not in ['monthly', 'weekly', 'daily']:
            raise ValueError(f"Invalid freq: {self.freq}")
        if self.role not in ['env', 'cond', 'signal']:
            raise ValueError(f"Invalid role: {self.role}")
        if self.combination not in ['and', 'or', 'weighted']:
            raise ValueError(f"Invalid combination: {self.combination}")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'name': self.name,
            'freq': self.freq,
            'role': self.role,
            'indicators': self.indicators,
            'combination': self.combination,
            'weights': self.weights,
            'enabled': self.enabled,
            'params': self.params,
        }
    
    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> 'Layer':
        return cls(**d)


@dataclass
class LayeredStrategyConfig:
    """分层策略配置
    
    描述完整的分层策略，包含多个层。
    """
    name: str
    layers: List[Layer]
    mm_config: Dict[str, Any] = field(default_factory=dict)
    description: str = ''
    
    def get_layer(self, name: str) -> Optional[Layer]:
        """按名称获取层"""
        for layer in self.layers:
            if layer.name == name:
                return layer
        return None
    
    def get_layer_by_role(self, role: str) -> List[Layer]:
        """按角色获取层"""
        return [l for l in self.layers if l.role == role and l.enabled]
    
    def get_layer_by_freq(self, freq: str) -> List[Layer]:
        """按频率获取层"""
        return [l for l in self.layers if l.freq == freq and l.enabled]
    
    def enable_layer(self, name: str):
        """启用层"""
        layer = self.get_layer(name)
        if layer:
            layer.enabled = True
    
    def disable_layer(self, name: str):
        """禁用层"""
        layer = self.get_layer(name)
        if layer:
            layer.enabled = False
    
    def set_layer_params(self, name: str, **params):
        """设置层参数"""
        layer = self.get_layer(name)
        if layer:
            layer.params.update(params)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'name': self.name,
            'description': self.description,
            'layers': [l.to_dict() for l in self.layers],
            'mm_config': self.mm_config,
        }
    
    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> 'LayeredStrategyConfig':
        layers = [Layer.from_dict(l) for l in d.get('layers', [])]
        return cls(
            name=d.get('name', ''),
            description=d.get('description', ''),
            layers=layers,
            mm_config=d.get('mm_config', {}),
        )


class LayeredStrategyBuilder:
    """分层策略构建器
    
    从 LayeredStrategyConfig 构建策略实例。
    
    Examples
    --------
    >>> config = LayeredStrategyConfig(
    ...     name='ERP+MA50 分层策略',
    ...     layers=[
    ...         Layer(name='valuation', freq='monthly', role='env',
    ...               indicators=['HS300_ERP'], params={'buy_threshold': 0.5}),
    ...         Layer(name='breadth', freq='weekly', role='cond',
    ...               indicators=['MA50_Ratio'], params={'buy_threshold': 0.3}),
    ...     ],
    ...     mm_config={'type': 'fixed', 'position_ratio': 1.0}
    ... )
    >>> 
    >>> builder = LayeredStrategyBuilder(config)
    >>> strategy = builder.build()
    """
    
    def __init__(
        self,
        config: LayeredStrategyConfig,
        registry=None,
        data_dir: str = 'data',
    ):
        self.config = config
        self.registry = registry or get_default_registry()
        self.data_dir = data_dir
    
    def build(self) -> 'TimingStrategy':
        """构建策略"""
        from ..strategies.timing_strategy import TimingStrategy
        from ..components.signals.sg_indicator import SG_Indicator
        from ..components.signals.sg_composite import SG_And, SG_Or, SG_Weighted, SG_Hierarchical
        from ..components.money_managers.mm_position import MM_Fixed, MM_MultiThreshold
        
        # 按角色分组层
        env_layers = self.config.get_layer_by_role('env')
        cond_layers = self.config.get_layer_by_role('cond')
        signal_layers = self.config.get_layer_by_role('signal')
        
        # 构建各层信号
        monthly_signal = self._build_layer_signal(env_layers + [l for l in cond_layers if l.freq == 'monthly'])
        weekly_signal = self._build_layer_signal([l for l in cond_layers if l.freq == 'weekly'])
        daily_signal = self._build_layer_signal(signal_layers + [l for l in cond_layers if l.freq == 'daily'])
        
        # 组合为分层信号
        signal = SG_Hierarchical(
            monthly_signal=monthly_signal,
            weekly_signal=weekly_signal,
            daily_signal=daily_signal,
        )
        
        # 构建仓位管理器
        money_manager = self._build_money_manager()
        
        return TimingStrategy(
            name=self.config.name,
            signal=signal,
            money_manager=money_manager,
        )
    
    def _build_layer_signal(self, layers: List[Layer]):
        """构建层信号"""
        if not layers:
            return None
        
        from ..components.signals.sg_indicator import SG_Indicator
        from ..components.signals.sg_composite import SG_And, SG_Or, SG_Weighted
        
        signals = []
        
        for layer in layers:
            if not layer.enabled:
                continue
            
            layer_signals = []
            for ind_name in layer.indicators:
                signal = self._build_indicator_signal(ind_name, layer.params)
                if signal:
                    layer_signals.append(signal)
            
            if not layer_signals:
                continue
            
            # 组合该层内的信号
            if len(layer_signals) == 1:
                layer_signal = layer_signals[0]
            elif layer.combination == 'and':
                layer_signal = SG_And(*layer_signals)
            elif layer.combination == 'or':
                layer_signal = SG_Or(*layer_signals)
            elif layer.combination == 'weighted':
                weights = layer.weights or [1.0] * len(layer_signals)
                layer_signal = SG_Weighted(
                    layer_signals,
                    weights,
                    buy_threshold=layer.params.get('buy_threshold', 0.5),
                    sell_threshold=layer.params.get('sell_threshold', -0.5),
                )
            else:
                layer_signal = layer_signals[0]
            
            signals.append(layer_signal)
        
        if not signals:
            return None
        
        # 多层组合（默认 AND）
        if len(signals) == 1:
            return signals[0]
        return SG_And(*signals)
    
    def _build_indicator_signal(self, indicator_name: str, params: Dict):
        """构建指标信号"""
        from ..components.signals.sg_indicator import SG_Indicator
        
        config = self.registry.get(indicator_name)
        if config is None:
            return None
        
        file_path = str(Path(self.data_dir) / config.file_path)
        column = config.standardized_column or config.column
        
        return SG_Indicator(
            indicator_file=file_path,
            column=column,
            buy_threshold=params.get('buy_threshold', config.buy_threshold or 0.0),
            sell_threshold=params.get('sell_threshold', config.sell_threshold or 0.0),
            signal_type=config.signal_type,
            name=f"SG_{indicator_name}",
        )
    
    def _build_money_manager(self):
        """构建仓位管理器"""
        from ..components.money_managers.mm_position import MM_Fixed, MM_MultiThreshold
        
        mm_config = self.config.mm_config
        mm_type = mm_config.get('type', 'fixed')
        
        if mm_type == 'fixed':
            return MM_Fixed(position_ratio=mm_config.get('position_ratio', 1.0))
        
        elif mm_type == 'multi_threshold':
            indicator_name = mm_config.get('indicator')
            config = self.registry.get(indicator_name) if indicator_name else None
            
            if config:
                file_path = str(Path(self.data_dir) / config.file_path)
                column = config.standardized_column or config.column
                thresholds = mm_config.get('thresholds', config.thresholds or [1.0, 0.0, -1.0])
                positions = mm_config.get('positions', config.positions or [0.8, 0.6, 0.4, 0.2])
                signal_type = mm_config.get('signal_type', config.signal_type)
            else:
                file_path = mm_config.get('file_path', '')
                column = mm_config.get('column', '')
                thresholds = mm_config.get('thresholds', [1.0, 0.0, -1.0])
                positions = mm_config.get('positions', [0.8, 0.6, 0.4, 0.2])
                signal_type = mm_config.get('signal_type', 'momentum')
            
            return MM_MultiThreshold(
                indicator_file=file_path,
                column=column,
                thresholds=thresholds,
                positions=positions,
                signal_type=signal_type,
            )
        
        return MM_Fixed(position_ratio=1.0)


def create_layered_strategy(
    name: str,
    layers: List[Dict],
    mm_config: Dict = None,
    registry=None,
    data_dir: str = 'data',
) -> 'TimingStrategy':
    """便捷函数：创建分层策略
    
    Parameters
    ----------
    name : str
        策略名称
    layers : List[Dict]
        层配置列表
    mm_config : Dict, optional
        仓位管理配置
    registry : IndicatorRegistry, optional
        指标注册表
    data_dir : str
        数据目录
    
    Returns
    -------
    TimingStrategy
    
    Examples
    --------
    >>> strategy = create_layered_strategy(
    ...     name='ERP+MA50',
    ...     layers=[
    ...         {'name': 'val', 'freq': 'monthly', 'role': 'env',
    ...          'indicators': ['HS300_ERP'], 'params': {'buy_threshold': 0.5}},
    ...         {'name': 'brd', 'freq': 'weekly', 'role': 'cond',
    ...          'indicators': ['MA50_Ratio'], 'params': {'buy_threshold': 0.3}},
    ...     ],
    ...     mm_config={'type': 'fixed', 'position_ratio': 1.0}
    ... )
    """
    config = LayeredStrategyConfig(
        name=name,
        layers=[Layer.from_dict(l) for l in layers],
        mm_config=mm_config or {},
    )
    
    builder = LayeredStrategyBuilder(config, registry, data_dir)
    return builder.build()

