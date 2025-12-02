"""
通用数据变换函数

提供标准化、去极值、滚动计算等常用变换，供获取层和特征层复用。

Notes
-----
所有函数都处理边缘情况（零方差、常数列、空数据），返回安全的结果而非 inf/NaN。
"""

from __future__ import annotations

from typing import List, Optional, Union

import numpy as np
import pandas as pd


def zscore(
    series: pd.Series,
    mean: Optional[float] = None,
    std: Optional[float] = None,
) -> pd.Series:
    """Z-Score 标准化
    
    Parameters
    ----------
    series : pd.Series
        输入序列
    mean : float, optional
        预计算的均值，None 时从 series 计算
    std : float, optional
        预计算的标准差，None 时从 series 计算
    
    Returns
    -------
    pd.Series
        标准化后的序列，零方差时返回全 0
    """
    if mean is None:
        mean = series.mean()
    if std is None:
        std = series.std()
    
    if std == 0 or pd.isna(std):
        return pd.Series(0.0, index=series.index)
    
    return (series - mean) / std


def minmax_scale(
    series: pd.Series,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
) -> pd.Series:
    """Min-Max 缩放到 [0, 1]
    
    Parameters
    ----------
    series : pd.Series
        输入序列
    min_val : float, optional
        预计算的最小值
    max_val : float, optional
        预计算的最大值
    
    Returns
    -------
    pd.Series
        缩放后的序列，常数列返回全 0
    """
    if min_val is None:
        min_val = series.min()
    if max_val is None:
        max_val = series.max()
    
    range_val = max_val - min_val
    if range_val == 0 or pd.isna(range_val):
        return pd.Series(0.0, index=series.index)
    
    return (series - min_val) / range_val


def rolling_zscore(series: pd.Series, window: int, min_periods: Optional[int] = None) -> pd.Series:
    """滚动 Z-Score 标准化
    
    Parameters
    ----------
    series : pd.Series
        输入序列
    window : int
        滚动窗口大小
    min_periods : int, optional
        最小观测数，默认为 window // 2
    
    Returns
    -------
    pd.Series
        滚动标准化后的序列
    """
    if min_periods is None:
        min_periods = max(1, window // 2)
    
    mean = series.rolling(window, min_periods=min_periods).mean()
    std = series.rolling(window, min_periods=min_periods).std()
    
    # 安全处理零标准差
    std = std.replace(0, np.nan)
    result = (series - mean) / std
    
    return result


def rolling_percentile(series: pd.Series, window: int, min_periods: Optional[int] = None) -> pd.Series:
    """滚动百分位排名
    
    Parameters
    ----------
    series : pd.Series
        输入序列
    window : int
        滚动窗口大小
    min_periods : int, optional
        最小观测数
    
    Returns
    -------
    pd.Series
        滚动百分位 [0, 1]
    """
    if min_periods is None:
        min_periods = max(1, window // 2)
    
    return series.rolling(window, min_periods=min_periods).rank(pct=True)


def rolling_sum(series: pd.Series, window: int, min_periods: Optional[int] = None) -> pd.Series:
    """滚动求和
    
    Parameters
    ----------
    series : pd.Series
        输入序列
    window : int
        滚动窗口大小
    min_periods : int, optional
        最小观测数
    
    Returns
    -------
    pd.Series
        滚动求和结果
    """
    if min_periods is None:
        min_periods = 1
    
    return series.rolling(window, min_periods=min_periods).sum()


def winsorize(
    series: pd.Series,
    window: int,
    n_std: float = 3.0,
    min_periods: Optional[int] = None,
) -> pd.Series:
    """滚动去极值（Winsorize）
    
    将超过 n_std 倍滚动标准差的值截断到边界。
    
    Parameters
    ----------
    series : pd.Series
        输入序列
    window : int
        滚动窗口大小
    n_std : float, default 3.0
        标准差倍数
    min_periods : int, optional
        最小观测数
    
    Returns
    -------
    pd.Series
        去极值后的序列
    """
    if min_periods is None:
        min_periods = max(1, window // 2)
    
    mean = series.rolling(window, min_periods=min_periods).mean()
    std = series.rolling(window, min_periods=min_periods).std()
    
    upper = mean + n_std * std
    lower = mean - n_std * std
    
    return series.clip(lower=lower, upper=upper)


def quantile_bins(
    series: pd.Series,
    boundaries: Optional[List[float]] = None,
    quantiles: Optional[List[float]] = None,
) -> pd.Series:
    """分位数分箱
    
    Parameters
    ----------
    series : pd.Series
        输入序列
    boundaries : list of float, optional
        预计算的分位边界值
    quantiles : list of float, optional
        分位点列表（如 [0.25, 0.5, 0.75]），用于从 series 计算边界
    
    Returns
    -------
    pd.Series
        分箱后的整数序列
    """
    if boundaries is None:
        if quantiles is None:
            quantiles = [0.25, 0.5, 0.75]
        boundaries = list(series.quantile(quantiles))
    
    # pd.cut 使用 (-inf, b1], (b1, b2], ..., (bn, inf]
    bins = [-np.inf] + list(boundaries) + [np.inf]
    labels = list(range(len(bins) - 1))
    
    return pd.cut(series, bins=bins, labels=labels).astype(float)


def ffill_align(
    series: pd.Series,
    target_index: pd.DatetimeIndex,
    limit: Optional[int] = None,
) -> pd.Series:
    """前向填充对齐到目标索引
    
    Parameters
    ----------
    series : pd.Series
        源序列（低频数据）
    target_index : pd.DatetimeIndex
        目标索引（高频，如交易日）
    limit : int, optional
        最大填充天数
    
    Returns
    -------
    pd.Series
        对齐后的序列
    """
    return series.reindex(target_index).ffill(limit=limit)


def rolling_rank(series: pd.Series, window: int, min_periods: Optional[int] = None) -> pd.Series:
    """滚动排名（返回排名值而非百分位）
    
    Parameters
    ----------
    series : pd.Series
        输入序列
    window : int
        滚动窗口大小
    min_periods : int, optional
        最小观测数
    
    Returns
    -------
    pd.Series
        滚动排名
    """
    if min_periods is None:
        min_periods = max(1, window // 2)
    
    return series.rolling(window, min_periods=min_periods).rank()


def diff_pct(series: pd.Series, periods: int = 1) -> pd.Series:
    """计算百分比变化
    
    Parameters
    ----------
    series : pd.Series
        输入序列
    periods : int, default 1
        差分周期
    
    Returns
    -------
    pd.Series
        百分比变化
    """
    return series.pct_change(periods=periods)


def log_return(series: pd.Series, periods: int = 1) -> pd.Series:
    """计算对数收益率
    
    Parameters
    ----------
    series : pd.Series
        价格序列
    periods : int, default 1
        差分周期
    
    Returns
    -------
    pd.Series
        对数收益率
    """
    return np.log(series / series.shift(periods))


def ema(series: pd.Series, span: int) -> pd.Series:
    """指数移动平均
    
    Parameters
    ----------
    series : pd.Series
        输入序列
    span : int
        EMA 跨度
    
    Returns
    -------
    pd.Series
        EMA 结果
    """
    return series.ewm(span=span, adjust=False).mean()
