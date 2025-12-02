"""
基于指标的信号组件 (SG)

用于生成买卖信号

hikyuu Signal 组件：
- 产生买入信号
- 产生卖出信号
"""

import sys
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
import pandas as pd
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

try:
    from hikyuu import (
        SignalBase, crtSG, SG_Bool, Datetime, KData, Query
    )
    HAS_HIKYUU = True
except ImportError:
    HAS_HIKYUU = False
    class SignalBase:
        pass


__all__ = [
    'IndicatorSignal',
    'SG_Indicator',
    'SG_ERP',
    'SG_MA50',
    'SG_Basis',
    'SG_Extreme',
]


class IndicatorSignal(SignalBase):
    """
    基于外部指标的信号生成器
    
    支持两种信号类型：
    - contrarian（逆势）：指标低于买入阈值买入，高于卖出阈值卖出
    - momentum（动量）：指标高于买入阈值买入，低于卖出阈值卖出
    """
    
    def __init__(
        self,
        indicator_file: str,
        column: str,
        buy_threshold: float,
        sell_threshold: float,
        signal_type: str = 'contrarian',
        name: str = 'SG_Indicator'
    ):
        """
        Parameters
        ----------
        indicator_file : str
            指标 CSV 文件路径
        column : str
            指标列名
        buy_threshold : float
            买入阈值
        sell_threshold : float
            卖出阈值
        signal_type : str
            信号类型：'contrarian' 或 'momentum'
        name : str
            组件名称
        """
        if HAS_HIKYUU:
            super().__init__(name)
        
        self.indicator_file = indicator_file
        self.column = column
        self.buy_threshold = buy_threshold
        self.sell_threshold = sell_threshold
        self.signal_type = signal_type
        self._name = name
        
        # 加载指标数据
        self._indicator_data: Optional[pd.Series] = None
        self._load_indicator()
        
        # 信号缓存
        self._buy_signals: Dict[str, bool] = {}
        self._sell_signals: Dict[str, bool] = {}
    
    def _load_indicator(self):
        """加载指标数据"""
        if not Path(self.indicator_file).exists():
            raise FileNotFoundError(f"Indicator file not found: {self.indicator_file}")
        
        df = pd.read_csv(self.indicator_file, index_col=0, parse_dates=True)
        
        if self.column not in df.columns:
            raise ValueError(f"Column '{self.column}' not found. "
                           f"Available: {list(df.columns)}")
        
        self._indicator_data = df[self.column].ffill()
    
    def _get_indicator_value(self, date) -> Optional[float]:
        """获取指定日期的指标值"""
        if self._indicator_data is None:
            return None
        
        if HAS_HIKYUU and isinstance(date, Datetime):
            dt_str = str(date)[:8]
            target_date = pd.Timestamp(dt_str)
        else:
            target_date = pd.Timestamp(date)
        
        valid_dates = self._indicator_data.index[self._indicator_data.index <= target_date]
        if len(valid_dates) == 0:
            return None
        
        return self._indicator_data.loc[valid_dates[-1]]
    
    def should_buy(self, date) -> bool:
        """
        判断是否应该买入
        
        Parameters
        ----------
        date : Datetime or str
            日期
        
        Returns
        -------
        bool
            True 表示应该买入
        """
        value = self._get_indicator_value(date)
        
        if value is None or np.isnan(value):
            return False
        
        if self.signal_type == 'contrarian':
            # 逆势：指标低于阈值时买入
            return value < self.buy_threshold
        else:
            # 动量：指标高于阈值时买入
            return value > self.buy_threshold
    
    def should_sell(self, date) -> bool:
        """
        判断是否应该卖出
        
        Parameters
        ----------
        date : Datetime or str
            日期
        
        Returns
        -------
        bool
            True 表示应该卖出
        """
        value = self._get_indicator_value(date)
        
        if value is None or np.isnan(value):
            return False
        
        if self.signal_type == 'contrarian':
            # 逆势：指标高于阈值时卖出
            return value > self.sell_threshold
        else:
            # 动量：指标低于阈值时卖出
            return value < self.sell_threshold
    
    def get_value(self, date) -> Optional[float]:
        """获取指定日期的指标值"""
        return self._get_indicator_value(date)
    
    def _calculate(self, kdata):
        """hikyuu 回调：计算信号"""
        # 从 KData 获取所有日期
        if not HAS_HIKYUU or kdata is None:
            return
        
        total = kdata.size()
        
        # 遍历每个 K 线，判断买卖信号
        for i in range(total):
            k = kdata[i]
            if self.should_buy(k.datetime):
                self._addBuySignal(k.datetime)
            if self.should_sell(k.datetime):
                self._addSellSignal(k.datetime)
    
    def _clone(self):
        """hikyuu 回调：克隆对象"""
        p = IndicatorSignal(
            indicator_file=self.indicator_file,
            column=self.column,
            buy_threshold=self.buy_threshold,
            sell_threshold=self.sell_threshold,
            signal_type=self.signal_type,
            name=self._name
        )
        return p
    
    def get_signals(
        self,
        start_date: str = '2007-01-01',
        end_date: Optional[str] = None
    ) -> pd.DataFrame:
        """
        获取指定日期范围内的所有信号
        
        Parameters
        ----------
        start_date : str
            开始日期
        end_date : str, optional
            结束日期
        
        Returns
        -------
        pd.DataFrame
            包含日期、指标值、买入信号、卖出信号的 DataFrame
        """
        if self._indicator_data is None:
            return pd.DataFrame()
        
        # 筛选日期范围
        data = self._indicator_data.copy()
        data = data[data.index >= start_date]
        if end_date:
            data = data[data.index <= end_date]
        
        # 生成信号
        if self.signal_type == 'contrarian':
            buy_signal = data < self.buy_threshold
            sell_signal = data > self.sell_threshold
        else:
            buy_signal = data > self.buy_threshold
            sell_signal = data < self.sell_threshold
        
        result = pd.DataFrame({
            'value': data,
            'buy_signal': buy_signal,
            'sell_signal': sell_signal
        })
        
        return result
    
    def __repr__(self):
        return (f"{self._name}(file={self.indicator_file}, "
                f"col={self.column}, buy={self.buy_threshold}, "
                f"sell={self.sell_threshold}, type={self.signal_type})")


