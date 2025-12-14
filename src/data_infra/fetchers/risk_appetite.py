"""
风险偏好代理特征获取器

基于可转债、ST股票、北交所、微盘股等边缘市场的表现，
提取风险偏好的代理指标。这些市场往往是资金风险偏好的敏感指标。

功能定位：
- 聚焦边缘市场的"资金流向"：成交额占比、超额收益、跨市场比较
- 数据源：stock_factor_pro + cbond_daily + stock_st（多表聚合）
- 适用场景：风险偏好判断、大小盘轮动、情绪周期识别

与 limit_features.py 的区分：
- limit_features: 涨跌停行为的精细刻画（连板、炸板、封板时间）
- risk_appetite: 边缘市场资金流向（可转债、ST、北交所、微盘股的成交额占比）

设计思路：
- 可转债：高弹性品种，情绪高涨时溢价率扩张、成交额占比上升
- ST股票：投机资金偏好，情绪极端时活跃
- 北交所：流动性敏感，情绪好时资金外溢
- 微盘股：风险偏好指标，与大盘的相对强弱反映情绪
"""

from __future__ import annotations

from typing import Optional
import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry
from data_infra.cleaners.transforms import rolling_zscore, rolling_percentile


@FetcherRegistry.register
class ConvertibleBondRiskAppetiteFetcher(BaseFetcher):
    """可转债市场风险偏好特征获取器
    
    从 tushare.cbond_daily 提取可转债市场特征：
    - 成交额占比（资金流向）
    - 涨跌幅分布（情绪方向）
    - 转股溢价率分布（投机程度）
    """
    
    name = "cb_risk_appetite"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取可转债市场特征"""
        
        # 可转债数据
        cb_query = f"""
        SELECT 
            trade_date,
            -- 成交统计
            COUNT(*) as cb_count,
            SUM(amount) / 100000000 as cb_amount_total,  -- 亿元
            AVG(amount) / 10000 as cb_amount_avg,  -- 万元
            
            -- 涨跌幅分布
            AVG(pct_chg) as cb_return_mean,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY pct_chg) as cb_return_median,
            STDDEV(pct_chg) as cb_return_std,
            SUM(CASE WHEN pct_chg > 0 THEN 1 ELSE 0 END) as cb_up_count,
            SUM(CASE WHEN pct_chg < 0 THEN 1 ELSE 0 END) as cb_down_count,
            SUM(CASE WHEN pct_chg > 5 THEN 1 ELSE 0 END) as cb_surge_count,
            SUM(CASE WHEN pct_chg < -5 THEN 1 ELSE 0 END) as cb_plunge_count,
            
            -- 转股溢价率分布（cb_value - bond_value 近似）
            AVG(cb_value) as cb_value_avg,
            AVG(bond_value) as bond_value_avg,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY cb_value - bond_value) as premium_median,
            PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY cb_value - bond_value) as premium_p90
            
        FROM tushare.cbond_daily
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY trade_date
        ORDER BY trade_date
        """
        
        # 全市场成交额（用于计算占比）
        market_query = f"""
        SELECT 
            trade_date,
            SUM(amount) / 100000000 as market_amount_total
        FROM tushare.stock_factor_pro
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY trade_date
        """
        
        df = self.query(cb_query)
        market_df = self.query(market_query)
        
        if df.empty:
            self.logger.warning("No convertible bond data")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        
        # 合并全市场成交额
        if not market_df.empty:
            market_df["trade_date"] = pd.to_datetime(market_df["trade_date"])
            market_df = market_df.set_index("trade_date")
            df = df.join(market_df, how="left")
        
        df = df.apply(pd.to_numeric, errors="coerce")
        
        return df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算可转债情绪指标"""
        if df.empty:
            return pd.DataFrame()
        
        features = pd.DataFrame(index=df.index)
        
        # 1. 基础统计
        features["cb_count"] = df["cb_count"]
        features["cb_amount_total"] = df["cb_amount_total"]
        features["cb_amount_avg"] = df["cb_amount_avg"]
        
        # 2. 涨跌幅特征
        features["cb_return_mean"] = df["cb_return_mean"]
        features["cb_return_median"] = df["cb_return_median"]
        features["cb_return_std"] = df["cb_return_std"]
        
        # 涨跌比
        features["cb_up_ratio"] = df["cb_up_count"] / (df["cb_count"] + 1)
        features["cb_up_down_ratio"] = df["cb_up_count"] / (df["cb_down_count"] + 1)
        
        # 极端涨跌占比
        features["cb_surge_ratio"] = df["cb_surge_count"] / (df["cb_count"] + 1)
        features["cb_plunge_ratio"] = df["cb_plunge_count"] / (df["cb_count"] + 1)
        
        # 3. 溢价率特征
        features["cb_premium_median"] = df["premium_median"]
        features["cb_premium_p90"] = df["premium_p90"]
        
        # 4. 成交额占比（核心情绪指标）
        if "market_amount_total" in df.columns:
            features["cb_amount_ratio"] = df["cb_amount_total"] / (df["market_amount_total"] + 0.01)
            features["cb_amount_ratio_pct"] = features["cb_amount_ratio"] * 100  # 百分比形式
        
        # 5. 标准化
        cols_to_normalize = ["cb_amount_total", "cb_return_mean", "cb_premium_median"]
        if "cb_amount_ratio" in features.columns:
            cols_to_normalize.append("cb_amount_ratio")
        for col in cols_to_normalize:
            features[f"{col}_zscore"] = rolling_zscore(features[col], 250)
            features[f"{col}_pctl"] = rolling_percentile(features[col], 500)
        
        # 6. 移动平均
        features["cb_amount_ma5"] = features["cb_amount_total"].rolling(5).mean()
        features["cb_amount_ma20"] = features["cb_amount_total"].rolling(20).mean()
        features["cb_amount_momentum"] = features["cb_amount_ma5"] / features["cb_amount_ma20"].replace(0, np.nan)
        
        # 成交额占比的移动平均
        if "cb_amount_ratio" in features.columns:
            features["cb_amount_ratio_ma5"] = features["cb_amount_ratio"].rolling(5).mean()
            features["cb_amount_ratio_ma20"] = features["cb_amount_ratio"].rolling(20).mean()
        
        return features


