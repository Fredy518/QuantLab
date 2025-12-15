"""
基于指标的止损/止盈组件 (ST/TP)

用于控制出场时机，实现入场/出场解耦

hikyuu Stoploss/TakeProfit 组件：
- 返回止损/止盈价格
- 或返回是否应该出场的信号
"""

from pathlib import Path
from typing import Optional, Dict, Any
import logging
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

try:
    from hikyuu import (
        StoplossBase, ProfitGoalBase, Datetime, KData
    )
    HAS_HIKYUU = True
except ImportError:
    HAS_HIKYUU = False
    class StoplossBase:
        pass
    class ProfitGoalBase:
        pass


__all__ = [
    'IndicatorStoploss',
    'ST_Indicator',
    'ST_MA50',
    'ST_Basis',
    'ST_Volatility',
    'IndicatorTakeProfit',
    'TP_Indicator',
    'TP_ERP',
]


class IndicatorStoploss(StoplossBase):
    """
    基于指标的止损组件
    
    当指标满足特定条件时触发止损出场
    """
    
    def __init__(
        self,
        indicator_file: str,
        column: str,
        threshold: float,
        direction: str = 'above',  # 'above' 或 'below'
        name: str = 'ST_Indicator'
    ):
        """
        Parameters
        ----------
        indicator_file : str
            指标 CSV 文件路径
        column : str
            指标列名
        threshold : float
            止损阈值
        direction : str
            方向：'above' 表示指标 > 阈值时止损，'below' 表示指标 < 阈值时止损
        name : str
            组件名称
        """
        if HAS_HIKYUU:
            super().__init__(name)
        
        self.indicator_file = indicator_file
        self.column = column
        self.threshold = threshold
        self.direction = direction
        self._name = name
        
        # 加载指标数据
        self._indicator_data: Optional[pd.Series] = None
        self._load_indicator()
    
    def _load_indicator(self):
        """加载指标数据"""
        if not Path(self.indicator_file).exists():
            raise FileNotFoundError(f"Indicator file not found: {self.indicator_file}")
        
        df = pd.read_csv(self.indicator_file, index_col=0, parse_dates=True)
        
        if self.column not in df.columns:
            raise ValueError(f"Column '{self.column}' not found")
        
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
    
    def should_stop(self, date) -> bool:
        """
        判断是否应该止损
        
        Parameters
        ----------
        date : Datetime or str
            日期
        
        Returns
        -------
        bool
            True 表示应该止损出场
        """
        value = self._get_indicator_value(date)
        
        if value is None or np.isnan(value):
            return False
        
        if self.direction == 'above':
            return value > self.threshold
        else:
            return value < self.threshold
    
    def get_value(self, date) -> Optional[float]:
        """获取指定日期的指标值"""
        return self._get_indicator_value(date)
    
    def _calculate(self):
        """hikyuu 回调：计算止损价格"""
        # 对于基于指标的止损，_calculate 可以为空
        # 实际的止损价格通过 getPrice() 方法返回
        pass
    
    def getPrice(self, datetime, price):
        """
        hikyuu 回调：获取止损价格
        
        Parameters
        ----------
        datetime : Datetime
            日期
        price : float
            买入价格
        
        Returns
        -------
        float
            止损价格，如果不需要止损则返回 constant.null_price
        """
        # 如果应该止损，直接返回买入价格（立即止损）
        # 避免遍历 KData，直接使用传入的 price 参数
        if self.should_stop(datetime):
            return price
        
        # 不需要止损，返回 null_price
        if HAS_HIKYUU:
            try:
                from hikyuu import constant
                return constant.null_price
            except ImportError as e:
                logger.debug(f"Failed to import hikyuu constant for stoploss: {e}")
        
        # 降级处理：返回一个很大的负数表示无止损
        return -1e10
    
    def _clone(self):
        """hikyuu 回调：克隆对象"""
        p = IndicatorStoploss(
            indicator_file=self.indicator_file,
            column=self.column,
            threshold=self.threshold,
            direction=self.direction,
            name=self._name
        )
        return p
    
    def __repr__(self):
        return (f"{self._name}(file={self.indicator_file}, "
                f"col={self.column}, threshold={self.threshold}, "
                f"direction={self.direction})")


