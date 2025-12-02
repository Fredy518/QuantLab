"""
组合信号组件 (SG)

支持多个信号的 AND/OR 组合，实现多指标联合择时
"""

import sys
from pathlib import Path
from typing import Optional, List, Dict, Any
import pandas as pd
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

try:
    from hikyuu import SignalBase, Datetime
    HAS_HIKYUU = True
except ImportError:
    HAS_HIKYUU = False
    class SignalBase:
        pass


__all__ = [
    'CompositeSignal',
    'SG_And',
    'SG_Or',
    'SG_Weighted',
]


class CompositeSignal(SignalBase):
    """
    组合信号：多个信号组件的 AND/OR 组合
    
    支持：
    - AND 组合：所有信号同时满足
    - OR 组合：任一信号满足
    - 加权组合：信号加权求和超过阈值
    """
    
    def __init__(
        self,
        signals: List,
        logic: str = 'AND',
        name: str = 'SG_Composite'
    ):
        """
        Parameters
        ----------
        signals : List
            信号组件列表
        logic : str
            组合逻辑：'AND' 或 'OR'
        name : str
            组件名称
        """
        if HAS_HIKYUU:
            super().__init__(name)
        
        self.signals = signals
        self.logic = logic.upper()
        self._name = name
    
    def should_buy(self, date) -> bool:
        """判断是否应该买入"""
        results = [sg.should_buy(date) for sg in self.signals]
        
        if self.logic == 'AND':
            return all(results)
        else:  # OR
            return any(results)
    
    def should_sell(self, date) -> bool:
        """判断是否应该卖出"""
        results = [sg.should_sell(date) for sg in self.signals]
        
        if self.logic == 'AND':
            return all(results)
        else:  # OR
            return any(results)
    
    def get_signals(
        self,
        start_date: str = '2007-01-01',
        end_date: Optional[str] = None
    ) -> pd.DataFrame:
        """
        获取组合信号
        
        Parameters
        ----------
        start_date : str
            开始日期
        end_date : str, optional
            结束日期
        
        Returns
        -------
        pd.DataFrame
            包含各子信号和组合信号的 DataFrame
        """
        # 获取各子信号的信号 DataFrame
        sub_signals = []
        for i, sg in enumerate(self.signals):
            if hasattr(sg, 'get_signals'):
                df = sg.get_signals(start_date, end_date)
                df = df.rename(columns={
                    'buy_signal': f'buy_{i}',
                    'sell_signal': f'sell_{i}',
                    'value': f'value_{i}'
                })
                sub_signals.append(df)
        
        if not sub_signals:
            return pd.DataFrame()
        
        # 合并所有子信号
        result = sub_signals[0]
        for df in sub_signals[1:]:
            result = result.join(df, how='outer')
        
        # 计算组合信号
        buy_cols = [c for c in result.columns if c.startswith('buy_')]
        sell_cols = [c for c in result.columns if c.startswith('sell_')]
        
        if self.logic == 'AND':
            result['buy_signal'] = result[buy_cols].all(axis=1)
            result['sell_signal'] = result[sell_cols].all(axis=1)
        else:
            result['buy_signal'] = result[buy_cols].any(axis=1)
            result['sell_signal'] = result[sell_cols].any(axis=1)
        
        return result
    
    def _calculate(self, kdata):
        """hikyuu 回调：计算组合信号"""
        # 先计算所有子信号
        for sg in self.signals:
            if hasattr(sg, '_calculate'):
                sg._calculate(kdata)
        
        # 从 KData 获取所有日期
        if not HAS_HIKYUU or kdata is None:
            return
        
        total = kdata.size()
        
        # 遍历每个 K 线，判断组合买卖信号
        for i in range(total):
            k = kdata[i]
            if self.should_buy(k.datetime):
                self._addBuySignal(k.datetime)
            if self.should_sell(k.datetime):
                self._addSellSignal(k.datetime)
    
    def _clone(self):
        """hikyuu 回调：克隆对象"""
        cloned_signals = [sg.clone() if hasattr(sg, 'clone') else sg for sg in self.signals]
        p = CompositeSignal(
            signals=cloned_signals,
            logic=self.logic,
            name=self._name
        )
        return p
    
    def __repr__(self):
        sg_names = [str(sg) for sg in self.signals]
        return f"CompositeSignal({self.logic}, {sg_names})"