@FetcherRegistry.register
class STStockRiskAppetiteFetcher(BaseFetcher):
    """ST股票风险偏好特征获取器
    
    ST股票是投机资金的重要标的，其活跃度反映市场风险偏好。
    
    数据来源：
    - tushare.stock_st: 每日ST股票列表（动态，避免幸存者偏差）
    - tushare.stock_factor_pro: 股票日度行情
    
    注意：stock_st 数据从 2016-08-09 开始
    """
    
    name = "st_risk_appetite"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取ST股票市场特征
        
        使用 stock_st 表动态获取每日ST股票列表，避免使用静态的 stock_basic 表
        导致的幸存者偏差问题。
        """
        
        # 主查询：使用 stock_st 表动态获取每日ST股票
        query = f"""
        WITH market_stats AS (
            SELECT 
                trade_date,
                SUM(amount) / 100000000 as market_amount_total
            FROM tushare.stock_factor_pro
            WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
            GROUP BY trade_date
        )
        SELECT 
            f.trade_date,
            -- 基础统计
            COUNT(*) as st_count,
            SUM(f.amount) / 100000000 as st_amount_total,  -- 亿元
            
            -- 涨跌幅分布
            AVG(f.pct_chg) as st_return_mean,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.pct_chg) as st_return_median,
            STDDEV(f.pct_chg) as st_return_std,
            
            -- 涨跌家数
            SUM(CASE WHEN f.pct_chg > 0 THEN 1 ELSE 0 END) as st_up_count,
            SUM(CASE WHEN f.pct_chg < 0 THEN 1 ELSE 0 END) as st_down_count,
            
            -- 涨停跌停（ST是5%涨跌停）
            SUM(CASE WHEN f.pct_chg >= 4.9 THEN 1 ELSE 0 END) as st_limit_up_count,
            SUM(CASE WHEN f.pct_chg <= -4.9 THEN 1 ELSE 0 END) as st_limit_down_count,
            
            -- 换手率
            AVG(f.turnover_rate_f) as st_turnover_avg,
            PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY f.turnover_rate_f) as st_turnover_p90,
            
            -- 全市场成交额
            MAX(m.market_amount_total) as market_amount_total
            
        FROM tushare.stock_factor_pro f
        -- 使用 stock_st 表动态获取当日ST股票（避免幸存者偏差）
        INNER JOIN tushare.stock_st s ON f.ts_code = s.ts_code AND f.trade_date = s.trade_date
        LEFT JOIN market_stats m ON f.trade_date = m.trade_date
        WHERE f.trade_date >= '{start_date}' AND f.trade_date <= '{end_date}'
        GROUP BY f.trade_date
        ORDER BY f.trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No ST stock data")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        return df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算ST股票情绪指标"""
        if df.empty:
            return pd.DataFrame()
        
        features = pd.DataFrame(index=df.index)
        
        # 1. 基础统计
        features["st_count"] = df["st_count"]
        features["st_amount_total"] = df["st_amount_total"]
        
        # 成交额占比（核心情绪指标）
        if "market_amount_total" in df.columns:
            features["st_amount_ratio"] = df["st_amount_total"] / (df["market_amount_total"] + 0.01)
            features["st_amount_ratio_pct"] = features["st_amount_ratio"] * 100  # 百分比形式
        
        # 2. 涨跌幅特征
        features["st_return_mean"] = df["st_return_mean"]
        features["st_return_median"] = df["st_return_median"]
        features["st_return_std"] = df["st_return_std"]
        
        # 涨跌比
        features["st_up_ratio"] = df["st_up_count"] / (df["st_count"] + 1)
        features["st_up_down_ratio"] = df["st_up_count"] / (df["st_down_count"] + 1)
        
        # 3. 涨跌停特征
        features["st_limit_up_count"] = df["st_limit_up_count"]
        features["st_limit_down_count"] = df["st_limit_down_count"]
        features["st_limit_up_ratio"] = df["st_limit_up_count"] / (df["st_count"] + 1)
        features["st_limit_net"] = df["st_limit_up_count"] - df["st_limit_down_count"]
        
        # 4. 换手率特征
        features["st_turnover_avg"] = df["st_turnover_avg"]
        features["st_turnover_p90"] = df["st_turnover_p90"]
        
        # 5. 标准化
        cols_to_normalize = ["st_amount_total", "st_return_mean", "st_limit_up_count", "st_turnover_avg"]
        if "st_amount_ratio" in features.columns:
            cols_to_normalize.append("st_amount_ratio")
        for col in cols_to_normalize:
            features[f"{col}_zscore"] = rolling_zscore(features[col], 250)
            features[f"{col}_pctl"] = rolling_percentile(features[col], 500)
        
        # 6. 移动平均
        features["st_amount_ma5"] = features["st_amount_total"].rolling(5).mean()
        features["st_amount_ma20"] = features["st_amount_total"].rolling(20).mean()
        
        # 成交额占比的移动平均
        if "st_amount_ratio" in features.columns:
            features["st_amount_ratio_ma5"] = features["st_amount_ratio"].rolling(5).mean()
            features["st_amount_ratio_ma20"] = features["st_amount_ratio"].rolling(20).mean()
        
        return features



