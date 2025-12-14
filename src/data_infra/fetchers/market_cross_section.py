"""
市场截面聚合特征获取器

基于 tushare.stock_factor_pro 表，计算市场整体的截面聚合特征，
如涨跌分布、估值分布、动量分布等。
"""

from __future__ import annotations

from typing import Optional, Dict, List
import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry
from data_infra.cleaners.transforms import rolling_zscore, rolling_percentile


@FetcherRegistry.register
class MarketReturnDistributionFetcher(BaseFetcher):
    """市场收益率分布特征获取器
    
    计算全市场个股收益率的分布特征，包括：
    - 上涨/下跌/平盘家数及比例
    - 涨幅中位数、分位数
    - 涨幅偏度、峰度
    - 极端收益比例
    """
    
    name = "market_return_distribution"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取市场收益率分布特征"""
        
        # 使用 SQL 聚合优化查询
        query = f"""
        SELECT 
            trade_date,
            COUNT(*) as total_count,
            SUM(CASE WHEN pct_chg > 0 THEN 1 ELSE 0 END) as up_count,
            SUM(CASE WHEN pct_chg < 0 THEN 1 ELSE 0 END) as down_count,
            SUM(CASE WHEN pct_chg = 0 THEN 1 ELSE 0 END) as flat_count,
            SUM(CASE WHEN pct_chg >= 9.5 THEN 1 ELSE 0 END) as limit_up_count,
            SUM(CASE WHEN pct_chg <= -9.5 THEN 1 ELSE 0 END) as limit_down_count,
            SUM(CASE WHEN pct_chg > 5 THEN 1 ELSE 0 END) as strong_up_count,
            SUM(CASE WHEN pct_chg < -5 THEN 1 ELSE 0 END) as strong_down_count,
            AVG(pct_chg) as mean_return,
            -- 上涨/下跌个股平均涨跌幅（用于衡量涨跌“质量”）
            AVG(pct_chg) FILTER (WHERE pct_chg > 0) as avg_up_return,
            AVG(pct_chg) FILTER (WHERE pct_chg < 0) as avg_down_return,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY pct_chg) as median_return,
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY pct_chg) as q25_return,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY pct_chg) as q75_return,
            STDDEV(pct_chg) as std_return
        FROM tushare.stock_factor_pro
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
          AND pct_chg IS NOT NULL
        GROUP BY trade_date
        ORDER BY trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No return distribution data")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        features = pd.DataFrame(index=df.index)
        
        # 1. 涨跌比例
        features["up_ratio"] = df["up_count"] / df["total_count"]
        features["down_ratio"] = df["down_count"] / df["total_count"]
        features["up_down_ratio"] = df["up_count"] / (df["down_count"] + 1)
        
        # 2. 涨停跌停统计
        # 注意：当前SQL使用简化的9.5%阈值，未来应改为分板块统计
        # TODO: 修改SQL为分板块涨跌停统计（主板10%、科创/创业板20%、ST 5%、北交所30%）
        if "limit_up_count" in df.columns:
            # 旧版SQL输出（统一9.5%阈值）
            features["limit_up_count"] = df["limit_up_count"]
            features["limit_down_count"] = df["limit_down_count"]
        else:
            # 新版SQL输出（分板块统计）
            limit_up_total = (
                df.get("limit_up_st", 0) + 
                df.get("limit_up_main", 0) + 
                df.get("limit_up_20cm", 0) + 
                df.get("limit_up_bse", 0)
            )
            limit_down_total = (
                df.get("limit_down_st", 0) + 
                df.get("limit_down_main", 0) + 
                df.get("limit_down_20cm", 0) + 
                df.get("limit_down_bse", 0)
            )
            features["limit_up_count"] = limit_up_total
            features["limit_down_count"] = limit_down_total
            # 分板块涨停统计
            features["limit_up_st"] = df.get("limit_up_st", 0)
            features["limit_up_main"] = df.get("limit_up_main", 0)
            features["limit_up_20cm"] = df.get("limit_up_20cm", 0)
            features["limit_up_bse"] = df.get("limit_up_bse", 0)
            features["limit_down_st"] = df.get("limit_down_st", 0)
            features["limit_down_main"] = df.get("limit_down_main", 0)
            features["limit_down_20cm"] = df.get("limit_down_20cm", 0)
            features["limit_down_bse"] = df.get("limit_down_bse", 0)
        
        features["limit_up_ratio"] = features["limit_up_count"] / df["total_count"]
        features["limit_down_ratio"] = features["limit_down_count"] / df["total_count"]
        features["limit_up_down_ratio"] = features["limit_up_count"] / (features["limit_down_count"] + 1)
        
        # 3. 强势/弱势股比例
        features["strong_up_ratio"] = df["strong_up_count"] / df["total_count"]
        features["strong_down_ratio"] = df["strong_down_count"] / df["total_count"]
        
        # 4. 收益率分布统计
        features["mean_return"] = df["mean_return"]
        features["median_return"] = df["median_return"]
        features["return_spread"] = df["q75_return"] - df["q25_return"]  # IQR
        features["return_std"] = df["std_return"]
        # 上涨/下跌个股平均涨跌幅（仍使用 pct_chg 的百分数刻度）
        features["avg_up_return"] = df["avg_up_return"]
        features["avg_down_return"] = df["avg_down_return"]
        
        # 5. 添加 zscore 和 percentile 标准化
        for col in ["up_ratio", "up_down_ratio", "limit_up_down_ratio", "median_return"]:
            features[f"{col}_zscore"] = rolling_zscore(features[col], 250)
            features[f"{col}_pctl"] = rolling_percentile(features[col], 1000)
        
        return features