class WeightedSignal(SignalBase):
    """
    加权信号：多个信号的加权组合
    
    信号值 = sum(signal_i * weight_i)
    当信号值 > buy_threshold 时买入
    当信号值 < sell_threshold 时卖出
    """
    
    def __init__(
        self,
        signals: List,
        weights: List[float],
        buy_threshold: float = 0.5,
        sell_threshold: float = -0.5,
        name: str = 'SG_Weighted'
    ):
        """
        Parameters
        ----------
        signals : List
            信号组件列表
        weights : List[float]
            权重列表，与 signals 一一对应
        buy_threshold : float
            买入阈值
        sell_threshold : float
            卖出阈值
        name : str
            组件名称
        """
        if HAS_HIKYUU:
            super().__init__(name)
        
        if len(signals) != len(weights):
            raise ValueError("signals and weights must have same length")
        
        self.signals = signals
        self.weights = weights
        self.buy_threshold = buy_threshold
        self.sell_threshold = sell_threshold
        self._name = name
    
    def _get_weighted_value(self, date) -> float:
        """计算加权信号值"""
        total = 0.0
        for sg, w in zip(self.signals, self.weights):
            if sg.should_buy(date):
                total += w
            elif sg.should_sell(date):
                total -= w
        return total
    
    def should_buy(self, date) -> bool:
        """判断是否应该买入"""
        return self._get_weighted_value(date) > self.buy_threshold
    
    def should_sell(self, date) -> bool:
        """判断是否应该卖出"""
        return self._get_weighted_value(date) < self.sell_threshold
    
    def _calculate(self, kdata):
        """hikyuu 回调：计算加权信号"""
        # 先计算所有子信号
        for sg in self.signals:
            if hasattr(sg, '_calculate'):
                sg._calculate(kdata)
        
        # 从 KData 获取所有日期
        if not HAS_HIKYUU or kdata is None:
            return
        
        total = kdata.size()
        
        # 遍历每个 K 线，判断加权买卖信号
        for i in range(total):
            k = kdata[i]
            if self.should_buy(k.datetime):
                self._addBuySignal(k.datetime)
            if self.should_sell(k.datetime):
                self._addSellSignal(k.datetime)
    
    def _clone(self):
        """hikyuu 回调：克隆对象"""
        cloned_signals = [sg.clone() if hasattr(sg, 'clone') else sg for sg in self.signals]
        p = WeightedSignal(
            signals=cloned_signals,
            weights=self.weights.copy(),
            buy_threshold=self.buy_threshold,
            sell_threshold=self.sell_threshold,
            name=self._name
        )
        return p
    
    def __repr__(self):
        return f"WeightedSignal(n={len(self.signals)}, buy={self.buy_threshold}, sell={self.sell_threshold})"


def SG_And(*signals) -> CompositeSignal:
    """
    创建 AND 组合信号
    
    所有信号同时满足时才产生信号
    
    Parameters
    ----------
    *signals
        信号组件
    
    Returns
    -------
    CompositeSignal
    
    Example
    -------
    >>> sg_erp = SG_ERP()
    >>> sg_ma50 = SG_MA50()
    >>> sg_combined = SG_And(sg_erp, sg_ma50)
    >>> sg_combined.should_buy('2020-03-20')
    True  # 只有当 ERP 和 MA50 都满足买入条件时
    """
    return CompositeSignal(list(signals), logic='AND', name='SG_And')


def SG_Or(*signals) -> CompositeSignal:
    """
    创建 OR 组合信号
    
    任一信号满足时就产生信号
    
    Parameters
    ----------
    *signals
        信号组件
    
    Returns
    -------
    CompositeSignal
    
    Example
    -------
    >>> sg_erp = SG_ERP()
    >>> sg_ma50 = SG_MA50()
    >>> sg_combined = SG_Or(sg_erp, sg_ma50)
    >>> sg_combined.should_buy('2020-03-20')
    True  # ERP 或 MA50 任一满足买入条件时
    """
    return CompositeSignal(list(signals), logic='OR', name='SG_Or')


