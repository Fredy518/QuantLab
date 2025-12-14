"""
股东增减持特征 - 周频版本

数据来源：tushare.stock_holdertrade

设计理念：
- 股东增减持反映内部人对公司前景的判断
- 高管(G)、公司(C)、个人(P)三类股东行为含义不同
- 增持是看多信号，减持是看空信号
- 以周为聚合单位，统计净增减持金额和家数

周定义说明：
- 使用 DATE_TRUNC('week') 按 ISO 周（周一起始）聚合
- week_start 为该周周一日期
- 若需对齐至周五，下游可用 week_start + 4 days
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry
from data_infra.cleaners.transforms import rolling_zscore, rolling_percentile


@FetcherRegistry.register
class HolderTradeWeeklyFetcher(BaseFetcher):
    """
    股东增减持特征 - 周频版本
    
    核心指标：
    - 周净增减持金额（增持-减持）
    - 增减持家数比
    - 按股东类型分层（高管/公司/个人）
    - 大额增减持（>1亿）
    """
    
    name = "holdertrade_weekly"
    frequency = "weekly"
    output_subdir = "weekly"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取周度聚合的股东增减持数据"""
        
        # stock_holdertrade 字段：
        # - holder_type: G=高管, C=公司, P=个人
        # - in_de: IN=增持, DE=减持
        # - change_vol: 变动数量（股）
        # - change_ratio: 变动比例(%)
        # - avg_price: 成交均价
        query = f"""
        SELECT 
            DATE_TRUNC('week', ann_date)::date as week_start,
            
            -- 总体统计
            COUNT(*) as record_count,
            COUNT(DISTINCT ts_code) as stock_count,
            
            -- 增持统计
            SUM(CASE WHEN in_de = 'IN' THEN 1 ELSE 0 END) as increase_count,
            SUM(CASE WHEN in_de = 'IN' THEN COALESCE(change_vol * avg_price, 0) ELSE 0 END) / 1e8 as increase_amount,
            COUNT(DISTINCT CASE WHEN in_de = 'IN' THEN ts_code END) as increase_stock_count,
            
            -- 减持统计
            SUM(CASE WHEN in_de = 'DE' THEN 1 ELSE 0 END) as decrease_count,
            SUM(CASE WHEN in_de = 'DE' THEN COALESCE(change_vol * avg_price, 0) ELSE 0 END) / 1e8 as decrease_amount,
            COUNT(DISTINCT CASE WHEN in_de = 'DE' THEN ts_code END) as decrease_stock_count,
            
            -- 高管(G)增减持
            SUM(CASE WHEN holder_type = 'G' AND in_de = 'IN' THEN 1 ELSE 0 END) as exec_increase_count,
            SUM(CASE WHEN holder_type = 'G' AND in_de = 'DE' THEN 1 ELSE 0 END) as exec_decrease_count,
            SUM(CASE WHEN holder_type = 'G' AND in_de = 'IN' THEN COALESCE(change_vol * avg_price, 0) ELSE 0 END) / 1e8 as exec_increase_amount,
            SUM(CASE WHEN holder_type = 'G' AND in_de = 'DE' THEN COALESCE(change_vol * avg_price, 0) ELSE 0 END) / 1e8 as exec_decrease_amount,
            
            -- 公司(C)增减持
            SUM(CASE WHEN holder_type = 'C' AND in_de = 'IN' THEN 1 ELSE 0 END) as corp_increase_count,
            SUM(CASE WHEN holder_type = 'C' AND in_de = 'DE' THEN 1 ELSE 0 END) as corp_decrease_count,
            SUM(CASE WHEN holder_type = 'C' AND in_de = 'IN' THEN COALESCE(change_vol * avg_price, 0) ELSE 0 END) / 1e8 as corp_increase_amount,
            SUM(CASE WHEN holder_type = 'C' AND in_de = 'DE' THEN COALESCE(change_vol * avg_price, 0) ELSE 0 END) / 1e8 as corp_decrease_amount,
            
            -- 个人(P)增减持
            SUM(CASE WHEN holder_type = 'P' AND in_de = 'IN' THEN 1 ELSE 0 END) as person_increase_count,
            SUM(CASE WHEN holder_type = 'P' AND in_de = 'DE' THEN 1 ELSE 0 END) as person_decrease_count,
            SUM(CASE WHEN holder_type = 'P' AND in_de = 'IN' THEN COALESCE(change_vol * avg_price, 0) ELSE 0 END) / 1e8 as person_increase_amount,
            SUM(CASE WHEN holder_type = 'P' AND in_de = 'DE' THEN COALESCE(change_vol * avg_price, 0) ELSE 0 END) / 1e8 as person_decrease_amount,
            
            -- 大额增减持（>1亿元）
            SUM(CASE WHEN in_de = 'IN' AND change_vol * avg_price > 1e8 THEN 1 ELSE 0 END) as large_increase_count,
            SUM(CASE WHEN in_de = 'DE' AND change_vol * avg_price > 1e8 THEN 1 ELSE 0 END) as large_decrease_count,
            SUM(CASE WHEN in_de = 'IN' AND change_vol * avg_price > 1e8 THEN change_vol * avg_price ELSE 0 END) / 1e8 as large_increase_amount,
            SUM(CASE WHEN in_de = 'DE' AND change_vol * avg_price > 1e8 THEN change_vol * avg_price ELSE 0 END) / 1e8 as large_decrease_amount,
            
            -- 交易日数
            COUNT(DISTINCT ann_date) as trading_days
            
        FROM tushare.stock_holdertrade
        WHERE ann_date >= '{start_date}' AND ann_date <= '{end_date}'
          AND change_vol IS NOT NULL
        GROUP BY DATE_TRUNC('week', ann_date)
        ORDER BY week_start
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No holder trade weekly data")
            return pd.DataFrame()
        
        df["week_start"] = pd.to_datetime(df["week_start"])
        df = df.set_index("week_start")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        return df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算周度股东增减持指标"""
        if df.empty:
            return pd.DataFrame()
        
        features = pd.DataFrame(index=df.index)
        
        # 1. 基础统计
        features["ht_record_count"] = df["record_count"]
        features["ht_stock_count"] = df["stock_count"]
        features["ht_trading_days"] = df["trading_days"]
        
        # 2. 增减持数量
        features["ht_increase_count"] = df["increase_count"]
        features["ht_decrease_count"] = df["decrease_count"]
        features["ht_net_count"] = df["increase_count"] - df["decrease_count"]
        
        # 3. 增减持金额
        features["ht_increase_amount"] = df["increase_amount"]
        features["ht_decrease_amount"] = df["decrease_amount"]
        features["ht_net_amount"] = df["increase_amount"] - df["decrease_amount"]
        
        # 4. 增减持比例
        total_count = df["increase_count"] + df["decrease_count"] + 1
        features["ht_increase_ratio"] = df["increase_count"] / total_count
        features["ht_decrease_ratio"] = df["decrease_count"] / total_count
        features["ht_net_ratio"] = features["ht_net_count"] / total_count
        
        # 5. 高管增减持
        features["ht_exec_increase_count"] = df["exec_increase_count"]
        features["ht_exec_decrease_count"] = df["exec_decrease_count"]
        features["ht_exec_net_count"] = df["exec_increase_count"] - df["exec_decrease_count"]
        features["ht_exec_increase_amount"] = df["exec_increase_amount"]
        features["ht_exec_decrease_amount"] = df["exec_decrease_amount"]
        features["ht_exec_net_amount"] = df["exec_increase_amount"] - df["exec_decrease_amount"]
        
        # 6. 公司增减持
        features["ht_corp_increase_count"] = df["corp_increase_count"]
        features["ht_corp_decrease_count"] = df["corp_decrease_count"]
        features["ht_corp_net_count"] = df["corp_increase_count"] - df["corp_decrease_count"]
        features["ht_corp_net_amount"] = df["corp_increase_amount"] - df["corp_decrease_amount"]
        
        # 7. 个人增减持
        features["ht_person_increase_count"] = df["person_increase_count"]
        features["ht_person_decrease_count"] = df["person_decrease_count"]
        features["ht_person_net_count"] = df["person_increase_count"] - df["person_decrease_count"]
        features["ht_person_net_amount"] = df["person_increase_amount"] - df["person_decrease_amount"]
        
        # 8. 大额增减持
        features["ht_large_increase_count"] = df["large_increase_count"]
        features["ht_large_decrease_count"] = df["large_decrease_count"]
        features["ht_large_net_count"] = df["large_increase_count"] - df["large_decrease_count"]
        features["ht_large_increase_amount"] = df["large_increase_amount"]
        features["ht_large_decrease_amount"] = df["large_decrease_amount"]
        features["ht_large_net_amount"] = df["large_increase_amount"] - df["large_decrease_amount"]
        
        # 9. 周环比
        features["ht_net_count_wow"] = features["ht_net_count"].diff()
        features["ht_net_amount_wow"] = features["ht_net_amount"].diff()
        features["ht_increase_ratio_wow"] = features["ht_increase_ratio"].diff()
        
        # 10. 4周移动平均
        features["ht_net_count_ma4w"] = features["ht_net_count"].rolling(4, min_periods=2).mean()
        features["ht_net_amount_ma4w"] = features["ht_net_amount"].rolling(4, min_periods=2).mean()
        features["ht_increase_ratio_ma4w"] = features["ht_increase_ratio"].rolling(4, min_periods=2).mean()
        features["ht_exec_net_amount_ma4w"] = features["ht_exec_net_amount"].rolling(4, min_periods=2).mean()
        
        # 11. 动量
        features["ht_net_count_momentum"] = features["ht_net_count"] - features["ht_net_count_ma4w"]
        features["ht_net_amount_momentum"] = features["ht_net_amount"] - features["ht_net_amount_ma4w"]
        
        # 12. 累计（4周/13周）
        features["ht_net_amount_sum4w"] = features["ht_net_amount"].rolling(4, min_periods=2).sum()
        features["ht_net_amount_sum13w"] = features["ht_net_amount"].rolling(13, min_periods=4).sum()
        features["ht_exec_net_amount_sum4w"] = features["ht_exec_net_amount"].rolling(4, min_periods=2).sum()
        
        # 13. 情绪指标（综合）
        # 净增持信号：净增持家数为正且金额为正
        features["ht_bullish_signal"] = ((features["ht_net_count"] > 0) & (features["ht_net_amount"] > 0)).astype(int)
        features["ht_bearish_signal"] = ((features["ht_net_count"] < 0) & (features["ht_net_amount"] < 0)).astype(int)
        
        # 14. 覆盖率和覆盖率加权
        TOTAL_STOCKS_APPROX = 5000
        features["coverage_ratio"] = features["ht_stock_count"] / TOTAL_STOCKS_APPROX
        features["coverage_weight"] = np.clip(features["coverage_ratio"] / 0.02, 0, 1)  # 2%为满权重
        features["weighted_net_amount"] = features["ht_net_amount"] * features["coverage_weight"]
        features["weighted_net_amount_ma4w"] = features["weighted_net_amount"].rolling(4, min_periods=2).mean()
        
        # 15. 标准化
        cols_to_normalize = ["ht_net_amount", "ht_net_count", "ht_exec_net_amount", "ht_large_net_amount"]
        for col in cols_to_normalize:
            if col in features.columns:
                features[f"{col}_zscore"] = rolling_zscore(features[col], 52)
                features[f"{col}_pctl"] = rolling_percentile(features[col], 104)
        
        # 16. 数据质量
        features["data_quality"] = "normal"
        features.loc[features["ht_record_count"] < 20, "data_quality"] = "low_sample"
        features.loc[features["ht_record_count"] < 5, "data_quality"] = "unreliable"
        
        return features