@FetcherRegistry.register
class MarketValuationDistributionFetcher(BaseFetcher):
    """市场估值分布特征获取器
    
    计算全市场个股估值的分布特征，包括：
    - PE/PB 中位数、均值
    - 估值分位数
    - 高估/低估股票比例
    """
    
    name = "market_valuation_distribution"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取市场估值分布特征"""
        
        query = f"""
        SELECT 
            trade_date,
            COUNT(*) as total_count,
            
            -- PE 分布
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY pe_ttm) 
                FILTER (WHERE pe_ttm > 0 AND pe_ttm < 500) as pe_median,
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY pe_ttm) 
                FILTER (WHERE pe_ttm > 0 AND pe_ttm < 500) as pe_q25,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY pe_ttm) 
                FILTER (WHERE pe_ttm > 0 AND pe_ttm < 500) as pe_q75,
            AVG(pe_ttm) FILTER (WHERE pe_ttm > 0 AND pe_ttm < 500) as pe_mean,
            
            -- PB 分布
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY pb) 
                FILTER (WHERE pb > 0 AND pb < 50) as pb_median,
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY pb) 
                FILTER (WHERE pb > 0 AND pb < 50) as pb_q25,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY pb) 
                FILTER (WHERE pb > 0 AND pb < 50) as pb_q75,
            AVG(pb) FILTER (WHERE pb > 0 AND pb < 50) as pb_mean,
            
            -- 低估值股票数量 (PE < 15 或 PB < 1)
            SUM(CASE WHEN pe_ttm > 0 AND pe_ttm < 15 THEN 1 ELSE 0 END) as low_pe_count,
            SUM(CASE WHEN pb > 0 AND pb < 1 THEN 1 ELSE 0 END) as low_pb_count,
            
            -- 高估值股票数量 (PE > 100 或 PB > 10)
            SUM(CASE WHEN pe_ttm > 100 AND pe_ttm < 500 THEN 1 ELSE 0 END) as high_pe_count,
            SUM(CASE WHEN pb > 10 AND pb < 50 THEN 1 ELSE 0 END) as high_pb_count
            
        FROM tushare.stock_factor_pro
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY trade_date
        ORDER BY trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No valuation distribution data")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        features = pd.DataFrame(index=df.index)
        
        # 1. PE 特征
        features["PE_median"] = df["pe_median"]
        features["PE_mean"] = df["pe_mean"]
        features["PE_spread"] = df["pe_q75"] - df["pe_q25"]
        features["low_PE_ratio"] = df["low_pe_count"] / df["total_count"]
        features["high_PE_ratio"] = df["high_pe_count"] / df["total_count"]
        
        # 2. PB 特征
        features["PB_median"] = df["pb_median"]
        features["PB_mean"] = df["pb_mean"]
        features["PB_spread"] = df["pb_q75"] - df["pb_q25"]
        features["low_PB_ratio"] = df["low_pb_count"] / df["total_count"]
        features["high_PB_ratio"] = df["high_pb_count"] / df["total_count"]
        
        # 3. 添加 zscore 和 percentile 标准化（长期历史）
        for col in ["PE_median", "PB_median"]:
            features[f"{col}_zscore"] = rolling_zscore(features[col], 250)
            features[f"{col}_pctl_1000d"] = rolling_percentile(features[col], 1000)
        
        return features


