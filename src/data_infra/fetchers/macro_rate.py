"""
宏观利率获取器

包含中美国债收益率、期限利差、中美利差等指标。
数据来源: akshare.macro_bond_rate
"""

from __future__ import annotations

import pandas as pd
import numpy as np

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry


@FetcherRegistry.register
class MacroBondRateFetcher(BaseFetcher):
    """中美国债收益率获取器
    
    获取中美国债收益率曲线及衍生指标：
    - 各期限收益率 (2y, 5y, 10y, 30y)
    - 期限利差 (10y-2y, 30y-10y)
    - 中美利差 (CN-US)
    - 收益率变化率
    """
    
    name = "macro_bond_rate"
    frequency = "daily"
    output_subdir = "daily"
    
    TERMS = ["2y", "5y", "10y", "30y"]
    COUNTRIES = ["CN", "US"]
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取国债收益率数据"""
        query = """
        SELECT date as trade_date, country, term, yield
        FROM akshare.macro_bond_rate
        WHERE date >= %s AND date <= %s
        ORDER BY date, country, term
        """
        df = self.query(query, (start_date, end_date))
        
        if df.empty:
            self.logger.warning("No bond rate data found")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df["yield"] = df["yield"].astype(float)
        
        # 透视表：行=日期，列=国家_期限
        pivot = df.pivot_table(
            index="trade_date",
            columns=["country", "term"],
            values="yield",
            aggfunc="first"
        )
        
        # 扁平化列名
        pivot.columns = [f"{country}_{term}" for country, term in pivot.columns]
        pivot = pivot.sort_index()
        
        # 计算衍生指标
        result = self._calculate_derived_indicators(pivot)
        
        return result
    
    def _calculate_derived_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算衍生指标"""
        result = df.copy()
        
        # 1. 期限利差 (Term Spread)
        for country in self.COUNTRIES:
            # 10y - 2y 利差（收益率曲线斜率）
            col_10y = f"{country}_10y"
            col_2y = f"{country}_2y"
            col_30y = f"{country}_30y"
            
            if col_10y in result.columns and col_2y in result.columns:
                result[f"{country}_TermSpread_10y2y"] = result[col_10y] - result[col_2y]
            
            # 30y - 10y 利差（超长端）
            if col_30y in result.columns and col_10y in result.columns:
                result[f"{country}_TermSpread_30y10y"] = result[col_30y] - result[col_10y]
        
        # 2. 中美利差 (CN - US)
        for term in self.TERMS:
            cn_col = f"CN_{term}"
            us_col = f"US_{term}"
            if cn_col in result.columns and us_col in result.columns:
                result[f"CNUS_Spread_{term}"] = result[cn_col] - result[us_col]
        
        # 3. 收益率变化（日度、周度、月度）
        for country in self.COUNTRIES:
            col_10y = f"{country}_10y"
            if col_10y in result.columns:
                # 日度变化 (bp)
                result[f"{country}_10y_Chg_1D"] = result[col_10y].diff() * 100
                # 周度变化 (bp)
                result[f"{country}_10y_Chg_5D"] = result[col_10y].diff(5) * 100
                # 月度变化 (bp)
                result[f"{country}_10y_Chg_20D"] = result[col_10y].diff(20) * 100
        
        # 4. 中美利差变化
        if "CNUS_Spread_10y" in result.columns:
            result["CNUS_Spread_10y_Chg_5D"] = result["CNUS_Spread_10y"].diff(5) * 100
            result["CNUS_Spread_10y_Chg_20D"] = result["CNUS_Spread_10y"].diff(20) * 100
        
        # 5. 期限利差变化
        if "CN_TermSpread_10y2y" in result.columns:
            result["CN_TermSpread_10y2y_Chg_20D"] = result["CN_TermSpread_10y2y"].diff(20) * 100
        
        if "US_TermSpread_10y2y" in result.columns:
            result["US_TermSpread_10y2y_Chg_20D"] = result["US_TermSpread_10y2y"].diff(20) * 100
        
        return result


@FetcherRegistry.register
class MacroRatePercentileFetcher(BaseFetcher):
    """利率历史分位数获取器
    
    计算利率的历史分位数，用于判断利率所处历史位置。
    """
    
    name = "macro_rate_percentile"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取利率分位数数据"""
        # 获取更长历史数据用于计算分位数
        extended_start = pd.to_datetime(start_date) - pd.DateOffset(years=5)
        extended_start_str = extended_start.strftime("%Y-%m-%d")
        
        query = """
        SELECT date as trade_date, country, term, yield
        FROM akshare.macro_bond_rate
        WHERE date >= %s AND date <= %s
        ORDER BY date, country, term
        """
        df = self.query(query, (extended_start_str, end_date))
        
        if df.empty:
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df["yield"] = df["yield"].astype(float)
        
        # 透视表
        pivot = df.pivot_table(
            index="trade_date",
            columns=["country", "term"],
            values="yield",
            aggfunc="first"
        )
        pivot.columns = [f"{country}_{term}" for country, term in pivot.columns]
        pivot = pivot.sort_index()
        
        # 计算滚动分位数
        result = pd.DataFrame(index=pivot.index)
        
        for col in pivot.columns:
            # 1年分位数
            result[f"{col}_Pct_1Y"] = pivot[col].rolling(252, min_periods=60).rank(pct=True)
            # 3年分位数
            result[f"{col}_Pct_3Y"] = pivot[col].rolling(252*3, min_periods=252).rank(pct=True)
            # 5年分位数
            result[f"{col}_Pct_5Y"] = pivot[col].rolling(252*5, min_periods=252*2).rank(pct=True)
        
        # 只返回请求的日期范围
        result = result[result.index >= start_date]
        
        return result
