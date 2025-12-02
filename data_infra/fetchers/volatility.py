"""
波动率指标获取器

包含指数实现波动率、波动率分位数等指标。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .base import BaseFetcher, FetcherRegistry


# 核心指数定义
INDEXES = {
    "000300.SH": "HS300",
    "000905.SH": "ZZ500",
    "399006.SZ": "CYB",
    "000016.SH": "SZ50",
    "000852.SH": "ZZ1000",
}


@FetcherRegistry.register
class IndexVolatilityFetcher(BaseFetcher):
    """指数实现波动率获取器
    
    计算 20/60/252 日年化实现波动率。
    """
    
    name = "index_volatility"
    frequency = "daily"
    output_subdir = "weekly"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取指数实现波动率"""
        results = {}
        
        for ts_code, alias in INDEXES.items():
            query = f"""
            SELECT trade_date, close
            FROM tushare.index_factor_pro
            WHERE ts_code = '{ts_code}'
              AND trade_date >= '{start_date}'
              AND trade_date <= '{end_date}'
            ORDER BY trade_date
            """
            df = self.query(query)
            
            if df.empty:
                self.logger.warning(f"No data for {ts_code}")
                continue
            
            df["trade_date"] = pd.to_datetime(df["trade_date"])
            df = df.set_index("trade_date")
            df["close"] = df["close"].astype(float)
            
            # 计算日收益率
            returns = df["close"].pct_change()
            
            # 年化因子
            ann_factor = np.sqrt(252)
            
            # 20 日实现波动率
            results[f"{alias}_RV_20D"] = returns.rolling(20, min_periods=10).std() * ann_factor
            
            # 60 日实现波动率
            results[f"{alias}_RV_60D"] = returns.rolling(60, min_periods=30).std() * ann_factor
            
            # 252 日实现波动率
            results[f"{alias}_RV_252D"] = returns.rolling(252, min_periods=120).std() * ann_factor
            
            # 波动率的 1 年分位数（用于判断当前波动环境）
            rv_20 = results[f"{alias}_RV_20D"]
            results[f"{alias}_RV_20D_Pct1Y"] = rv_20.rolling(252, min_periods=120).rank(pct=True)
        
        if not results:
            return pd.DataFrame()
        
        return pd.DataFrame(results)