@FetcherRegistry.register
class MarketTurnoverDistributionFetcher(BaseFetcher):
    """市场换手率分布特征获取器
    
    计算全市场个股换手率的分布特征，包括：
    - 换手率中位数、均值
    - 高换手股票比例
    - 换手率变化
    """
    
    name = "market_turnover_distribution"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取市场换手率分布特征"""
        
        query = f"""
        WITH daily AS (
            SELECT 
                trade_date,
                COUNT(*) as total_count,
                
                -- 换手率分布（使用自由流通换手率 turnover_rate_f）
                AVG(turnover_rate_f) as turnover_mean,
                PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY turnover_rate_f) as turnover_median,
                PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY turnover_rate_f) as turnover_q75,
                PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY turnover_rate_f) as turnover_q90,
                
                -- 高换手股票数量
                SUM(CASE WHEN turnover_rate_f > 5 THEN 1 ELSE 0 END) as high_turnover_count,
                SUM(CASE WHEN turnover_rate_f > 10 THEN 1 ELSE 0 END) as very_high_turnover_count,
                
                -- 低换手股票数量
                SUM(CASE WHEN turnover_rate_f < 1 THEN 1 ELSE 0 END) as low_turnover_count,
                
                -- 成交额（亿元）
                SUM(amount) / 100000000 as total_amount_billion,
                
                -- 上涨/下跌个股成交额（亿元）
                SUM(amount) FILTER (WHERE pct_chg > 0) / 100000000 as up_amount_billion,
                SUM(amount) FILTER (WHERE pct_chg < 0) / 100000000 as down_amount_billion
                
            FROM tushare.stock_factor_pro
            WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
              AND turnover_rate_f IS NOT NULL
            GROUP BY trade_date
        ),
        ranked AS (
            SELECT
                trade_date,
                amount,
                ROW_NUMBER() OVER (PARTITION BY trade_date ORDER BY amount DESC) as rn
            FROM tushare.stock_factor_pro
            WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
              AND turnover_rate_f IS NOT NULL
        ),
        topn AS (
            SELECT
                trade_date,
                -- 成交额前 10 / 50 名个股的成交额占比（集中度）
                SUM(amount) FILTER (WHERE rn <= 10) / NULLIF(SUM(amount), 0) as top10_amount_ratio,
                SUM(amount) FILTER (WHERE rn <= 50) / NULLIF(SUM(amount), 0) as top50_amount_ratio
            FROM ranked
            GROUP BY trade_date
        )
        SELECT
            d.*,
            t.top10_amount_ratio,
            t.top50_amount_ratio
        FROM daily d
        LEFT JOIN topn t USING (trade_date)
        ORDER BY trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No turnover distribution data")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        features = pd.DataFrame(index=df.index)
        
        # 1. 换手率统计
        features["turnover_median"] = df["turnover_median"]
        features["turnover_mean"] = df["turnover_mean"]
        features["turnover_q90"] = df["turnover_q90"]
        
        # 2. 高/低换手比例
        features["high_turnover_ratio"] = df["high_turnover_count"] / df["total_count"]
        features["very_high_turnover_ratio"] = df["very_high_turnover_count"] / df["total_count"]
        features["low_turnover_ratio"] = df["low_turnover_count"] / df["total_count"]
        
        # 3. 成交额
        features["total_amount_billion"] = df["total_amount_billion"]
        features["up_amount_billion"] = df["up_amount_billion"]
        features["down_amount_billion"] = df["down_amount_billion"]
        # 上涨/下跌成交额占比（资金“站队”方向）
        denom = df["total_amount_billion"].replace(0, np.nan)
        features["up_amount_ratio"] = df["up_amount_billion"] / denom
        features["down_amount_ratio"] = df["down_amount_billion"] / denom
        # 成交额集中度（前 10 / 50 名个股）
        features["top10_amount_ratio"] = df["top10_amount_ratio"]
        features["top50_amount_ratio"] = df["top50_amount_ratio"]
        
        # 4. 标准化
        for col in ["turnover_median", "total_amount_billion"]:
            features[f"{col}_zscore"] = rolling_zscore(features[col], 250)
            features[f"{col}_pctl"] = rolling_percentile(features[col], 500)
        
        # 5. 成交额变化
        features["amount_change_5d"] = features["total_amount_billion"].pct_change(5)
        features["amount_change_20d"] = features["total_amount_billion"].pct_change(20)
        
        return features


