"""
市场技术特征获取器

基于 tushare.stock_factor_pro 表，计算常用横截面技术特征，
包括动量、波动、成交活跃度、价量背离等，供择时/选股共用。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry
from data_infra.cleaners.transforms import rolling_zscore, rolling_percentile


@FetcherRegistry.register
class MarketTechnicalFetcher(BaseFetcher):
    """市场技术特征获取器
    
    计算全市场个股的横截面技术特征聚合，包括：
    
    1. 动量特征：
       - 5/10/20/60日动量分布（中位数、分位数）
       - 动量强度（正动量股票比例）
       - 动量分化（动量标准差）
    
    2. 波动特征：
       - 20/60日实现波动率分布
       - 波动率变化（短期/长期比）
       - 高波动股票比例
    
    3. 成交活跃度：
       - 量比分布
       - 放量/缩量股票比例
       - 成交额集中度变化
    
    4. 价量背离：
       - 价涨量缩/价跌量增比例
       - 量价相关性
    """
    
    name = "market_technical"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取横截面技术特征"""
        
        # 一次性获取所有需要的字段
        # 注意：stock_factor_pro 表无 vol 字段，使用 volume 替代
        # PostgreSQL 不允许在同一 SELECT 中引用别名，需要嵌套子查询
        query = f"""
        WITH raw_data AS (
            -- 第一层：获取原始字段
            SELECT 
                trade_date,
                ts_code,
                close_hfq,
                pct_chg,
                amount,
                volume,
                turnover_rate_f
            FROM tushare.stock_factor_pro
            WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        ),
        base AS (
            -- 第二层：计算窗口函数（直接使用 volume）
            SELECT 
                trade_date,
                ts_code,
                close_hfq,
                pct_chg,
                amount,
                volume,
                turnover_rate_f,
                -- 动量：使用后复权价格计算
                (close_hfq / NULLIF(LAG(close_hfq, 5) OVER (PARTITION BY ts_code ORDER BY trade_date), 0) - 1) * 100 as mom_5d,
                (close_hfq / NULLIF(LAG(close_hfq, 10) OVER (PARTITION BY ts_code ORDER BY trade_date), 0) - 1) * 100 as mom_10d,
                (close_hfq / NULLIF(LAG(close_hfq, 20) OVER (PARTITION BY ts_code ORDER BY trade_date), 0) - 1) * 100 as mom_20d,
                (close_hfq / NULLIF(LAG(close_hfq, 60) OVER (PARTITION BY ts_code ORDER BY trade_date), 0) - 1) * 100 as mom_60d,
                -- 成交量变化（直接使用 volume）
                volume / NULLIF(AVG(volume) OVER (PARTITION BY ts_code ORDER BY trade_date ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING), 0) as vol_ratio_5d,
                volume / NULLIF(AVG(volume) OVER (PARTITION BY ts_code ORDER BY trade_date ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING), 0) as vol_ratio_20d,
                -- 波动率（20日）
                STDDEV(pct_chg) OVER (PARTITION BY ts_code ORDER BY trade_date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW) * SQRT(252) as vol_20d,
                -- 波动率（60日）
                STDDEV(pct_chg) OVER (PARTITION BY ts_code ORDER BY trade_date ROWS BETWEEN 59 PRECEDING AND CURRENT ROW) * SQRT(252) as vol_60d
            FROM raw_data
        )
        SELECT 
            trade_date,
            COUNT(*) as total_count,
            
            -- 动量分布
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY mom_5d) FILTER (WHERE mom_5d IS NOT NULL) as mom_5d_median,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY mom_10d) FILTER (WHERE mom_10d IS NOT NULL) as mom_10d_median,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY mom_20d) FILTER (WHERE mom_20d IS NOT NULL) as mom_20d_median,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY mom_60d) FILTER (WHERE mom_60d IS NOT NULL) as mom_60d_median,
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY mom_20d) FILTER (WHERE mom_20d IS NOT NULL) as mom_20d_q25,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY mom_20d) FILTER (WHERE mom_20d IS NOT NULL) as mom_20d_q75,
            STDDEV(mom_20d) FILTER (WHERE mom_20d IS NOT NULL) as mom_20d_std,
            
            -- 动量强度（正动量比例）
            SUM(CASE WHEN mom_5d > 0 THEN 1 ELSE 0 END)::float / NULLIF(COUNT(*) FILTER (WHERE mom_5d IS NOT NULL), 0) as mom_5d_pos_ratio,
            SUM(CASE WHEN mom_20d > 0 THEN 1 ELSE 0 END)::float / NULLIF(COUNT(*) FILTER (WHERE mom_20d IS NOT NULL), 0) as mom_20d_pos_ratio,
            SUM(CASE WHEN mom_60d > 0 THEN 1 ELSE 0 END)::float / NULLIF(COUNT(*) FILTER (WHERE mom_60d IS NOT NULL), 0) as mom_60d_pos_ratio,
            
            -- 强动量股票比例（20日涨幅>10%）
            SUM(CASE WHEN mom_20d > 10 THEN 1 ELSE 0 END)::float / NULLIF(COUNT(*) FILTER (WHERE mom_20d IS NOT NULL), 0) as strong_mom_ratio,
            -- 弱动量股票比例（20日跌幅>10%）
            SUM(CASE WHEN mom_20d < -10 THEN 1 ELSE 0 END)::float / NULLIF(COUNT(*) FILTER (WHERE mom_20d IS NOT NULL), 0) as weak_mom_ratio,
            
            -- 波动率分布
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY vol_20d) FILTER (WHERE vol_20d IS NOT NULL AND vol_20d > 0) as vol_20d_median,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY vol_60d) FILTER (WHERE vol_60d IS NOT NULL AND vol_60d > 0) as vol_60d_median,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY vol_20d) FILTER (WHERE vol_20d IS NOT NULL AND vol_20d > 0) as vol_20d_q75,
            AVG(vol_20d) FILTER (WHERE vol_20d IS NOT NULL AND vol_20d > 0) as vol_20d_mean,
            
            -- 高波动股票比例（年化波动>50%）
            SUM(CASE WHEN vol_20d > 50 THEN 1 ELSE 0 END)::float / NULLIF(COUNT(*) FILTER (WHERE vol_20d IS NOT NULL), 0) as high_vol_ratio,
            -- 低波动股票比例（年化波动<20%）
            SUM(CASE WHEN vol_20d < 20 AND vol_20d > 0 THEN 1 ELSE 0 END)::float / NULLIF(COUNT(*) FILTER (WHERE vol_20d IS NOT NULL), 0) as low_vol_ratio,
            
            -- 量比分布
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY vol_ratio_5d) FILTER (WHERE vol_ratio_5d IS NOT NULL AND vol_ratio_5d > 0) as vol_ratio_5d_median,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY vol_ratio_20d) FILTER (WHERE vol_ratio_20d IS NOT NULL AND vol_ratio_20d > 0) as vol_ratio_20d_median,
            
            -- 放量/缩量股票比例
            SUM(CASE WHEN vol_ratio_5d > 1.5 THEN 1 ELSE 0 END)::float / NULLIF(COUNT(*) FILTER (WHERE vol_ratio_5d IS NOT NULL), 0) as vol_expand_ratio,
            SUM(CASE WHEN vol_ratio_5d < 0.7 THEN 1 ELSE 0 END)::float / NULLIF(COUNT(*) FILTER (WHERE vol_ratio_5d IS NOT NULL), 0) as vol_shrink_ratio,
            
            -- 价量背离
            -- 价涨量缩（pct_chg>0 且 vol_ratio<0.8）
            SUM(CASE WHEN pct_chg > 0 AND vol_ratio_5d < 0.8 THEN 1 ELSE 0 END)::float / NULLIF(COUNT(*) FILTER (WHERE vol_ratio_5d IS NOT NULL), 0) as price_up_vol_down_ratio,
            -- 价跌量增（pct_chg<0 且 vol_ratio>1.2）
            SUM(CASE WHEN pct_chg < 0 AND vol_ratio_5d > 1.2 THEN 1 ELSE 0 END)::float / NULLIF(COUNT(*) FILTER (WHERE vol_ratio_5d IS NOT NULL), 0) as price_down_vol_up_ratio,
            
            -- 量价同向比例（健康市场特征）
            SUM(CASE WHEN (pct_chg > 0 AND vol_ratio_5d > 1) OR (pct_chg < 0 AND vol_ratio_5d < 1) THEN 1 ELSE 0 END)::float / NULLIF(COUNT(*) FILTER (WHERE vol_ratio_5d IS NOT NULL), 0) as vol_price_aligned_ratio
            
        FROM base
        GROUP BY trade_date
        ORDER BY trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No cross-section technical data")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        return self._compute_derived_features(df)
    
    def _compute_derived_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算衍生特征"""
        features = pd.DataFrame(index=df.index)
        
        # === 动量特征 ===
        features["Mom_5D_Median"] = df["mom_5d_median"]
        features["Mom_10D_Median"] = df["mom_10d_median"]
        features["Mom_20D_Median"] = df["mom_20d_median"]
        features["Mom_60D_Median"] = df["mom_60d_median"]
        features["Mom_20D_Spread"] = df["mom_20d_q75"] - df["mom_20d_q25"]  # IQR
        features["Mom_20D_Dispersion"] = df["mom_20d_std"]  # 动量分化程度
        
        # 动量强度
        features["Mom_5D_Pos_Ratio"] = df["mom_5d_pos_ratio"]
        features["Mom_20D_Pos_Ratio"] = df["mom_20d_pos_ratio"]
        features["Mom_60D_Pos_Ratio"] = df["mom_60d_pos_ratio"]
        features["Strong_Mom_Ratio"] = df["strong_mom_ratio"]
        features["Weak_Mom_Ratio"] = df["weak_mom_ratio"]
        features["Mom_Strength_Diff"] = df["strong_mom_ratio"] - df["weak_mom_ratio"]
        
        # === 波动特征 ===
        features["Vol_20D_Median"] = df["vol_20d_median"]
        features["Vol_60D_Median"] = df["vol_60d_median"]
        features["Vol_20D_Q75"] = df["vol_20d_q75"]
        features["Vol_20D_Mean"] = df["vol_20d_mean"]
        features["High_Vol_Ratio"] = df["high_vol_ratio"]
        features["Low_Vol_Ratio"] = df["low_vol_ratio"]
        
        # 波动率变化（短期/长期）
        features["Vol_Ratio_20_60"] = df["vol_20d_median"] / df["vol_60d_median"].replace(0, np.nan)
        
        # === 成交活跃度 ===
        features["Vol_Ratio_5D_Median"] = df["vol_ratio_5d_median"]
        features["Vol_Ratio_20D_Median"] = df["vol_ratio_20d_median"]
        features["Vol_Expand_Ratio"] = df["vol_expand_ratio"]
        features["Vol_Shrink_Ratio"] = df["vol_shrink_ratio"]
        features["Vol_Activity_Diff"] = df["vol_expand_ratio"] - df["vol_shrink_ratio"]
        
        # === 价量背离 ===
        features["Price_Up_Vol_Down_Ratio"] = df["price_up_vol_down_ratio"]
        features["Price_Down_Vol_Up_Ratio"] = df["price_down_vol_up_ratio"]
        features["Vol_Price_Aligned_Ratio"] = df["vol_price_aligned_ratio"]
        # 背离强度（背离比例之和，越高越不健康）
        features["Divergence_Intensity"] = (
            df["price_up_vol_down_ratio"] + df["price_down_vol_up_ratio"]
        )
        
        # === 标准化 ===
        zscore_cols = [
            "Mom_20D_Median", "Mom_20D_Pos_Ratio", "Mom_Strength_Diff",
            "Vol_20D_Median", "Vol_Ratio_20_60",
            "Vol_Activity_Diff", "Divergence_Intensity"
        ]
        for col in zscore_cols:
            if col in features.columns:
                features[f"{col}_ZScore"] = rolling_zscore(features[col], 252)
        
        pctl_cols = [
            "Mom_20D_Median", "Vol_20D_Median", "Vol_Price_Aligned_Ratio"
        ]
        for col in pctl_cols:
            if col in features.columns:
                features[f"{col}_Pctl"] = rolling_percentile(features[col], 500)
        
        # === 变化率 ===
        features["Mom_20D_Median_Chg5D"] = features["Mom_20D_Median"].diff(5)
        features["Vol_20D_Median_Chg5D"] = features["Vol_20D_Median"].diff(5)
        
        return features
