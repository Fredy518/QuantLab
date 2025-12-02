"""
行业指数获取器

包含申万行业指数收益、行业宽度等指标。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .base import BaseFetcher, FetcherRegistry


@FetcherRegistry.register
class IndustryReturnFetcher(BaseFetcher):
    """申万一级行业指数收益获取器"""
    
    name = "industry_return"
    frequency = "daily"
    output_subdir = "weekly"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取申万一级行业指数收益"""
        # 申万一级行业指数（31个）
        query = f"""
        SELECT trade_date, index_code, close
        FROM tushare.index_swdaily
        WHERE trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
          AND index_code LIKE '8010__.SW'  -- 申万一级行业格式
        ORDER BY trade_date, index_code
        """
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No SW industry data found")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df["close"] = df["close"].astype(float)
        
        # 转为宽表
        pivot = df.pivot(index="trade_date", columns="index_code", values="close")
        
        # 计算日收益率
        returns = pivot.pct_change()
        
        # 重命名列
        returns.columns = [f"SW_{c.replace('.SW', '')}" for c in returns.columns]
        
        return returns


@FetcherRegistry.register
class IndustryBreadthFetcher(BaseFetcher):
    """行业宽度获取器
    
    计算上涨行业占比、行业收益分散度等。
    """
    
    name = "industry_breadth"
    frequency = "daily"
    output_subdir = "weekly"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取行业宽度指标"""
        # 申万一级行业指数
        query = f"""
        SELECT trade_date, index_code, close
        FROM tushare.index_swdaily
        WHERE trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
          AND index_code LIKE '8010__.SW'
        ORDER BY trade_date, index_code
        """
        df = self.query(query)
        
        if df.empty:
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df["close"] = df["close"].astype(float)
        
        pivot = df.pivot(index="trade_date", columns="index_code", values="close")
        returns = pivot.pct_change()
        
        results = {}
        
        # 上涨行业占比
        results["Industry_Up_Ratio"] = (returns > 0).sum(axis=1) / returns.notna().sum(axis=1)
        
        # 强势行业占比（涨幅 > 1%）
        results["Industry_Strong_Ratio"] = (returns > 0.01).sum(axis=1) / returns.notna().sum(axis=1)
        
        # 弱势行业占比（跌幅 > 1%）
        results["Industry_Weak_Ratio"] = (returns < -0.01).sum(axis=1) / returns.notna().sum(axis=1)
        
        # 行业收益标准差（分散度）
        results["Industry_Return_Std"] = returns.std(axis=1)
        
        # 行业收益偏度（正偏 = 少数行业强势，负偏 = 少数行业弱势）
        results["Industry_Return_Skew"] = returns.apply(
            lambda x: x.dropna().skew() if x.notna().sum() >= 5 else np.nan, axis=1
        )
        
        # 5 日滚动上涨行业占比
        results["Industry_Up_Ratio_5D"] = results["Industry_Up_Ratio"].rolling(5, min_periods=3).mean()
        
        return pd.DataFrame(results)

