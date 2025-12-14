"""
资金流向指标获取器

包含主力净流入、净流入率、大单/特大单等资金流向指标。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry


@FetcherRegistry.register
class MoneyFlowFetcher(BaseFetcher):
    """资金流向获取器
    
    主频率为日度，同时输出周度聚合列。
    
    输出列说明：
    - total_net_mf_amount: 日度主力净流入
    - Net_MF_ZScore: 日度Z-Score (252日滚动)
    - Net_MF_Rate_Daily: 日度净流入率
    - Net_MF_Rate_Weekly: 周度净流入率 (周内日度累加)
    
    大单/特大单字段：
    - Net_LG_Amount: 大单净流入（元）
    - Net_ELG_Amount: 特大单净流入（元）
    - Net_LG_Rate_Daily: 大单日度净流入率
    - Net_ELG_Rate_Daily: 特大单日度净流入率
    - Net_*_Rate_ZScore / Net_*_Rate_Pctl: 净流入率的Z-Score与分位数
    - Net_LG_Share: 大单占总净流入比例
    - Net_ELG_Share: 特大单占总净流入比例
    - Net_LG_ZScore / Net_ELG_ZScore: 252日滚动Z-Score
    - Net_LG_Pctl / Net_ELG_Pctl: 252日滚动分位数
    - Net_LG_Rate_Weekly / Net_ELG_Rate_Weekly: 周度净流入率
    """
    
    name = "money_flow"
    frequency = "daily"
    output_subdir = "daily"
    
    ZSCORE_WINDOW = 252
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取主力净流入数据
        
        注意：stock_moneyflow 表无 net_mf_amount_lg/net_mf_amount_elg 字段，
        仅使用 net_mf_amount（主力净流入）。
        """
        # 一次性取出所有资金流向字段
        query = f"""
        SELECT 
            trade_date,
            SUM(net_mf_amount) as total_net_mf_amount
        FROM tushare.stock_moneyflow
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY trade_date
        ORDER BY trade_date
        """
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No money flow data found")
            return pd.DataFrame()
        
        # 市场总流通市值
        mv_query = f"""
        SELECT 
            trade_date,
            SUM(circ_mv) as total_circ_mv
        FROM tushare.stock_dailybasic
        WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        GROUP BY trade_date
        ORDER BY trade_date
        """
        mv_df = self.query(mv_query)
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("trade_date")
        
        # 转换为 float
        df["total_net_mf_amount"] = pd.to_numeric(df["total_net_mf_amount"], errors="coerce")
        
        # 合并市值数据
        if not mv_df.empty:
            mv_df["trade_date"] = pd.to_datetime(mv_df["trade_date"])
            mv_df = mv_df.set_index("trade_date")
            mv_df["total_circ_mv"] = pd.to_numeric(mv_df["total_circ_mv"], errors="coerce")
            df = df.join(mv_df, how="left")
        else:
            df["total_circ_mv"] = np.nan
        
        # 计算各类指标
        df = self._compute_indicators(df)
        
        return df
    
    def _compute_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算所有衍生指标
        
        注意：数据库无大单/特大单字段，仅计算主力净流入相关指标。
        """
        # 流通市值（万元转元）
        circ_mv_yuan = df["total_circ_mv"] * 10000
        circ_mv_yuan = circ_mv_yuan.replace(0, np.nan)
        
        # === 日度净流入率 ===
        df["Net_MF_Rate_Daily"] = df["total_net_mf_amount"] / circ_mv_yuan
        
        # 日度净流入率的波动刻画
        df["Net_MF_Rate_ZScore"] = self._rolling_zscore(df["Net_MF_Rate_Daily"])
        df["Net_MF_Rate_Pctl"] = self._rolling_percentile(df["Net_MF_Rate_Daily"])
        
        # === Z-Score（252日滚动）===
        df["Net_MF_ZScore"] = self._rolling_zscore(df["total_net_mf_amount"])
        
        # === 周度聚合 ===
        df["week"] = df.index.to_period("W")
        
        # 周度净流入率（周内日度累加）
        weekly_sum = df.groupby("week")["Net_MF_Rate_Daily"].sum()
        weekly_sum.index = weekly_sum.index.to_timestamp("W")
        df["Net_MF_Rate_Weekly"] = df["week"].map(weekly_sum)
        
        # 清理中间列
        df = df.drop(columns=["week", "total_circ_mv"])
        
        return df
    
    def _rolling_zscore(self, series: pd.Series) -> pd.Series:
        """计算滚动 Z-Score，std=0 时返回 NaN"""
        mean = series.rolling(self.ZSCORE_WINDOW, min_periods=60).mean()
        std = series.rolling(self.ZSCORE_WINDOW, min_periods=60).std()
        std = std.replace(0, np.nan)
        return (series - mean) / std
    
    def _rolling_percentile(self, series: pd.Series) -> pd.Series:
        """计算滚动分位数（0-100）"""
        def pctl(x):
            if len(x) < 60:
                return np.nan
            return (x.iloc[-1] <= x).mean() * 100
        return series.rolling(self.ZSCORE_WINDOW, min_periods=60).apply(pctl, raw=False)
