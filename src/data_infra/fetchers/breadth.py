"""
市场宽度指标获取器

包含 MA 占比、涨跌停比、新高新低比等市场广度指标。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry


@FetcherRegistry.register
class MarketBreadthFetcher(BaseFetcher):
    """市场宽度获取器
    
    包含 MA50/60/90 占比、涨跌停家数等。
    """
    
    name = "market_breadth"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取市场宽度数据"""
        # 1. MA60/MA90 占比（SQL 优化版）
        ma_query = f"""
        SELECT 
            trade_date,
            COUNT(*) as total_count,
            SUM(CASE WHEN close_hfq > ma_hfq_60 THEN 1 ELSE 0 END) as above_ma60_count,
            SUM(CASE WHEN close_hfq > ma_hfq_90 THEN 1 ELSE 0 END) as above_ma90_count
        FROM tushare.stock_factor_pro
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY trade_date
        ORDER BY trade_date
        """
        ma_df = self.query(ma_query)
        
        if ma_df.empty:
            self.logger.warning("No MA data found")
            return pd.DataFrame()
        
        ma_df["trade_date"] = pd.to_datetime(ma_df["trade_date"])
        ma_df = ma_df.set_index("trade_date")
        ma_df = ma_df.astype(float)
        
        ma_df["Above_MA60_Ratio"] = ma_df["above_ma60_count"] / ma_df["total_count"]
        ma_df["Above_MA90_Ratio"] = ma_df["above_ma90_count"] / ma_df["total_count"]
        
        # 2. 涨跌停家数
        limit_query = f"""
        SELECT 
            trade_date,
            SUM(CASE WHEN "limit" = 'U' THEN 1 ELSE 0 END) as limit_up_count,
            SUM(CASE WHEN "limit" = 'D' THEN 1 ELSE 0 END) as limit_down_count
        FROM tushare.stock_limitlist
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY trade_date
        ORDER BY trade_date
        """
        limit_df = self.query(limit_query)
        
        if not limit_df.empty:
            limit_df["trade_date"] = pd.to_datetime(limit_df["trade_date"])
            limit_df = limit_df.set_index("trade_date")
            limit_df = limit_df.astype(float)
            
            # 涨跌停比（+1 避免除零）
            limit_df["limit_up_down_ratio"] = (
                limit_df["limit_up_count"] / (limit_df["limit_down_count"] + 1)
            )
            
            ma_df = ma_df.join(limit_df, how="left")
        
        return ma_df


@FetcherRegistry.register
class NewHighLowFetcher(BaseFetcher):
    """52 周新高新低比获取器"""
    
    name = "new_high_new_low_diff"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取 52 周新高新低差值和比值"""
        query = f"""
        SELECT ts_code, trade_date, close_hfq
        FROM tushare.stock_factor_pro
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        """
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No price data for new high/low calculation")
            return pd.DataFrame()
        
        df["close_hfq"] = df["close_hfq"].astype(float)
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.sort_values(["ts_code", "trade_date"])
        
        # 252 个交易日（52 周）
        window = 252
        
        # 计算滚动最大值/最小值（不包含当天）
        grouped = df.groupby("ts_code")["close_hfq"]
        
        df["rolling_max_prev"] = grouped.transform(
            lambda x: x.rolling(window=window, min_periods=window).max().shift(1)
        )
        df["rolling_min_prev"] = grouped.transform(
            lambda x: x.rolling(window=window, min_periods=window).min().shift(1)
        )
        
        # 标记新高新低
        new_highs_mask = df["close_hfq"] > df["rolling_max_prev"]
        new_lows_mask = df["close_hfq"] < df["rolling_min_prev"]
        
        # 按日期聚合
        daily_stats = pd.DataFrame({
            "new_high_count": df[new_highs_mask].groupby("trade_date").size(),
            "new_low_count": df[new_lows_mask].groupby("trade_date").size(),
        })
        
        # 填充没有新高新低的日期
        all_dates = sorted(df["trade_date"].unique())
        daily_stats = daily_stats.reindex(all_dates).fillna(0)
        
        # 计算差值和比值
        daily_stats["new_high_new_low_diff"] = (
            daily_stats["new_high_count"] - daily_stats["new_low_count"]
        )
        daily_stats["new_high_new_low_ratio"] = (
            daily_stats["new_high_count"] / (daily_stats["new_low_count"] + 1)
        )
        
        return daily_stats