class IndicatorTakeProfit(ProfitGoalBase):
    """
    基于指标的止盈组件
    
    当指标满足特定条件时触发止盈出场
    """
    
    def __init__(
        self,
        indicator_file: str,
        column: str,
        threshold: float,
        direction: str = 'below',  # 'above' 或 'below'
        name: str = 'TP_Indicator'
    ):
        """
        Parameters
        ----------
        indicator_file : str
            指标 CSV 文件路径
        column : str
            指标列名
        threshold : float
            止盈阈值
        direction : str
            方向：'above' 表示指标 > 阈值时止盈，'below' 表示指标 < 阈值时止盈
        name : str
            组件名称
        """
        if HAS_HIKYUU:
            super().__init__(name)
        
        self.indicator_file = indicator_file
        self.column = column
        self.threshold = threshold
        self.direction = direction
        self._name = name
        
        # 加载指标数据
        self._indicator_data: Optional[pd.Series] = None
        self._load_indicator()
    
    def _load_indicator(self):
        """加载指标数据"""
        if not Path(self.indicator_file).exists():
            raise FileNotFoundError(f"Indicator file not found: {self.indicator_file}")
        
        df = pd.read_csv(self.indicator_file, index_col=0, parse_dates=True)
        
        if self.column not in df.columns:
            raise ValueError(f"Column '{self.column}' not found")
        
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
    
    def should_take_profit(self, date) -> bool:
        """
        判断是否应该止盈
        
        Parameters
        ----------
        date : Datetime or str
            日期
        
        Returns
        -------
        bool
            True 表示应该止盈出场
        """
        value = self._get_indicator_value(date)
        
        if value is None or np.isnan(value):
            return False
        
        if self.direction == 'above':
            return value > self.threshold
        else:
            return value < self.threshold
    
    def get_value(self, date) -> Optional[float]:
        """获取指定日期的指标值"""
        return self._get_indicator_value(date)
    
    def _calculate(self):
        """hikyuu 回调：计算止盈价格"""
        # 对于基于指标的止盈，_calculate 可以为空
        # 实际的止盈价格通过 getGoal() 方法返回
        pass
    
    def getGoal(self, datetime, price):
        """
        hikyuu 回调：获取止盈目标价格
        
        hikyuu 语义（重要）：
        - 返回 constant.null_price: 未限定目标，继续持有
        - 返回 0.0: 触发止盈信号，需要卖出（这是信号层面的"卖出"指令，不是以 0 价格卖出）
        - 返回其他正数价格: 目标价格（当价格达到此目标时卖出）
        
        注意：返回 0.0 时，hikyuu 框架会以当前市场价格执行卖出，不会以 0 价格成交。
        这是 hikyuu 的设计：0 作为特殊信号值表示"立即卖出"，而非实际成交价格。
        
        Parameters
        ----------
        datetime : Datetime
            买入日期
        price : float
            买入价格
        
        Returns
        -------
        float
            止盈目标价格
        """
        # 如果应该止盈，返回 0.0 表示触发卖出信号
        # hikyuu 框架会将 0.0 解释为"立即卖出"信号，以当前市场价格执行
        if self.should_take_profit(datetime):
            return 0.0
        
        # 不需要止盈，返回 null_price 表示未限定目标
        if HAS_HIKYUU:
            try:
                from hikyuu import constant
                return constant.null_price
            except ImportError as e:
                logger.debug(f"Failed to import hikyuu constant for takeprofit: {e}")
        
        # 降级处理：返回一个很大的数表示无止盈目标
        return 1e10
    
    def _clone(self):
        """hikyuu 回调：克隆对象"""
        p = IndicatorTakeProfit(
            indicator_file=self.indicator_file,
            column=self.column,
            threshold=self.threshold,
            direction=self.direction,
            name=self._name
        )
        return p
    
    def __repr__(self):
        return (f"{self._name}(file={self.indicator_file}, "
                f"col={self.column}, threshold={self.threshold}, "
                f"direction={self.direction})")


def ST_Indicator(
    indicator_file: str,
    column: str,
    threshold: float,
    direction: str = 'above',
    name: str = 'ST_Indicator'
) -> IndicatorStoploss:
    """
    创建基于指标的止损组件
    
    Parameters
    ----------
    indicator_file : str
        指标 CSV 文件路径
    column : str
        指标列名
    threshold : float
        止损阈值
    direction : str
        方向：'above' 或 'below'
    name : str
        组件名称
    
    Returns
    -------
    IndicatorStoploss
    """
    return IndicatorStoploss(
        indicator_file=indicator_file,
        column=column,
        threshold=threshold,
        direction=direction,
        name=name
    )


def ST_MA50(
    indicator_file: str = 'data/feature_store/weekly/market_breadth.csv',
    column: str = 'Above_MA50_Ratio',
    threshold: float = 0.90
) -> IndicatorStoploss:
    """
    创建 MA50 占比止损组件
    
    MA50 占比 > threshold 时止损（市场过热）
    
    Parameters
    ----------
    indicator_file : str
        宽度指标文件路径
    column : str
        MA50 占比列名
    threshold : float
        止损阈值
    
    Returns
    -------
    IndicatorStoploss
    """
    return ST_Indicator(
        indicator_file=indicator_file,
        column=column,
        threshold=threshold,
        direction='above',
        name='ST_MA50'
    )


