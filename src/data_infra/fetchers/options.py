"""
期权指标获取器

包含 PCR（Put/Call Ratio）等期权相关指标。

设计说明：
- 仅使用 ETF 期权（SSE/SZSE），不包含 CFFEX 指数期权
- 按标的分组计算（50ETF、300ETF、500ETF 等），同时保留全市场汇总
- 通过 opt_code 字段推断标的 ETF（option_basic 表无 underlying_asset 列）
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry
from data_infra.cleaners.transforms import rolling_zscore, rolling_percentile


# ETF 期权标的映射：opt_code -> (聚合标的, 明细标的)
# - 聚合标的：同一指数的沪深多只 ETF 映射到同一组，如 HS300、ZZ500
# - 明细标的：保留原有区分（如 ETF300_SH / ETF300_SZ）便于调试与监控
ETF_OPTION_UNDERLYINGS = {
    'OP510050.SH': ('ETF50', 'ETF50_SH'),       # 上证50ETF（华夏）
    'OP510300.SH': ('HS300', 'ETF300_SH'),      # 沪深300ETF（华泰柏瑞，沪市）
    'OP159919.SZ': ('HS300', 'ETF300_SZ'),      # 沪深300ETF（嘉实，深市）
    'OP510500.SH': ('ZZ500', 'ETF500_SH'),      # 中证500ETF（南方，沪市）
    'OP159922.SZ': ('ZZ500', 'ETF500_SZ'),      # 中证500ETF（嘉实，深市）
    'OP588000.SH': ('KC50', 'KC50_SH1'),        # 科创50ETF（华夏）
    'OP588080.SH': ('KC50', 'KC50_SH2'),        # 科创50ETF（易方达）
    'OP159901.SZ': ('SZ100', 'SZ100'),          # 深证100ETF（易方达）
    'OP159915.SZ': ('CYB', 'CYB'),              # 创业板ETF（易方达）
}


@FetcherRegistry.register
class PCRFetcher(BaseFetcher):
    """PCR（看跌/看涨比）获取器
    
    仅使用 ETF 期权（SSE/SZSE），不包含 CFFEX 指数期权。
    按标的分组计算，同时提供全市场汇总。
    
    标的识别：
    - 通过 opt_code 字段推断（如 OP510050.SH -> 50ETF）
    - option_basic 表没有 underlying_asset 列
    """
    
    name = "pcr_weekly"
    frequency = "daily"
    output_subdir = "weekly"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取 PCR 指标"""
        # 1. ETF 期权基本信息（仅 SSE/SZSE，排除 CFFEX）
        # 使用 opt_code 字段来识别标的（没有 underlying_asset 列）
        basic_query = """
        SELECT ts_code, call_put, opt_code
        FROM tushare.option_basic
        WHERE exchange IN ('SSE', 'SZSE')
          AND opt_type = 'ETF期权'
        """
        basic_df = self.query(basic_query)
        
        if basic_df.empty:
            self.logger.warning("No ETF option basic data found")
            return pd.DataFrame()
        
        self.logger.info(f"Found {len(basic_df)} ETF option contracts")
        
        # 构建映射：ts_code -> call_put, ts_code -> opt_code
        code_to_cp = basic_df.set_index("ts_code")["call_put"].to_dict()
        code_to_opt_code = basic_df.set_index("ts_code")["opt_code"].to_dict()
        
        etf_codes = list(code_to_cp.keys())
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
        daily_df["call_put"] = daily_df["ts_code"].map(code_to_cp)
        daily_df["opt_code"] = daily_df["ts_code"].map(code_to_opt_code)
        daily_df = daily_df.dropna(subset=["call_put", "opt_code"])
        daily_df = daily_df.astype({"amount": float, "oi": float})
        
        return daily_df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算分标的和全市场 PCR"""
        if df.empty:
            return pd.DataFrame()
        
        # 先映射 opt_code 到 聚合标的/明细标的
        df["underlying_group"] = df["opt_code"].map(lambda x: ETF_OPTION_UNDERLYINGS.get(x, (None, None))[0])
        df["underlying_detail"] = df["opt_code"].map(lambda x: ETF_OPTION_UNDERLYINGS.get(x, (None, None))[1])
        
        results_list = []
        
        def _compute_pcr(df_slice: pd.DataFrame, prefix: str) -> pd.DataFrame:
            grouped = (
                df_slice.groupby(["trade_date", "call_put"])[["amount", "oi"]]
                .sum()
                .unstack()
            )
            if 'amount' not in grouped or 'oi' not in grouped:
                return pd.DataFrame()
            if 'P' not in grouped['amount'].columns or 'C' not in grouped['amount'].columns:
                return pd.DataFrame()
            pcr_df = pd.DataFrame(index=grouped.index)
            pcr_df[f"{prefix}_PCR_Turnover"] = (
                grouped["amount"]["P"] / grouped["amount"]["C"].replace(0, np.nan)
            )
            pcr_df[f"{prefix}_PCR_OI"] = (
                grouped["oi"]["P"] / grouped["oi"]["C"].replace(0, np.nan)
            )
            return pcr_df
        
        # ========== Part 1: 明细标的（保留沪/深分市场） ==========
        for detail_name in df["underlying_detail"].dropna().unique():
            detail_df = df[df["underlying_detail"] == detail_name]
            pcr_df = _compute_pcr(detail_df, detail_name)
            if not pcr_df.empty:
                results_list.append(pcr_df)
        
        # ========== Part 2: 聚合标的（同指数合并） ==========
        for group_name in df["underlying_group"].dropna().unique():
            group_df = df[df["underlying_group"] == group_name]
            pcr_df = _compute_pcr(group_df, group_name)
            if not pcr_df.empty:
                results_list.append(pcr_df)
        
        # ========== Part 3: 全市场汇总 PCR ==========
        all_grouped = (
            df.groupby(["trade_date", "call_put"])[["amount", "oi"]]
            .sum()
            .unstack()
        )
        
        all_pcr = pd.DataFrame(index=all_grouped.index)
        
        # Turnover PCR = Put Amount / Call Amount
        all_pcr["PCR_Turnover"] = (
            all_grouped["amount"]["P"] / all_grouped["amount"]["C"].replace(0, np.nan)
        )
        
        # OI PCR = Put OI / Call OI
        all_pcr["PCR_OI"] = (
            all_grouped["oi"]["P"] / all_grouped["oi"]["C"].replace(0, np.nan)
        )
        
        # PCR_OI 标准化
        all_pcr["PCR_OI_ZScore"] = rolling_zscore(all_pcr["PCR_OI"], 250)
        all_pcr["PCR_OI_Percentile"] = rolling_percentile(all_pcr["PCR_OI"], 252)
        
        # PCR_Turnover 标准化
        all_pcr["PCR_Turnover_ZScore"] = rolling_zscore(all_pcr["PCR_Turnover"], 250)
        
        # 周度极值
        all_pcr["week"] = all_pcr.index.to_period("W")
        weekly_max = all_pcr.groupby("week")["PCR_Turnover"].max()
        weekly_min = all_pcr.groupby("week")["PCR_Turnover"].min()
        weekly_max.index = weekly_max.index.to_timestamp("W")
        weekly_min.index = weekly_min.index.to_timestamp("W")
        
        all_pcr["PCR_Turnover_WeeklyMax"] = all_pcr["week"].map(weekly_max)
        all_pcr["PCR_Turnover_WeeklyMin"] = all_pcr["week"].map(weekly_min)
        all_pcr = all_pcr.drop(columns=["week"])
        
        results_list.append(all_pcr)
        
        # 合并所有结果
        if not results_list:
            return pd.DataFrame()
        
        result_df = pd.concat(results_list, axis=1)
        
        self.logger.info(
            f"PCR calculation completed. Date range: "
            f"{result_df.index.min()} to {result_df.index.max()}"
        )
        
        return result_df
