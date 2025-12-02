"""
风格指数获取器

包含规模、红利、价值/成长、低波、质量等风格指数收益。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .base import BaseFetcher, FetcherRegistry


# 风格指数定义
STYLE_INDEXES = {
    # 规模指数
    "000016.SH": "SZ50",        # 上证50
    "000300.SH": "HS300",       # 沪深300
    "000905.SH": "ZZ500",       # 中证500
    "000852.SH": "ZZ1000",      # 中证1000
    "399006.SZ": "CYB",         # 创业板指
    # 红利指数
    "000922.CSI": "DIV",        # 中证红利
    "H30269.CSI": "DIV_LV",     # 红利低波
    "930955.CSI": "DIV_LV100",  # 红利低波100
    "399324.SZ": "SZ_DIV",      # 深证红利
    # 价值/成长指数
    "000919.CSI": "HS300_VAL",  # 300价值
    "000918.CSI": "HS300_GRO",  # 300成长
    "399631.SZ": "ZZ1000_VAL",  # 1000价值
    "399630.SZ": "ZZ1000_GRO",  # 1000成长
    # 低波/质量
    "399645.SZ": "LV100",       # 100低波
    "932431.CSI": "HS300_Q",    # 300质量
}


@FetcherRegistry.register
class StyleIndexReturnFetcher(BaseFetcher):
    """风格指数收益获取器
    
    计算风格指数的日收益、周收益、月收益。
    """
    
    name = "style_index_return"
    frequency = "daily"
    output_subdir = "weekly"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取风格指数收益"""
        # 查询所有风格指数
        codes_str = "', '".join(STYLE_INDEXES.keys())
        query = f"""
        SELECT trade_date, ts_code, close
        FROM tushare.index_factor_pro
        WHERE ts_code IN ('{codes_str}')
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY trade_date, ts_code
        """
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No style index data found")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df["close"] = df["close"].astype(float)
        
        # 转为宽表
        pivot = df.pivot(index="trade_date", columns="ts_code", values="close")
        
        # 重命名列
        pivot.columns = [STYLE_INDEXES.get(c, c) for c in pivot.columns]
        
        results = {}
        
        for col in pivot.columns:
            prices = pivot[col]
            
            # 日收益率
            results[f"{col}_Return"] = prices.pct_change()
            
            # 5 日收益率（周收益）
            results[f"{col}_Return_5D"] = prices.pct_change(5)
            
            # 20 日收益率（月收益）
            results[f"{col}_Return_20D"] = prices.pct_change(20)
            
            # 60 日收益率（季收益）
            results[f"{col}_Return_60D"] = prices.pct_change(60)
        
        return pd.DataFrame(results)


@FetcherRegistry.register
class StyleMomentumFetcher(BaseFetcher):
    """风格动量获取器
    
    计算风格因子的相对强弱（如价值-成长、大盘-小盘）。
    """
    
    name = "style_momentum"
    frequency = "daily"
    output_subdir = "weekly"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取风格动量"""
        # 查询主要风格指数
        key_indexes = {
            "000300.SH": "HS300",
            "000905.SH": "ZZ500",
            "000852.SH": "ZZ1000",
            "000922.CSI": "DIV",
            "000919.CSI": "HS300_VAL",
            "000918.CSI": "HS300_GRO",
        }
        
        codes_str = "', '".join(key_indexes.keys())
        query = f"""
        SELECT trade_date, ts_code, close
        FROM tushare.index_factor_pro
        WHERE ts_code IN ('{codes_str}')
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY trade_date
        """
        df = self.query(query)
        
        if df.empty:
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df["close"] = df["close"].astype(float)
        
        pivot = df.pivot(index="trade_date", columns="ts_code", values="close")
        pivot.columns = [key_indexes.get(c, c) for c in pivot.columns]
        
        results = {}
        
        # 计算各窗口收益
        for window in [5, 20, 60]:
            rets = pivot.pct_change(window)
            
            # 大盘-小盘动量（沪深300 vs 中证1000）
            if "HS300" in rets.columns and "ZZ1000" in rets.columns:
                results[f"Large_Small_Mom_{window}D"] = rets["HS300"] - rets["ZZ1000"]
            
            # 价值-成长动量
            if "HS300_VAL" in rets.columns and "HS300_GRO" in rets.columns:
                results[f"Value_Growth_Mom_{window}D"] = rets["HS300_VAL"] - rets["HS300_GRO"]
            
            # 红利超额（红利 vs 沪深300）
            if "DIV" in rets.columns and "HS300" in rets.columns:
                results[f"Dividend_Excess_{window}D"] = rets["DIV"] - rets["HS300"]
        
        return pd.DataFrame(results)

