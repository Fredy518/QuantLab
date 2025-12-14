"""
资金管理组件 (MM)

用于控制仓位大小

hikyuu MoneyManager 组件：
- 返回应该买入的数量
- 控制仓位比例
"""

import sys
from pathlib import Path
from typing import Optional
import pandas as pd
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

try:
    from hikyuu import MoneyManagerBase, Datetime, KData
    HAS_HIKYUU = True
except ImportError:
    HAS_HIKYUU = False
    class MoneyManagerBase:
        pass


__all__ = [
    'FixedPositionMM',
    'IndicatorPositionMM',
    'MultiThresholdMM',
    'MM_Fixed',
    'MM_Indicator',
    'MM_MultiThreshold',
    'MM_ERP',
]


class FixedPositionMM(MoneyManagerBase):
    """
    固定仓位资金管理
    
    始终使用固定比例的资金
    """
    
    def __init__(
        self,
        position_ratio: float = 1.0,
        name: str = 'MM_Fixed'
    ):
        """
        Parameters
        ----------
        position_ratio : float
            仓位比例，0.0 - 1.0
        name : str
            组件名称
        """
        if HAS_HIKYUU:
            super().__init__(name)
        
        self.position_ratio = position_ratio
        self._name = name
    
    def get_position_ratio(self, date=None) -> float:
        """获取仓位比例"""
        return self.position_ratio
    
    def _getBuyNumber(self, datetime, stock, price, risk, part_from):
        """
        hikyuu 回调：获取应该买入的数量
        
        Parameters
        ----------
        datetime : Datetime
            买入日期
        stock : Stock
            买入股票
        price : float
            买入价格
        risk : float
            每股风险金额（当前价格 - 止损价格），由止损策略决定
        part_from : SystemPart
            信号来源
        
        Returns
        -------
        float
            应该买入的数量
        """
        if not HAS_HIKYUU:
            return 0
        
        # 通过 TradeManager 获取可用现金
        if hasattr(self, 'tm') and self.tm is not None:
            cash = self.tm.cash(datetime)
        else:
            # 降级处理：无法获取现金时返回 0
            return 0
        
        # 根据仓位比例计算买入金额
        buy_value = cash * self.position_ratio
        # 计算买入数量
        return buy_value / price if price > 0 else 0
    
    def _clone(self):
        """hikyuu 回调：克隆对象"""
        p = FixedPositionMM(
            position_ratio=self.position_ratio,
            name=self._name
        )
        return p
    
    def __repr__(self):
        return f"{self._name}(ratio={self.position_ratio})"