class ExtremeSignal(SignalBase):
    """
    极端信号生成器
    
    检测指标的局部极值，用于捕捉市场极端情况
    """
    
    def __init__(
        self,
        indicator_file: str,
        column: str,
        extreme_type: str = 'low',  # 'low' 或 'high'
        lookback: int = 20,
        threshold_percentile: float = 5.0,  # 极端值百分位
        name: str = 'SG_Extreme'
    ):
        """
        Parameters
        ----------
        indicator_file : str
            指标 CSV 文件路径
        column : str
            指标列名
        extreme_type : str
            极端类型：'low'（局部极低）或 'high'（局部极高）
        lookback : int
            回看周期
        threshold_percentile : float
            极端值百分位阈值
        name : str
            组件名称
        """
        if HAS_HIKYUU:
            super().__init__(name)
        
        self.indicator_file = indicator_file
        self.column = column
        self.extreme_type = extreme_type
        self.lookback = lookback
        self.threshold_percentile = threshold_percentile
        self._name = name
        
        # 加载指标数据
        self._indicator_data: Optional[pd.Series] = None
        self._extreme_dates: List[pd.Timestamp] = []
        self._load_indicator()
        self._detect_extremes()
    
    def _load_indicator(self):
        """加载指标数据"""
        if not Path(self.indicator_file).exists():
            raise FileNotFoundError(f"Indicator file not found: {self.indicator_file}")
        
        df = pd.read_csv(self.indicator_file, index_col=0, parse_dates=True)
        
        if self.column not in df.columns:
            raise ValueError(f"Column '{self.column}' not found")
        
        self._indicator_data = df[self.column].ffill()
    
    def _detect_extremes(self):
        """检测极端值日期"""
        if self._indicator_data is None:
            return
        
        data = self._indicator_data.dropna()
        
        # 计算滚动极值
        if self.extreme_type == 'low':
            rolling_min = data.rolling(self.lookback, center=True).min()
            is_extreme = data == rolling_min
        else:
            rolling_max = data.rolling(self.lookback, center=True).max()
            is_extreme = data == rolling_max
        
        # 筛选符合百分位阈值的极端值
        if self.extreme_type == 'low':
            threshold = np.percentile(data.dropna(), self.threshold_percentile)
            is_extreme = is_extreme & (data <= threshold)
        else:
            threshold = np.percentile(data.dropna(), 100 - self.threshold_percentile)
            is_extreme = is_extreme & (data >= threshold)
        
        self._extreme_dates = list(data[is_extreme].index)
    
    def is_extreme(self, date) -> bool:
        """判断指定日期是否为极端值"""
        if HAS_HIKYUU and isinstance(date, Datetime):
            dt_str = str(date)[:8]
            target_date = pd.Timestamp(dt_str)
        else:
            target_date = pd.Timestamp(date)
        
        # 检查是否在极端日期列表中（允许一定误差）
        for ext_date in self._extreme_dates:
            if abs((target_date - ext_date).days) <= 1:
                return True
        return False
    
    def should_buy(self, date) -> bool:
        """极端低点时买入"""
        if self.extreme_type == 'low':
            return self.is_extreme(date)
        return False
    
    def should_sell(self, date) -> bool:
        """极端高点时卖出"""
        if self.extreme_type == 'high':
            return self.is_extreme(date)
        return False
    
    def get_extreme_dates(self) -> List[pd.Timestamp]:
        """获取所有极端值日期"""
        return self._extreme_dates
    
    def _calculate(self, kdata):
        """hikyuu 回调：计算极端信号"""
        if not HAS_HIKYUU or kdata is None:
            return
        
        total = kdata.size()
        
        for i in range(total):
            k = kdata[i]
            if self.should_buy(k.datetime):
                self._addBuySignal(k.datetime)
            if self.should_sell(k.datetime):
                self._addSellSignal(k.datetime)
    
    def _clone(self):
        """hikyuu 回调：克隆对象"""
        p = ExtremeSignal(
            indicator_file=self.indicator_file,
            column=self.column,
            extreme_type=self.extreme_type,
            lookback=self.lookback,
            threshold_percentile=self.threshold_percentile,
            name=self._name
        )
        return p
    
    def __repr__(self):
        return (f"{self._name}(file={self.indicator_file}, "
                f"col={self.column}, type={self.extreme_type}, "
                f"lookback={self.lookback})")


