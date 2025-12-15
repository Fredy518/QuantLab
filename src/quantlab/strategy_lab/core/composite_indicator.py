# -*- coding: utf-8 -*-
"""
复合指标

将多个指标加权组合为单一指标。
"""

from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import logging
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class IndicatorComponent:
    """复合指标的组成成分"""
    name: str               # 指标名称
    weight: float           # 权重
    file_path: str          # 文件路径
    column: str             # 列名
    signal_type: str = 'momentum'  # 'momentum' 或 'contrarian'


class CompositeIndicator:
    """复合指标
    
    将多个指标通过加权组合生成单一复合指标。
    
    支持的组合方式：
    - zscore_weighted_sum: ZScore 标准化后加权求和
    - simple_weighted_sum: 简单加权求和
    - voting: 投票（多数信号方向）
    
    Examples
    --------
    >>> # 创建市场温度计
    >>> market_temp = CompositeIndicator(
    ...     name='Market_Temperature',
    ...     components=[
    ...         IndicatorComponent('ERP', 0.25, 'valuation.csv', 'HS300_ERP_ZScore'),
    ...         IndicatorComponent('PCR', 0.20, 'pcr.csv', 'PCR_OI_ZScore', 'contrarian'),
    ...         IndicatorComponent('MA50', 0.20, 'breadth.csv', 'MA50_Ratio', 'contrarian'),
    ...     ],
    ...     method='zscore_weighted_sum'
    ... )
    >>> 
    >>> value = market_temp.get_value('2023-01-15')
    """
    
    def __init__(
        self,
        name: str,
        components: List[IndicatorComponent],
        method: str = 'zscore_weighted_sum',
        smoothing: Optional[str] = None,
        data_dir: str = 'data',
    ):
        """
        Parameters
        ----------
        name : str
            复合指标名称
        components : List[IndicatorComponent]
            组成成分列表
        method : str
            组合方式: 'zscore_weighted_sum', 'simple_weighted_sum', 'voting'
        smoothing : str, optional
            平滑方式: 'ema_5', 'sma_5', 'ema_10' 等
        data_dir : str
            数据目录
        """
        self.name = name
        self.components = components
        self.method = method
        self.smoothing = smoothing
        self.data_dir = data_dir
        
        # 验证权重
        total_weight = sum(c.weight for c in components)
        if abs(total_weight - 1.0) > 0.01:
            # 自动归一化
            for c in self.components:
                c.weight = c.weight / total_weight
        
        # 缓存数据
        self._data_cache: Dict[str, pd.Series] = {}
        self._composite_series: Optional[pd.Series] = None
    
    def _load_component_data(self, component: IndicatorComponent) -> pd.Series:
        """加载单个成分的数据"""
        cache_key = f"{component.file_path}::{component.column}"
        
        if cache_key not in self._data_cache:
            from pathlib import Path
            file_path = Path(self.data_dir) / component.file_path
            
            if not file_path.exists():
                # 尝试 standardized 目录
                file_path = Path(self.data_dir).parent / 'standardized' / component.file_path
            
            if file_path.exists():
                df = pd.read_csv(file_path, index_col=0, parse_dates=True)
                if component.column in df.columns:
                    series = df[component.column].ffill()
                    self._data_cache[cache_key] = series
                else:
                    raise ValueError(f"Column {component.column} not found in {file_path}")
            else:
                raise FileNotFoundError(f"File not found: {component.file_path}")
        
        return self._data_cache[cache_key]
    
    def _zscore(self, series: pd.Series, window: int = 252) -> pd.Series:
        """滚动 ZScore 标准化"""
        rolling_mean = series.rolling(window=window, min_periods=20).mean()
        rolling_std = series.rolling(window=window, min_periods=20).std()
        return (series - rolling_mean) / (rolling_std + 1e-10)
    
    def _apply_smoothing(self, series: pd.Series) -> pd.Series:
        """应用平滑"""
        if self.smoothing is None:
            return series
        
        if self.smoothing.startswith('ema_'):
            span = int(self.smoothing.split('_')[1])
            return series.ewm(span=span).mean()
        elif self.smoothing.startswith('sma_'):
            window = int(self.smoothing.split('_')[1])
            return series.rolling(window=window).mean()
        
        return series
    
    def compute(self) -> pd.Series:
        """计算复合指标"""
        if self._composite_series is not None:
            return self._composite_series
        
        # 加载所有成分数据
        component_series = []
        for comp in self.components:
            try:
                series = self._load_component_data(comp)
                
                # contrarian 类型取反
                if comp.signal_type == 'contrarian':
                    series = -series
                
                component_series.append((series, comp.weight))
            except Exception as e:
                print(f"Warning: Failed to load {comp.name}: {e}")
        
        if not component_series:
            raise ValueError("No valid component data loaded")
        
        # 合并数据
        df = pd.DataFrame({f'comp_{i}': s for i, (s, _) in enumerate(component_series)})
        df = df.dropna()
        
        if self.method == 'zscore_weighted_sum':
            # ZScore 标准化后加权求和
            for i, (_, weight) in enumerate(component_series):
                col = f'comp_{i}'
                df[col] = self._zscore(df[col])
            
            composite = pd.Series(0.0, index=df.index)
            for i, (_, weight) in enumerate(component_series):
                composite += df[f'comp_{i}'] * weight
        
        elif self.method == 'simple_weighted_sum':
            # 简单加权求和
            composite = pd.Series(0.0, index=df.index)
            for i, (_, weight) in enumerate(component_series):
                composite += df[f'comp_{i}'] * weight
        
        elif self.method == 'voting':
            # 投票（基于符号）
            votes = pd.DataFrame()
            for i in range(len(component_series)):
                votes[f'vote_{i}'] = np.sign(df[f'comp_{i}'])
            composite = votes.mean(axis=1)
        
        else:
            raise ValueError(f"Unknown method: {self.method}")
        
        # 应用平滑
        composite = self._apply_smoothing(composite)
        
        self._composite_series = composite
        return composite
    
    def get_value(self, date) -> Optional[float]:
        """获取指定日期的复合指标值"""
        composite = self.compute()
        
        target_date = pd.Timestamp(date)
        valid_dates = composite.index[composite.index <= target_date]
        
        if len(valid_dates) == 0:
            return None
        
        return composite.loc[valid_dates[-1]]
    
    def get_signal(self, date, thresholds: List[float] = None) -> str:
        """获取信号
        
        Parameters
        ----------
        date : str or datetime
            日期
        thresholds : List[float], optional
            阈值列表，默认 [0.5, -0.5]
        
        Returns
        -------
        str
            'bullish', 'bearish', 或 'neutral'
        """
        if thresholds is None:
            thresholds = [0.5, -0.5]
        
        value = self.get_value(date)
        
        if value is None:
            return 'neutral'
        
        if value > thresholds[0]:
            return 'bullish'
        elif value < thresholds[1]:
            return 'bearish'
        else:
            return 'neutral'
    
    def to_dataframe(self) -> pd.DataFrame:
        """导出为 DataFrame，包含各成分和复合值"""
        composite = self.compute()
        
        df = pd.DataFrame()
        df[self.name] = composite
        
        # 添加各成分
        for comp in self.components:
            try:
                series = self._load_component_data(comp)
                df[comp.name] = series
            except Exception as e:
                logger.debug(f"Failed to load component data for '{comp.name}': {e}")
        
        return df


