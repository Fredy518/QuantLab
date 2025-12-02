"""
期权指标获取器

包含 PCR（Put/Call Ratio）等期权相关指标。
"""

from __future__ import annotations

import pandas as pd

from .base import BaseFetcher, FetcherRegistry


@FetcherRegistry.register
class PCRFetcher(BaseFetcher):
    """PCR（看跌/看涨比）获取器
    
    仅使用 ETF 期权，不包含指数期权。
    """
    
    name = "pcr"
    frequency = "daily"
    output_subdir = "weekly"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取 PCR 指标"""
        # 1. ETF 期权基本信息
        basic_query = """
        SELECT ts_code, call_put
        FROM tushare.option_basic
        WHERE exchange IN ('SSE', 'SZSE', 'CFFEX')
          AND opt_type = 'ETF期权'
        """
        basic_df = self.query(basic_query)
        
        if basic_df.empty:
            self.logger.warning("No ETF option basic data found")
            return pd.DataFrame()
        
        self.logger.info(f"Found {len(basic_df)} ETF option contracts")
        code_map = basic_df.set_index("ts_code")["call_put"].to_dict()
        
        etf_codes = list(code_map.keys())
        if not etf_codes:
            self.logger.warning("No ETF option codes to query")
            return pd.DataFrame()
        
        # 2. 分批获取 ETF 期权日行情
        daily_dfs = []
        batch_size = 1000
        
        for i in range(0, len(etf_codes), batch_size):
            batch_codes = etf_codes[i : i + batch_size]
            codes_str = "', '".join(batch_codes)
            
            daily_query = f"""
            SELECT trade_date, ts_code, amount, oi
            FROM tushare.option_daily
            WHERE trade_date >= '{start_date}' 
              AND trade_date <= '{end_date}'
              AND ts_code IN ('{codes_str}')
            """
            batch_df = self.query(daily_query)
            
            if not batch_df.empty:
                daily_dfs.append(batch_df)
        
        if not daily_dfs:
            self.logger.warning("No ETF option daily data found")
            return pd.DataFrame()
        
        daily_df = pd.concat(daily_dfs, ignore_index=True)
        
        daily_df["trade_date"] = pd.to_datetime(daily_df["trade_date"])
        daily_df["call_put"] = daily_df["ts_code"].map(code_map)
        daily_df = daily_df.dropna(subset=["call_put"])
        daily_df = daily_df.astype({"amount": float, "oi": float})
        
        # 3. 聚合计算 PCR
        grouped = (
            daily_df.groupby(["trade_date", "call_put"])[["amount", "oi"]]
            .sum()
            .unstack()
        )
        
        pcr_df = pd.DataFrame(index=grouped.index)
        
        # Turnover PCR = Put Amount / Call Amount
        pcr_df["PCR_Turnover"] = grouped["amount"]["P"] / grouped["amount"]["C"]
        
        # OI PCR = Put OI / Call OI
        pcr_df["PCR_OI"] = grouped["oi"]["P"] / grouped["oi"]["C"]
        
        # PCR_OI 历史分位数（1 年滚动）
        window_1y = 252
        pcr_df["PCR_OI_Percentile_1Y"] = (
            pcr_df["PCR_OI"].rolling(window=window_1y, min_periods=60).rank(pct=True)
        )
        
        # 周度极值
        pcr_df["week"] = pcr_df.index.to_period("W")
        weekly_max = pcr_df.groupby("week")["PCR_Turnover"].max()
        weekly_min = pcr_df.groupby("week")["PCR_Turnover"].min()
        weekly_max.index = weekly_max.index.to_timestamp("W")
        weekly_min.index = weekly_min.index.to_timestamp("W")
        
        pcr_df["PCR_Turnover_WeeklyMax"] = pcr_df["week"].map(weekly_max)
        pcr_df["PCR_Turnover_WeeklyMin"] = pcr_df["week"].map(weekly_min)
        pcr_df = pcr_df.drop(columns=["week"])
        
        self.logger.info(
            f"PCR calculation completed. Date range: "
            f"{pcr_df.index.min()} to {pcr_df.index.max()}"
        )
        
        return pcr_df
