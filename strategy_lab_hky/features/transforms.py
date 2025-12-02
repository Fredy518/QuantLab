"""Reusable feature transformation helpers."""

from __future__ import annotations

from typing import Callable, Iterable, Optional

import numpy as np
import pandas as pd


def rolling_zscore(series: pd.Series, window: int) -> pd.Series:
    if window is None or window <= 1:
        return pd.Series(index=series.index, dtype=float)
    roll = series.rolling(window=window, min_periods=window)
    mean = roll.mean()
    std = roll.std()
    return (series - mean) / std


def rolling_percentile(series: pd.Series, window: int) -> pd.Series:
    if window is None or window <= 1:
        return pd.Series(index=series.index, dtype=float)

    def _percentile(window_series: pd.Series) -> float:
        current = window_series.iloc[-1]
        if pd.isna(current):
            return np.nan
        valid = window_series.dropna()
        if valid.empty:
            return np.nan
        return (valid <= current).sum() / len(valid)

    return series.rolling(window=window, min_periods=window).apply(_percentile, raw=False)


def rolling_sum(series: pd.Series, window: int) -> pd.Series:
    if window is None or window <= 1:
        return pd.Series(index=series.index, dtype=float)
    return series.rolling(window=window, min_periods=1).sum()


def zscore(series: pd.Series, mean: float, std: float) -> pd.Series:
    if std == 0:
        return pd.Series(0.0, index=series.index)
    return (series - mean) / std


def minmax_scale(series: pd.Series, min_value: float, max_value: float) -> pd.Series:
    if max_value == min_value:
        return pd.Series(0.0, index=series.index)
    return (series - min_value) / (max_value - min_value)


def quantile_bins(series: pd.Series, boundaries: Iterable[float]) -> pd.Series:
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
