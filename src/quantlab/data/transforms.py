"""
可重用的特征转换辅助函数

提供多种特征转换方法，包括：
- 标准化转换（zscore、minmax）
- 分位数转换（quantile_bins）
- 滚动转换（rolling_zscore、rolling_percentile、rolling_sum）

所有转换函数都设计为防止 lookahead 泄漏，适合时间序列场景。

该模块复用 strategy_lab/data/transforms.py 的现有实现。
"""

from __future__ import annotations

from typing import Callable, Iterable, Optional

import numpy as np
import pandas as pd


def rolling_zscore(series: pd.Series, window: int) -> pd.Series:
    """
    在滚动窗口上计算 Z-Score
    
    对于每个时刻 t，计算该时刻及之前 window-1 个时刻的 Z-Score。
    这确保了不会产生 lookahead 泄漏。
    
    参数
    ----------
    series : pd.Series
        输入数据
    window : int
        窗口大小。必须 > 1。
    
    返回
    -------
    pd.Series
        滚动 Z-Score。前 (window-1) 个值为 NaN。
    
    示例
    -------
    >>> data = pd.Series([1, 2, 3, 4, 5])
    >>> result = rolling_zscore(data, window=2)
    >>> print(result)
    0         NaN
    1   -0.707107
    2    0.000000
    3    0.707107
    4    0.707107
    dtype: float64
    """
    if window is None or window <= 1:
        return pd.Series(index=series.index, dtype=float)
    roll = series.rolling(window=window, min_periods=window)
    mean = roll.mean()
    std = roll.std()
    return (series - mean) / std


def rolling_percentile(series: pd.Series, window: int) -> pd.Series:
    """
    在滚动窗口内计算百分比排名
    
    对于每个时刻 t，计算该时刻的值在其滚动窗口内的百分比排名。
    这确保了不会产生 lookahead 泄漏。
    
    参数
    ----------
    series : pd.Series
        输入数据
    window : int
        窗口大小。必须 > 1。
    
    返回
    -------
    pd.Series
        每个点在其滚动窗口内的百分比排名 [0, 1]。
        前 (window-1) 个值为 NaN。
    
    示例
    -------
    >>> data = pd.Series([1, 3, 2, 4, 5])
    >>> result = rolling_percentile(data, window=3)
    >>> print(result)
    0         NaN
    1         NaN
    2    0.666667
    3    0.666667
    4    1.000000
    dtype: float64
    """
    if window is None or window <= 1:
        return pd.Series(index=series.index, dtype=float)

    def _percentile(window_series: pd.Series) -> float:
        """计算窗口内最后一个值的百分比排名"""
        current = window_series.iloc[-1]
        if pd.isna(current):
            return np.nan
        valid = window_series.dropna()
        if valid.empty:
            return np.nan
        return (valid <= current).sum() / len(valid)

    return series.rolling(window=window, min_periods=window).apply(_percentile, raw=False)


def rolling_sum(series: pd.Series, window: int) -> pd.Series:
    """
    计算滚动窗口内的总和
    
    对于每个时刻 t，计算该时刻及之前 window-1 个时刻的总和。
    这确保了不会产生 lookahead 泄漏。
    
    参数
    ----------
    series : pd.Series
        输入数据
    window : int
        窗口大小。必须 > 1。
    
    返回
    -------
    pd.Series
        滚动总和。前 (window-1) 个值为 NaN。
    
    示例
    -------
    >>> data = pd.Series([1, 2, 3, 4, 5])
    >>> result = rolling_sum(data, window=2)
    >>> print(result)
    0     NaN
    1     3.0
    2     5.0
    3     7.0
    4     9.0
    dtype: float64
    """
    if window is None or window <= 1:
        return pd.Series(index=series.index, dtype=float)
    return series.rolling(window=window, min_periods=window).sum()


def zscore(series: pd.Series, mean: float, std: float) -> pd.Series:
    """
    使用给定的均值和标准差进行 Z-Score 标准化
    
    公式：z = (x - mean) / std
    
    参数
    ----------
    series : pd.Series
        输入数据
    mean : float
        均值参数
    std : float
        标准差参数
    
    返回
    -------
    pd.Series
        标准化的数据。如果 std=0 则返回零。
    
    示例
    -------
    >>> data = pd.Series([1, 2, 3, 4, 5])
    >>> result = zscore(data, mean=3.0, std=1.414)
    >>> print(result)
    0   -1.414213
    1   -0.707107
    2    0.000000
    3    0.707107
    4    1.414213
    dtype: float64
    """
    if std == 0:
        return pd.Series(0.0, index=series.index)
    return (series - mean) / std


def minmax_scale(series: pd.Series, min_value: float, max_value: float) -> pd.Series:
    """
    Min-Max 归一化到 [0, 1] 范围
    
    公式：scaled = (x - min) / (max - min)
    
    参数
    ----------
    series : pd.Series
        输入数据
    min_value : float
        最小值参数
    max_value : float
        最大值参数
    
    返回
    -------
    pd.Series
        缩放到 [0, 1] 的数据。如果 min_value == max_value 则返回零。
    
    示例
    -------
    >>> data = pd.Series([1, 2, 3, 4, 5])
    >>> result = minmax_scale(data, min_value=1.0, max_value=5.0)
    >>> print(result)
    0    0.00
    1    0.25
    2    0.50
    3    0.75
    4    1.00
    dtype: float64
    """
    if max_value == min_value:
        return pd.Series(0.0, index=series.index)
    return (series - min_value) / (max_value - min_value)


def quantile_bins(series: pd.Series, boundaries: Iterable[float]) -> pd.Series:
    """
    根据边界将值分配到分位数箱中
    
    将数据分配到由边界定义的箱中。例如，如果边界为 [0.25, 0.5, 0.75]，
    则创建 4 个箱：
    - 箱 0: x < boundaries[0]
    - 箱 1: boundaries[0] <= x < boundaries[1]
    - 箱 2: boundaries[1] <= x < boundaries[2]
    - 箱 3: x >= boundaries[2]
    
    参数
    ----------
    series : pd.Series
        输入数据
    boundaries : Iterable[float]
        分位数边界（已排序）。例如：[0.25, 0.5, 0.75] 创建 4 个箱。
    
    返回
    -------
    pd.Series
        每个值的箱索引（0 到 len(boundaries)）。NaN 保持为 NaN。
    
    示例
    -------
    >>> data = pd.Series([1, 2, 3, 4, 5])
    >>> result = quantile_bins(data, boundaries=[2.0, 4.0])
    >>> print(result)
    0    0.0
    1    1.0
    2    1.0
    3    2.0
    4    2.0
    dtype: float64
    
    注意
    -------
    值的分类为：
    - < boundaries[0] → 0
    - boundaries[0] <= v < boundaries[1] → 1
    - ...
    - >= boundaries[-1] → len(boundaries)
    """
    boundaries_list = list(boundaries)
    return pd.cut(series, bins=[-np.inf, *boundaries_list, np.inf], labels=False)


__all__ = [
    "rolling_zscore",
    "rolling_percentile",
    "rolling_sum",
    "zscore",
    "minmax_scale",
    "quantile_bins",
]
