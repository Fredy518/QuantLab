"""
RSRS（阻力支撑相对强度）择时指标

基于光大证券金融工程团队的研究，计算 RSRS 指标用于市场择时。

原理:
- 用每日最高价(High)和最低价(Low)做线性回归: High = α + β × Low
- 斜率 β 反映支撑位和阻力位的相对强度
- β 越大，说明上涨时阻力小、下跌时支撑强，市场偏强势

计算步骤:
1. 滚动回归: 用过去 N 日的 High 和 Low 做 OLS 回归，得到斜率 β
2. 标准化: 对 β 做 M 日滚动 Z-Score 标准化
3. 右偏修正: RSRS_修正 = RSRS标准分 × R²

参考文献:
- 光大证券《基于阻力支撑相对强度(RSRS)的市场择时》
"""

from __future__ import annotations

import logging
from typing import Optional

import numpy as np
import pandas as pd
from scipy import stats

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry

logger = logging.getLogger(__name__)


# 覆盖的主要指数
RSRS_INDICES = {
    "000300.SH": "沪深300",
    "000905.SH": "中证500",
    "000852.SH": "中证1000",
    "000016.SH": "上证50",
    "399006.SZ": "创业板指",
    "000001.SH": "上证综指",
}

# 默认参数
DEFAULT_REGRESSION_WINDOW = 18   # 回归窗口（交易日）
DEFAULT_ZSCORE_WINDOW = 600      # Z-Score 标准化窗口


def calc_rsrs_beta(high: pd.Series, low: pd.Series, window: int = 18) -> tuple:
    """
    计算 RSRS 斜率 β 和 R²
    
    对每个时点，用过去 window 日的 High 和 Low 做线性回归:
    High = α + β × Low
    
    Parameters
    ----------
    high : pd.Series
        最高价序列
    low : pd.Series
        最低价序列
    window : int
        回归窗口大小
    
    Returns
    -------
    tuple
        (beta_series, r2_series)
    """
    n = len(high)
    beta_list = [np.nan] * n
    r2_list = [np.nan] * n
    
    for i in range(window - 1, n):
        h = high.iloc[i - window + 1:i + 1].values
        l = low.iloc[i - window + 1:i + 1].values
        
        # 检查数据有效性
        if np.any(np.isnan(h)) or np.any(np.isnan(l)):
            continue
        if np.std(l) == 0:  # 避免除零
            continue
        
        # OLS 回归: High = α + β × Low
        slope, intercept, r_value, p_value, std_err = stats.linregress(l, h)
        beta_list[i] = slope
        r2_list[i] = r_value ** 2
    
    return pd.Series(beta_list, index=high.index), pd.Series(r2_list, index=high.index)


