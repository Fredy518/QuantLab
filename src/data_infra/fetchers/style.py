"""
风格指数获取器

包含规模、红利、价值/成长、低波、质量等风格指数收益。

设计说明：
- 复用 index_factor_pro.py 中定义的 STYLE_INDEXES
- 通过共享定义确保指数清单的一致性
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry
from data_infra.fetchers.index_factor_pro import STYLE_INDEXES, CORE_INDEXES
from data_infra.cleaners.transforms import (
    rolling_zscore, rolling_percentile, price_acceleration,
)


@FetcherRegistry.register
class StyleIndexReturnFetcher(BaseFetcher):
    """风格指数收益获取器
    
    计算风格指数的日收益、周收益、月收益。
    """
    
    name = "style_index_return"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取风格指数收益"""
        # 使用共享的 STYLE_INDEXES 定义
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
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取风格动量"""
        # 查询主要风格指数（从共享定义中选择关键指数）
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



@FetcherRegistry.register
class StyleAccelerationFetcher(BaseFetcher):
    """风格轮动加速度获取器
    
    计算风格因子相对强弱的加速度，用于：
    - 风格切换预警（如大小盘切换、价值成长切换）
    - 风格动量策略增强
    
    核心逻辑：
    - 计算风格价差（如大盘-小盘）的加速度
    - 加速度由正转负：当前风格优势可能见顶
    - 加速度由负转正：当前风格劣势可能见底
    """
    
    name = "style_acceleration"
    frequency = "daily"
    output_subdir = "daily"
    
    def __init__(
        self,
        connection=None,
        long_window: int = 120,
        short_window: int = 20,
    ):
        """
        Parameters
        ----------
        long_window : int, default 120
            长期窗口（约半年）
        short_window : int, default 20
            短期窗口（约1个月）
        """
        super().__init__(connection)
        self.long_window = long_window
        self.short_window = short_window
        
        # 风格配对定义
        self.style_pairs = {
            "Large_Small": ("000300.SH", "000852.SH"),      # 沪深300 vs 中证1000
            "Value_Growth": ("000919.CSI", "000918.CSI"),   # 价值 vs 成长
            "Dividend_Market": ("000922.CSI", "000300.SH"), # 红利 vs 市场
        }
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取风格指数价格数据"""
        # 收集所有需要的指数代码
        all_codes = set()
        for pair in self.style_pairs.values():
            all_codes.update(pair)
        
        codes_str = "', '".join(all_codes)
        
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
            self.logger.warning("No style index data for acceleration")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        return df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算风格轮动加速度"""
        if df.empty:
            return pd.DataFrame()
        
        df["close"] = df["close"].astype(float)
        pivot = df.pivot(index="trade_date", columns="ts_code", values="close")
        
        results = {}
        
        for pair_name, (code1, code2) in self.style_pairs.items():
            if code1 not in pivot.columns or code2 not in pivot.columns:
                self.logger.warning(f"Missing data for {pair_name}: {code1} or {code2}")
                continue
            
            # 计算相对强弱（价格比）
            price_ratio = pivot[code1] / pivot[code2]
            
            # 计算价格比的加速度
            accel_df = price_acceleration(
                price_ratio,
                long_window=self.long_window,
                short_window=self.short_window,
                vol_adjusted=True,
            )
            
            # 添加到结果
            for col in accel_df.columns:
                results[f"{pair_name}_{col}"] = accel_df[col]
            
            # 额外计算：相对强弱的 zscore 和 percentile
            results[f"{pair_name}_ratio"] = price_ratio
            results[f"{pair_name}_ratio_zscore"] = rolling_zscore(price_ratio, 250)
            results[f"{pair_name}_ratio_pctl"] = rolling_percentile(price_ratio, 500)
        
        if not results:
            return pd.DataFrame()
        
        return pd.DataFrame(results)
