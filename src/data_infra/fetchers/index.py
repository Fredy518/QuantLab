"""
指数指标获取器

包含布林带信号、MA 偏离度等指数相关指标。
"""

from __future__ import annotations

import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry


# 核心指数定义
INDEXES = {
    "000300.SH": "HS300",
    "000905.SH": "ZZ500",
    "399006.SZ": "CYB",
}


@FetcherRegistry.register
class IndexBollSignalsFetcher(BaseFetcher):
    """指数布林带突破信号获取器"""
    
    name = "index_boll_signals"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取指数布林带突破信号"""
        frames = []
        
        for ts_code, alias in INDEXES.items():
            query = f"""
            SELECT trade_date, close, boll_upper_bfq, boll_lower_bfq
            FROM tushare.index_factor_pro
            WHERE ts_code = '{ts_code}' 
              AND trade_date >= '{start_date}'
              AND trade_date <= '{end_date}'
            ORDER BY trade_date
            """
            df = self.query(query)
            
            if df.empty:
                self.logger.warning(f"No Bollinger data for {ts_code}")
                continue
            
            df["trade_date"] = pd.to_datetime(df["trade_date"])
            df = df.drop_duplicates(subset=["trade_date"]).set_index("trade_date")
            df = df.astype(float)
            
            upper_col = f"{alias}_UpperBollBreak"
            lower_col = f"{alias}_LowerBollBreak"
            df[upper_col] = (df["close"] > df["boll_upper_bfq"]).astype(int)
            df[lower_col] = (df["close"] < df["boll_lower_bfq"]).astype(int)
            
            frames.append(df[[upper_col, lower_col]])
        
        if not frames:
            self.logger.warning("No Bollinger signals generated")
            return pd.DataFrame()
        
        result = pd.concat(frames, axis=1).sort_index()
        return result


@FetcherRegistry.register
class IndexMA120DistanceFetcher(BaseFetcher):
    """指数相对 120 日均线距离获取器"""
    
    name = "index_ma120_distance"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取指数相对 MA120 的偏离度"""
        results = {}
        
        for ts_code, name in INDEXES.items():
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
                continue
            
            df["trade_date"] = pd.to_datetime(df["trade_date"])
            df = df.set_index("trade_date")
            df["close"] = df["close"].astype(float)
            
            # 120 日均线
            df["ma120"] = df["close"].rolling(window=120, min_periods=60).mean()
            
            # 偏离度 = (当前价格 - 均线) / 均线 * 100
            results[f"{name}_MA120_Distance"] = (
                (df["close"] - df["ma120"]) / df["ma120"] * 100
            )
        
        if not results:
            return pd.DataFrame()
        
        return pd.DataFrame(results)