def SG_Indicator(
    indicator_file: str,
    column: str,
    buy_threshold: float,
    sell_threshold: float,
    signal_type: str = 'contrarian',
    name: str = 'SG_Indicator'
) -> IndicatorSignal:
    """
    创建基于指标的信号组件
    
    Parameters
    ----------
    indicator_file : str
        指标 CSV 文件路径
    column : str
        指标列名
    buy_threshold : float
        买入阈值
    sell_threshold : float
        卖出阈值
    signal_type : str
        信号类型：'contrarian' 或 'momentum'
    name : str
        组件名称
    
    Returns
    -------
    IndicatorSignal
    """
    return IndicatorSignal(
        indicator_file=indicator_file,
        column=column,
        buy_threshold=buy_threshold,
        sell_threshold=sell_threshold,
        signal_type=signal_type,
        name=name
    )


def SG_ERP(
    indicator_file: str = 'data/monthly/valuation.csv',
    column: str = 'HS300_ERP',
    buy_threshold: float = 0.03,
    sell_threshold: float = 0.01
) -> IndicatorSignal:
    """
    创建 ERP 信号组件
    
    ERP > buy_threshold 时买入（股票有吸引力）
    ERP < sell_threshold 时卖出（股票缺乏吸引力）
    
    使用 momentum 类型，因为 ERP 越高越看多
    """
    return SG_Indicator(
        indicator_file=indicator_file,
        column=column,
        buy_threshold=buy_threshold,
        sell_threshold=sell_threshold,
        signal_type='momentum',
        name='SG_ERP'
    )


def SG_MA50(
    indicator_file: str = 'data/weekly/market_breadth.csv',
    column: str = 'Above_MA50_Ratio',
    buy_threshold: float = 0.15,
    sell_threshold: float = 0.85
) -> IndicatorSignal:
    """
    创建 MA50 占比信号组件
    
    MA50 占比 < buy_threshold 时买入（市场极度悲观，可能是底部）
    MA50 占比 > sell_threshold 时卖出（市场极度乐观，可能是顶部）
    
    使用 contrarian 类型
    """
    return SG_Indicator(
        indicator_file=indicator_file,
        column=column,
        buy_threshold=buy_threshold,
        sell_threshold=sell_threshold,
        signal_type='contrarian',
        name='SG_MA50'
    )


def SG_Basis(
    indicator_file: str = 'data/weekly/futures_basis.csv',
    column: str = 'IC_Basis',
    buy_threshold: float = 50.0,
    sell_threshold: float = -20.0
) -> IndicatorSignal:
    """
    创建期货基差信号组件
    
    基差 > buy_threshold 时买入（深度贴水，有安全边际）
    基差 < sell_threshold 时卖出（升水，无安全边际）
    
    使用 momentum 类型，因为贴水越大越看多
    """
    return SG_Indicator(
        indicator_file=indicator_file,
        column=column,
        buy_threshold=buy_threshold,
        sell_threshold=sell_threshold,
        signal_type='momentum',
        name='SG_Basis'
    )


def SG_Extreme(
    indicator_file: str,
    column: str,
    extreme_type: str = 'low',
    lookback: int = 20,
    threshold_percentile: float = 5.0,
    name: str = 'SG_Extreme'
) -> ExtremeSignal:
    """
    创建极端信号组件
    
    Parameters
    ----------
    indicator_file : str
        指标 CSV 文件路径
    column : str
        指标列名
    extreme_type : str
        极端类型：'low' 或 'high'
    lookback : int
        回看周期
    threshold_percentile : float
        极端值百分位阈值
    name : str
        组件名称
    
    Returns
    -------
    ExtremeSignal
    """
    return ExtremeSignal(
        indicator_file=indicator_file,
        column=column,
        extreme_type=extreme_type,
        lookback=lookback,
        threshold_percentile=threshold_percentile,
        name=name
    )

