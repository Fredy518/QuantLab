"""
ETF 资金流获取器

包含宽基 ETF、行业 ETF 的份额变化和资金流向。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .base import BaseFetcher, FetcherRegistry


# 主要宽基 ETF
BROAD_ETFS = {
    "510050.SH": "ETF_SZ50",      # 华夏上证50ETF
    "510300.SH": "ETF_HS300",     # 华泰柏瑞沪深300ETF
    "510500.SH": "ETF_ZZ500",     # 南方中证500ETF
    "159919.SZ": "ETF_HS300_SZ",  # 嘉实沪深300ETF
    "159915.SZ": "ETF_CYB",       # 易方达创业板ETF
    "512100.SH": "ETF_ZZ1000",    # 南方中证1000ETF
    "588000.SH": "ETF_KC50",      # 华夏科创50ETF
}

# 主要行业 ETF
SECTOR_ETFS = {
    "512880.SH": "ETF_BANK",      # 证券ETF -> 实际是银行
    "512000.SH": "ETF_BROKER",    # 券商ETF
    "512010.SH": "ETF_MEDICINE",  # 医药ETF
    "159928.SZ": "ETF_CONSUME",   # 消费ETF
    "515180.SH": "ETF_AI",        # 人工智能ETF
    "512660.SH": "ETF_MILITARY",  # 军工ETF
    "512480.SH": "ETF_SEMI",      # 半导体ETF
    "515790.SH": "ETF_PHOTOV",    # 光伏ETF
    "515030.SH": "ETF_NEWENERGY", # 新能源车ETF
}


@FetcherRegistry.register
class ETFFlowFetcher(BaseFetcher):
    """ETF 资金流获取器
    
    计算宽基 ETF 的份额变化和资金流向。
    """
    
    name = "etf_flow"
    frequency = "daily"
    output_subdir = "weekly"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取 ETF 份额变化"""
        all_etfs = {**BROAD_ETFS, **SECTOR_ETFS}
        codes_str = "', '".join(all_etfs.keys())
        
        # 获取 ETF 份额数据
        query = f"""
        SELECT ann_date, ts_code, fd_share
        FROM tushare.fund_share
        WHERE ts_code IN ('{codes_str}')
          AND ann_date >= '{start_date}'
          AND ann_date <= '{end_date}'
        ORDER BY ann_date, ts_code
        """
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No ETF share data found")
            return pd.DataFrame()
        
        df["ann_date"] = pd.to_datetime(df["ann_date"])
        df["fd_share"] = df["fd_share"].astype(float)
        
        # 转为宽表
        pivot = df.pivot(index="ann_date", columns="ts_code", values="fd_share")
        pivot.columns = [all_etfs.get(c, c) for c in pivot.columns]
        
        results = {}
        
        for col in pivot.columns:
            shares = pivot[col]
            
            # 份额变化（绝对值，单位：亿份）
            results[f"{col}_Share_Chg"] = shares.diff() / 1e8
            
            # 份额变化率
            results[f"{col}_Share_ChgPct"] = shares.pct_change()
            
            # 5 日累计份额变化
            results[f"{col}_Share_Chg_5D"] = shares.diff(5) / 1e8
        
        result_df = pd.DataFrame(results)
        
        # 计算宽基 ETF 汇总指标
        broad_cols = [c for c in pivot.columns if c in BROAD_ETFS.values()]
        if broad_cols:
            broad_shares = pivot[broad_cols].sum(axis=1)
            result_df["Broad_ETF_Share_Chg"] = broad_shares.diff() / 1e8
            result_df["Broad_ETF_Share_ChgPct"] = broad_shares.pct_change()
        
        return result_df


@FetcherRegistry.register
class ETFFlowMomentumFetcher(BaseFetcher):
    """ETF 资金流动量获取器
    
    计算 ETF 资金流的动量指标。
    """
    
    name = "etf_flow_momentum"
    frequency = "daily"
    output_subdir = "weekly"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取 ETF 资金流动量"""
        # 仅使用宽基 ETF
        codes_str = "', '".join(BROAD_ETFS.keys())
        
        query = f"""
        SELECT ann_date, ts_code, fd_share
        FROM tushare.fund_share
        WHERE ts_code IN ('{codes_str}')
          AND ann_date >= '{start_date}'
          AND ann_date <= '{end_date}'
        ORDER BY ann_date, ts_code
        """
        df = self.query(query)
        
        if df.empty:
            return pd.DataFrame()
        
        df["ann_date"] = pd.to_datetime(df["ann_date"])
        df["fd_share"] = df["fd_share"].astype(float)
        
        pivot = df.pivot(index="ann_date", columns="ts_code", values="fd_share")
        pivot.columns = [BROAD_ETFS.get(c, c) for c in pivot.columns]
        
        # 计算总份额
        total_share = pivot.sum(axis=1)
        share_chg = total_share.diff()
        
        results = {}
        
        # 份额变化的 Z-Score
        mean = share_chg.rolling(60, min_periods=20).mean()
        std = share_chg.rolling(60, min_periods=20).std()
        results["ETF_Flow_ZScore"] = (share_chg - mean) / std
        
        # 5 日累计流入/流出
        results["ETF_Flow_5D_Sum"] = share_chg.rolling(5).sum() / 1e8
        
        # 20 日累计流入/流出
        results["ETF_Flow_20D_Sum"] = share_chg.rolling(20).sum() / 1e8
        
        # 流入/流出强度（5日均值 / 20日均值）
        ma5 = share_chg.rolling(5).mean()
        ma20 = share_chg.rolling(20).mean()
        results["ETF_Flow_Momentum"] = ma5 / ma20.replace(0, np.nan)
        
        return pd.DataFrame(results)