@FetcherRegistry.register
class MarketMomentumDistributionFetcher(BaseFetcher):
    """市场动量分布特征获取器
    
    计算全市场个股动量指标的分布特征，包括：
    - RSI 分布（超买/超卖比例）
    - MACD 分布（金叉/死叉比例）
    - 均线占比（在 MA 上方的比例）
    """
    
    name = "market_momentum_distribution"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取市场动量分布特征"""
        
        query = f"""
        SELECT 
            trade_date,
            COUNT(*) as total_count,
            
            -- RSI 分布
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY rsi_hfq_6) as rsi6_median,
            SUM(CASE WHEN rsi_hfq_6 > 80 THEN 1 ELSE 0 END) as rsi_overbought_count,
            SUM(CASE WHEN rsi_hfq_6 < 20 THEN 1 ELSE 0 END) as rsi_oversold_count,
            
            -- MACD 分布
            SUM(CASE WHEN macd_dif_hfq > macd_dea_hfq THEN 1 ELSE 0 END) as macd_golden_count,
            SUM(CASE WHEN macd_dif_hfq > 0 THEN 1 ELSE 0 END) as macd_above_zero_count,
            
            -- 均线占比
            SUM(CASE WHEN close_hfq > ma_hfq_5 THEN 1 ELSE 0 END) as above_ma5_count,
            SUM(CASE WHEN close_hfq > ma_hfq_10 THEN 1 ELSE 0 END) as above_ma10_count,
            SUM(CASE WHEN close_hfq > ma_hfq_20 THEN 1 ELSE 0 END) as above_ma20_count,
            SUM(CASE WHEN close_hfq > ma_hfq_60 THEN 1 ELSE 0 END) as above_ma60_count,
            SUM(CASE WHEN close_hfq > ma_hfq_250 THEN 1 ELSE 0 END) as above_ma250_count
            
        FROM tushare.stock_factor_pro
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY trade_date
        ORDER BY trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No momentum distribution data")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        features = pd.DataFrame(index=df.index)
        
        # 1. RSI 分布
        features["RSI6_median"] = df["rsi6_median"]
        features["RSI_overbought_ratio"] = df["rsi_overbought_count"] / df["total_count"]
        features["RSI_oversold_ratio"] = df["rsi_oversold_count"] / df["total_count"]
        features["RSI_ob_os_diff"] = features["RSI_overbought_ratio"] - features["RSI_oversold_ratio"]
        
        # 2. MACD 分布
        features["MACD_golden_ratio"] = df["macd_golden_count"] / df["total_count"]
        features["MACD_above_zero_ratio"] = df["macd_above_zero_count"] / df["total_count"]
        
        # 3. 均线占比
        features["above_MA5_ratio"] = df["above_ma5_count"] / df["total_count"]
        features["above_MA10_ratio"] = df["above_ma10_count"] / df["total_count"]
        features["above_MA20_ratio"] = df["above_ma20_count"] / df["total_count"]
        features["above_MA60_ratio"] = df["above_ma60_count"] / df["total_count"]
        features["above_MA250_ratio"] = df["above_ma250_count"] / df["total_count"]
        
        # 4. 均线占比综合评分
        features["MA_strength_score"] = (
            features["above_MA5_ratio"] * 0.1 +
            features["above_MA10_ratio"] * 0.15 +
            features["above_MA20_ratio"] * 0.2 +
            features["above_MA60_ratio"] * 0.25 +
            features["above_MA250_ratio"] * 0.3
        )
        
        # 5. 标准化
        for col in ["RSI6_median", "above_MA20_ratio", "above_MA60_ratio", "MA_strength_score"]:
            features[f"{col}_zscore"] = rolling_zscore(features[col], 250)
            features[f"{col}_pctl"] = rolling_percentile(features[col], 1000)
        
        return features


