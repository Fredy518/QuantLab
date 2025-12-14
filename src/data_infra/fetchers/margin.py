"""
融资融券指标获取器

包含融资余额占比、两融交易占比等指标。
"""

from __future__ import annotations

import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry


@FetcherRegistry.register
class MarginFetcher(BaseFetcher):
    """融资余额占比获取器"""
    
    name = "margin"
    frequency = "daily"
    output_subdir = "monthly"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取融资余额及市值占比"""
        # 1. 获取融资余额（全市场）
        margin_query = f"""
        SELECT trade_date, SUM(rzye) as total_margin_balance
        FROM tushare.stock_margin
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY trade_date
        ORDER BY trade_date
        """
        margin_df = self.query(margin_query)
        
        if margin_df.empty:
            self.logger.warning("No margin data found")
            return pd.DataFrame()
        
        # 2. 获取全市场总市值与流通市值
        mv_query = f"""
        SELECT 
            trade_date, 
            SUM(total_mv) AS total_market_cap,
            SUM(circ_mv) AS circ_market_cap
        FROM tushare.stock_dailybasic
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY trade_date
        ORDER BY trade_date
        """
        mv_df = self.query(mv_query)
        
        margin_df["trade_date"] = pd.to_datetime(margin_df["trade_date"])
        margin_df = margin_df.set_index("trade_date")
        margin_df = margin_df.astype(float)
        
        if mv_df.empty:
            self.logger.warning("No market cap data, returning margin balance only")
            return margin_df
        
        mv_df["trade_date"] = pd.to_datetime(mv_df["trade_date"])
        mv_df = mv_df.set_index("trade_date")
        mv_df = mv_df.astype(float)
        
        df = margin_df.join(mv_df, how="inner")
        
        # 计算融资余额占比
        # rzye: 元, total_mv/circ_mv: 万元 (tushare标准)
        df["Margin_TotalMV_Ratio"] = df["total_margin_balance"] / (
            df["total_market_cap"] * 10000
        )
        df["Margin_CircMV_Ratio"] = df["total_margin_balance"] / (
            df["circ_market_cap"] * 10000
        )
        
        # 对流通市值占比进行去极值和 z-score 标准化
        df = self._add_zscore(df, "Margin_CircMV_Ratio")
        
        return df
    
    def _add_zscore(
        self, df: pd.DataFrame, col: str, window: int = 252
    ) -> pd.DataFrame:
        """添加去极值和 z-score 标准化"""
        # 去极值：3 倍标准差
        mean_ratio = df[col].rolling(window=window, min_periods=60).mean()
        std_ratio = df[col].rolling(window=window, min_periods=60).std()
        upper_bound = mean_ratio + 3 * std_ratio
        lower_bound = mean_ratio - 3 * std_ratio
        df[f"{col}_Winsorized"] = df[col].clip(lower=lower_bound, upper=upper_bound)
        
        # z-score
        mean_winsor = df[f"{col}_Winsorized"].rolling(window=window, min_periods=60).mean()
        std_winsor = df[f"{col}_Winsorized"].rolling(window=window, min_periods=60).std()
        df[f"{col}_ZScore"] = (df[f"{col}_Winsorized"] - mean_winsor) / std_winsor
        
        return df


@FetcherRegistry.register
class MarginTurnoverFetcher(BaseFetcher):
    """两融交易占比获取器"""
    
    name = "margin_turnover_ratio"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取两融交易占市场成交比例"""
        # 1. 两融成交数据
        margin_query = f"""
        SELECT 
            trade_date,
            SUM(rzmre) as margin_buy_amount,
            SUM(rzche) as margin_sell_amount
        FROM tushare.stock_margin
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY trade_date
        ORDER BY trade_date
        """
        margin_df = self.query(margin_query)
        
        # 2. 市场总成交额
        market_query = f"""
        SELECT 
            trade_date,
            SUM(amount) as total_amount
        FROM tushare.stock_daily
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY trade_date
        ORDER BY trade_date
        """
        market_df = self.query(market_query)
        
        if margin_df.empty or market_df.empty:
            self.logger.warning("Missing margin or market data")
            return pd.DataFrame()
        
        margin_df["trade_date"] = pd.to_datetime(margin_df["trade_date"])
        market_df["trade_date"] = pd.to_datetime(market_df["trade_date"])
        
        margin_df = margin_df.set_index("trade_date").astype(float)
        market_df = market_df.set_index("trade_date").astype(float)
        
        df = margin_df.join(market_df, how="inner")
        
        # 两融成交总额（融资买入 + 融券卖出）
        df["margin_turnover"] = df["margin_buy_amount"] + df["margin_sell_amount"]
        
        # stock_daily.amount 单位为千元，转换为元
        df["total_amount_yuan"] = df["total_amount"] * 1000
        
        # 两融交易占比（百分比）
        df["Margin_Turnover_Ratio"] = (
            df["margin_turnover"] / df["total_amount_yuan"]
        ) * 100
        
        # 滚动均值（识别突发放大）
        df["Margin_Turnover_Ratio_MA20"] = (
            df["Margin_Turnover_Ratio"].rolling(window=20, min_periods=5).mean()
        )
        df["Margin_Turnover_Ratio_Spike"] = (
            df["Margin_Turnover_Ratio"] / df["Margin_Turnover_Ratio_MA20"] - 1
        )
        
        return df[["Margin_Turnover_Ratio", "Margin_Turnover_Ratio_Spike"]]


