"""
大宗交易特征获取器

基于 tushare.stock_blocktrade 表，计算大宗交易相关特征。
大宗交易的折溢价和成交规模反映机构资金动向。

功能定位：
- 大宗交易成交额
- 折溢价分布
- 与市场走势的关系

稀疏数据处理策略：
- 大宗交易每日覆盖约0.83%股票，属于稀疏事件数据
- 采用滚动窗口聚合（5日/10日）平滑日间波动
- 添加覆盖率指标作为数据质量标志
- 低样本量时标记数据质量警告
- 对折溢价极端值进行winsorize处理
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry
from data_infra.cleaners.transforms import rolling_zscore, rolling_percentile


# ==================== 稀疏数据处理工具函数 ====================

def add_sparse_data_features(df: pd.DataFrame, count_col: str, 
                             total_stocks: int = 5000) -> pd.DataFrame:
    """为稀疏数据添加覆盖率和质量标志"""
    # 覆盖率
    df['coverage_ratio'] = df[count_col] / total_stocks
    
    # 数据质量标志
    df['data_quality'] = 'normal'
    df.loc[df[count_col] < 20, 'data_quality'] = 'low_sample'
    df.loc[df[count_col] < 5, 'data_quality'] = 'unreliable'
    
    # 覆盖率权重（1%覆盖率为满权重）
    df['coverage_weight'] = np.clip(df['coverage_ratio'] / 0.01, 0, 1)
    
    return df


def winsorize_series(series: pd.Series, lower: float = 0.01, upper: float = 0.99) -> pd.Series:
    """对极端值进行winsorize处理"""
    lower_bound = series.quantile(lower)
    upper_bound = series.quantile(upper)
    return series.clip(lower=lower_bound, upper=upper_bound)


@FetcherRegistry.register
class BlockTradeFetcher(BaseFetcher):
    """大宗交易特征获取器
    
    计算大宗交易相关的市场情绪特征：
    - 成交金额
    - 折溢价分布
    - 成交笔数
    """
    
    name = "blocktrade"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取大宗交易特征"""
        
        # stock_blocktrade 字段：ts_code, trade_date, price, volume, amount, buyer, seller
        # 注意：amount 单位是万元，volume 单位是万股
        # 需要关联 stock_factor_pro 获取收盘价计算折溢价
        query = f"""
        WITH bt_with_close AS (
            SELECT 
                b.trade_date,
                b.ts_code,
                b.price,
                b.volume,    -- 万股
                b.amount,    -- 万元
                f.close
            FROM tushare.stock_blocktrade b
            LEFT JOIN tushare.stock_factor_pro f 
                ON b.ts_code = f.ts_code AND b.trade_date = f.trade_date
            WHERE b.trade_date >= '{start_date}' AND b.trade_date <= '{end_date}'
              AND b.price IS NOT NULL
              AND b.amount IS NOT NULL
        )
        SELECT 
            trade_date,
            -- 成交统计
            COUNT(*) as trade_count,
            COUNT(DISTINCT ts_code) as stock_count,
            
            -- 成交金额（亿元）- amount 单位是万元，除以 1e4 得到亿元
            SUM(amount) / 10000 as total_turnover,
            AVG(amount) as avg_turnover,  -- 万元
            
            -- 成交量（万股）
            SUM(volume) as total_vol,
            
            -- 折溢价分布（premium = (price - close) / close * 100）
            AVG(CASE WHEN close > 0 THEN (price - close) / close * 100 END) as avg_premium,
            PERCENTILE_CONT(0.5) WITHIN GROUP (
                ORDER BY CASE WHEN close > 0 THEN (price - close) / close * 100 END
            ) as median_premium,
            STDDEV(CASE WHEN close > 0 THEN (price - close) / close * 100 END) as std_premium,
            
            -- 折价/溢价笔数
            SUM(CASE WHEN close > 0 AND price < close THEN 1 ELSE 0 END) as discount_count,
            SUM(CASE WHEN close > 0 AND price > close THEN 1 ELSE 0 END) as premium_count,
            SUM(CASE WHEN close > 0 AND price = close THEN 1 ELSE 0 END) as par_count,
            
            -- 大额交易（>1亿元，即 amount > 10000 万元）
            SUM(CASE WHEN amount > 10000 THEN 1 ELSE 0 END) as large_trade_count,
            SUM(CASE WHEN amount > 10000 THEN amount ELSE 0 END) / 10000 as large_trade_amount,
            
            -- 深度折价（<-5%）
            SUM(CASE WHEN close > 0 AND (price - close) / close * 100 < -5 THEN 1 ELSE 0 END) as deep_discount_count,
            -- 溢价成交额（>0%）- 单位亿元
            SUM(CASE WHEN close > 0 AND (price - close) / close > 0 THEN amount ELSE 0 END) / 10000 as premium_turnover
            
        FROM bt_with_close
        GROUP BY trade_date
        ORDER BY trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No block trade data")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        return df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算大宗交易情绪指标"""
        if df.empty:
            return pd.DataFrame()
        
        features = pd.DataFrame(index=df.index)
        
        # ==================== 稀疏数据处理增强 ====================
        
        # 0. 添加覆盖率和数据质量标志
        features["bt_stock_count"] = df["stock_count"]
        features = add_sparse_data_features(features, "bt_stock_count")
        
        # 1. 基础统计
        features["bt_trade_count"] = df["trade_count"]
        features["bt_total_turnover"] = df["total_turnover"]
        features["bt_avg_turnover"] = df["avg_turnover"]
        
        # 2. 折溢价特征（对极端值进行winsorize）
        features["bt_avg_premium"] = winsorize_series(df["avg_premium"], 0.01, 0.99)
        features["bt_median_premium"] = winsorize_series(df["median_premium"], 0.01, 0.99)
        features["bt_std_premium"] = df["std_premium"]
        
        # 折价/溢价比例
        total = df["trade_count"] + 1
        features["bt_discount_ratio"] = df["discount_count"] / total
        features["bt_premium_ratio"] = df["premium_count"] / total
        features["bt_discount_premium_diff"] = features["bt_discount_ratio"] - features["bt_premium_ratio"]
        
        # 3. 大额交易
        features["bt_large_trade_count"] = df["large_trade_count"]
        features["bt_large_trade_amount"] = df["large_trade_amount"]
        features["bt_large_trade_ratio"] = df["large_trade_amount"] / (df["total_turnover"] + 0.01)
        
        # 4. 深度折价
        features["bt_deep_discount_count"] = df["deep_discount_count"]
        features["bt_deep_discount_ratio"] = df["deep_discount_count"] / total
        
        # 5. 溢价成交额占比
        features["bt_premium_turnover"] = df["premium_turnover"]
        features["bt_premium_turnover_ratio"] = df["premium_turnover"] / (df["total_turnover"] + 0.01)
        
        # ==================== 滚动窗口聚合（平滑稀疏性） ====================
        
        # 6. 滚动窗口累计（5日/10日窗口）
        features["bt_trade_count_sum5"] = features["bt_trade_count"].rolling(5, min_periods=1).sum()
        features["bt_trade_count_sum10"] = features["bt_trade_count"].rolling(10, min_periods=3).sum()
        features["bt_turnover_sum5"] = features["bt_total_turnover"].rolling(5, min_periods=1).sum()
        features["bt_turnover_sum10"] = features["bt_total_turnover"].rolling(10, min_periods=3).sum()
        features["bt_turnover_sum20"] = features["bt_total_turnover"].rolling(20, min_periods=5).sum()
        
        # 7. 滚动窗口平均
        features["bt_turnover_ma5"] = features["bt_total_turnover"].rolling(5, min_periods=1).mean()
        features["bt_turnover_ma10"] = features["bt_total_turnover"].rolling(10, min_periods=3).mean()
        features["bt_turnover_ma20"] = features["bt_total_turnover"].rolling(20, min_periods=5).mean()
        
        # 8. 滚动窗口折溢价（基于累计数据，更稳定）
        features["bt_discount_sum5"] = df["discount_count"].rolling(5, min_periods=1).sum()
        features["bt_premium_sum5"] = df["premium_count"].rolling(5, min_periods=1).sum()
        features["rolling_discount_ratio_5d"] = features["bt_discount_sum5"] / (features["bt_trade_count_sum5"] + 1)
        features["rolling_premium_ratio_5d"] = features["bt_premium_sum5"] / (features["bt_trade_count_sum5"] + 1)
        features["rolling_discount_premium_diff_5d"] = features["rolling_discount_ratio_5d"] - features["rolling_premium_ratio_5d"]
        
        # 9. 滚动窗口折溢价均值
        features["bt_premium_ma5"] = features["bt_avg_premium"].rolling(5, min_periods=1).mean()
        features["bt_premium_ma10"] = features["bt_avg_premium"].rolling(10, min_periods=3).mean()
        features["bt_premium_ma20"] = features["bt_avg_premium"].rolling(20, min_periods=5).mean()
        
        # 10. 大额交易滚动累计
        features["bt_large_trade_sum5"] = features["bt_large_trade_count"].rolling(5, min_periods=1).sum()
        features["bt_large_amount_sum5"] = features["bt_large_trade_amount"].rolling(5, min_periods=1).sum()
        features["rolling_large_ratio_5d"] = features["bt_large_amount_sum5"] / (features["bt_turnover_sum5"] + 0.01)
        
        # ==================== 覆盖率加权指标 ====================
        
        # 11. 覆盖率加权成交额
        features["weighted_turnover"] = features["bt_total_turnover"] * features["coverage_weight"]
        features["weighted_turnover_ma5"] = features["weighted_turnover"].rolling(5, min_periods=1).mean()
        
        # 12. 覆盖率加权折溢价
        features["weighted_premium"] = features["bt_avg_premium"] * features["coverage_weight"]
        features["weighted_premium_ma5"] = features["weighted_premium"].rolling(5, min_periods=1).mean()
        
        # ==================== 动量指标 ====================
        
        # 13. 成交额动量
        features["bt_turnover_momentum"] = features["bt_turnover_ma5"] / features["bt_turnover_ma20"].replace(0, np.nan)
        features["bt_turnover_momentum_10_20"] = features["bt_turnover_ma10"] / features["bt_turnover_ma20"].replace(0, np.nan)
        
        # 14. 折溢价动量
        features["bt_premium_momentum"] = features["bt_premium_ma5"] - features["bt_premium_ma20"]
        
        # 15. 活跃度变化
        features["bt_activity_ma5"] = features["bt_trade_count"].rolling(5, min_periods=1).mean()
        features["bt_activity_change_5d"] = features["bt_activity_ma5"] / features["bt_activity_ma5"].shift(5).replace(0, np.nan) - 1
        
        # ==================== 标准化 ====================
        
        # 16. 标准化（基于滚动窗口数据）
        cols_to_normalize = [
            "bt_total_turnover", "bt_avg_premium", 
            "bt_discount_premium_diff", "bt_large_trade_amount",
            "bt_turnover_sum5", "rolling_discount_premium_diff_5d"
        ]
        for col in cols_to_normalize:
            if col in features.columns:
                features[f"{col}_zscore"] = rolling_zscore(features[col], 250)
                features[f"{col}_pctl"] = rolling_percentile(features[col], 500)
        
        return features
