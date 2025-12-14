"""
涨跌停行为特征获取器

基于 tushare.stock_limitlist 表，计算涨跌停相关的短线情绪特征。

功能定位：
- 聚焦涨跌停的"行为特征"：连板高度、炸板率、封板时间、行业分布
- 数据源：stock_limitlist（专业涨跌停表，有精确的封板/炸板信息）
- 适用场景：短线情绪判断、打板策略参考

与 risk_appetite.py 的区分：
- limit_features: 涨跌停行为的精细刻画（连板、炸板、封板时间）
- risk_appetite: 边缘市场资金流向（可转债、ST、北交所、微盘股的成交额占比）
"""

from __future__ import annotations

from typing import Optional
import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry
from data_infra.cleaners.transforms import rolling_zscore, rolling_percentile


@FetcherRegistry.register
class LimitUpDownFeaturesFetcher(BaseFetcher):
    """涨跌停特征获取器
    
    计算涨跌停相关的市场情绪特征，包括：
    - 涨停/跌停家数及比例
    - 连板高度分布
    - 炸板率（封板失败率）
    - 涨跌停成交额
    """
    
    name = "limit_updown_features"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取涨跌停特征
        
        使用 stock_st 表动态识别 ST 股票，避免名称匹配的不准确性。
        stock_st 表记录每日 ST 状态，可精确判断某只股票在某天是否为 ST。
        """
        
        query = f"""
        WITH limit_with_st AS (
            -- 将涨跌停数据与 ST 状态关联
            SELECT 
                l.trade_date,
                l.ts_code,
                l.name,
                l."limit",
                l.amount,
                l.open_times,
                l.limit_times,
                l.first_time,
                CASE WHEN s.ts_code IS NOT NULL THEN 1 ELSE 0 END as is_st
            FROM tushare.stock_limitlist l
            LEFT JOIN tushare.stock_st s 
                ON l.ts_code = s.ts_code AND l.trade_date = s.trade_date
            WHERE l.trade_date >= '{start_date}' AND l.trade_date <= '{end_date}'
        )
        SELECT 
            trade_date,
            
            -- 涨跌停家数（总体 + 分板块）
            SUM(CASE WHEN "limit" = 'U' THEN 1 ELSE 0 END) as limit_up_count_all,
            SUM(CASE WHEN "limit" = 'D' THEN 1 ELSE 0 END) as limit_down_count_all,

            -- ST 涨跌停（使用 stock_st 表精确识别）
            SUM(CASE WHEN "limit" = 'U' AND is_st = 1 THEN 1 ELSE 0 END) as limit_up_count_st,
            SUM(CASE WHEN "limit" = 'D' AND is_st = 1 THEN 1 ELSE 0 END) as limit_down_count_st,

            -- 非 ST 涨跌停（用于总体情绪 proxy）
            SUM(CASE WHEN "limit" = 'U' AND is_st = 0 THEN 1 ELSE 0 END) as limit_up_count_non_st,
            SUM(CASE WHEN "limit" = 'D' AND is_st = 0 THEN 1 ELSE 0 END) as limit_down_count_non_st,

            -- 20cm 板（科创 + 创业，非 ST）
            SUM(
                CASE 
                    WHEN "limit" = 'U'
                         AND is_st = 0
                         AND (ts_code LIKE '688%%.SH' OR ts_code LIKE '689%%.SH' OR ts_code LIKE '300%%.SZ')
                    THEN 1 ELSE 0 END
            ) as limit_up_count_20cm,
            SUM(
                CASE 
                    WHEN "limit" = 'D'
                         AND is_st = 0
                         AND (ts_code LIKE '688%%.SH' OR ts_code LIKE '689%%.SH' OR ts_code LIKE '300%%.SZ')
                    THEN 1 ELSE 0 END
            ) as limit_down_count_20cm,

            -- 10cm 主板（非 ST、非 20cm）
            SUM(
                CASE 
                    WHEN "limit" = 'U'
                         AND is_st = 0
                         AND NOT (ts_code LIKE '688%%.SH' OR ts_code LIKE '689%%.SH' OR ts_code LIKE '300%%.SZ')
                    THEN 1 ELSE 0 END
            ) as limit_up_count_main,
            SUM(
                CASE 
                    WHEN "limit" = 'D'
                         AND is_st = 0
                         AND NOT (ts_code LIKE '688%%.SH' OR ts_code LIKE '689%%.SH' OR ts_code LIKE '300%%.SZ')
                    THEN 1 ELSE 0 END
            ) as limit_down_count_main,
            
            -- 涨跌停成交额（亿元，总体 + 非 ST）
            SUM(CASE WHEN "limit" = 'U' THEN amount ELSE 0 END) / 100000000 as limit_up_amount_all,
            SUM(CASE WHEN "limit" = 'D' THEN amount ELSE 0 END) / 100000000 as limit_down_amount_all,
            SUM(CASE WHEN "limit" = 'U' AND is_st = 0 THEN amount ELSE 0 END) / 100000000 as limit_up_amount_non_st,
            SUM(CASE WHEN "limit" = 'D' AND is_st = 0 THEN amount ELSE 0 END) / 100000000 as limit_down_amount_non_st,
            
            -- 打开次数分布（炸板情况，总体 + 非 ST）
            AVG(CASE WHEN "limit" = 'U' THEN open_times ELSE NULL END) as avg_open_times_up_all,
            AVG(CASE WHEN "limit" = 'U' AND is_st = 0 THEN open_times ELSE NULL END) as avg_open_times_up_non_st,
            SUM(CASE WHEN "limit" = 'U' AND open_times > 0 THEN 1 ELSE 0 END) as broken_limit_count_all,
            SUM(CASE WHEN "limit" = 'U' AND open_times > 0 AND is_st = 0 THEN 1 ELSE 0 END) as broken_limit_count_non_st,
            
            -- 连板分布（仍按非 ST 涨停口径）
            SUM(CASE WHEN "limit" = 'U' AND is_st = 0 AND limit_times >= 2 THEN 1 ELSE 0 END) as consec_limit_2_count,
            SUM(CASE WHEN "limit" = 'U' AND is_st = 0 AND limit_times >= 3 THEN 1 ELSE 0 END) as consec_limit_3_count,
            SUM(CASE WHEN "limit" = 'U' AND is_st = 0 AND limit_times >= 5 THEN 1 ELSE 0 END) as consec_limit_5_count,
            MAX(CASE WHEN "limit" = 'U' AND is_st = 0 THEN limit_times ELSE 0 END) as max_consec_limit,
            
            -- 封板时间分布（总体 + 非 ST）
            -- first_time 格式为 'HHMMSS'（如 '103951'），转为整数与 100000 比较判断是否早于 10:00:00
            SUM(CASE WHEN "limit" = 'U' AND CAST(first_time AS INTEGER) < 100000 THEN 1 ELSE 0 END) as early_limit_count_all,
            SUM(
                CASE 
                    WHEN "limit" = 'U' AND CAST(first_time AS INTEGER) < 100000 AND is_st = 0
                    THEN 1 ELSE 0 END
            ) as early_limit_count_non_st
            
        FROM limit_with_st
        GROUP BY trade_date
        ORDER BY trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No limit up/down data")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        features = pd.DataFrame(index=df.index)
        
        # 1. 基础涨跌停统计
        # 总体统计（含 ST），作为参考
        features["limit_up_count_all"] = df["limit_up_count_all"]
        features["limit_down_count_all"] = df["limit_down_count_all"]

        # 非 ST 总体统计，作为“主”口径（情绪 proxy）
        features["limit_up_count"] = df["limit_up_count_non_st"]
        features["limit_down_count"] = df["limit_down_count_non_st"]
        features["limit_up_down_ratio"] = features["limit_up_count"] / (features["limit_down_count"] + 1)
        features["limit_up_down_diff"] = features["limit_up_count"] - features["limit_down_count"]

        # 分板块统计（非 ST）
        features["limit_up_count_main"] = df["limit_up_count_main"]
        features["limit_down_count_main"] = df["limit_down_count_main"]
        features["limit_up_count_20cm"] = df["limit_up_count_20cm"]
        features["limit_down_count_20cm"] = df["limit_down_count_20cm"]
        features["limit_up_count_st"] = df["limit_up_count_st"]
        features["limit_down_count_st"] = df["limit_down_count_st"]
        
        # 2. 成交额
        # 总体成交额（含 ST）
        features["limit_up_amount_all"] = df["limit_up_amount_all"]
        features["limit_down_amount_all"] = df["limit_down_amount_all"]
        # 非 ST 口径
        features["limit_up_amount"] = df["limit_up_amount_non_st"]
        features["limit_down_amount"] = df["limit_down_amount_non_st"]
        
        # 3. 炸板率（非 ST 口径）
        features["broken_limit_ratio"] = df["broken_limit_count_non_st"] / (features["limit_up_count"] + 1)
        features["avg_open_times"] = df["avg_open_times_up_non_st"]
        
        # 4. 连板高度（非 ST）
        features["consec_2_count"] = df["consec_limit_2_count"]
        features["consec_3_count"] = df["consec_limit_3_count"]
        features["consec_5_count"] = df["consec_limit_5_count"]
        features["max_consec_limit"] = df["max_consec_limit"]
        features["consec_ratio"] = df["consec_limit_2_count"] / (features["limit_up_count"] + 1)
        
        # 5. 早盘封板率（市场情绪强弱，非 ST）
        features["early_limit_ratio"] = df["early_limit_count_non_st"] / (features["limit_up_count"] + 1)
        
        # 6. 标准化
        for col in ["limit_up_count", "limit_up_down_ratio", "max_consec_limit", "early_limit_ratio"]:
            features[f"{col}_zscore"] = rolling_zscore(features[col], 250)
            features[f"{col}_pctl"] = rolling_percentile(features[col], 1000)
        
        # 7. 移动平均
        features["limit_up_count_ma5"] = features["limit_up_count"].rolling(5).mean()
        features["limit_up_count_ma20"] = features["limit_up_count"].rolling(20).mean()
        
        return features


