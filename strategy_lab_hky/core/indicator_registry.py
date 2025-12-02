"""
指标注册表：管理指标配置和元数据

支持：
- 从 YAML 配置文件加载指标映射
- 指标分类（估值/情绪/技术/资金四大类）
- 指标频率（月度/周度/日度）
- 指标元数据（名称、描述、阈值等）
"""

import os
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False


__all__ = [
    'IndicatorConfig',
    'IndicatorRegistry',
    'get_default_registry',
]


@dataclass
class IndicatorConfig:
    """指标配置"""
    name: str                          # 指标名称
    file_path: str                     # CSV 文件路径（相对于 data 目录）
    column: str                        # 列名
    frequency: str = 'daily'           # 频率：'monthly', 'weekly', 'daily'
    signal_type: str = 'contrarian'    # 信号类型：'contrarian', 'momentum'
    category: str = 'other'            # 分类：'valuation', 'sentiment', 'technical', 'fund_flow', 'other'
    description: str = ''              # 描述
    
    # 默认阈值（用于二元信号）
    buy_threshold: Optional[float] = None
    sell_threshold: Optional[float] = None
    
    # 多阈值配置（用于渐进式仓位管理）
    thresholds: Optional[List[float]] = None    # 阈值列表
    positions: Optional[List[float]] = None     # 对应仓位列表
    
    # 标准化相关
    standardized_column: Optional[str] = None   # 标准化后的列名
    standardized_file: Optional[str] = None     # 标准化文件路径
    
    # 元数据
    metadata: Dict[str, Any] = field(default_factory=dict)


