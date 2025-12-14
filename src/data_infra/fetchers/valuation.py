"""
估值指标获取器

包含 PE/PB 分位数、ERP 等估值相关指标。
"""

from __future__ import annotations

import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry


@FetcherRegistry.register
class ValuationFetcher(BaseFetcher):
    """估值指标获取器
    
    获取 PE/PB 及其历史分位数、ERP（股债溢价）等。
    """
    
    name = "valuation"
    frequency = "daily"
    output_subdir = "monthly"
    
    # 核心指数定义
    INDEXES = {
        "000300.SH": "HS300",
        "000905.SH": "ZZ500",
        "399006.SZ": "CYB",
    }
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取估值数据"""
        dfs = []
        
        for ts_code, name in self.INDEXES.items():
            query = f"""
            SELECT trade_date, pe_ttm, pb
            FROM tushare.index_dailybasic
            WHERE ts_code = '{ts_code}' 
              AND trade_date >= '{start_date}'
              AND trade_date <= '{end_date}'
            ORDER BY trade_date
            """
            df = self.query(query)
            
            if df.empty:
                self.logger.warning(f"No valuation data for {ts_code}")
                continue
            
            df["trade_date"] = pd.to_datetime(df["trade_date"])
            df = df.set_index("trade_date")
            df = df.astype(float)
            
            # 计算历史分位数
            # 10年滚动窗口
            window_10y = 252 * 10
            df[f"{name}_PE_Percentile_10Y"] = (
                df["pe_ttm"].rolling(window_10y, min_periods=252).rank(pct=True)
            )
            df[f"{name}_PB_Percentile_10Y"] = (
                df["pb"].rolling(window_10y, min_periods=252).rank(pct=True)
            )
            
            # 12个月滚动窗口
            window_12m = 252
            df[f"{name}_PE_Percentile_12M"] = (
                df["pe_ttm"].rolling(window_12m, min_periods=60).rank(pct=True)
            )
            df[f"{name}_PB_Percentile_12M"] = (
                df["pb"].rolling(window_12m, min_periods=60).rank(pct=True)
            )
            
            # 重命名原始列
            df = df.rename(columns={"pe_ttm": f"{name}_PE", "pb": f"{name}_PB"})
            dfs.append(df)
        
        if not dfs:
            return pd.DataFrame()
        
        result = pd.concat(dfs, axis=1)
        
        # 获取国债收益率计算 ERP
        result = self._add_erp(result, start_date, end_date)
        
        return result
    
    def _add_erp(
        self, df: pd.DataFrame, start_date: str, end_date: str
    ) -> pd.DataFrame:
        """添加 ERP（股债溢价）指标"""
        yield_query = f"""
        SELECT date AS trade_date, yield
        FROM akshare.macro_bond_rate
        WHERE country = 'CN' 
          AND term = '10y' 
          AND date >= '{start_date}'
          AND date <= '{end_date}'
        ORDER BY trade_date
        """
        yield_df = self.query(yield_query)
        
        if yield_df.empty:
            self.logger.warning("No bond yield data, ERP will not be calculated")
            return df
        
        yield_df["trade_date"] = pd.to_datetime(yield_df["trade_date"])
        yield_df = yield_df.set_index("trade_date")
        yield_df["yield"] = yield_df["yield"].astype(float)
        
        # 基于指数数据的交易日索引进行前向填充
        yield_df = yield_df.reindex(df.index).ffill()
        
        # 合并并计算 ERP
        df = df.join(yield_df, how="left")
        df["China_10Y_Yield"] = df["yield"]
        
        for name in self.INDEXES.values():
            pe_col = f"{name}_PE"
            if pe_col in df.columns:
                # ERP = 1/PE - Yield/100
                # yield 是百分数形式（如 3.5 表示 3.5%），需要除以 100 转换为小数
                df[f"{name}_ERP"] = (1 / df[pe_col]) - (df["yield"] / 100)
        
        df = df.drop(columns=["yield"], errors="ignore")
        
        return df
