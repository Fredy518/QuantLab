"""
资金流向指标获取器

包含主力净流入、净流入率等资金流向指标。
"""

from __future__ import annotations

import pandas as pd

from .base import BaseFetcher, FetcherRegistry


@FetcherRegistry.register
class MoneyFlowFetcher(BaseFetcher):
    """资金流向获取器
    
    主频率为日度，同时输出周度聚合列。
    输出到 weekly 目录以便与其他周度指标合并。
    
    输出列说明：
    - total_net_mf_amount: 日度主力净流入
    - Net_MF_ZScore: 日度Z-Score (252日滚动)
    - Net_MF_Rate_Daily: 日度净流入率
    - Net_MF_Rate_Weekly: 周度净流入率 (周内日度累加)
    """
    
    name = "money_flow"
    frequency = "daily"  # 主频率为日度
    output_subdir = "weekly"  # 输出到周度目录以便合并
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取主力净流入及净流入率"""
        # 1. 主力净流入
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
        
        # 2. 市场总流通市值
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
        df["total_net_mf_amount"] = df["total_net_mf_amount"].astype(float)
        
        # Z-Score（1 年滚动）
        # 注意：std 可能为 0（数据恒定时），需要处理避免除零
        import numpy as np
        window = 252
        mean = df["total_net_mf_amount"].rolling(window).mean()
        std = df["total_net_mf_amount"].rolling(window).std()
        std = std.replace(0, np.nan)  # 避免除零，恒定值情况返回 NaN
        df["Net_MF_ZScore"] = (df["total_net_mf_amount"] - mean) / std
        
        # 合并市值数据计算净流入率
        if not mv_df.empty:
            mv_df["trade_date"] = pd.to_datetime(mv_df["trade_date"])
            mv_df = mv_df.set_index("trade_date")
            mv_df = mv_df.astype(float)
            
            df = df.join(mv_df, how="left")
            
            # 日度净流入率 = 净流入 / 流通市值
            # net_mf_amount: 元, circ_mv: 万元
            df["Net_MF_Rate_Daily"] = (
                df["total_net_mf_amount"] / (df["total_circ_mv"] * 10000)
            )
            
            # 周度净流入率
            df["week"] = df.index.to_period("W")
            weekly_rate = df.groupby("week")["Net_MF_Rate_Daily"].sum()
            weekly_rate.index = weekly_rate.index.to_timestamp("W")
            weekly_rate.name = "Net_MF_Rate_Weekly"
            
            df["Net_MF_Rate_Weekly"] = df["week"].map(weekly_rate)
            df = df.drop(columns=["week", "total_circ_mv"])
        
        return df