def ST_Basis(
    indicator_file: str = 'data/feature_store/weekly/futures_basis.csv',
    column: str = 'IC_Basis',
    threshold: float = -30.0
) -> IndicatorStoploss:
    """
    创建期货基差止损组件
    
    基差 < threshold 时止损（升水过大，无安全边际）
    
    Parameters
    ----------
    indicator_file : str
        基差指标文件路径
    column : str
        基差列名
    threshold : float
        止损阈值
    
    Returns
    -------
    IndicatorStoploss
    """
    return ST_Indicator(
        indicator_file=indicator_file,
        column=column,
        threshold=threshold,
        direction='below',
        name='ST_Basis'
    )


def ST_Volatility(
    indicator_file: str,
    column: str,
    threshold: float,
    name: str = 'ST_Volatility'
) -> IndicatorStoploss:
    """
    创建波动率止损组件
    
    波动率 > threshold 时止损（市场波动过大）
    
    Parameters
    ----------
    indicator_file : str
        波动率指标文件路径
    column : str
        波动率列名
    threshold : float
        止损阈值
    name : str
        组件名称
    
    Returns
    -------
    IndicatorStoploss
    """
    return ST_Indicator(
        indicator_file=indicator_file,
        column=column,
        threshold=threshold,
        direction='above',
        name=name
    )


def TP_Indicator(
    indicator_file: str,
    column: str,
    threshold: float,
    direction: str = 'below',
    name: str = 'TP_Indicator'
) -> IndicatorTakeProfit:
    """
    创建基于指标的止盈组件
    
    Parameters
    ----------
    indicator_file : str
        指标 CSV 文件路径
    column : str
        指标列名
    threshold : float
        止盈阈值
    direction : str
        方向：'above' 或 'below'
    name : str
        组件名称
    
    Returns
    -------
    IndicatorTakeProfit
    """
    return IndicatorTakeProfit(
        indicator_file=indicator_file,
        column=column,
        threshold=threshold,
        direction=direction,
        name=name
    )


def TP_ERP(
    indicator_file: str = 'data/feature_store/monthly/valuation.csv',
    column: str = 'HS300_ERP',
    threshold: float = 0.01
) -> IndicatorTakeProfit:
    """
    创建 ERP 止盈组件
    
    ERP < threshold 时止盈（股票吸引力下降）
    
    Parameters
    ----------
    indicator_file : str
        估值指标文件路径
    column : str
        ERP 列名
    threshold : float
        止盈阈值
    
    Returns
    -------
    IndicatorTakeProfit
    """
    return TP_Indicator(
        indicator_file=indicator_file,
        column=column,
        threshold=threshold,
        direction='below',
        name='TP_ERP'
    )


class CompositeStoploss(StoplossBase):
    """
    组合止损：多个止损条件的 OR 组合
    
    任一止损条件满足即触发止损
    """
    
    def __init__(
        self,
        stoplosses: list,
        name: str = 'ST_Composite'
    ):
        """
        Parameters
        ----------
        stoplosses : list
            止损组件列表
        name : str
            组件名称
        """
        if HAS_HIKYUU:
            super().__init__(name)
        
        self.stoplosses = stoplosses
        self._name = name
    
    def should_stop(self, date) -> bool:
        """判断是否应该止损（任一条件满足即可）"""
        return any(st.should_stop(date) for st in self.stoplosses)
    
    def get_triggered(self, date) -> list:
        """获取触发的止损组件列表"""
        return [st for st in self.stoplosses if st.should_stop(date)]
    
    def _calculate(self):
        """hikyuu 回调：计算组合止损"""
        # 计算所有子止损组件
        for st in self.stoplosses:
            if hasattr(st, '_calculate'):
                st._calculate()
    
    def _clone(self):
        """hikyuu 回调：克隆对象"""
        cloned_stoplosses = [st.clone() if hasattr(st, 'clone') else st for st in self.stoplosses]
        p = CompositeStoploss(
            stoplosses=cloned_stoplosses,
            name=self._name
        )
        return p
    
    def getPrice(self, datetime, price):
        """hikyuu 回调：获取组合止损价格"""
        # 如果任一子组件应该止损，返回买入价格（立即止损）
        if self.should_stop(datetime):
            return price
        
        # 不需要止损，返回 null_price
        if HAS_HIKYUU:
            try:
                from hikyuu import constant
                return constant.null_price
            except ImportError:
                pass
        return -1e10
    
    def __repr__(self):
        st_names = [str(st) for st in self.stoplosses]
        return f"CompositeStoploss({st_names})"


def ST_Or(*stoplosses) -> CompositeStoploss:
    """创建 OR 组合止损"""
    return CompositeStoploss(list(stoplosses), name='ST_Or')
