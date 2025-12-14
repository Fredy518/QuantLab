"""
龙虎榜特征获取器

基于 tushare.stock_toplist 和 tushare.stock_topinst 表，
计算龙虎榜相关的短线情绪特征。

功能定位：
- 机构净买入金额与方向
- 游资活跃度（席位集中度）
- 买卖力量对比
- 龙虎榜上榜原因分布

数据说明：
- stock_toplist: 龙虎榜每日汇总（上榜股票、原因、买卖金额）
- stock_topinst: 龙虎榜机构明细（各席位买卖金额）

稀疏数据处理策略：
- 龙虎榜每日覆盖约0.93%股票，属于稀疏事件数据
- 采用滚动窗口聚合（5日/10日）平滑日间波动
- 添加覆盖率指标作为数据质量标志
- 低样本量时标记数据质量警告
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


def add_sparse_data_features(df: pd.DataFrame, count_col: str, 
                             total_stocks: int = 5000) -> pd.DataFrame:
    """为稀疏数据添加覆盖率和质量标志
    
    Parameters
    ----------
    df : DataFrame
        输入数据（需有DatetimeIndex）
    count_col : str
        股票数量列名
    total_stocks : int
        全市场股票总数估计
    """
    # 覆盖率
    df['coverage_ratio'] = df[count_col] / total_stocks
    
    # 数据质量标志
    df['data_quality'] = 'normal'
    df.loc[df[count_col] < 20, 'data_quality'] = 'low_sample'
    df.loc[df[count_col] < 5, 'data_quality'] = 'unreliable'
    
    # 覆盖率权重（1%覆盖率为满权重）
    df['coverage_weight'] = np.clip(df['coverage_ratio'] / 0.01, 0, 1)
    
    return df


@FetcherRegistry.register
class DragonTigerFetcher(BaseFetcher):
    """龙虎榜特征获取器
    
    计算龙虎榜相关的市场情绪特征：
    - 上榜股票数量
    - 机构净买入金额
    - 买卖金额比
    - 席位集中度
    """
    
    name = "dragon_tiger"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取龙虎榜特征"""
        
        # 龙虎榜汇总数据
        # stock_toplist 字段：l_buy(买入金额), l_sell(卖出金额), net_amount(净买入)
        query = f"""
        SELECT 
            trade_date,
            -- 上榜股票数量
            COUNT(DISTINCT ts_code) as toplist_stock_count,
            
            -- 买卖金额（亿元）- l_buy/l_sell 是龙虎榜买卖金额
            SUM(l_buy) / 100000000 as total_buy_amount,
            SUM(l_sell) / 100000000 as total_sell_amount,
            SUM(net_amount) / 100000000 as total_net_amount,
            
            -- 平均每只股票的买卖金额
            AVG(l_buy) / 10000 as avg_buy_amount,  -- 万元
            AVG(l_sell) / 10000 as avg_sell_amount,
            AVG(net_amount) / 10000 as avg_net_amount,
            
            -- 净买入为正的股票数量
            SUM(CASE WHEN net_amount > 0 THEN 1 ELSE 0 END) as net_buy_count,
            SUM(CASE WHEN net_amount < 0 THEN 1 ELSE 0 END) as net_sell_count,
            
            -- 大额净买入（>5000万）
            SUM(CASE WHEN net_amount > 50000000 THEN 1 ELSE 0 END) as large_net_buy_count,
            SUM(CASE WHEN net_amount < -50000000 THEN 1 ELSE 0 END) as large_net_sell_count
            
        FROM tushare.stock_toplist
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY trade_date
        ORDER BY trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No dragon tiger data")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        return df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算龙虎榜情绪指标"""
        if df.empty:
            return pd.DataFrame()
        
        features = pd.DataFrame(index=df.index)
        
        # ==================== 稀疏数据处理增强 ====================
        
        # 0. 添加覆盖率和数据质量标志
        features = add_sparse_data_features(features, "toplist_stock_count")
        features["toplist_stock_count"] = df["toplist_stock_count"]
        features = add_sparse_data_features(features, "toplist_stock_count")
        
        # 1. 基础统计
        features["total_buy_amount"] = df["total_buy_amount"]
        features["total_sell_amount"] = df["total_sell_amount"]
        features["total_net_amount"] = df["total_net_amount"]
        
        # 2. 买卖比
        features["buy_sell_ratio"] = df["total_buy_amount"] / (df["total_sell_amount"] + 0.01)
        features["net_buy_ratio"] = df["net_buy_count"] / (df["toplist_stock_count"] + 1)
        
        # 3. 大额交易
        features["large_net_buy_count"] = df["large_net_buy_count"]
        features["large_net_sell_count"] = df["large_net_sell_count"]
        features["large_net_diff"] = df["large_net_buy_count"] - df["large_net_sell_count"]
        
        # 4. 平均金额
        features["avg_buy_amount"] = df["avg_buy_amount"]
        features["avg_net_amount"] = df["avg_net_amount"]
        
        # ==================== 滚动窗口聚合（平滑稀疏性） ====================
        
        # 5. 滚动窗口累计（5日/10日窗口）
        features["stock_count_sum5"] = features["toplist_stock_count"].rolling(5, min_periods=1).sum()
        features["stock_count_sum10"] = features["toplist_stock_count"].rolling(10, min_periods=3).sum()
        features["net_amount_sum5"] = features["total_net_amount"].rolling(5, min_periods=1).sum()
        features["net_amount_sum10"] = features["total_net_amount"].rolling(10, min_periods=3).sum()
        features["net_amount_sum20"] = features["total_net_amount"].rolling(20, min_periods=5).sum()
        
        # 6. 滚动窗口平均（更稳定的指标）
        features["net_amount_ma5"] = features["total_net_amount"].rolling(5, min_periods=1).mean()
        features["net_amount_ma10"] = features["total_net_amount"].rolling(10, min_periods=3).mean()
        features["net_amount_ma20"] = features["total_net_amount"].rolling(20, min_periods=5).mean()
        
        # 7. 滚动窗口内的净买入比例（基于累计数据，更稳定）
        features["net_buy_count_sum5"] = df["net_buy_count"].rolling(5, min_periods=1).sum()
        features["rolling_net_buy_ratio_5d"] = features["net_buy_count_sum5"] / (features["stock_count_sum5"] + 1)
        
        # 8. 大额交易滚动累计
        features["large_net_buy_sum5"] = features["large_net_buy_count"].rolling(5, min_periods=1).sum()
        features["large_net_sell_sum5"] = features["large_net_sell_count"].rolling(5, min_periods=1).sum()
        features["large_net_diff_sum5"] = features["large_net_buy_sum5"] - features["large_net_sell_sum5"]
        
        # ==================== 覆盖率加权指标 ====================
        
        # 9. 覆盖率加权净买入（低覆盖率时降低权重）
        features["weighted_net_amount"] = features["total_net_amount"] * features["coverage_weight"]
        features["weighted_net_amount_ma5"] = features["weighted_net_amount"].rolling(5, min_periods=1).mean()
        
        # ==================== 动量指标 ====================
        
        # 10. 净买入动量
        features["net_amount_momentum"] = features["net_amount_ma5"] - features["net_amount_ma20"]
        features["net_amount_momentum_10_20"] = features["net_amount_ma10"] - features["net_amount_ma20"]
        
        # 11. 活跃度变化
        features["activity_ma5"] = features["toplist_stock_count"].rolling(5, min_periods=1).mean()
        features["activity_change_5d"] = features["activity_ma5"] / features["activity_ma5"].shift(5).replace(0, np.nan) - 1
        
        # ==================== Winsorize 极端值 ====================
        
        # 12. 对金额类指标进行 winsorize（避免少数票驱动的尖峰）
        cols_to_winsorize = [
            "total_net_amount", "total_buy_amount", "total_sell_amount",
            "avg_net_amount", "avg_buy_amount"
        ]
        for col in cols_to_winsorize:
            if col in features.columns:
                features[f"{col}_winsorized"] = winsorize_series(features[col], 0.01, 0.99)
        
        # ==================== 标准化 ====================
        
        # 13. 标准化（基于滚动窗口数据）
        cols_to_normalize = [
            "toplist_stock_count", "total_net_amount", 
            "buy_sell_ratio", "large_net_diff",
            "net_amount_sum5", "rolling_net_buy_ratio_5d",
            "total_net_amount_winsorized"
        ]
        for col in cols_to_normalize:
            if col in features.columns:
                features[f"{col}_zscore"] = rolling_zscore(features[col], 250)
                features[f"{col}_pctl"] = rolling_percentile(features[col], 500)
        
        return features