class IndicatorRegistry:
    """
    指标注册表
    
    管理所有可用指标的配置信息。
    
    分类体系：
    - valuation: 估值类（ERP、PB分位、PE分位等）
    - sentiment: 情绪类（PCR、涨跌停比、换手率等）
    - technical: 技术类（MA偏离、布林带、MACD等）
    - fund_flow: 资金流向（北向资金、融资融券等）
    """
    
    # 标准分类
    CATEGORIES = ['valuation', 'sentiment', 'technical', 'fund_flow', 'other']

    # 频率白名单
    VALID_FREQUENCIES = ['monthly', 'weekly', 'daily']

    def __init__(self):
        self._indicators: Dict[str, IndicatorConfig] = {}
        self._categories: Dict[str, List[str]] = {cat: [] for cat in self.CATEGORIES}
    
    def register(self, config: IndicatorConfig, category: str = 'other'):
        """
        注册指标

        Parameters
        ----------
        config : IndicatorConfig
            指标配置
        category : str
            分类名称，必须是 CATEGORIES 中的值
        """
        # 校验分类
        if category not in self.CATEGORIES:
            raise ValueError(f"分类 '{category}' 不合法，必须是 {self.CATEGORIES} 之一")

        # 校验频率
        if config.frequency not in self.VALID_FREQUENCIES:
            raise ValueError(f"频率 '{config.frequency}' 不合法，必须是 {self.VALID_FREQUENCIES} 之一")

        # 校验阈值和仓位长度关系
        if config.thresholds is not None and config.positions is not None:
            expected_positions = len(config.thresholds) + 1
            if len(config.positions) != expected_positions:
                raise ValueError(
                    f"指标 {config.name}: positions 长度应为 len(thresholds)+1 = {expected_positions}，"
                    f"但得到 {len(config.positions)}"
                )

        # 校验是否重复注册
        if config.name in self._indicators:
            raise ValueError(f"指标 '{config.name}' 已注册，不能重复注册")

        self._indicators[config.name] = config

        if category not in self._categories:
            self._categories[category] = []
        if config.name not in self._categories[category]:
            self._categories[category].append(config.name)

    def validate(self) -> List[str]:
        """
        验证注册表的一致性

        Returns
        -------
        List[str]
            警告信息列表
        """
        warnings = []

        # 检查分类一致性
        for category in self._categories:
            if category not in self.CATEGORIES:
                warnings.append(f"发现非标准分类: {category}")

        # 检查指标配置
        for name, config in self._indicators.items():
            # 频率合法性
            if config.frequency not in self.VALID_FREQUENCIES:
                warnings.append(f"指标 {name}: 频率 '{config.frequency}' 不合法")

            # 阈值和仓位长度关系
            if config.thresholds is not None and config.positions is not None:
                expected = len(config.thresholds) + 1
                if len(config.positions) != expected:
                    warnings.append(
                        f"指标 {name}: positions 长度应为 {expected}，实际为 {len(config.positions)}"
                    )

            # 分类存在性
            found_in_category = False
            for cat, names in self._categories.items():
                if name in names:
                    found_in_category = True
                    break
            if not found_in_category:
                warnings.append(f"指标 {name}: 未找到对应分类")

        return warnings
    
    def get(self, name: str) -> Optional[IndicatorConfig]:
        """获取指标配置"""
        return self._indicators.get(name)
    
    def get_by_category(self, category: str) -> List[IndicatorConfig]:
        """获取某分类下的所有指标"""
        names = self._categories.get(category, [])
        return [self._indicators[n] for n in names if n in self._indicators]
    
    def get_by_frequency(self, frequency: str) -> List[IndicatorConfig]:
        """获取某频率的所有指标"""
        return [c for c in self._indicators.values() if c.frequency == frequency]
    
    def list_all(self) -> List[str]:
        """列出所有指标名称"""
        return list(self._indicators.keys())
    
    def list_categories(self) -> List[str]:
        """列出所有分类"""
        return list(self._categories.keys())
    
    def load_from_yaml(self, yaml_path: str):
        """
        从 YAML 文件加载指标配置
        
        YAML 格式示例：
        ```yaml
        indicators:
          valuation:
            - name: HS300_ERP
              file_path: monthly/valuation.csv
              column: HS300_ERP
              frequency: monthly
              signal_type: momentum
              buy_threshold: 0.03
              sell_threshold: 0.01
        ```
        """
        if not HAS_YAML:
            raise ImportError("PyYAML is required to load YAML config files")
        
        with open(yaml_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        
        if 'indicators' not in data:
            raise ValueError("YAML file must contain 'indicators' key")
        
        for category, indicators in data['indicators'].items():
            for ind_data in indicators:
                config = IndicatorConfig(
                    name=ind_data['name'],
                    file_path=ind_data['file_path'],
                    column=ind_data['column'],
                    frequency=ind_data.get('frequency', 'daily'),
                    signal_type=ind_data.get('signal_type', 'contrarian'),
                    category=category,  # 填充分类
                    description=ind_data.get('description', ''),
                    buy_threshold=ind_data.get('buy_threshold'),
                    sell_threshold=ind_data.get('sell_threshold'),
                    standardized_column=ind_data.get('standardized_column'),
                    standardized_file=ind_data.get('standardized_file'),
                    thresholds=ind_data.get('thresholds'),
                    positions=ind_data.get('positions'),
                    metadata=ind_data.get('metadata', {}),
                )
                self.register(config, category)
    
    def to_dict(self) -> Dict[str, Any]:
        """导出为字典"""
        return {
            'indicators': {
                cat: [
                    {
                        'name': self._indicators[name].name,
                        'file_path': self._indicators[name].file_path,
                        'column': self._indicators[name].column,
                        'frequency': self._indicators[name].frequency,
                        'signal_type': self._indicators[name].signal_type,
                    }
                    for name in names
                ]
                for cat, names in self._categories.items()
            }
        }


def get_default_registry() -> IndicatorRegistry:
    """
    获取默认的指标注册表，包含预定义的常用指标
    
    分类体系：
    - valuation: 估值类指标
    - sentiment: 情绪类指标
    - technical: 技术类指标
    - fund_flow: 资金流向指标
    """
    registry = IndicatorRegistry()
    
    # ========== 估值类指标 (valuation) ==========
    valuation_indicators = [
        IndicatorConfig(
            name='HS300_ERP',
            file_path='monthly/valuation.csv',
            column='HS300_ERP',
            frequency='monthly',
            signal_type='momentum',
            category='valuation',
            description='沪深300股权风险溢价',
            buy_threshold=0.03,
            sell_threshold=0.01,
            standardized_column='HS300_ERP_ZScore',
            standardized_file='standardized/monthly/valuation.csv',
            thresholds=[1.0, 0.0, -1.0],
            positions=[0.8, 0.6, 0.4, 0.2],
        ),
        IndicatorConfig(
            name='ZZ500_ERP',
            file_path='monthly/valuation.csv',
            column='ZZ500_ERP',
            frequency='monthly',
            signal_type='momentum',
            category='valuation',
            description='中证500股权风险溢价',
            buy_threshold=0.03,
            sell_threshold=0.01,
            standardized_column='ZZ500_ERP_ZScore',
            thresholds=[1.0, 0.0, -1.0],
            positions=[0.8, 0.6, 0.4, 0.2],
        ),
        IndicatorConfig(
            name='CYB_ERP',
            file_path='monthly/valuation.csv',
            column='CYB_ERP',
            frequency='monthly',
            signal_type='momentum',
            category='valuation',
            description='创业板股权风险溢价',
            thresholds=[1.0, 0.0, -1.0],
            positions=[0.8, 0.6, 0.4, 0.2],
        ),
    ]
    
    for config in valuation_indicators:
        registry.register(config, 'valuation')
    
    # ========== 情绪类指标 (sentiment) ==========
    sentiment_indicators = [
        # 期权 PCR
        IndicatorConfig(
            name='PCR_OI_Weekly',
            file_path='weekly/pcr_weekly.csv',
            column='PCR_OI',
            frequency='weekly',
            signal_type='contrarian',
            category='sentiment',
            description='期权持仓量 PCR（高值→看跌情绪重→逆向做多）',
            standardized_column='PCR_OI_ZScore',
            thresholds=[1.0, 0.0, -1.0],
            positions=[0.8, 0.6, 0.4, 0.2],
        ),
        IndicatorConfig(
            name='PCR_OI_Monthly',
            file_path='monthly/pcr_monthly.csv',
            column='PCR_OI',
            frequency='monthly',
            signal_type='contrarian',
            category='sentiment',
            description='期权持仓量 PCR（月度）',
            thresholds=[1.0, 0.0, -1.0],
            positions=[0.8, 0.6, 0.4, 0.2],
        ),
        # 涨跌停比
        IndicatorConfig(
            name='LimitUpDown_Ratio',
            file_path='daily/limit_updown.csv',
            column='limit_up_down_ratio',
            frequency='daily',
            signal_type='momentum',
            category='sentiment',
            description='涨停/跌停比（高值→市场乐观）',
            thresholds=[1.0, 0.0, -1.0],
            positions=[0.8, 0.6, 0.4, 0.2],
        ),
        # 新高新低比
        IndicatorConfig(
            name='NewHighLow_Diff',
            file_path='daily/market_breadth.csv',
            column='new_high_low_diff',
            frequency='daily',
            signal_type='momentum',
            category='sentiment',
            description='创新高-创新低个股数差',
            thresholds=[1.0, 0.0, -1.0],
            positions=[0.8, 0.6, 0.4, 0.2],
        ),
        IndicatorConfig(
            name='NewHighLow_Ratio',
            file_path='daily/market_breadth.csv',
            column='new_high_low_ratio',
            frequency='daily',
            signal_type='momentum',
            category='sentiment',
            description='创新高/创新低个股数比',
            thresholds=[1.0, 0.0, -1.0],
            positions=[0.8, 0.6, 0.4, 0.2],
        ),
    ]
    
    for config in sentiment_indicators:
        registry.register(config, 'sentiment')
    
    # ========== 技术类指标 (technical) ==========
    technical_indicators = [
        # MA 偏离
        IndicatorConfig(
            name='MA50_Ratio',
            file_path='daily/market_breadth.csv',
            column='above_ma50_ratio',
            frequency='daily',
            signal_type='contrarian',
            category='technical',
            description='站上50日均线个股占比',
            buy_threshold=0.15,
            sell_threshold=0.85,
            thresholds=[0.7, 0.5, 0.3],
            positions=[0.2, 0.4, 0.6, 0.8],  # 低占比→高仓位
        ),
        IndicatorConfig(
            name='MA60_Ratio',
            file_path='daily/market_breadth.csv',
            column='above_ma60_ratio',
            frequency='daily',
            signal_type='contrarian',
            category='technical',
            description='站上60日均线个股占比',
            thresholds=[0.7, 0.5, 0.3],
            positions=[0.2, 0.4, 0.6, 0.8],
        ),
        # 布林带位置
        IndicatorConfig(
            name='Boll_Upper_HS300',
            file_path='daily/boll_position.csv',
            column='HS300_boll_upper',
            frequency='daily',
            signal_type='contrarian',
            category='technical',
            description='沪深300布林带上轨位置',
            thresholds=[1.0, 0.0, -1.0],
            positions=[0.2, 0.4, 0.6, 0.8],
        ),
        IndicatorConfig(
            name='Boll_Lower_HS300',
            file_path='daily/boll_position.csv',
            column='HS300_boll_lower',
            frequency='daily',
            signal_type='momentum',
            category='technical',
            description='沪深300布林带下轨位置',
            thresholds=[1.0, 0.0, -1.0],
            positions=[0.8, 0.6, 0.4, 0.2],
        ),
    ]
    
    for config in technical_indicators:
        registry.register(config, 'technical')
    
    # ========== 资金流向指标 (fund_flow) ==========
    fund_flow_indicators = [
        # 融资融券
        IndicatorConfig(
            name='Margin_Ratio',
            file_path='daily/margin.csv',
            column='margin_ratio',
            frequency='daily',
            signal_type='contrarian',
            category='fund_flow',
            description='融资余额/流通市值',
            thresholds=[1.0, 0.0, -1.0],
            positions=[0.2, 0.4, 0.6, 0.8],
        ),
        IndicatorConfig(
            name='MarginTurnover_Ratio',
            file_path='daily/margin.csv',
            column='margin_turnover_ratio',
            frequency='daily',
            signal_type='momentum',
            category='fund_flow',
            description='融资买入额/成交额',
            thresholds=[1.0, 0.0, -1.0],
            positions=[0.8, 0.6, 0.4, 0.2],
        ),
        # 北向资金
        IndicatorConfig(
            name='NorthFlow_MA20',
            file_path='daily/north_flow.csv',
            column='north_flow_ma20',
            frequency='daily',
            signal_type='momentum',
            category='fund_flow',
            description='北向资金20日均值',
            thresholds=[1.0, 0.0, -1.0],
            positions=[0.8, 0.6, 0.4, 0.2],
        ),
        # 期货基差
        IndicatorConfig(
            name='IF_Basis',
            file_path='daily/futures_basis.csv',
            column='IF_basis',
            frequency='daily',
            signal_type='contrarian',
            category='fund_flow',
            description='IF基差（贴水为正→做多）',
            thresholds=[1.0, 0.0, -1.0],
            positions=[0.8, 0.6, 0.4, 0.2],
        ),
        IndicatorConfig(
            name='IC_Basis',
            file_path='daily/futures_basis.csv',
            column='IC_basis',
            frequency='daily',
            signal_type='contrarian',
            category='fund_flow',
            description='IC基差（贴水为正→做多）',
            thresholds=[1.0, 0.0, -1.0],
            positions=[0.8, 0.6, 0.4, 0.2],
        ),
        # 会员持仓
        IndicatorConfig(
            name='IF_MemberPos_NetLong',
            file_path='daily/member_position.csv',
            column='IF_net_long',
            frequency='daily',
            signal_type='momentum',
            category='fund_flow',
            description='IF会员净多头持仓',
            thresholds=[1.0, 0.0, -1.0],
            positions=[0.8, 0.6, 0.4, 0.2],
        ),
    ]
    
    for config in fund_flow_indicators:
        registry.register(config, 'fund_flow')
    
    return registry

