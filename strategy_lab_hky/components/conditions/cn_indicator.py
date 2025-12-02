"""
基于指标的系统有效条件组件 (CN)

用于周度层面的系统有效条件判定

hikyuu Condition 组件：
- 返回 True 时系统有效，允许产生信号
- 返回 False 时系统无效，忽略信号
"""

import sys
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
import pandas as pd
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

try:
    from hikyuu import (
        ConditionBase, crtCN, Datetime, KData, Query
    )
    HAS_HIKYUU = True
except ImportError:
    HAS_HIKYUU = False
    class ConditionBase:
        pass


__all__ = [
    'IndicatorCondition',
    'CN_Indicator',
    'CN_MA50',
    'CN_PCR',
    'CN_Basis',
    'CN_Range',
    'CN_And',
    'CN_Or',
]


class IndicatorCondition(ConditionBase):
    """
    基于外部指标的系统有效条件
    
    从 CSV 文件加载指标，根据阈值判断系统是否有效
    """
    
    def __init__(
        self,
        indicator_file: str,
        column: str,
        threshold: float,
        direction: str = 'below',  # 'above' 或 'below'
        name: str = 'CN_Indicator'
    ):
        """
        Parameters
        ----------
        indicator_file : str
            指标 CSV 文件路径
        column : str
            指标列名
        threshold : float
            阈值
        direction : str
            方向：'above' 表示指标 > 阈值时有效，'below' 表示指标 < 阈值时有效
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
            raise ValueError(f"Column '{self.column}' not found. "
                           f"Available: {list(df.columns)}")
        
        self._indicator_data = df[self.column].ffill()
    
    def _get_indicator_value(self, date) -> Optional[float]:
        """获取指定日期的指标值（使用最近的可用值）"""
        if self._indicator_data is None:
            return None
        
        # 转换日期
        if HAS_HIKYUU and isinstance(date, Datetime):
            dt_str = str(date)[:8]
            target_date = pd.Timestamp(dt_str)
        else:
            target_date = pd.Timestamp(date)
        
        # 找到最近的可用值
        valid_dates = self._indicator_data.index[self._indicator_data.index <= target_date]
        if len(valid_dates) == 0:
            return None
        
        return self._indicator_data.loc[valid_dates[-1]]
    
    def _is_valid(self, date) -> bool:
        """判断指定日期的系统是否有效"""
        value = self._get_indicator_value(date)
        
        if value is None or np.isnan(value):
            return False
        
        if self.direction == 'above':
            return value > self.threshold
        else:
            return value < self.threshold
    
    def is_valid(self, date) -> bool:
        """
        判断系统是否有效
        
        Parameters
        ----------
        date : Datetime or str
            日期
        
        Returns
        -------
        bool
            True 表示系统有效
        """
        return self._is_valid(date)
    
    def get_value(self, date) -> Optional[float]:
        """获取指定日期的指标值"""
        return self._get_indicator_value(date)
    
    def _calculate(self):
        """hikyuu 回调：计算系统有效性"""
        # 从交易对象获取 KData
        if not HAS_HIKYUU or not hasattr(self, 'to') or self.to is None:
            return
        
        kdata = self.to.getKData()
        total = kdata.size()
        
        # 遍历每个 K 线，判断系统是否有效
        for i in range(total):
            k = kdata[i]
            if self._is_valid(k.datetime):
                self._addValid(k.datetime)
    
    def _clone(self):
        """hikyuu 回调：克隆对象"""
        p = IndicatorCondition(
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


class RangeCondition(ConditionBase):
    """
    基于指标范围的系统有效条件
    
    指标值在 [low, high] 范围内时系统有效
    """
    
    def __init__(
        self,
        indicator_file: str,
        column: str,
        low_threshold: float,
        high_threshold: float,
        name: str = 'CN_Range'
    ):
        """
        Parameters
        ----------
        indicator_file : str
            指标 CSV 文件路径
        column : str
            指标列名
        low_threshold : float
            下限阈值
        high_threshold : float
            上限阈值
        name : str
            组件名称
        """
        if HAS_HIKYUU:
            super().__init__(name)
        
        self.indicator_file = indicator_file
        self.column = column
        self.low_threshold = low_threshold
        self.high_threshold = high_threshold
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
    
    def is_valid(self, date) -> bool:
        """判断系统是否有效：指标在范围内"""
        value = self._get_indicator_value(date)
        
        if value is None or np.isnan(value):
            return False
        
        return self.low_threshold <= value <= self.high_threshold
    
    def get_value(self, date) -> Optional[float]:
        """获取指定日期的指标值"""
        return self._get_indicator_value(date)
    
    def _calculate(self):
        """hikyuu 回调：计算系统有效性"""
        # 从交易对象获取 KData
        if not HAS_HIKYUU or not hasattr(self, 'to') or self.to is None:
            return
        
        kdata = self.to.getKData()
        total = kdata.size()
        
        # 遍历每个 K 线，判断系统是否有效
        for i in range(total):
            k = kdata[i]
            if self.is_valid(k.datetime):
                self._addValid(k.datetime)
    
    def _clone(self):
        """hikyuu 回调：克隆对象"""
        p = RangeCondition(
            indicator_file=self.indicator_file,
            column=self.column,
            low_threshold=self.low_threshold,
            high_threshold=self.high_threshold,
            name=self._name
        )
        return p
    
    def __repr__(self):
        return (f"{self._name}(file={self.indicator_file}, "
                f"col={self.column}, range=[{self.low_threshold}, {self.high_threshold}])")


def CN_Indicator(
    indicator_file: str,
    column: str,
    threshold: float,
    direction: str = 'below',
    name: str = 'CN_Indicator'
) -> IndicatorCondition:
    """
    创建基于指标的条件组件
    
    Parameters
    ----------
    indicator_file : str
        指标 CSV 文件路径
    column : str
        指标列名
    threshold : float
        阈值
    direction : str
        方向：'above' 或 'below'
    name : str
        组件名称
    
    Returns
    -------
    IndicatorCondition
    """
    return IndicatorCondition(
        indicator_file=indicator_file,
        column=column,
        threshold=threshold,
        direction=direction,
        name=name
    )


def CN_Range(
    indicator_file: str,
    column: str,
    low_threshold: float,
    high_threshold: float,
    name: str = 'CN_Range'
) -> RangeCondition:
    """
    创建基于范围的条件组件
    
    Parameters
    ----------
    indicator_file : str
        指标 CSV 文件路径
    column : str
        指标列名
    low_threshold : float
        下限阈值
    high_threshold : float
        上限阈值
    name : str
        组件名称
    
    Returns
    -------
    RangeCondition
    """
    return RangeCondition(
        indicator_file=indicator_file,
        column=column,
        low_threshold=low_threshold,
        high_threshold=high_threshold,
        name=name
    )


def CN_MA50(
    indicator_file: str = 'data/weekly/market_breadth.csv',
    column: str = 'Above_MA50_Ratio',
    low_threshold: float = 0.15,
    high_threshold: float = 0.85
) -> RangeCondition:
    """
    创建 MA50 占比条件组件
    
    MA50 占比在 [low, high] 范围内时系统有效
    - 过低（< 15%）：市场极度悲观，可能是底部
    - 过高（> 85%）：市场极度乐观，可能是顶部
    - 中间区域：正常交易环境
    
    Parameters
    ----------
    indicator_file : str
        宽度指标文件路径
    column : str
        MA50 占比列名
    low_threshold : float
        下限阈值
    high_threshold : float
        上限阈值
    
    Returns
    -------
    RangeCondition
    """
    return CN_Range(
        indicator_file=indicator_file,
        column=column,
        low_threshold=low_threshold,
        high_threshold=high_threshold,
        name='CN_MA50'
    )


def CN_PCR(
    indicator_file: str = 'data/weekly/pcr_weekly.csv',
    column: str = 'PCR_OI',
    threshold: float = 1.0,
    direction: str = 'below'
) -> IndicatorCondition:
    """
    创建 PCR 条件组件
    
    PCR < threshold 时系统有效（看涨期权活跃）
    
    Parameters
    ----------
    indicator_file : str
        PCR 指标文件路径
    column : str
        PCR 列名
    threshold : float
        阈值
    direction : str
        方向
    
    Returns
    -------
    IndicatorCondition
    """
    return CN_Indicator(
        indicator_file=indicator_file,
        column=column,
        threshold=threshold,
        direction=direction,
        name='CN_PCR'
    )


def CN_Basis(
    indicator_file: str = 'data/weekly/futures_basis.csv',
    column: str = 'IC_Basis',
    threshold: float = 50.0,
    direction: str = 'above'
) -> IndicatorCondition:
    """
    创建期货基差条件组件
    
    基差 > threshold 时系统有效（贴水较大，有安全边际）
    
    Parameters
    ----------
    indicator_file : str
        基差指标文件路径
    column : str
        基差列名
    threshold : float
        阈值
    direction : str
        方向
    
    Returns
    -------
    IndicatorCondition
    """
    return CN_Indicator(
        indicator_file=indicator_file,
        column=column,
        threshold=threshold,
        direction=direction,
        name='CN_Basis'
    )


class CompositeCondition(ConditionBase):
    """
    组合条件：多个 CN 组件的 AND/OR 组合
    """
    
    def __init__(
        self,
        conditions: list,
        logic: str = 'AND',
        name: str = 'CN_Composite'
    ):
        """
        Parameters
        ----------
        conditions : list
            条件组件列表
        logic : str
            组合逻辑：'AND' 或 'OR'
        name : str
            组件名称
        """
        if HAS_HIKYUU:
            super().__init__(name)
        
        self.conditions = conditions
        self.logic = logic.upper()
        self._name = name
    
    def _calculate(self):
        """hikyuu 回调：计算组合条件有效性"""
        # 先计算所有子条件
        for cn in self.conditions:
            if hasattr(cn, '_calculate'):
                cn._calculate()
        
        # 从交易对象获取 KData
        if not HAS_HIKYUU or not hasattr(self, 'to') or self.to is None:
            return
        
        kdata = self.to.getKData()
        total = kdata.size()
        
        # 遍历每个 K 线，判断组合条件是否有效
        for i in range(total):
            k = kdata[i]
            if self.is_valid(k.datetime):
                self._addValid(k.datetime)
    
    def _clone(self):
        """hikyuu 回调：克隆对象"""
        cloned_conditions = [cn.clone() if hasattr(cn, 'clone') else cn for cn in self.conditions]
        p = CompositeCondition(
            conditions=cloned_conditions,
            logic=self.logic,
            name=self._name
        )
        return p
    
    def is_valid(self, date) -> bool:
        """判断组合条件是否有效"""
        results = [cn.is_valid(date) for cn in self.conditions]
        
        if self.logic == 'AND':
            return all(results)
        else:  # OR
            return any(results)
    
    def __repr__(self):
        cn_names = [str(cn) for cn in self.conditions]
        return f"CompositeCondition({self.logic}, {cn_names})"


def CN_And(*conditions) -> CompositeCondition:
    """创建 AND 组合条件"""
    return CompositeCondition(list(conditions), logic='AND', name='CN_And')


def CN_Or(*conditions) -> CompositeCondition:
    """创建 OR 组合条件"""
    return CompositeCondition(list(conditions), logic='OR', name='CN_Or')