@FetcherRegistry.register
class LimitIndustryDistributionFetcher(BaseFetcher):
    """涨跌停行业分布特征获取器
    
    计算涨跌停在各行业的分布，用于判断热点板块。
    """
    
    name = "limit_industry_distribution"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取涨跌停行业分布特征"""
        
        query = f"""
        SELECT 
            trade_date,
            industry,
            SUM(CASE WHEN "limit" = 'U' THEN 1 ELSE 0 END) as limit_up_count,
            SUM(CASE WHEN "limit" = 'D' THEN 1 ELSE 0 END) as limit_down_count
        FROM tushare.stock_limitlist
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
          AND industry IS NOT NULL
        GROUP BY trade_date, industry
        ORDER BY trade_date, industry
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No limit industry data")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        
        # 计算行业集中度
        daily_features = []
        
        for date, group in df.groupby("trade_date"):
            total_up = group["limit_up_count"].sum()
            total_down = group["limit_down_count"].sum()
            
            if total_up > 0:
                # 涨停行业集中度（HHI）
                up_shares = group["limit_up_count"] / total_up
                up_hhi = (up_shares ** 2).sum()
                
                # 最热门行业占比
                top1_up_ratio = group["limit_up_count"].max() / total_up
                top3_up_ratio = group.nlargest(3, "limit_up_count")["limit_up_count"].sum() / total_up
                
                # 涨停行业数量
                up_industry_count = (group["limit_up_count"] > 0).sum()
            else:
                up_hhi = 0
                top1_up_ratio = 0
                top3_up_ratio = 0
                up_industry_count = 0
            
            daily_features.append({
                "trade_date": date,
                "limit_up_hhi": up_hhi,
                "top1_industry_up_ratio": top1_up_ratio,
                "top3_industry_up_ratio": top3_up_ratio,
                "up_industry_count": up_industry_count,
                "total_limit_up": total_up,
                "total_limit_down": total_down,
            })
        
        features = pd.DataFrame(daily_features).set_index("trade_date")
        
        # 标准化
        features["limit_up_hhi_zscore"] = rolling_zscore(features["limit_up_hhi"], 250)
        features["up_industry_count_zscore"] = rolling_zscore(features["up_industry_count"], 250)
        
        return features
