"""
龙虎榜特征 - 周频版本

数据来源：tushare.stock_toplist, tushare.stock_topinst

周频设计理念：
- 周累计上榜股票数、净买入金额
- 周度机构vs游资行为对比
- 周内分布特征（周一效应等）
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


# ==================== 稀疏数据处理工具函数 ====================

def winsorize_series(series: pd.Series, lower: float = 0.01, upper: float = 0.99) -> pd.Series:
    """对极端值进行winsorize处理"""
    if series.isna().all():
        return series
    lower_bound = series.quantile(lower)
    upper_bound = series.quantile(upper)
    return series.clip(lower=lower_bound, upper=upper_bound)


@FetcherRegistry.register
class DragonTigerWeeklyFetcher(BaseFetcher):
    """
    龙虎榜特征 - 周频版本
    
    周频特有指标：
    - 周累计上榜股票数、净买入金额
    - 周度买卖力量对比
    - 周内分布（周一vs周五上榜情况）
    - 周环比变化
    """
    
    name = "dragon_tiger_weekly"
    frequency = "weekly"
    output_subdir = "weekly"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取周度聚合的龙虎榜数据"""
        
        query = f"""
        SELECT 
            DATE_TRUNC('week', trade_date::date)::date as week_start,
            
            -- 周累计统计
            COUNT(DISTINCT ts_code) as stock_count,
            COUNT(*) as record_count,
            
            -- 买卖金额（亿元）
            SUM(l_buy) / 1e8 as total_buy,
            SUM(l_sell) / 1e8 as total_sell,
            SUM(net_amount) / 1e8 as total_net,
            
            -- 平均每只股票
            AVG(l_buy) / 1e4 as avg_buy,
            AVG(l_sell) / 1e4 as avg_sell,
            AVG(net_amount) / 1e4 as avg_net,
            
            -- 净买入方向
            SUM(CASE WHEN net_amount > 0 THEN 1 ELSE 0 END) as net_buy_count,
            SUM(CASE WHEN net_amount < 0 THEN 1 ELSE 0 END) as net_sell_count,
            
            -- 大额净买入（>5000万）
            SUM(CASE WHEN net_amount > 5e7 THEN 1 ELSE 0 END) as large_buy_count,
            SUM(CASE WHEN net_amount < -5e7 THEN 1 ELSE 0 END) as large_sell_count,
            SUM(CASE WHEN net_amount > 5e7 THEN net_amount ELSE 0 END) / 1e8 as large_buy_amount,
            SUM(CASE WHEN net_amount < -5e7 THEN net_amount ELSE 0 END) / 1e8 as large_sell_amount,
            
            -- 交易日数
            COUNT(DISTINCT trade_date) as trading_days,
            
            -- 周内分布
            SUM(CASE WHEN EXTRACT(DOW FROM trade_date::date) = 1 THEN 1 ELSE 0 END) as monday_records,
            SUM(CASE WHEN EXTRACT(DOW FROM trade_date::date) = 5 THEN 1 ELSE 0 END) as friday_records
            
        FROM tushare.stock_toplist
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY DATE_TRUNC('week', trade_date::date)
        ORDER BY week_start
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No dragon tiger weekly data")
            return pd.DataFrame()
        
        df["week_start"] = pd.to_datetime(df["week_start"])
        df = df.set_index("week_start")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        return df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算周度龙虎榜指标"""
        if df.empty:
            return pd.DataFrame()
        
        features = pd.DataFrame(index=df.index)
        
        # 1. 基础统计
        features["stock_count"] = df["stock_count"]
        features["record_count"] = df["record_count"]
        features["trading_days"] = df["trading_days"]
        features["avg_daily_stocks"] = df["stock_count"] / df["trading_days"].replace(0, np.nan)
        
        # 2. 买卖金额
        features["total_buy"] = df["total_buy"]
        features["total_sell"] = df["total_sell"]
        features["total_net"] = df["total_net"]
        features["avg_net"] = df["avg_net"]
        
        # 3. 买卖比
        features["buy_sell_ratio"] = df["total_buy"] / (df["total_sell"] + 0.01)
        features["net_buy_ratio"] = df["net_buy_count"] / (df["stock_count"] + 1)
        features["net_sell_ratio"] = df["net_sell_count"] / (df["stock_count"] + 1)
        
        # 4. 大额交易
        features["large_buy_count"] = df["large_buy_count"]
        features["large_sell_count"] = df["large_sell_count"]
        features["large_net_diff"] = df["large_buy_count"] - df["large_sell_count"]
        features["large_buy_amount"] = df["large_buy_amount"]
        features["large_sell_amount"] = df["large_sell_amount"]
        features["large_net_amount"] = df["large_buy_amount"] + df["large_sell_amount"]  # sell is negative
        
        # 5. 周内分布
        total_records = df["record_count"] + 1
        features["monday_ratio"] = df["monday_records"] / total_records
        features["friday_ratio"] = df["friday_records"] / total_records
        features["monday_friday_diff"] = features["monday_ratio"] - features["friday_ratio"]
        
        # 6. 周环比
        features["stock_count_wow"] = df["stock_count"].pct_change() * 100
        features["total_net_wow"] = df["total_net"].diff()
        features["net_buy_ratio_wow"] = features["net_buy_ratio"].diff()
        
        # 7. 4周移动平均（月度趋势）
        features["total_net_ma4w"] = features["total_net"].rolling(4, min_periods=2).mean()
        features["stock_count_ma4w"] = features["stock_count"].rolling(4, min_periods=2).mean()
        features["net_buy_ratio_ma4w"] = features["net_buy_ratio"].rolling(4, min_periods=2).mean()
        
        # 8. 动量
        features["net_momentum"] = features["total_net"] - features["total_net_ma4w"]
        features["activity_momentum"] = features["stock_count"] - features["stock_count_ma4w"]
        
        # 9. 累计（4周/13周）
        features["total_net_sum4w"] = features["total_net"].rolling(4, min_periods=2).sum()
        features["total_net_sum13w"] = features["total_net"].rolling(13, min_periods=4).sum()
        
        # 10. Winsorize 极端值
        cols_to_winsorize = ["total_net", "total_buy", "total_sell", "avg_net"]
        for col in cols_to_winsorize:
            if col in features.columns:
                features[f"{col}_winsorized"] = winsorize_series(features[col], 0.01, 0.99)
        
        # 11. 覆盖率和覆盖率加权
        TOTAL_STOCKS_APPROX = 5000
        features["coverage_ratio"] = features["stock_count"] / TOTAL_STOCKS_APPROX
        features["coverage_weight"] = np.clip(features["coverage_ratio"] / 0.02, 0, 1)  # 2%为满权重
        features["weighted_net"] = features["total_net"] * features["coverage_weight"]
        features["weighted_net_ma4w"] = features["weighted_net"].rolling(4, min_periods=2).mean()
        
        # 12. 标准化
        cols_to_normalize = ["total_net", "stock_count", "buy_sell_ratio", "large_net_diff", "total_net_winsorized"]
        for col in cols_to_normalize:
            if col in features.columns:
                features[f"{col}_zscore"] = rolling_zscore(features[col], 52)  # 1年
                features[f"{col}_pctl"] = rolling_percentile(features[col], 104)  # 2年
        
        # 13. 数据质量
        features["data_quality"] = "normal"
        features.loc[features["stock_count"] < 50, "data_quality"] = "low_sample"
        features.loc[features["stock_count"] < 20, "data_quality"] = "unreliable"
        
        return features


