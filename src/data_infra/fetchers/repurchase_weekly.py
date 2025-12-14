"""
股票回购特征 - 周频版本

数据来源：tushare.stock_repurchase

设计理念：
- 公司回购是管理层看多信号，表明认为股价被低估
- 以周为聚合单位，统计回购公告数量和金额
- 区分回购进度（新公告/实施中/完成）
- 适合周度调仓的择时策略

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
class RepurchaseWeeklyFetcher(BaseFetcher):
    """
    股票回购特征 - 周频版本
    
    核心指标：
    - 周回购公告数量（新增/完成）
    - 周回购金额（亿元）
    - 回购活跃度变化
    - 周环比/4周移动平均
    """
    
    name = "repurchase_weekly"
    frequency = "weekly"
    output_subdir = "weekly"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取周度聚合的回购数据"""
        
        # stock_repurchase 字段：
        # - proc: 进度（股东大会通过/董事会预案/实施中/完成/停止实施）
        # - volume: 回购数量（股）
        # - amount: 回购金额（元）
        query = f"""
        SELECT 
            DATE_TRUNC('week', ann_date)::date as week_start,
            
            -- 公告数量
            COUNT(*) as announcement_count,
            COUNT(DISTINCT ts_code) as stock_count,
            
            -- 按进度分类
            SUM(CASE WHEN proc IN ('董事会预案', '股东大会通过') THEN 1 ELSE 0 END) as new_plan_count,
            SUM(CASE WHEN proc = '实施中' THEN 1 ELSE 0 END) as in_progress_count,
            SUM(CASE WHEN proc = '完成' THEN 1 ELSE 0 END) as completed_count,
            SUM(CASE WHEN proc = '停止实施' THEN 1 ELSE 0 END) as cancelled_count,
            
            -- 回购金额（亿元）- amount 单位是元
            SUM(COALESCE(amount, 0)) / 1e8 as total_amount,
            SUM(CASE WHEN proc = '完成' THEN COALESCE(amount, 0) ELSE 0 END) / 1e8 as completed_amount,
            AVG(CASE WHEN amount > 0 THEN amount END) / 1e8 as avg_amount,
            
            -- 回购数量（万股）- volume 单位是股
            SUM(COALESCE(volume, 0)) / 1e4 as total_volume,
            
            -- 大额回购（>1亿元）
            SUM(CASE WHEN amount > 1e8 THEN 1 ELSE 0 END) as large_repurchase_count,
            SUM(CASE WHEN amount > 1e8 THEN amount ELSE 0 END) / 1e8 as large_repurchase_amount,
            
            -- 交易日数
            COUNT(DISTINCT ann_date) as trading_days
            
        FROM tushare.stock_repurchase
        WHERE ann_date >= '{start_date}' AND ann_date <= '{end_date}'
        GROUP BY DATE_TRUNC('week', ann_date)
        ORDER BY week_start
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No repurchase weekly data")
            return pd.DataFrame()
        
        df["week_start"] = pd.to_datetime(df["week_start"])
        df = df.set_index("week_start")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        return df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算周度回购指标"""
        if df.empty:
            return pd.DataFrame()
        
        features = pd.DataFrame(index=df.index)
        
        # 1. 基础统计
        features["rp_announcement_count"] = df["announcement_count"]
        features["rp_stock_count"] = df["stock_count"]
        features["rp_trading_days"] = df["trading_days"]
        
        # 2. 按进度分类
        features["rp_new_plan_count"] = df["new_plan_count"]
        features["rp_in_progress_count"] = df["in_progress_count"]
        features["rp_completed_count"] = df["completed_count"]
        features["rp_cancelled_count"] = df["cancelled_count"]
        
        # 3. 回购金额
        features["rp_total_amount"] = df["total_amount"]
        features["rp_completed_amount"] = df["completed_amount"]
        features["rp_avg_amount"] = df["avg_amount"]
        features["rp_total_volume"] = df["total_volume"]
        
        # 4. 大额回购
        features["rp_large_count"] = df["large_repurchase_count"]
        features["rp_large_amount"] = df["large_repurchase_amount"]
        features["rp_large_ratio"] = df["large_repurchase_amount"] / (df["total_amount"] + 0.01)
        
        # 5. 完成率
        total_count = df["announcement_count"] + 1
        features["rp_completed_ratio"] = df["completed_count"] / total_count
        features["rp_new_plan_ratio"] = df["new_plan_count"] / total_count
        
        # 6. 周环比
        features["rp_count_wow"] = df["announcement_count"].pct_change() * 100
        features["rp_amount_wow"] = df["total_amount"].pct_change() * 100
        features["rp_stock_count_wow"] = df["stock_count"].pct_change() * 100
        
        # 7. 4周移动平均（月度趋势）
        features["rp_count_ma4w"] = features["rp_announcement_count"].rolling(4, min_periods=2).mean()
        features["rp_amount_ma4w"] = features["rp_total_amount"].rolling(4, min_periods=2).mean()
        features["rp_stock_count_ma4w"] = features["rp_stock_count"].rolling(4, min_periods=2).mean()
        
        # 8. 动量
        features["rp_count_momentum"] = features["rp_announcement_count"] - features["rp_count_ma4w"]
        features["rp_amount_momentum"] = features["rp_total_amount"] - features["rp_amount_ma4w"]
        
        # 9. 累计（4周/13周）
        features["rp_amount_sum4w"] = features["rp_total_amount"].rolling(4, min_periods=2).sum()
        features["rp_amount_sum13w"] = features["rp_total_amount"].rolling(13, min_periods=4).sum()
        features["rp_count_sum4w"] = features["rp_announcement_count"].rolling(4, min_periods=2).sum()
        
        # 10. 覆盖率和覆盖率加权
        TOTAL_STOCKS_APPROX = 5000
        features["coverage_ratio"] = features["rp_stock_count"] / TOTAL_STOCKS_APPROX
        features["coverage_weight"] = np.clip(features["coverage_ratio"] / 0.01, 0, 1)  # 1%为满权重
        features["weighted_amount"] = features["rp_total_amount"] * features["coverage_weight"]
        features["weighted_amount_ma4w"] = features["weighted_amount"].rolling(4, min_periods=2).mean()
        
        # 11. 标准化
        cols_to_normalize = ["rp_total_amount", "rp_announcement_count", "rp_stock_count", "rp_large_amount"]
        for col in cols_to_normalize:
            if col in features.columns:
                features[f"{col}_zscore"] = rolling_zscore(features[col], 52)
                features[f"{col}_pctl"] = rolling_percentile(features[col], 104)
        
        # 12. 数据质量
        features["data_quality"] = "normal"
        features.loc[features["rp_announcement_count"] < 10, "data_quality"] = "low_sample"
        features.loc[features["rp_announcement_count"] < 3, "data_quality"] = "unreliable"
        
        return features