def calc_rsrs_zscore(beta: pd.Series, window: int = 600) -> pd.Series:
    """
    计算 RSRS 标准分（Z-Score）
    
    Parameters
    ----------
    beta : pd.Series
        RSRS 斜率序列
    window : int
        Z-Score 标准化窗口
    
    Returns
    -------
    pd.Series
        RSRS 标准分
    """
    rolling_mean = beta.rolling(window=window, min_periods=window // 2).mean()
    rolling_std = beta.rolling(window=window, min_periods=window // 2).std()
    
    zscore = (beta - rolling_mean) / rolling_std
    return zscore


@FetcherRegistry.register
class RSRSFetcher(BaseFetcher):
    """RSRS 择时指标获取器
    
    计算主要指数的 RSRS 指标，包括:
    - RSRS_Beta: 原始斜率
    - RSRS_R2: 拟合优度
    - RSRS_ZScore: 标准化得分
    - RSRS_ZScore_R2: 右偏修正得分 (ZScore × R²)
    
    Parameters
    ----------
    regression_window : int, default 18
        回归窗口大小
    zscore_window : int, default 600
        Z-Score 标准化窗口
    """
    
    name = "rsrs"
    frequency = "daily"
    output_subdir = "daily"
    
    def __init__(
        self,
        regression_window: int = DEFAULT_REGRESSION_WINDOW,
        zscore_window: int = DEFAULT_ZSCORE_WINDOW,
        **kwargs
    ):
        super().__init__(**kwargs)
        self.regression_window = regression_window
        self.zscore_window = zscore_window
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取指数 High/Low 数据"""
        indices = list(RSRS_INDICES.keys())
        indices_str = ",".join([f"'{x}'" for x in indices])
        
        # 多取历史数据用于计算滚动指标
        query = f"""
        SELECT 
            trade_date,
            ts_code,
            high,
            low,
            close
        FROM tushare.index_factor_pro
        WHERE ts_code IN ({indices_str})
          AND trade_date >= ('{start_date}'::date - INTERVAL '{self.zscore_window + 100} days')
          AND trade_date <= '{end_date}'
        ORDER BY ts_code, trade_date
        """
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算 RSRS 指标"""
        if df.empty:
            return df
        
        df = super().clean(df)
        
        # 转换数值类型
        for col in ["high", "low", "close"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        
        result_frames = []
        
        for ts_code, group in df.groupby("ts_code"):
            name = RSRS_INDICES.get(ts_code, ts_code)
            group = group.sort_values("trade_date").set_index("trade_date")
            
            # 计算 RSRS Beta 和 R²
            beta, r2 = calc_rsrs_beta(
                group["high"], 
                group["low"], 
                window=self.regression_window
            )
            
            # 计算 Z-Score
            zscore = calc_rsrs_zscore(beta, window=self.zscore_window)
            
            # 右偏修正
            zscore_r2 = zscore * r2
            
            # 构建结果
            result = pd.DataFrame({
                f"{name}_RSRS_Beta": beta,
                f"{name}_RSRS_R2": r2,
                f"{name}_RSRS_ZScore": zscore,
                f"{name}_RSRS_ZScore_R2": zscore_r2,
                f"{name}_收盘价": group["close"],
            })
            result_frames.append(result)
        
        # 合并所有指数
        if not result_frames:
            return pd.DataFrame()
        
        merged = pd.concat(result_frames, axis=1)
        merged.index = pd.to_datetime(merged.index)
        merged = merged.sort_index()
        
        # 只保留请求的日期范围内的数据（去掉用于计算的历史数据）
        # 这里不做截断，让 pipeline 处理
        
        return merged


@FetcherRegistry.register
class RSRSSignalFetcher(BaseFetcher):
    """RSRS 交易信号获取器
    
    基于 RSRS 指标生成交易信号:
    - 信号 = 1: 看多 (RSRS_ZScore_R2 > buy_threshold)
    - 信号 = -1: 看空 (RSRS_ZScore_R2 < sell_threshold)
    - 信号 = 0: 观望
    
    Parameters
    ----------
    buy_threshold : float, default 0.7
        买入阈值
    sell_threshold : float, default -0.7
        卖出阈值
    """
    
    name = "rsrs_signal"
    frequency = "daily"
    output_subdir = "daily"
    
    def __init__(
        self,
        buy_threshold: float = 0.7,
        sell_threshold: float = -0.7,
        regression_window: int = DEFAULT_REGRESSION_WINDOW,
        zscore_window: int = DEFAULT_ZSCORE_WINDOW,
        **kwargs
    ):
        super().__init__(**kwargs)
        self.buy_threshold = buy_threshold
        self.sell_threshold = sell_threshold
        self.regression_window = regression_window
        self.zscore_window = zscore_window
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取指数 High/Low 数据"""
        indices = list(RSRS_INDICES.keys())
        indices_str = ",".join([f"'{x}'" for x in indices])
        
        query = f"""
        SELECT 
            trade_date,
            ts_code,
            high,
            low,
            close
        FROM tushare.index_factor_pro
        WHERE ts_code IN ({indices_str})
          AND trade_date >= ('{start_date}'::date - INTERVAL '{self.zscore_window + 100} days')
          AND trade_date <= '{end_date}'
        ORDER BY ts_code, trade_date
        """
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算 RSRS 信号"""
        if df.empty:
            return df
        
        df = super().clean(df)
        
        for col in ["high", "low", "close"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        
        result_frames = []
        
        for ts_code, group in df.groupby("ts_code"):
            name = RSRS_INDICES.get(ts_code, ts_code)
            group = group.sort_values("trade_date").set_index("trade_date")
            
            # 计算 RSRS
            beta, r2 = calc_rsrs_beta(
                group["high"], 
                group["low"], 
                window=self.regression_window
            )
            zscore = calc_rsrs_zscore(beta, window=self.zscore_window)
            zscore_r2 = zscore * r2
            
            # 生成信号
            signal = pd.Series(0, index=group.index)
            signal[zscore_r2 > self.buy_threshold] = 1
            signal[zscore_r2 < self.sell_threshold] = -1
            
            # 信号变化点
            signal_change = signal.diff().fillna(0)
            
            result = pd.DataFrame({
                f"{name}_RSRS_ZScore_R2": zscore_r2,
                f"{name}_RSRS_Signal": signal,
                f"{name}_RSRS_Signal_Change": signal_change,
            })
            result_frames.append(result)
        
        if not result_frames:
            return pd.DataFrame()
        
        merged = pd.concat(result_frames, axis=1)
        merged.index = pd.to_datetime(merged.index)
        merged = merged.sort_index()
        
        # 添加综合信号（多数指数看多/看空）
        signal_cols = [c for c in merged.columns if c.endswith("_RSRS_Signal")]
        if signal_cols:
            merged["RSRS_综合信号"] = merged[signal_cols].mean(axis=1)
            merged["RSRS_看多指数数"] = (merged[signal_cols] == 1).sum(axis=1)
            merged["RSRS_看空指数数"] = (merged[signal_cols] == -1).sum(axis=1)
        
        return merged
