"""
基于指标的市场环境判定组件 (EV)

用于月度层面的市场环境判定，决定是否允许交易

hikyuu Environment 组件：
- 返回 True 时允许交易
- 返回 False 时禁止交易
"""

import sys
from pathlib import Path
from typing import Optional, Dict, Any, Callable
import pandas as pd
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

try:
    from hikyuu import (
        EnvironmentBase, crtEV, Datetime, KData, Query
    )
    HAS_HIKYUU = True
except ImportError:
    HAS_HIKYUU = False
    # 创建占位类
    class EnvironmentBase:
        pass


__all__ = [
    'IndicatorEnvironment',
    'EV_Indicator',
    'EV_ERP',
    'EV_Margin',
]


class IndicatorEnvironment(EnvironmentBase):
    """
    基于外部指标的市场环境判定
    
    从 CSV 文件加载指标，根据阈值判断市场环境
    """
    
    def __init__(
        self,
        indicator_file: str,
        column: str,
        threshold: float,
        direction: str = 'above',  # 'above' 或 'below'
        name: str = 'EV_Indicator'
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
    
    def _get_indicator_value(self, date: 'Datetime') -> Optional[float]:
        """获取指定日期的指标值（使用最近的可用值）"""
        if self._indicator_data is None:
            return None
        
        # 转换 hikyuu Datetime 为 pandas Timestamp
        if HAS_HIKYUU and isinstance(date, Datetime):
            dt_str = str(date)[:8]  # YYYYMMDD
            target_date = pd.Timestamp(dt_str)
        else:
            target_date = pd.Timestamp(date)
        
        # 找到最近的可用值
        valid_dates = self._indicator_data.index[self._indicator_data.index <= target_date]
        if len(valid_dates) == 0:
            return None
        
        return self._indicator_data.loc[valid_dates[-1]]
    
    def _is_valid(self, date: 'Datetime') -> bool:
        """判断指定日期的市场环境是否有效"""
        value = self._get_indicator_value(date)
        
        if value is None or np.isnan(value):
            return False
        
        if self.direction == 'above':
            return value > self.threshold
        else:
            return value < self.threshold
    
    def _calculate(self):
        """hikyuu 回调：计算环境有效性"""
        # 从交易对象获取 KData
        if not HAS_HIKYUU or not hasattr(self, 'to') or self.to is None:
            return
        
        kdata = self.to.getKData()
        total = kdata.size()
        
        # 遍历每个 K 线，判断环境是否有效
        for i in range(total):
            k = kdata[i]
            if self._is_valid(k.datetime):
                self._addValid(k.datetime)
    
    def _clone(self):
        """hikyuu 回调：克隆对象"""
        p = IndicatorEnvironment(
            indicator_file=self.indicator_file,
            column=self.column,
            threshold=self.threshold,
            direction=self.direction,
            name=self._name
        )
        return p
    
    def is_valid(self, date) -> bool:
        """
        判断市场环境是否有效
        
        Parameters
        ----------
        date : Datetime or str
            日期
        
        Returns
        -------
        bool
            True 表示环境有效，允许交易
        """
        return self._is_valid(date)
    
    def get_value(self, date) -> Optional[float]:
        """获取指定日期的指标值"""
        return self._get_indicator_value(date)
    
    def __repr__(self):
        return (f"{self._name}(file={self.indicator_file}, "
                f"col={self.column}, threshold={self.threshold}, "
                f"direction={self.direction})")


def EV_Indicator(
    indicator_file: str,
    column: str,
    threshold: float,
    direction: str = 'above',
    name: str = 'EV_Indicator'
) -> IndicatorEnvironment:
    """
    创建基于指标的环境判定组件
    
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
    IndicatorEnvironment
    
    Example
    -------
    >>> ev = EV_Indicator(
    ...     'data/monthly/valuation.csv',
    ...     'HS300_ERP',
    ...     threshold=0.02,
    ...     direction='above',
    ...     name='EV_ERP'
    ... )
    >>> ev.is_valid('2020-03-20')
    True
    """
    return IndicatorEnvironment(
        indicator_file=indicator_file,
        column=column,
        threshold=threshold,
        direction=direction,
        name=name
    )


def EV_ERP(
    indicator_file: str = 'data/monthly/valuation.csv',
    column: str = 'HS300_ERP',
    threshold: float = 0.02
) -> IndicatorEnvironment:
    """
    创建 ERP 环境判定组件
    
    ERP > threshold 时市场环境有效（股票有吸引力）
    
    Parameters
    ----------
    indicator_file : str
        估值指标文件路径
    column : str
        ERP 列名
    threshold : float
        ERP 阈值
    
    Returns
    -------
    IndicatorEnvironment
    """
    return EV_Indicator(
        indicator_file=indicator_file,
        column=column,
        threshold=threshold,
        direction='above',
        name='EV_ERP'
    )


def EV_Margin(
    indicator_file: str = 'data/monthly/margin.csv',
    column: str = 'Margin_CircMV_Ratio',
    threshold: float = 0.025
) -> IndicatorEnvironment:
    """
    创建融资余额占比环境判定组件
    
    融资余额/流通市值 < threshold 时市场环境有效（杠杆不过高）
    
    Parameters
    ----------
    indicator_file : str
        杠杆指标文件路径
    column : str
        融资余额占比列名
    threshold : float
        阈值
    
    Returns
    -------
    IndicatorEnvironment
    """
    return EV_Indicator(
        indicator_file=indicator_file,
        column=column,
        threshold=threshold,
        direction='below',
        name='EV_Margin'
    )


class CompositeEnvironment(EnvironmentBase):
    """
    组合环境判定：多个 EV 组件的 AND/OR 组合
    """
    
    def __init__(
        self,
        environments: list,
        logic: str = 'AND',  # 'AND' 或 'OR'
        name: str = 'EV_Composite'
    ):
        """
        Parameters
        ----------
        environments : list
            环境组件列表
        logic : str
            组合逻辑：'AND' 或 'OR'
        name : str
            组件名称
        """
        if HAS_HIKYUU:
            super().__init__(name)
        
        self.environments = environments
        self.logic = logic.upper()
        self._name = name
    
    def _calculate(self):
        """hikyuu 回调：计算组合环境有效性"""
        # 先计算所有子环境
        for ev in self.environments:
            if hasattr(ev, '_calculate'):
                ev._calculate()
        
        # 从交易对象获取 KData
        if not HAS_HIKYUU or not hasattr(self, 'to') or self.to is None:
            return
        
        kdata = self.to.getKData()
        total = kdata.size()
        
        # 遍历每个 K 线，判断组合环境是否有效
        for i in range(total):
            k = kdata[i]
            if self.is_valid(k.datetime):
                self._addValid(k.datetime)
    
    def _clone(self):
        """hikyuu 回调：克隆对象"""
        cloned_envs = [ev.clone() if hasattr(ev, 'clone') else ev for ev in self.environments]
        p = CompositeEnvironment(
            environments=cloned_envs,
            logic=self.logic,
            name=self._name
        )
        return p
    
    def is_valid(self, date) -> bool:
        """判断组合环境是否有效"""
        results = [ev.is_valid(date) for ev in self.environments]
        
        if self.logic == 'AND':
            return all(results)
        else:  # OR
            return any(results)
    
    def __repr__(self):
        env_names = [str(ev) for ev in self.environments]
        return f"CompositeEnvironment({self.logic}, {env_names})"


def EV_And(*environments) -> CompositeEnvironment:
    """创建 AND 组合环境"""
    return CompositeEnvironment(list(environments), logic='AND', name='EV_And')


def EV_Or(*environments) -> CompositeEnvironment:
    """创建 OR 组合环境"""
    return CompositeEnvironment(list(environments), logic='OR', name='EV_Or')