@FetcherRegistry.register
class BSERiskAppetiteFetcher(BaseFetcher):
    """北交所市场风险偏好特征获取器
    
    北交所流动性较差，情绪好时资金外溢效应明显。
    从 tushare.stock_factor_pro 提取北交所股票的市场表现。
    """
    
    name = "bse_risk_appetite"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取北交所市场特征"""
        
        query = f"""
        WITH bse_stocks AS (
            SELECT ts_code FROM tushare.stock_basic 
            WHERE exchange = 'BSE' OR ts_code LIKE '%%.BJ'
        ),
        market_stats AS (
            SELECT 
                trade_date,
                SUM(amount) / 100000000 as market_amount_total
            FROM tushare.stock_factor_pro
            WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
            GROUP BY trade_date
        )
        SELECT 
            f.trade_date,
            -- 基础统计
            COUNT(*) as bse_count,
            SUM(f.amount) / 100000000 as bse_amount_total,  -- 亿元
            
            -- 涨跌幅分布
            AVG(f.pct_chg) as bse_return_mean,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.pct_chg) as bse_return_median,
            STDDEV(f.pct_chg) as bse_return_std,
            
            -- 涨跌家数
            SUM(CASE WHEN f.pct_chg > 0 THEN 1 ELSE 0 END) as bse_up_count,
            SUM(CASE WHEN f.pct_chg < 0 THEN 1 ELSE 0 END) as bse_down_count,
            
            -- 涨停跌停（北交所是30%涨跌停）
            SUM(CASE WHEN f.pct_chg >= 29 THEN 1 ELSE 0 END) as bse_limit_up_count,
            SUM(CASE WHEN f.pct_chg <= -29 THEN 1 ELSE 0 END) as bse_limit_down_count,
            
            -- 大涨大跌（>10%）
            SUM(CASE WHEN f.pct_chg >= 10 THEN 1 ELSE 0 END) as bse_surge_count,
            SUM(CASE WHEN f.pct_chg <= -10 THEN 1 ELSE 0 END) as bse_plunge_count,
            
            -- 换手率
            AVG(f.turnover_rate_f) as bse_turnover_avg,
            PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY f.turnover_rate_f) as bse_turnover_p90,
            
            -- 全市场成交额
            MAX(m.market_amount_total) as market_amount_total
            
        FROM tushare.stock_factor_pro f
        INNER JOIN bse_stocks b ON f.ts_code = b.ts_code
        LEFT JOIN market_stats m ON f.trade_date = m.trade_date
        WHERE f.trade_date >= '{start_date}' AND f.trade_date <= '{end_date}'
        GROUP BY f.trade_date
        ORDER BY f.trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No BSE stock data")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        return df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算北交所市场情绪指标"""
        if df.empty:
            return pd.DataFrame()
        
        features = pd.DataFrame(index=df.index)
        
        # 1. 基础统计
        features["bse_count"] = df["bse_count"]
        features["bse_amount_total"] = df["bse_amount_total"]
        
        # 成交额占比（核心情绪指标）
        if "market_amount_total" in df.columns:
            features["bse_amount_ratio"] = df["bse_amount_total"] / (df["market_amount_total"] + 0.01)
            features["bse_amount_ratio_pct"] = features["bse_amount_ratio"] * 100  # 百分比形式
        
        # 2. 涨跌幅特征
        features["bse_return_mean"] = df["bse_return_mean"]
        features["bse_return_median"] = df["bse_return_median"]
        features["bse_return_std"] = df["bse_return_std"]
        
        # 涨跌比
        features["bse_up_ratio"] = df["bse_up_count"] / (df["bse_count"] + 1)
        features["bse_up_down_ratio"] = df["bse_up_count"] / (df["bse_down_count"] + 1)
        
        # 3. 极端涨跌特征
        features["bse_limit_up_count"] = df["bse_limit_up_count"]
        features["bse_limit_down_count"] = df["bse_limit_down_count"]
        features["bse_surge_count"] = df["bse_surge_count"]
        features["bse_plunge_count"] = df["bse_plunge_count"]
        features["bse_surge_ratio"] = df["bse_surge_count"] / (df["bse_count"] + 1)
        
        # 4. 换手率特征
        features["bse_turnover_avg"] = df["bse_turnover_avg"]
        features["bse_turnover_p90"] = df["bse_turnover_p90"]
        
        # 5. 标准化
        cols_to_normalize = ["bse_amount_total", "bse_return_mean", "bse_turnover_avg"]
        if "bse_amount_ratio" in features.columns:
            cols_to_normalize.append("bse_amount_ratio")
        for col in cols_to_normalize:
            features[f"{col}_zscore"] = rolling_zscore(features[col], 250)
            features[f"{col}_pctl"] = rolling_percentile(features[col], 500)
        
        # 6. 移动平均
        features["bse_amount_ma5"] = features["bse_amount_total"].rolling(5).mean()
        features["bse_amount_ma20"] = features["bse_amount_total"].rolling(20).mean()
        features["bse_amount_momentum"] = features["bse_amount_ma5"] / features["bse_amount_ma20"].replace(0, np.nan)
        
        # 成交额占比的移动平均
        if "bse_amount_ratio" in features.columns:
            features["bse_amount_ratio_ma5"] = features["bse_amount_ratio"].rolling(5).mean()
            features["bse_amount_ratio_ma20"] = features["bse_amount_ratio"].rolling(20).mean()
        
        return features