def SG_Weighted(
    signals: List,
    weights: List[float],
    buy_threshold: float = 0.5,
    sell_threshold: float = -0.5,
    name: str = 'SG_Weighted'
) -> WeightedSignal:
    """
    创建加权组合信号
    
    Parameters
    ----------
    signals : List
        信号组件列表
    weights : List[float]
        权重列表
    buy_threshold : float
        买入阈值
    sell_threshold : float
        卖出阈值
    name : str
        组件名称
    
    Returns
    -------
    WeightedSignal
    
    Example
    -------
    >>> sg_erp = SG_ERP()
    >>> sg_ma50 = SG_MA50()
    >>> sg_combined = SG_Weighted(
    ...     [sg_erp, sg_ma50],
    ...     [0.6, 0.4],
    ...     buy_threshold=0.3
    ... )
    """
    return WeightedSignal(
        signals=signals,
        weights=weights,
        buy_threshold=buy_threshold,
        sell_threshold=sell_threshold,
        name=name
    )


class HierarchicalSignal(SignalBase):
    """
    分层信号：多时间尺度的信号组合
    
    支持月度/周度/日度分层：
    - 月度层决定大方向
    - 周度层决定时机
    - 日度层决定具体入场点
    """
    
    def __init__(
        self,
        monthly_signal=None,
        weekly_signal=None,
        daily_signal=None,
        name: str = 'SG_Hierarchical'
    ):
        """
        Parameters
        ----------
        monthly_signal : SignalBase, optional
            月度层信号
        weekly_signal : SignalBase, optional
            周度层信号
        daily_signal : SignalBase, optional
            日度层信号
        name : str
            组件名称
        """
        if HAS_HIKYUU:
            super().__init__(name)
        
        self.monthly_signal = monthly_signal
        self.weekly_signal = weekly_signal
        self.daily_signal = daily_signal
        self._name = name
    
    def should_buy(self, date) -> bool:
        """
        判断是否应该买入
        
        所有非空层级都必须满足买入条件
        """
        results = []
        
        if self.monthly_signal is not None:
            results.append(self.monthly_signal.should_buy(date))
        
        if self.weekly_signal is not None:
            results.append(self.weekly_signal.should_buy(date))
        
        if self.daily_signal is not None:
            results.append(self.daily_signal.should_buy(date))
        
        if not results:
            return False
        
        return all(results)
    
    def should_sell(self, date) -> bool:
        """
        判断是否应该卖出
        
        任一层级满足卖出条件即可
        """
        if self.monthly_signal is not None and self.monthly_signal.should_sell(date):
            return True
        
        if self.weekly_signal is not None and self.weekly_signal.should_sell(date):
            return True
        
        if self.daily_signal is not None and self.daily_signal.should_sell(date):
            return True
        
        return False
    
    def __repr__(self):
        layers = []
        if self.monthly_signal:
            layers.append('M')
        if self.weekly_signal:
            layers.append('W')
        if self.daily_signal:
            layers.append('D')
        return f"HierarchicalSignal(layers={'+'.join(layers)})"


def SG_Hierarchical(
    monthly_signal=None,
    weekly_signal=None,
    daily_signal=None,
    name: str = 'SG_Hierarchical'
) -> HierarchicalSignal:
    """
    创建分层信号
    
    Parameters
    ----------
    monthly_signal : SignalBase, optional
        月度层信号（如 ERP）
    weekly_signal : SignalBase, optional
        周度层信号（如 MA50 占比）
    daily_signal : SignalBase, optional
        日度层信号
    name : str
        组件名称
    
    Returns
    -------
    HierarchicalSignal
    
    Example
    -------
    >>> sg_monthly = SG_ERP()
    >>> sg_weekly = SG_MA50()
    >>> sg = SG_Hierarchical(
    ...     monthly_signal=sg_monthly,
    ...     weekly_signal=sg_weekly
    ... )
    """
    return HierarchicalSignal(
        monthly_signal=monthly_signal,
        weekly_signal=weekly_signal,
        daily_signal=daily_signal,
        name=name
    )

