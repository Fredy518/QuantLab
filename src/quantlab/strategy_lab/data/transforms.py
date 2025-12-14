"""可重用的特征转换辅助函数。"""

from __future__ import annotations

from typing import Callable, Iterable, Optional

import numpy as np
import pandas as pd


def rolling_zscore(series: pd.Series, window: int) -> pd.Series:
    """在滚动窗口上计算 Z-Score。
    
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
    """
    if window is None or window <= 1:
        return pd.Series(index=series.index, dtype=float)
    roll = series.rolling(window=window, min_periods=window)
    mean = roll.mean()
    std = roll.std()
    return (series - mean) / std


def rolling_percentile(series: pd.Series, window: int) -> pd.Series:
    """在滚动窗口内计算百分比排名。
    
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
    """
    if window is None or window <= 1:
        return pd.Series(index=series.index, dtype=float)

    def _percentile(window_series: pd.Series) -> float:
        """计算窗口内最后一个值的百分比排名。"""
        current = window_series.iloc[-1]
        if pd.isna(current):
            return np.nan
        valid = window_series.dropna()
        if valid.empty:
            return np.nan
        return (valid <= current).sum() / len(valid)

    return series.rolling(window=window, min_periods=window).apply(_percentile, raw=False)


def rolling_sum(series: pd.Series, window: int) -> pd.Series:
    """计算滚动窗口内的总和。
    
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
    """
    if window is None or window <= 1:
        return pd.Series(index=series.index, dtype=float)
    return series.rolling(window=window, min_periods=1).sum()


def zscore(series: pd.Series, mean: float, std: float) -> pd.Series:
    """使用给定的均值和标准差进行 Z-Score 标准化。
    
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
    """
    if std == 0:
        return pd.Series(0.0, index=series.index)
    return (series - mean) / std


def minmax_scale(series: pd.Series, min_value: float, max_value: float) -> pd.Series:
    """Min-Max 归一化到 [0, 1] 范围。
    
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
    """
    if max_value == min_value:
        return pd.Series(0.0, index=series.index)
    return (series - min_value) / (max_value - min_value)


def quantile_bins(series: pd.Series, boundaries: Iterable[float]) -> pd.Series:
    """根据边界将值分配到分位数箱中。
    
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