@FetcherRegistry.register
class MicroCapRiskAppetiteFetcher(BaseFetcher):
    """微盘股风险偏好特征获取器
    
    微盘股定义：剔除ST后，每日市值最小的400只股票
    小盘股定义：剔除ST后，每日市值排名401-1400的股票
    大盘股定义：剔除ST后，每日市值最大的300只股票
    
    与大盘的相对强弱反映市场情绪和资金风险偏好。
    
    数据来源：
    - tushare.stock_factor_pro (total_mv 单位万元)
    - tushare.stock_st (动态ST列表，用于剔除)
    """
    
    name = "micro_cap_risk_appetite"
    frequency = "daily"
    output_subdir = "daily"
    
    # 微盘股：市值最小的400只
    MICRO_CAP_COUNT = 400
    # 小盘股：市值排名401-1400
    SMALL_CAP_START = 401
    SMALL_CAP_END = 1400
    # 大盘股：市值最大的300只
    LARGE_CAP_COUNT = 300
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取微盘股市场特征
        
        使用窗口函数按市值排名，剔除ST股票后：
        - 微盘股：排名 1-400
        - 小盘股：排名 401-1400
        - 大盘股：排名倒数 1-300
        """
        
        query = f"""
        WITH ranked_stocks AS (
            SELECT 
                f.trade_date,
                f.ts_code,
                f.pct_chg,
                f.amount,
                f.turnover_rate_f,
                f.total_mv,
                -- 按市值升序排名（剔除ST）
                ROW_NUMBER() OVER (PARTITION BY f.trade_date ORDER BY f.total_mv ASC) as mv_rank_asc,
                -- 按市值降序排名（用于大盘股）
                ROW_NUMBER() OVER (PARTITION BY f.trade_date ORDER BY f.total_mv DESC) as mv_rank_desc,
                COUNT(*) OVER (PARTITION BY f.trade_date) as total_non_st_count
            FROM tushare.stock_factor_pro f
            -- 剔除ST股票
            LEFT JOIN tushare.stock_st s ON f.ts_code = s.ts_code AND f.trade_date = s.trade_date
            WHERE f.trade_date >= '{start_date}' AND f.trade_date <= '{end_date}'
              AND s.ts_code IS NULL  -- 非ST股票
              AND f.total_mv IS NOT NULL
              AND f.total_mv > 0
        )
        SELECT 
            trade_date,
            -- 全市场统计（非ST）
            MAX(total_non_st_count) as total_count,
            AVG(pct_chg) as market_return_mean,
            SUM(amount) / 100000000 as market_amount_total,
            
            -- 微盘股统计（市值最小的400只）
            SUM(CASE WHEN mv_rank_asc <= {self.MICRO_CAP_COUNT} THEN 1 ELSE 0 END) as micro_count,
            AVG(CASE WHEN mv_rank_asc <= {self.MICRO_CAP_COUNT} THEN pct_chg END) as micro_return_mean,
            PERCENTILE_CONT(0.5) WITHIN GROUP (
                ORDER BY CASE WHEN mv_rank_asc <= {self.MICRO_CAP_COUNT} THEN pct_chg END
            ) as micro_return_median,
            SUM(CASE WHEN mv_rank_asc <= {self.MICRO_CAP_COUNT} THEN amount ELSE 0 END) / 100000000 as micro_amount_total,
            
            -- 微盘股涨跌家数
            SUM(CASE WHEN mv_rank_asc <= {self.MICRO_CAP_COUNT} AND pct_chg > 0 THEN 1 ELSE 0 END) as micro_up_count,
            SUM(CASE WHEN mv_rank_asc <= {self.MICRO_CAP_COUNT} AND pct_chg < 0 THEN 1 ELSE 0 END) as micro_down_count,
            
            -- 微盘股涨停跌停
            SUM(CASE WHEN mv_rank_asc <= {self.MICRO_CAP_COUNT} AND pct_chg >= 9.9 THEN 1 ELSE 0 END) as micro_limit_up_count,
            SUM(CASE WHEN mv_rank_asc <= {self.MICRO_CAP_COUNT} AND pct_chg <= -9.9 THEN 1 ELSE 0 END) as micro_limit_down_count,
            
            -- 微盘股换手率
            AVG(CASE WHEN mv_rank_asc <= {self.MICRO_CAP_COUNT} THEN turnover_rate_f END) as micro_turnover_avg,
            
            -- 小盘股统计（市值排名401-1400）
            SUM(CASE WHEN mv_rank_asc > {self.MICRO_CAP_COUNT} AND mv_rank_asc <= {self.SMALL_CAP_END} THEN 1 ELSE 0 END) as small_count,
            AVG(CASE WHEN mv_rank_asc > {self.MICRO_CAP_COUNT} AND mv_rank_asc <= {self.SMALL_CAP_END} THEN pct_chg END) as small_return_mean,
            SUM(CASE WHEN mv_rank_asc > {self.MICRO_CAP_COUNT} AND mv_rank_asc <= {self.SMALL_CAP_END} THEN amount ELSE 0 END) / 100000000 as small_amount_total,
            
            -- 大盘股统计（市值最大的300只）
            SUM(CASE WHEN mv_rank_desc <= {self.LARGE_CAP_COUNT} THEN 1 ELSE 0 END) as large_count,
            AVG(CASE WHEN mv_rank_desc <= {self.LARGE_CAP_COUNT} THEN pct_chg END) as large_return_mean,
            SUM(CASE WHEN mv_rank_desc <= {self.LARGE_CAP_COUNT} THEN amount ELSE 0 END) / 100000000 as large_amount_total
            
        FROM ranked_stocks
        GROUP BY trade_date
        ORDER BY trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No micro cap data")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        return df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算微盘股情绪指标"""
        if df.empty:
            return pd.DataFrame()
        
        features = pd.DataFrame(index=df.index)
        
        # 1. 基础统计
        features["total_count"] = df["total_count"]
        features["micro_count"] = df["micro_count"]
        features["small_count"] = df["small_count"]
        features["large_count"] = df["large_count"]
        
        # 2. 成交额及占比
        features["market_amount_total"] = df["market_amount_total"]
        features["micro_amount_total"] = df["micro_amount_total"]
        features["small_amount_total"] = df["small_amount_total"]
        features["large_amount_total"] = df["large_amount_total"]
        
        features["micro_amount_ratio"] = df["micro_amount_total"] / (df["market_amount_total"] + 0.01)
        features["small_amount_ratio"] = df["small_amount_total"] / (df["market_amount_total"] + 0.01)
        features["large_amount_ratio"] = df["large_amount_total"] / (df["market_amount_total"] + 0.01)
        
        # 3. 涨跌幅特征
        features["micro_return_mean"] = df["micro_return_mean"]
        features["micro_return_median"] = df["micro_return_median"]
        features["small_return_mean"] = df["small_return_mean"]
        features["large_return_mean"] = df["large_return_mean"]
        features["market_return_mean"] = df["market_return_mean"]
        
        # 超额收益
        features["micro_excess_return"] = df["micro_return_mean"] - df["market_return_mean"]
        features["micro_vs_large"] = df["micro_return_mean"] - df["large_return_mean"]
        features["small_vs_large"] = df["small_return_mean"] - df["large_return_mean"]
        features["small_excess_return"] = df["small_return_mean"] - df["market_return_mean"]
        
        # 4. 涨跌比
        features["micro_up_ratio"] = df["micro_up_count"] / (df["micro_count"] + 1)
        features["micro_up_down_ratio"] = df["micro_up_count"] / (df["micro_down_count"] + 1)
        
        # 5. 涨跌停特征
        features["micro_limit_up_count"] = df["micro_limit_up_count"]
        features["micro_limit_down_count"] = df["micro_limit_down_count"]
        features["micro_limit_up_ratio"] = df["micro_limit_up_count"] / (df["micro_count"] + 1)
        features["micro_limit_net"] = df["micro_limit_up_count"] - df["micro_limit_down_count"]
        
        # 6. 换手率
        features["micro_turnover_avg"] = df["micro_turnover_avg"]
        
        # 7. 标准化
        cols_to_normalize = [
            "micro_excess_return", "micro_vs_large", "small_vs_large",
            "micro_amount_ratio", "small_amount_ratio", "micro_turnover_avg"
        ]
        for col in cols_to_normalize:
            features[f"{col}_zscore"] = rolling_zscore(features[col], 250)
            features[f"{col}_pctl"] = rolling_percentile(features[col], 500)
        
        # 8. 移动平均
        features["micro_excess_ma5"] = features["micro_excess_return"].rolling(5).mean()
        features["micro_excess_ma20"] = features["micro_excess_return"].rolling(20).mean()
        features["micro_amount_ratio_ma5"] = features["micro_amount_ratio"].rolling(5).mean()
        features["micro_amount_ratio_ma20"] = features["micro_amount_ratio"].rolling(20).mean()
        
        # 9. 微盘股动量（5日累计超额）
        features["micro_momentum_5d"] = features["micro_excess_return"].rolling(5).sum()
        features["micro_momentum_20d"] = features["micro_excess_return"].rolling(20).sum()
        
        return features


