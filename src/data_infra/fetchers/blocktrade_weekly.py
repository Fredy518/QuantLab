"""
大宗交易特征 - 周频版本

数据来源：tushare.stock_blocktrade

周频设计理念：
- 周累计成交额、成交笔数
- 周度折溢价分布
- 周内分布特征
- 适合周度调仓的择时策略

周定义说明：
- 使用 DATE_TRUNC('week') 按 ISO 周（周一起始）聚合
- week_start 为该周周一日期
- 若需对齐至周五，下游可用 week_start + 4 days

量纲说明：
- bt_total_turnover: 亿元
- bt_avg_turnover: 亿元（已统一）
- 所有金额类指标统一为亿元
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry
from data_infra.cleaners.transforms import rolling_zscore, rolling_percentile


@FetcherRegistry.register
class BlockTradeWeeklyFetcher(BaseFetcher):
    """
    大宗交易特征 - 周频版本
    
    周频特有指标：
    - 周累计成交额、成交笔数
    - 周度折溢价分布
    - 周内分布（周一vs周五）
    - 周环比变化
    """
    
    name = "blocktrade_weekly"
    frequency = "weekly"
    output_subdir = "weekly"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取周度聚合的大宗交易数据"""
        
        # amount 单位是万元，volume 单位是万股
        query = f"""
        WITH bt_with_close AS (
            SELECT 
                DATE_TRUNC('week', b.trade_date::date)::date as week_start,
                b.trade_date,
                b.ts_code,
                b.price,
                b.volume,
                b.amount,
                f.close,
                EXTRACT(DOW FROM b.trade_date::date) as day_of_week
            FROM tushare.stock_blocktrade b
            LEFT JOIN tushare.stock_factor_pro f 
                ON b.ts_code = f.ts_code AND b.trade_date = f.trade_date
            WHERE b.trade_date >= '{start_date}' AND b.trade_date <= '{end_date}'
              AND b.price IS NOT NULL
              AND b.amount IS NOT NULL
        )
        SELECT 
            week_start,
            
            -- 成交统计
            COUNT(*) as trade_count,
            COUNT(DISTINCT ts_code) as stock_count,
            COUNT(DISTINCT trade_date) as trading_days,
            
            -- 成交金额（亿元）- amount 单位是万元
            SUM(amount) / 1e4 as total_turnover,
            AVG(amount) / 1e4 as avg_turnover,  -- 统一为亿元
            
            -- 成交量（万股）
            SUM(volume) as total_volume,
            
            -- 折溢价分布
            AVG(CASE WHEN close > 0 THEN (price - close) / close * 100 END) as avg_premium,
            PERCENTILE_CONT(0.5) WITHIN GROUP (
                ORDER BY CASE WHEN close > 0 THEN (price - close) / close * 100 END
            ) as median_premium,
            STDDEV(CASE WHEN close > 0 THEN (price - close) / close * 100 END) as std_premium,
            PERCENTILE_CONT(0.25) WITHIN GROUP (
                ORDER BY CASE WHEN close > 0 THEN (price - close) / close * 100 END
            ) as premium_p25,
            PERCENTILE_CONT(0.75) WITHIN GROUP (
                ORDER BY CASE WHEN close > 0 THEN (price - close) / close * 100 END
            ) as premium_p75,
            
            -- 折价/溢价笔数
            SUM(CASE WHEN close > 0 AND price < close THEN 1 ELSE 0 END) as discount_count,
            SUM(CASE WHEN close > 0 AND price > close THEN 1 ELSE 0 END) as premium_count,
            SUM(CASE WHEN close > 0 AND price = close THEN 1 ELSE 0 END) as par_count,
            
            -- 大额交易（>1亿元）
            SUM(CASE WHEN amount > 10000 THEN 1 ELSE 0 END) as large_trade_count,
            SUM(CASE WHEN amount > 10000 THEN amount ELSE 0 END) / 1e4 as large_trade_amount,
            
            -- 深度折价（<-5%）
            SUM(CASE WHEN close > 0 AND (price - close) / close * 100 < -5 THEN 1 ELSE 0 END) as deep_discount_count,
            SUM(CASE WHEN close > 0 AND (price - close) / close * 100 < -5 THEN amount ELSE 0 END) / 1e4 as deep_discount_amount,
            
            -- 溢价成交
            SUM(CASE WHEN close > 0 AND price > close THEN amount ELSE 0 END) / 1e4 as premium_turnover,
            
            -- 周内分布
            SUM(CASE WHEN day_of_week = 1 THEN 1 ELSE 0 END) as monday_count,
            SUM(CASE WHEN day_of_week = 5 THEN 1 ELSE 0 END) as friday_count,
            SUM(CASE WHEN day_of_week = 1 THEN amount ELSE 0 END) / 1e4 as monday_amount,
            SUM(CASE WHEN day_of_week = 5 THEN amount ELSE 0 END) / 1e4 as friday_amount
            
        FROM bt_with_close
        GROUP BY week_start
        ORDER BY week_start
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No block trade weekly data")
            return pd.DataFrame()
        
        df["week_start"] = pd.to_datetime(df["week_start"])
        df = df.set_index("week_start")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        return df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算周度大宗交易指标"""
        if df.empty:
            return pd.DataFrame()
        
        features = pd.DataFrame(index=df.index)
        
        # 1. 基础统计
        features["bt_trade_count"] = df["trade_count"]
        features["bt_stock_count"] = df["stock_count"]
        features["bt_trading_days"] = df["trading_days"]
        features["bt_avg_daily_trades"] = df["trade_count"] / df["trading_days"].replace(0, np.nan)
        
        # 2. 成交额
        features["bt_total_turnover"] = df["total_turnover"]
        features["bt_avg_turnover"] = df["avg_turnover"]
        features["bt_total_volume"] = df["total_volume"]
        
        # 3. 折溢价特征
        features["bt_avg_premium"] = df["avg_premium"]
        features["bt_median_premium"] = df["median_premium"]
        features["bt_std_premium"] = df["std_premium"]
        features["bt_premium_p25"] = df["premium_p25"]
        features["bt_premium_p75"] = df["premium_p75"]
        features["bt_premium_iqr"] = df["premium_p75"] - df["premium_p25"]
        
        # 4. 折价/溢价比例
        total = df["trade_count"] + 1
        features["bt_discount_ratio"] = df["discount_count"] / total
        features["bt_premium_ratio"] = df["premium_count"] / total
        features["bt_par_ratio"] = df["par_count"] / total
        features["bt_discount_premium_diff"] = features["bt_discount_ratio"] - features["bt_premium_ratio"]
        
        # 5. 大额交易
        features["bt_large_trade_count"] = df["large_trade_count"]
        features["bt_large_trade_amount"] = df["large_trade_amount"]
        features["bt_large_trade_ratio"] = df["large_trade_amount"] / (df["total_turnover"] + 0.01)
        
        # 6. 深度折价
        features["bt_deep_discount_count"] = df["deep_discount_count"]
        features["bt_deep_discount_amount"] = df["deep_discount_amount"]
        features["bt_deep_discount_ratio"] = df["deep_discount_count"] / total
        
        # 7. 溢价成交
        features["bt_premium_turnover"] = df["premium_turnover"]
        features["bt_premium_turnover_ratio"] = df["premium_turnover"] / (df["total_turnover"] + 0.01)
        
        # 8. 周内分布
        features["bt_monday_ratio"] = df["monday_count"] / total
        features["bt_friday_ratio"] = df["friday_count"] / total
        features["bt_monday_friday_diff"] = features["bt_monday_ratio"] - features["bt_friday_ratio"]
        features["bt_monday_amount_ratio"] = df["monday_amount"] / (df["total_turnover"] + 0.01)
        features["bt_friday_amount_ratio"] = df["friday_amount"] / (df["total_turnover"] + 0.01)
        
        # 9. 周环比
        features["bt_turnover_wow"] = df["total_turnover"].pct_change() * 100
        features["bt_trade_count_wow"] = df["trade_count"].pct_change() * 100
        features["bt_premium_wow"] = df["avg_premium"].diff()
        features["bt_discount_ratio_wow"] = features["bt_discount_ratio"].diff()
        
        # 10. 4周移动平均
        features["bt_turnover_ma4w"] = features["bt_total_turnover"].rolling(4, min_periods=2).mean()
        features["bt_trade_count_ma4w"] = features["bt_trade_count"].rolling(4, min_periods=2).mean()
        features["bt_premium_ma4w"] = features["bt_avg_premium"].rolling(4, min_periods=2).mean()
        features["bt_discount_ratio_ma4w"] = features["bt_discount_ratio"].rolling(4, min_periods=2).mean()
        
        # 11. 动量
        features["bt_turnover_momentum"] = features["bt_total_turnover"] / features["bt_turnover_ma4w"].replace(0, np.nan)
        features["bt_premium_momentum"] = features["bt_avg_premium"] - features["bt_premium_ma4w"]
        features["bt_activity_momentum"] = features["bt_trade_count"] - features["bt_trade_count_ma4w"]
        
        # 12. 累计
        features["bt_turnover_sum4w"] = features["bt_total_turnover"].rolling(4, min_periods=2).sum()
        features["bt_turnover_sum13w"] = features["bt_total_turnover"].rolling(13, min_periods=4).sum()
        
        # 13. 标准化
        cols_to_normalize = [
            "bt_total_turnover", "bt_avg_premium", 
            "bt_discount_premium_diff", "bt_large_trade_amount"
        ]
        for col in cols_to_normalize:
            features[f"{col}_zscore"] = rolling_zscore(features[col], 52)
            features[f"{col}_pctl"] = rolling_percentile(features[col], 104)
        
        # 14. 数据质量
        features["data_quality"] = "normal"
        features.loc[features["bt_trade_count"] < 100, "data_quality"] = "low_sample"
        features.loc[features["bt_trade_count"] < 30, "data_quality"] = "unreliable"
        
        return features