@FetcherRegistry.register
class MarginDetailFetcher(BaseFetcher):
    """两融拆分指标获取器
    
    计算融资/融券余额比、融券余量变化等。
    """
    
    name = "margin_detail"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取两融拆分指标
        
        注意：stock_margin 表无 rqchl（融券偿还量）字段，
        融券净卖出改用 rqmcl（融券卖出量）的日度变化近似。
        """
        query = f"""
        SELECT 
            trade_date,
            SUM(rzye) as total_rzye,      -- 融资余额
            SUM(rqye) as total_rqye,      -- 融券余额
            SUM(rqyl) as total_rqyl,      -- 融券余量
            SUM(rzmre) as total_rzmre,    -- 融资买入额
            SUM(rzche) as total_rzche,    -- 融资偿还额
            SUM(rqmcl) as total_rqmcl     -- 融券卖出量
        FROM tushare.stock_margin
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY trade_date
        ORDER BY trade_date
        """
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No margin detail data found")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        df = df.astype(float)
        
        results = {}
        
        # 融资余额（亿元）
        results["Margin_RZYE"] = df["total_rzye"] / 1e8
        
        # 融券余额（亿元）
        results["Margin_RQYE"] = df["total_rqye"] / 1e8
        
        # 融资/融券余额比（核心指标）
        # 高 -> 市场偏多情绪，低 -> 市场偏空情绪
        results["Margin_RZ_RQ_Ratio"] = df["total_rzye"] / df["total_rqye"].replace(0, float("nan"))
        
        # 融券余量（万股）
        results["Margin_RQYL"] = df["total_rqyl"] / 1e4
        
        # 融券余量变化（日度）
        results["Margin_RQYL_Chg"] = df["total_rqyl"].diff() / 1e4
        
        # 融券余量变化率
        results["Margin_RQYL_ChgPct"] = df["total_rqyl"].pct_change()
        
        # 融资净买入（融资买入 - 融资偿还）
        results["Margin_RZ_NetBuy"] = (df["total_rzmre"] - df["total_rzche"]) / 1e8
        
        # 融券卖出量（万股）- 无偿还量字段，直接输出卖出量
        results["Margin_RQ_Sell"] = df["total_rqmcl"] / 1e4
        
        # 融资/融券比 Z-Score（1年滚动）
        rz_rq_ratio = results["Margin_RZ_RQ_Ratio"]
        mean = rz_rq_ratio.rolling(252, min_periods=60).mean()
        std = rz_rq_ratio.rolling(252, min_periods=60).std()
        results["Margin_RZ_RQ_Ratio_ZScore"] = (rz_rq_ratio - mean) / std
        
        # 融券余量 5 日变化（券源紧张度指标）
        results["Margin_RQYL_Chg_5D"] = df["total_rqyl"].diff(5) / 1e4
        
        return pd.DataFrame(results)