@FetcherRegistry.register
class RiskAppetiteCompositeFetcher(BaseFetcher):
    """风险偏好综合指标获取器
    
    综合可转债、ST、北交所、微盘股的风险偏好信号，
    构建统一的风险偏好指数。
    
    注意：此fetcher依赖其他四个fetcher的输出，
    建议在pipeline中最后执行，或单独运行。
    """
    
    name = "risk_appetite_composite"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取各情绪代理的核心指标"""
        
        # 1. 可转债核心指标
        cb_query = f"""
        SELECT 
            trade_date,
            SUM(amount) / 100000000 as cb_amount,
            AVG(pct_chg) as cb_return
        FROM tushare.cbond_daily
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY trade_date
        """
        
        # 2. ST股票核心指标（使用 stock_st 表动态获取当日ST股票）
        st_query = f"""
        SELECT 
            f.trade_date,
            AVG(f.pct_chg) as st_return,
            SUM(f.amount) / 100000000 as st_amount
        FROM tushare.stock_factor_pro f
        INNER JOIN tushare.stock_st s ON f.ts_code = s.ts_code AND f.trade_date = s.trade_date
        WHERE f.trade_date >= '{start_date}' AND f.trade_date <= '{end_date}'
        GROUP BY f.trade_date
        """
        
        # 3. 北交所核心指标
        bse_query = f"""
        WITH bse_stocks AS (
            SELECT ts_code FROM tushare.stock_basic 
            WHERE exchange = 'BSE' OR ts_code LIKE '%%.BJ'
        )
        SELECT 
            f.trade_date,
            AVG(f.pct_chg) as bse_return,
            SUM(f.amount) / 100000000 as bse_amount
        FROM tushare.stock_factor_pro f
        INNER JOIN bse_stocks b ON f.ts_code = b.ts_code
        WHERE f.trade_date >= '{start_date}' AND f.trade_date <= '{end_date}'
        GROUP BY f.trade_date
        """
        
        # 4. 微盘股核心指标 + 全市场成交额（使用排名定义，剔除ST）
        micro_query = f"""
        WITH ranked_stocks AS (
            SELECT 
                f.trade_date,
                f.pct_chg,
                f.amount,
                f.total_mv,
                ROW_NUMBER() OVER (PARTITION BY f.trade_date ORDER BY f.total_mv ASC) as mv_rank_asc,
                ROW_NUMBER() OVER (PARTITION BY f.trade_date ORDER BY f.total_mv DESC) as mv_rank_desc
            FROM tushare.stock_factor_pro f
            LEFT JOIN tushare.stock_st s ON f.ts_code = s.ts_code AND f.trade_date = s.trade_date
            WHERE f.trade_date >= '{start_date}' AND f.trade_date <= '{end_date}'
              AND s.ts_code IS NULL
              AND f.total_mv IS NOT NULL AND f.total_mv > 0
        )
        SELECT 
            trade_date,
            SUM(amount) / 100000000 as market_amount,
            AVG(pct_chg) as market_return,
            SUM(CASE WHEN mv_rank_asc <= 400 THEN amount ELSE 0 END) / 100000000 as micro_amount,
            AVG(CASE WHEN mv_rank_asc <= 400 THEN pct_chg END) as micro_return,
            AVG(CASE WHEN mv_rank_desc <= 300 THEN pct_chg END) as large_return
        FROM ranked_stocks
        GROUP BY trade_date
        """
        
        # 执行查询
        cb_df = self.query(cb_query)
        st_df = self.query(st_query)
        bse_df = self.query(bse_query)
        micro_df = self.query(micro_query)
        
        # 合并数据
        dfs = []
        for df, prefix in [(cb_df, "cb"), (st_df, "st"), (bse_df, "bse"), (micro_df, "")]:
            if not df.empty:
                df["trade_date"] = pd.to_datetime(df["trade_date"])
                df = df.set_index("trade_date")
                dfs.append(df)
        
        if not dfs:
            self.logger.warning("No sentiment proxy data")
            return pd.DataFrame()
        
        # 合并所有数据
        result = dfs[0]
        for df in dfs[1:]:
            result = result.join(df, how="outer")
        
        result = result.sort_index()
        result = result.apply(pd.to_numeric, errors="coerce")
        
        return result
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算综合情绪代理指数"""
        if df.empty:
            return pd.DataFrame()
        
        features = pd.DataFrame(index=df.index)
        
        # 1. 各市场收益率
        features["cb_return"] = df.get("cb_return", np.nan)
        features["st_return"] = df.get("st_return", np.nan)
        features["bse_return"] = df.get("bse_return", np.nan)
        features["micro_return"] = df.get("micro_return", np.nan)
        features["large_return"] = df.get("large_return", np.nan)
        features["market_return"] = df.get("market_return", np.nan)
        
        # 2. 各市场成交额及占比
        market_amount = df.get("market_amount", 1)
        features["cb_amount"] = df.get("cb_amount", np.nan)
        features["st_amount"] = df.get("st_amount", np.nan)
        features["bse_amount"] = df.get("bse_amount", np.nan)
        features["micro_amount"] = df.get("micro_amount", np.nan)
        
        # 成交额占比（核心情绪指标）
        features["cb_amount_ratio"] = features["cb_amount"] / (market_amount + 0.01)
        features["st_amount_ratio"] = features["st_amount"] / (market_amount + 0.01)
        features["bse_amount_ratio"] = features["bse_amount"] / (market_amount + 0.01)
        features["micro_amount_ratio"] = features["micro_amount"] / (market_amount + 0.01)
        
        # 3. 超额收益（相对大盘）
        features["cb_excess"] = features["cb_return"] - features["market_return"]
        features["st_excess"] = features["st_return"] - features["market_return"]
        features["bse_excess"] = features["bse_return"] - features["market_return"]
        features["micro_excess"] = features["micro_return"] - features["large_return"]
        
        # 4. 综合情绪代理指数（等权平均超额收益）
        excess_cols = ["cb_excess", "st_excess", "bse_excess", "micro_excess"]
        features["sentiment_proxy_index"] = features[excess_cols].mean(axis=1)
        
        # 5. 综合成交额占比指数（等权平均）
        ratio_cols = ["cb_amount_ratio", "st_amount_ratio", "bse_amount_ratio", "micro_amount_ratio"]
        features["amount_ratio_index"] = features[ratio_cols].mean(axis=1)
        
        # 6. 标准化
        features["sentiment_proxy_zscore"] = rolling_zscore(features["sentiment_proxy_index"], 250)
        features["sentiment_proxy_pctl"] = rolling_percentile(features["sentiment_proxy_index"], 500)
        features["amount_ratio_zscore"] = rolling_zscore(features["amount_ratio_index"], 250)
        features["amount_ratio_pctl"] = rolling_percentile(features["amount_ratio_index"], 500)
        
        # 7. 移动平均
        features["sentiment_proxy_ma5"] = features["sentiment_proxy_index"].rolling(5).mean()
        features["sentiment_proxy_ma20"] = features["sentiment_proxy_index"].rolling(20).mean()
        features["amount_ratio_ma5"] = features["amount_ratio_index"].rolling(5).mean()
        features["amount_ratio_ma20"] = features["amount_ratio_index"].rolling(20).mean()
        
        # 8. 动量
        features["sentiment_proxy_momentum_5d"] = features["sentiment_proxy_index"].rolling(5).sum()
        features["sentiment_proxy_change_5d"] = features["sentiment_proxy_index"].diff(5)
        features["amount_ratio_change_5d"] = features["amount_ratio_index"].diff(5)
        
        # 9. 极端情绪标记
        pctl = features["sentiment_proxy_pctl"]
        features["proxy_extreme_high"] = (pctl > 0.9).astype(int)
        features["proxy_extreme_low"] = (pctl < 0.1).astype(int)
        
        return features