def create_market_temperature(data_dir: str = 'data') -> CompositeIndicator:
    """创建市场温度计复合指标
    
    综合估值、情绪、资金流向等多维度指标。
    
    Parameters
    ----------
    data_dir : str
        数据目录
    
    Returns
    -------
    CompositeIndicator
        市场温度计
    """
    components = [
        IndicatorComponent(
            name='ERP',
            weight=0.25,
            file_path='standardized/monthly/valuation.csv',
            column='HS300_ERP_ZScore',
            signal_type='momentum',
        ),
        IndicatorComponent(
            name='PCR',
            weight=0.20,
            file_path='standardized/weekly/pcr_data.csv',
            column='PCR_OI_ZScore',
            signal_type='contrarian',
        ),
        IndicatorComponent(
            name='MA50_Ratio',
            weight=0.20,
            file_path='daily/market_breadth.csv',
            column='above_ma50_ratio',
            signal_type='contrarian',
        ),
        IndicatorComponent(
            name='Margin_Ratio',
            weight=0.15,
            file_path='daily/margin.csv',
            column='margin_ratio_zscore',
            signal_type='contrarian',
        ),
        IndicatorComponent(
            name='NorthFlow',
            weight=0.20,
            file_path='daily/north_flow.csv',
            column='north_flow_zscore',
            signal_type='momentum',
        ),
    ]
    
    return CompositeIndicator(
        name='Market_Temperature',
        components=components,
        method='zscore_weighted_sum',
        smoothing='ema_5',
        data_dir=data_dir,
    )