@FetcherRegistry.register
class MarketSizeDispersionFetcher(BaseFetcher):
    """大小盘分化特征获取器
    
    计算大盘股与小盘股的表现差异，包括：
    - 大/小盘收益差
    - 市值分布
    - 成交集中度
    """
    
    name = "market_size_dispersion"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取大小盘分化特征"""
        
        # 按市值分组统计
        query = f"""
        WITH ranked AS (
            SELECT 
                trade_date,
                ts_code,
                pct_chg,
                total_mv,
                amount,
                NTILE(10) OVER (PARTITION BY trade_date ORDER BY total_mv DESC) as mv_decile
            FROM tushare.stock_factor_pro
            WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
              AND total_mv IS NOT NULL AND total_mv > 0
        )
        SELECT 
            trade_date,
            
            -- 大盘股（前10%）平均收益
            AVG(pct_chg) FILTER (WHERE mv_decile = 1) as large_cap_return,
            -- 小盘股（后10%）平均收益
            AVG(pct_chg) FILTER (WHERE mv_decile = 10) as small_cap_return,
            
            -- 大盘股成交额占比
            SUM(amount) FILTER (WHERE mv_decile = 1) / NULLIF(SUM(amount), 0) as large_cap_amount_ratio,
            
            -- 市值中位数
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY total_mv) as mv_median,
            
            -- 前10%市值占比
            SUM(total_mv) FILTER (WHERE mv_decile = 1) / NULLIF(SUM(total_mv), 0) as top10_mv_ratio
            
        FROM ranked
        GROUP BY trade_date
        ORDER BY trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No size dispersion data")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        features = pd.DataFrame(index=df.index)
        
        # 1. 大小盘收益差
        features["large_cap_return"] = df["large_cap_return"]
        features["small_cap_return"] = df["small_cap_return"]
        features["size_return_spread"] = df["large_cap_return"] - df["small_cap_return"]
        
        # 2. 大盘股集中度
        features["large_cap_amount_ratio"] = df["large_cap_amount_ratio"]
        features["top10_mv_ratio"] = df["top10_mv_ratio"]
        
        # 3. 市值中位数（亿元）
        features["mv_median_billion"] = df["mv_median"] / 100000000
        
        # 4. 滚动统计
        features["size_spread_ma20"] = features["size_return_spread"].rolling(20).mean()
        features["size_spread_zscore"] = rolling_zscore(features["size_return_spread"], 250)
        
        return features


@FetcherRegistry.register
class MarketVolatilityDistributionFetcher(BaseFetcher):
    """市场波动率分布特征获取器
    
    计算全市场个股波动率的分布特征，包括：
    - ATR 分布
    - 日内振幅分布
    - 波动率聚集度
    """
    
    name = "market_volatility_distribution"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取市场波动率分布特征"""
        
        query = f"""
        SELECT 
            trade_date,
            COUNT(*) as total_count,
            
            -- ATR 分布（标准化为百分比）
            PERCENTILE_CONT(0.5) WITHIN GROUP (
                ORDER BY atr_hfq / NULLIF(close_hfq, 0) * 100
            ) as atr_pct_median,
            PERCENTILE_CONT(0.75) WITHIN GROUP (
                ORDER BY atr_hfq / NULLIF(close_hfq, 0) * 100
            ) as atr_pct_q75,
            
            -- 日内振幅分布
            AVG((high_hfq - low_hfq) / NULLIF(close_hfq, 0) * 100) as intraday_range_mean,
            PERCENTILE_CONT(0.5) WITHIN GROUP (
                ORDER BY (high_hfq - low_hfq) / NULLIF(close_hfq, 0) * 100
            ) as intraday_range_median,
            
            -- 高波动股票数量（日内振幅 > 5%）
            SUM(CASE 
                WHEN (high_hfq - low_hfq) / NULLIF(close_hfq, 0) * 100 > 5 
                THEN 1 ELSE 0 
            END) as high_vol_count
            
        FROM tushare.stock_factor_pro
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
          AND close_hfq > 0
        GROUP BY trade_date
        ORDER BY trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No volatility distribution data")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        df = df.apply(pd.to_numeric, errors="coerce")
        
        features = pd.DataFrame(index=df.index)
        
        # 1. ATR 分布
        features["ATR_pct_median"] = df["atr_pct_median"]
        features["ATR_pct_q75"] = df["atr_pct_q75"]
        
        # 2. 日内振幅分布
        features["intraday_range_mean"] = df["intraday_range_mean"]
        features["intraday_range_median"] = df["intraday_range_median"]
        
        # 3. 高波动股票比例
        features["high_vol_ratio"] = df["high_vol_count"] / df["total_count"]
        
        # 4. 标准化
        for col in ["ATR_pct_median", "intraday_range_median", "high_vol_ratio"]:
            features[f"{col}_zscore"] = rolling_zscore(features[col], 250)
            features[f"{col}_pctl"] = rolling_percentile(features[col], 1000)
        
        return features