class IndicatorPositionMM(MoneyManagerBase):
    """
    基于指标的仓位管理
    
    根据指标值动态调整仓位
    """
    
    def __init__(
        self,
        indicator_file: str,
        column: str,
        min_position: float = 0.0,
        max_position: float = 1.0,
        low_threshold: float = None,
        high_threshold: float = None,
        signal_type: str = 'momentum',  # 'momentum' 或 'contrarian'
        name: str = 'MM_Indicator'
    ):
        """
        Parameters
        ----------
        indicator_file : str
            指标 CSV 文件路径
        column : str
            指标列名
        min_position : float
            最小仓位比例
        max_position : float
            最大仓位比例
        low_threshold : float, optional
            低阈值，低于此值时仓位最小/最大（取决于 signal_type）
        high_threshold : float, optional
            高阈值，高于此值时仓位最大/最小（取决于 signal_type）
        signal_type : str
            信号类型：'momentum'（指标越高仓位越高）或 'contrarian'（指标越高仓位越低）
        name : str
            组件名称
        """
        if HAS_HIKYUU:
            super().__init__(name)
        
        self.indicator_file = indicator_file
        self.column = column
        self.min_position = min_position
        self.max_position = max_position
        self.low_threshold = low_threshold
        self.high_threshold = high_threshold
        self.signal_type = signal_type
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
        
        # 自动设置阈值
        if self.low_threshold is None:
            self.low_threshold = self._indicator_data.quantile(0.2)
        if self.high_threshold is None:
            self.high_threshold = self._indicator_data.quantile(0.8)
    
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
    
    def get_position_ratio(self, date) -> float:
        """
        获取指定日期的仓位比例
        
        Parameters
        ----------
        date : Datetime or str
            日期
        
        Returns
        -------
        float
            仓位比例
        """
        value = self._get_indicator_value(date)
        
        if value is None or np.isnan(value):
            return self.min_position
        
        # 计算仓位比例（线性插值）
        if value <= self.low_threshold:
            ratio = 0.0
        elif value >= self.high_threshold:
            ratio = 1.0
        else:
            ratio = (value - self.low_threshold) / (self.high_threshold - self.low_threshold)
        
        # 根据信号类型调整
        if self.signal_type == 'contrarian':
            ratio = 1.0 - ratio
        
        # 映射到 [min_position, max_position]
        position = self.min_position + ratio * (self.max_position - self.min_position)
        
        return position
    
    def get_value(self, date) -> Optional[float]:
        """获取指定日期的指标值"""
        return self._get_indicator_value(date)
    
    def _getBuyNumber(self, datetime, stock, price, risk, part_from):
        """
        hikyuu 回调：获取应该买入的数量
        
        Parameters
        ----------
        datetime : Datetime
            买入日期
        stock : Stock
            买入股票
        price : float
            买入价格
        risk : float
            每股风险金额（当前价格 - 止损价格），由止损策略决定
        part_from : SystemPart
            信号来源
        
        Returns
        -------
        float
            应该买入的数量
        """
        if not HAS_HIKYUU:
            return 0
        
        # 通过 TradeManager 获取可用现金
        if hasattr(self, 'tm') and self.tm is not None:
            cash = self.tm.cash(datetime)
        else:
            # 降级处理：无法获取现金时返回 0
            return 0
        
        # 根据动态仓位比例计算买入金额
        position_ratio = self.get_position_ratio(datetime)
        buy_value = cash * position_ratio
        # 计算买入数量
        return buy_value / price if price > 0 else 0
    
    def _clone(self):
        """hikyuu 回调：克隆对象"""
        p = IndicatorPositionMM(
            indicator_file=self.indicator_file,
            column=self.column,
            min_position=self.min_position,
            max_position=self.max_position,
            low_threshold=self.low_threshold,
            high_threshold=self.high_threshold,
            signal_type=self.signal_type,
            name=self._name
        )
        return p
    
    def __repr__(self):
        return (f"{self._name}(file={self.indicator_file}, "
                f"col={self.column}, range=[{self.min_position}, {self.max_position}])")


# 注意：MM_Fixed 和 MM_Indicator 工厂函数定义在文件末尾，避免重复定义