@FetcherRegistry.register
class DragonTigerInstFetcher(BaseFetcher):
    """龙虎榜机构明细特征获取器
    
    从 stock_topinst 表提取机构席位的买卖行为：
    - 机构净买入金额
    - 游资 vs 机构对比
    - 席位集中度
    """
    
    name = "dragon_tiger_inst"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取龙虎榜机构明细特征"""
        
        query = f"""
        SELECT 
            trade_date,
            -- 总体统计
            COUNT(*) as record_count,
            COUNT(DISTINCT ts_code) as stock_count,
            
            -- 买入金额（亿元）
            SUM(buy) / 100000000 as inst_buy_total,
            SUM(sell) / 100000000 as inst_sell_total,
            SUM(net_buy) / 100000000 as inst_net_total,
            
            -- 机构专用席位（exalter 包含"机构"）
            SUM(CASE WHEN exalter LIKE '%%机构%%' THEN buy ELSE 0 END) / 100000000 as org_buy,
            SUM(CASE WHEN exalter LIKE '%%机构%%' THEN sell ELSE 0 END) / 100000000 as org_sell,
            SUM(CASE WHEN exalter LIKE '%%机构%%' THEN net_buy ELSE 0 END) / 100000000 as org_net,
            COUNT(CASE WHEN exalter LIKE '%%机构%%' THEN 1 END) as org_record_count,
            
            -- 游资席位（非机构）
            SUM(CASE WHEN exalter NOT LIKE '%%机构%%' THEN buy ELSE 0 END) / 100000000 as retail_buy,
            SUM(CASE WHEN exalter NOT LIKE '%%机构%%' THEN sell ELSE 0 END) / 100000000 as retail_sell,
            SUM(CASE WHEN exalter NOT LIKE '%%机构%%' THEN net_buy ELSE 0 END) / 100000000 as retail_net,
            
            -- 席位集中度（前5大席位买入占比）
            SUM(buy) as total_buy_raw
            
        FROM tushare.stock_topinst
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY trade_date
        ORDER BY trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No dragon tiger inst data")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        return df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算机构席位情绪指标"""
        if df.empty:
            return pd.DataFrame()
        
        features = pd.DataFrame(index=df.index)
        
        # ==================== 稀疏数据处理增强 ====================
        
        # 0. 添加覆盖率和数据质量标志
        features["inst_stock_count"] = df["stock_count"]
        features = add_sparse_data_features(features, "inst_stock_count")
        
        # 1. 基础统计
        features["inst_record_count"] = df["record_count"]
        
        # 2. 总体买卖
        features["inst_buy_total"] = df["inst_buy_total"]
        features["inst_sell_total"] = df["inst_sell_total"]
        features["inst_net_total"] = df["inst_net_total"]
        
        # 3. 机构 vs 游资
        features["org_net"] = df["org_net"]
        features["retail_net"] = df["retail_net"]
        features["org_retail_diff"] = df["org_net"] - df["retail_net"]
        
        # 机构占比
        total_net = df["inst_net_total"].abs() + 0.01
        features["org_net_ratio"] = df["org_net"] / total_net
        features["org_record_ratio"] = df["org_record_count"] / (df["record_count"] + 1)
        
        # 4. 机构方向
        features["org_buy"] = df["org_buy"]
        features["org_sell"] = df["org_sell"]
        features["org_buy_sell_ratio"] = df["org_buy"] / (df["org_sell"] + 0.01)
        
        # ==================== 滚动窗口聚合（平滑稀疏性） ====================
        
        # 5. 滚动窗口累计（5日/10日窗口）
        features["org_net_sum5"] = features["org_net"].rolling(5, min_periods=1).sum()
        features["org_net_sum10"] = features["org_net"].rolling(10, min_periods=3).sum()
        features["org_net_sum20"] = features["org_net"].rolling(20, min_periods=5).sum()
        features["retail_net_sum5"] = features["retail_net"].rolling(5, min_periods=1).sum()
        features["retail_net_sum10"] = features["retail_net"].rolling(10, min_periods=3).sum()
        
        # 6. 滚动窗口平均
        features["org_net_ma5"] = features["org_net"].rolling(5, min_periods=1).mean()
        features["org_net_ma10"] = features["org_net"].rolling(10, min_periods=3).mean()
        features["org_net_ma20"] = features["org_net"].rolling(20, min_periods=5).mean()
        features["retail_net_ma5"] = features["retail_net"].rolling(5, min_periods=1).mean()
        features["retail_net_ma10"] = features["retail_net"].rolling(10, min_periods=3).mean()
        
        # 7. 滚动窗口内的机构占比（基于累计数据，更稳定）
        features["inst_net_sum5"] = features["inst_net_total"].rolling(5, min_periods=1).sum()
        features["rolling_org_ratio_5d"] = features["org_net_sum5"] / (features["inst_net_sum5"].abs() + 0.01)
        
        # ==================== 覆盖率加权指标 ====================
        
        # 8. 覆盖率加权净买入
        features["weighted_org_net"] = features["org_net"] * features["coverage_weight"]
        features["weighted_org_net_ma5"] = features["weighted_org_net"].rolling(5, min_periods=1).mean()
        
        # ==================== 动量指标 ====================
        
        # 9. 机构净买入动量
        features["org_net_momentum"] = features["org_net_ma5"] - features["org_net_ma20"]
        features["org_net_momentum_10_20"] = features["org_net_ma10"] - features["org_net_ma20"]
        
        # 10. 机构vs游资动量差
        features["org_retail_diff_ma5"] = features["org_retail_diff"].rolling(5, min_periods=1).mean()
        features["org_retail_diff_ma10"] = features["org_retail_diff"].rolling(10, min_periods=3).mean()
        
        # ==================== Winsorize 极端值 ====================
        
        # 11. 对金额类指标进行 winsorize
        cols_to_winsorize = [
            "inst_net_total", "org_net", "retail_net", "org_retail_diff",
            "inst_buy_total", "inst_sell_total"
        ]
        for col in cols_to_winsorize:
            if col in features.columns:
                features[f"{col}_winsorized"] = winsorize_series(features[col], 0.01, 0.99)
        
        # ==================== 标准化 ====================
        
        # 12. 标准化
        cols_to_normalize = [
            "inst_net_total", "org_net", "retail_net", "org_retail_diff",
            "org_net_sum5", "rolling_org_ratio_5d",
            "org_net_winsorized", "inst_net_total_winsorized"
        ]
        for col in cols_to_normalize:
            if col in features.columns:
                features[f"{col}_zscore"] = rolling_zscore(features[col], 250)
                features[f"{col}_pctl"] = rolling_percentile(features[col], 500)
        
        return features