@FetcherRegistry.register
class DragonTigerInstWeeklyFetcher(BaseFetcher):
    """
    龙虎榜机构明细 - 周频版本
    
    周频特有指标：
    - 周累计机构净买入
    - 周度机构vs游资对比
    - 机构参与度变化
    """
    
    name = "dragon_tiger_inst_weekly"
    frequency = "weekly"
    output_subdir = "weekly"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取周度聚合的机构明细数据"""
        
        query = f"""
        SELECT 
            DATE_TRUNC('week', trade_date::date)::date as week_start,
            
            -- 总体统计
            COUNT(*) as record_count,
            COUNT(DISTINCT ts_code) as stock_count,
            
            -- 买卖金额（亿元）
            SUM(buy) / 1e8 as inst_buy_total,
            SUM(sell) / 1e8 as inst_sell_total,
            SUM(net_buy) / 1e8 as inst_net_total,
            
            -- 机构专用席位
            SUM(CASE WHEN exalter LIKE '%%机构%%' THEN buy ELSE 0 END) / 1e8 as org_buy,
            SUM(CASE WHEN exalter LIKE '%%机构%%' THEN sell ELSE 0 END) / 1e8 as org_sell,
            SUM(CASE WHEN exalter LIKE '%%机构%%' THEN net_buy ELSE 0 END) / 1e8 as org_net,
            COUNT(CASE WHEN exalter LIKE '%%机构%%' THEN 1 END) as org_record_count,
            
            -- 游资席位
            SUM(CASE WHEN exalter NOT LIKE '%%机构%%' THEN buy ELSE 0 END) / 1e8 as retail_buy,
            SUM(CASE WHEN exalter NOT LIKE '%%机构%%' THEN sell ELSE 0 END) / 1e8 as retail_sell,
            SUM(CASE WHEN exalter NOT LIKE '%%机构%%' THEN net_buy ELSE 0 END) / 1e8 as retail_net,
            
            -- 交易日数
            COUNT(DISTINCT trade_date) as trading_days
            
        FROM tushare.stock_topinst
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY DATE_TRUNC('week', trade_date::date)
        ORDER BY week_start
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No dragon tiger inst weekly data")
            return pd.DataFrame()
        
        df["week_start"] = pd.to_datetime(df["week_start"])
        df = df.set_index("week_start")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        return df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算周度机构席位指标"""
        if df.empty:
            return pd.DataFrame()
        
        features = pd.DataFrame(index=df.index)
        
        # 1. 基础统计
        features["inst_record_count"] = df["record_count"]
        features["inst_stock_count"] = df["stock_count"]
        features["trading_days"] = df["trading_days"]
        
        # 2. 总体买卖
        features["inst_buy_total"] = df["inst_buy_total"]
        features["inst_sell_total"] = df["inst_sell_total"]
        features["inst_net_total"] = df["inst_net_total"]
        
        # 3. 机构 vs 游资
        features["org_buy"] = df["org_buy"]
        features["org_sell"] = df["org_sell"]
        features["org_net"] = df["org_net"]
        features["retail_buy"] = df["retail_buy"]
        features["retail_sell"] = df["retail_sell"]
        features["retail_net"] = df["retail_net"]
        features["org_retail_diff"] = df["org_net"] - df["retail_net"]
        
        # 4. 机构占比
        total_net_abs = df["inst_net_total"].abs() + 0.01
        features["org_net_ratio"] = df["org_net"] / total_net_abs
        features["org_record_ratio"] = df["org_record_count"] / (df["record_count"] + 1)
        features["org_buy_sell_ratio"] = df["org_buy"] / (df["org_sell"] + 0.01)
        
        # 5. 周环比
        features["org_net_wow"] = df["org_net"].diff()
        features["retail_net_wow"] = df["retail_net"].diff()
        features["org_retail_diff_wow"] = features["org_retail_diff"].diff()
        
        # 6. 4周移动平均
        features["org_net_ma4w"] = features["org_net"].rolling(4, min_periods=2).mean()
        features["retail_net_ma4w"] = features["retail_net"].rolling(4, min_periods=2).mean()
        features["org_retail_diff_ma4w"] = features["org_retail_diff"].rolling(4, min_periods=2).mean()
        
        # 7. 动量
        features["org_net_momentum"] = features["org_net"] - features["org_net_ma4w"]
        features["retail_net_momentum"] = features["retail_net"] - features["retail_net_ma4w"]
        
        # 8. 累计
        features["org_net_sum4w"] = features["org_net"].rolling(4, min_periods=2).sum()
        features["org_net_sum13w"] = features["org_net"].rolling(13, min_periods=4).sum()
        features["retail_net_sum4w"] = features["retail_net"].rolling(4, min_periods=2).sum()
        
        # 9. Winsorize 极端值
        cols_to_winsorize = ["org_net", "retail_net", "org_retail_diff", "inst_net_total"]
        for col in cols_to_winsorize:
            if col in features.columns:
                features[f"{col}_winsorized"] = winsorize_series(features[col], 0.01, 0.99)
        
        # 10. 覆盖率和覆盖率加权
        TOTAL_STOCKS_APPROX = 5000
        features["coverage_ratio"] = features["inst_stock_count"] / TOTAL_STOCKS_APPROX
        features["coverage_weight"] = np.clip(features["coverage_ratio"] / 0.02, 0, 1)
        features["weighted_org_net"] = features["org_net"] * features["coverage_weight"]
        features["weighted_org_net_ma4w"] = features["weighted_org_net"].rolling(4, min_periods=2).mean()
        
        # 11. 标准化
        cols_to_normalize = ["org_net", "retail_net", "org_retail_diff", "inst_net_total", "org_net_winsorized"]
        for col in cols_to_normalize:
            if col in features.columns:
                features[f"{col}_zscore"] = rolling_zscore(features[col], 52)
                features[f"{col}_pctl"] = rolling_percentile(features[col], 104)
        
        # 12. 数据质量
        features["data_quality"] = "normal"
        features.loc[features["inst_stock_count"] < 30, "data_quality"] = "low_sample"
        features.loc[features["inst_stock_count"] < 10, "data_quality"] = "unreliable"
        
        return features