class MultiThresholdMM(MoneyManagerBase):
    """
    多阈值渐进式仓位管理
    
    实现标准的渐进式仓位管理逻辑：
    - 支持多个阈值，将指标值分成多个区间
    - 每个区间对应一个仓位级别
    - 支持 momentum 和 contrarian 信号类型
    - contrarian 时反转仓位映射
    """
    
    def __init__(
        self,
        indicator_file: str,
        column: str,
        thresholds: list,
        positions: list,
        signal_type: str = 'momentum',
        name: str = 'MM_MultiThreshold'
    ):
        """
        Parameters
        ----------
        indicator_file : str
            指标 CSV 文件路径
        column : str
            指标列名
        thresholds : list
            阈值列表，用于划分指标区间（如 [1.5, 0.5, -0.5]）。
            内部会自动从高到低排序，无需手动排序。
        positions : list
            对应的仓位列表，长度 = len(thresholds) + 1（如 [0.8, 0.6, 0.4, 0.3]）。
            positions[i] 对应指标值 > thresholds[i] 时的仓位，
            positions[-1] 对应指标值 <= 所有阈值时的仓位。
        signal_type : str
            信号类型：'momentum' 或 'contrarian'
        name : str
            组件名称
        
        Note
        ----
        thresholds 和 positions[:-1] 会自动配对并按 threshold 从高到低排序，
        确保无论输入顺序如何，映射关系都正确。positions[-1] 始终作为兜底仓位。
        """
        if HAS_HIKYUU:
            super().__init__(name)
        
        self.indicator_file = indicator_file
        self.column = column
        self.signal_type = signal_type
        self._name = name
        
        # 验证参数
        if len(positions) != len(thresholds) + 1:
            raise ValueError(f"positions 长度必须等于 thresholds 长度 + 1. "
                           f"Got {len(positions)} positions for {len(thresholds)} thresholds")

        # 对 thresholds 和所有对应的 positions 一起排序，确保映射关系正确
        # 输入约定：
        #   - thresholds[i] 对应 positions[i]（指标 >= threshold[i] 时使用该仓位）
        #   - positions[-1] 始终是指标 < 所有阈值时的仓位（fallback）
        # 排序策略：
        #   1. 将 (threshold, position) 配对，从高到低排序 threshold
        #   2. positions[-1] 保持不变，作为末尾仓位
        
        # 创建 (threshold, position) 配对
        pairs = list(zip(thresholds, positions[:-1]))
        # 从高到低排序 thresholds
        sorted_pairs = sorted(pairs, key=lambda x: x[0], reverse=True)
        
        self.thresholds = [pair[0] for pair in sorted_pairs]
        sorted_positions = [pair[1] for pair in sorted_pairs]
        
        # 末尾仓位始终使用原始输入的 positions[-1]
        # 因为 positions[-1] 的语义是 "< 所有阈值时的仓位"
        self.positions = sorted_positions + [positions[-1]]
        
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
    
    def get_position_ratio(self, date) -> float:
        """
        根据指标值和阈值确定目标仓位
        
        实现标准的目标仓位计算逻辑
        
        Parameters
        ----------
        date : Datetime or str
            日期
        
        Returns
        -------
        float
            仓位比例
        """
        indicator_value = self._get_indicator_value(date)
        
        if indicator_value is None or np.isnan(indicator_value):
            # 无数据时返回中间仓位
            return self.positions[len(self.positions) // 2]
        
        # contrarian 时反转仓位映射
        if self.signal_type == 'contrarian':
            positions = self.positions[::-1]
        else:
            positions = self.positions

        # 从高到低遍历阈值
        for i, threshold in enumerate(self.thresholds):
            if indicator_value > threshold:
                return positions[i]

        # 如果指标值小于所有阈值，返回最后一个仓位
        return positions[-1]
    
    def get_value(self, date) -> Optional[float]:
        """获取指定日期的指标值"""
        return self._get_indicator_value(date)
    
    def _getBuyNumber(self, datetime, stock, price, risk, part_from):
        """hikyuu 回调：获取应该买入的数量"""
        if not HAS_HIKYUU:
            return 0
        
        if hasattr(self, 'tm') and self.tm is not None:
            cash = self.tm.cash(datetime)
        else:
            return 0
        
        position_ratio = self.get_position_ratio(datetime)
        buy_value = cash * position_ratio
        return buy_value / price if price > 0 else 0
    
    def _clone(self):
        """hikyuu 回调：克隆对象"""
        p = MultiThresholdMM(
            indicator_file=self.indicator_file,
            column=self.column,
            thresholds=self.thresholds,
            positions=self.positions,
            signal_type=self.signal_type,
            name=self._name
        )
        return p
    
    def __repr__(self):
        return (f"{self._name}(file={self.indicator_file}, "
                f"col={self.column}, thresholds={self.thresholds}, "
                f"positions={self.positions}, type={self.signal_type})")


def MM_Fixed(position_ratio: float = 1.0, name: str = 'MM_Fixed') -> FixedPositionMM:
    """
    创建固定仓位资金管理组件
    
    Parameters
    ----------
    position_ratio : float
        仓位比例
    name : str
        组件名称
    
    Returns
    -------
    FixedPositionMM
    """
    return FixedPositionMM(position_ratio=position_ratio, name=name)


def MM_Indicator(
    indicator_file: str,
    column: str,
    min_position: float = 0.0,
    max_position: float = 1.0,
    low_threshold: float = None,
    high_threshold: float = None,
    signal_type: str = 'momentum',
    name: str = 'MM_Indicator'
) -> IndicatorPositionMM:
    """
    创建基于指标的仓位管理组件
    
    Parameters
    ----------
    indicator_file : str
        指标 CSV 文件路径
    column : str
        指标列名
    min_position : float
        最小仓位比例
    max_position : float
        最大仓位比例
    low_threshold : float, optional
        低阈值
    high_threshold : float, optional
        高阈值
    signal_type : str
        信号类型
    name : str
        组件名称
    
    Returns
    -------
    IndicatorPositionMM
    """
    return IndicatorPositionMM(
        indicator_file=indicator_file,
        column=column,
        min_position=min_position,
        max_position=max_position,
        low_threshold=low_threshold,
        high_threshold=high_threshold,
        signal_type=signal_type,
        name=name
    )


def MM_MultiThreshold(
    indicator_file: str,
    column: str,
    thresholds: list,
    positions: list,
    signal_type: str = 'momentum',
    name: str = 'MM_MultiThreshold'
) -> MultiThresholdMM:
    """
    创建多阈值渐进式仓位管理组件
    
    实现标准的渐进式仓位管理逻辑
    
    Parameters
    ----------
    indicator_file : str
        指标 CSV 文件路径
    column : str
        指标列名
    thresholds : list
        阈值列表，从高到低排列（如 [1.5, 0.5, -0.5]）
    positions : list
        对应的仓位列表，长度 = len(thresholds) + 1（如 [0.8, 0.6, 0.4, 0.3]）
    signal_type : str
        信号类型：'momentum' 或 'contrarian'
    name : str
        组件名称
    
    Returns
    -------
    MultiThresholdMM
    
    Example
    -------
    >>> # PCR 策略：标准配置示例
    >>> mm = MM_MultiThreshold(
    ...     indicator_file='data/weekly/pcr_weekly.csv',
    ...     column='PCR_OI_ZScore',
    ...     thresholds=[1.5, 0.5, -0.5],
    ...     positions=[0.8, 0.6, 0.4, 0.3],
    ...     signal_type='contrarian'
    ... )
    >>> # contrarian 时 positions 反转：[0.3, 0.4, 0.6, 0.8]
    >>> # ZScore > 1.5 → 0.3, 0.5 < ZScore ≤ 1.5 → 0.4, 
    >>> # -0.5 < ZScore ≤ 0.5 → 0.6, ZScore ≤ -0.5 → 0.8
    """
    return MultiThresholdMM(
        indicator_file=indicator_file,
        column=column,
        thresholds=thresholds,
        positions=positions,
        signal_type=signal_type,
        name=name
    )


def MM_ERP(
    indicator_file: str = 'data/monthly/valuation.csv',
    column: str = 'HS300_ERP',
    min_position: float = 0.0,
    max_position: float = 1.0,
    low_threshold: float = 0.01,
    high_threshold: float = 0.04
) -> IndicatorPositionMM:
    """
    创建 ERP 仓位管理组件
    
    ERP 越高，仓位越高
    
    Parameters
    ----------
    indicator_file : str
        估值指标文件路径
    column : str
        ERP 列名
    min_position : float
        最小仓位比例
    max_position : float
        最大仓位比例
    low_threshold : float
        ERP 低阈值
    high_threshold : float
        ERP 高阈值
    
    Returns
    -------
    IndicatorPositionMM
    """
    return MM_Indicator(
        indicator_file=indicator_file,
        column=column,
        min_position=min_position,
        max_position=max_position,
        low_threshold=low_threshold,
        high_threshold=high_threshold,
        signal_type='momentum',
        name='MM_ERP'
    )

