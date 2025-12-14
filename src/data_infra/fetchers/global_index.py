"""
国际指数数据获取器

从 tushare.index_global 获取外围市场指数数据，用于分析国际市场对A股风险偏好的影响。

覆盖指数:
- 美股: SPX(标普500), DJI(道琼斯), IXIC(纳斯达克), RUT(罗素2000)
- 港股: HSI(恒生指数), HKAH(恒生AH股H指数), HKTECH(恒生科技)
- 亚太: N225(日经225), KS11(韩国综合), TWII(台湾加权), AS51(澳洲标普200)
- 欧洲: FTSE(富时100), GDAXI(德国DAX), FCHI(法国CAC40), CSX5P(欧洲斯托克50)
- 新兴: SENSEX(印度孟买), XIN9(富时中国A50), CKLSE(马来西亚)
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry

logger = logging.getLogger(__name__)


# 国际指数映射表
GLOBAL_INDEX_MAP = {
    # 美股
    "SPX": "标普500",
    "DJI": "道琼斯",
    "IXIC": "纳斯达克",
    "RUT": "罗素2000",
    # 港股
    "HSI": "恒生指数",
    "HKAH": "恒生AH股H指数",
    "HKTECH": "恒生科技",
    # 亚太
    "N225": "日经225",
    "KS11": "韩国综合",
    "TWII": "台湾加权",
    "AS51": "澳洲标普200",
    # 欧洲
    "FTSE": "富时100",
    "GDAXI": "德国DAX",
    "FCHI": "法国CAC40",
    "CSX5P": "欧洲斯托克50",
    # 新兴市场
    "SENSEX": "印度孟买",
    "XIN9": "富时中国A50",
    "CKLSE": "马来西亚",
}


# 核心指数（用于风险偏好分析）
CORE_INDICES = ["SPX", "DJI", "IXIC", "HSI", "N225", "FTSE", "GDAXI", "XIN9"]


@FetcherRegistry.register
class GlobalIndexFetcher(BaseFetcher):
    """国际指数日行情获取器
    
    获取主要国际指数的日度行情数据，包括收盘价、涨跌幅等。
    """
    
    name = "global_index"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取国际指数日行情"""
        indices = list(GLOBAL_INDEX_MAP.keys())
        indices_str = ",".join([f"'{x}'" for x in indices])
        
        query = f"""
        SELECT 
            trade_date,
            ts_code,
            name,
            open,
            high,
            low,
            close,
            pre_close,
            change,
            pct_chg,
            swing,
            volume
        FROM tushare.index_global
        WHERE ts_code IN ({indices_str})
          AND trade_date BETWEEN '{start_date}' AND '{end_date}'
        ORDER BY trade_date, ts_code
        """
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """清洗并转换为宽表格式"""
        if df.empty:
            return df
        
        df = super().clean(df)
        
        # 转换数值类型
        numeric_cols = ["open", "high", "low", "close", "pre_close", 
                       "change", "pct_chg", "swing", "volume"]
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        
        # 透视为宽表：每个指数一列
        pivot_df = df.pivot(index="trade_date", columns="ts_code", values="pct_chg")
        
        # 重命名列
        pivot_df.columns = [f"{GLOBAL_INDEX_MAP.get(col, col)}_涨跌幅" for col in pivot_df.columns]
        
        # 添加收盘价列
        close_pivot = df.pivot(index="trade_date", columns="ts_code", values="close")
        close_pivot.columns = [f"{GLOBAL_INDEX_MAP.get(col, col)}_收盘" for col in close_pivot.columns]
        
        result = pd.concat([pivot_df, close_pivot], axis=1)
        result.index = pd.to_datetime(result.index)
        result = result.sort_index()
        
        return result


@FetcherRegistry.register
class GlobalIndexMomentumFetcher(BaseFetcher):
    """国际指数动量特征获取器
    
    计算国际指数的动量特征，用于判断外围市场趋势。
    """
    
    name = "global_index_momentum"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取国际指数收盘价"""
        indices = CORE_INDICES
        indices_str = ",".join([f"'{x}'" for x in indices])
        
        # 多取一些历史数据用于计算动量
        query = f"""
        SELECT 
            trade_date,
            ts_code,
            close,
            pct_chg
        FROM tushare.index_global
        WHERE ts_code IN ({indices_str})
          AND trade_date >= ('{start_date}'::date - INTERVAL '60 days')
          AND trade_date <= '{end_date}'
        ORDER BY trade_date, ts_code
        """
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算动量特征"""
        if df.empty:
            return df
        
        df = super().clean(df)
        df["close"] = pd.to_numeric(df["close"], errors="coerce")
        df["pct_chg"] = pd.to_numeric(df["pct_chg"], errors="coerce")
        
        # 透视为宽表
        close_df = df.pivot(index="trade_date", columns="ts_code", values="close")
        close_df.index = pd.to_datetime(close_df.index)
        close_df = close_df.sort_index()
        
        result = pd.DataFrame(index=close_df.index)
        
        for code in CORE_INDICES:
            if code not in close_df.columns:
                continue
            
            name = GLOBAL_INDEX_MAP.get(code, code)
            series = close_df[code]
            
            # 计算收益率
            returns = series.pct_change(fill_method=None)
            
            # 动量指标
            result[f"{name}_5日动量"] = series.pct_change(5, fill_method=None) * 100
            result[f"{name}_20日动量"] = series.pct_change(20, fill_method=None) * 100
            
            # 波动率
            result[f"{name}_20日波动率"] = returns.rolling(20).std() * np.sqrt(252) * 100
            
            # 相对强弱
            result[f"{name}_RSI_14"] = self._calc_rsi(series, 14)
        
        # 计算美股综合动量
        us_indices = ["SPX", "DJI", "IXIC"]
        us_mom_cols = [f"{GLOBAL_INDEX_MAP[x]}_20日动量" for x in us_indices if f"{GLOBAL_INDEX_MAP[x]}_20日动量" in result.columns]
        if us_mom_cols:
            result["美股综合动量"] = result[us_mom_cols].mean(axis=1)
        
        # 计算亚太综合动量
        asia_indices = ["HSI", "N225", "KS11", "TWII"]
        asia_mom_cols = [f"{GLOBAL_INDEX_MAP.get(x, x)}_20日动量" for x in asia_indices if f"{GLOBAL_INDEX_MAP.get(x, x)}_20日动量" in result.columns]
        if asia_mom_cols:
            result["亚太综合动量"] = result[asia_mom_cols].mean(axis=1)
        
        return result
    
    @staticmethod
    def _calc_rsi(series: pd.Series, period: int = 14) -> pd.Series:
        """计算RSI指标"""
        delta = series.diff()
        gain = delta.where(delta > 0, 0)
        loss = (-delta).where(delta < 0, 0)
        
        avg_gain = gain.rolling(window=period).mean()
        avg_loss = loss.rolling(window=period).mean()
        
        rs = avg_gain / avg_loss.replace(0, np.nan)
        rsi = 100 - (100 / (1 + rs))
        return rsi


@FetcherRegistry.register
class GlobalRiskSentimentFetcher(BaseFetcher):
    """全球风险情绪指标获取器
    
    基于国际指数计算全球风险情绪指标，用于判断外围市场对A股的影响。
    
    生成指标:
    - 隔夜美股涨跌幅（对A股开盘影响最大）
    - 全球股市同步性（相关性）
    - 风险偏好指数（基于多市场综合）
    """
    
    name = "global_risk_sentiment"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取国际指数数据"""
        indices = CORE_INDICES + ["RUT", "HKTECH"]
        indices_str = ",".join([f"'{x}'" for x in indices])
        
        # 多取历史数据用于计算滚动指标
        query = f"""
        SELECT 
            trade_date,
            ts_code,
            close,
            pct_chg
        FROM tushare.index_global
        WHERE ts_code IN ({indices_str})
          AND trade_date >= ('{start_date}'::date - INTERVAL '60 days')
          AND trade_date <= '{end_date}'
        ORDER BY trade_date, ts_code
        """
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算全球风险情绪指标"""
        if df.empty:
            return df
        
        df = super().clean(df)
        df["pct_chg"] = pd.to_numeric(df["pct_chg"], errors="coerce")
        
        # 透视为宽表
        returns_df = df.pivot(index="trade_date", columns="ts_code", values="pct_chg")
        returns_df.index = pd.to_datetime(returns_df.index)
        returns_df = returns_df.sort_index()
        
        result = pd.DataFrame(index=returns_df.index)
        
        # 1. 隔夜美股涨跌幅（标普500为代表）
        if "SPX" in returns_df.columns:
            result["隔夜美股涨跌幅"] = returns_df["SPX"]
            result["隔夜美股5日均值"] = returns_df["SPX"].rolling(5).mean()
        
        # 2. 美股综合涨跌幅
        us_cols = [c for c in ["SPX", "DJI", "IXIC"] if c in returns_df.columns]
        if us_cols:
            result["美股综合涨跌幅"] = returns_df[us_cols].mean(axis=1)
        
        # 3. 港股涨跌幅（对A股影响显著）
        hk_cols = [c for c in ["HSI", "HKTECH"] if c in returns_df.columns]
        if hk_cols:
            result["港股综合涨跌幅"] = returns_df[hk_cols].mean(axis=1)
        
        # 4. 全球股市同步性（20日滚动相关性均值）
        if len(returns_df.columns) >= 3:
            corr_series = returns_df.rolling(20).corr()
            # 计算平均相关性（排除对角线）
            avg_corr = []
            for date in returns_df.index:
                try:
                    corr_matrix = corr_series.loc[date]
                    if isinstance(corr_matrix, pd.DataFrame):
                        mask = ~np.eye(len(corr_matrix), dtype=bool)
                        avg = corr_matrix.values[mask].mean()
                        avg_corr.append(avg)
                    else:
                        avg_corr.append(np.nan)
                except:
                    avg_corr.append(np.nan)
            result["全球股市同步性"] = avg_corr
        
        # 5. 全球风险偏好指数（所有市场涨跌幅均值）
        all_cols = [c for c in returns_df.columns if c in GLOBAL_INDEX_MAP]
        if all_cols:
            result["全球风险偏好"] = returns_df[all_cols].mean(axis=1)
            result["全球风险偏好_5日"] = result["全球风险偏好"].rolling(5).mean()
            result["全球风险偏好_20日"] = result["全球风险偏好"].rolling(20).mean()
        
        # 6. 上涨市场占比
        if all_cols:
            result["全球上涨市场占比"] = (returns_df[all_cols] > 0).sum(axis=1) / len(all_cols) * 100
        
        # 7. 大小盘风格（罗素2000 vs 标普500）
        if "RUT" in returns_df.columns and "SPX" in returns_df.columns:
            result["美股大小盘价差"] = returns_df["RUT"] - returns_df["SPX"]
            result["美股大小盘价差_20日"] = result["美股大小盘价差"].rolling(20).mean()
        
        return result


@FetcherRegistry.register  
class OvernightReturnFetcher(BaseFetcher):
    """隔夜收益率获取器
    
    计算A股开盘前的外围市场表现，用于预测A股开盘方向。
    
    逻辑:
    - A股收盘后，美股开盘交易
    - 次日A股开盘前，可观察到美股收盘、亚太早盘
    - 这些信息对A股开盘有显著影响
    """
    
    name = "overnight_return"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取隔夜相关指数"""
        # 美股（隔夜）+ 亚太早盘
        indices = ["SPX", "DJI", "IXIC", "HSI", "N225", "KS11", "TWII", "XIN9"]
        indices_str = ",".join([f"'{x}'" for x in indices])
        
        query = f"""
        SELECT 
            trade_date,
            ts_code,
            pct_chg
        FROM tushare.index_global
        WHERE ts_code IN ({indices_str})
          AND trade_date BETWEEN '{start_date}' AND '{end_date}'
        ORDER BY trade_date, ts_code
        """
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算隔夜收益指标"""
        if df.empty:
            return df
        
        df = super().clean(df)
        df["pct_chg"] = pd.to_numeric(df["pct_chg"], errors="coerce")
        
        # 透视为宽表
        returns_df = df.pivot(index="trade_date", columns="ts_code", values="pct_chg")
        returns_df.index = pd.to_datetime(returns_df.index)
        returns_df = returns_df.sort_index()
        
        result = pd.DataFrame(index=returns_df.index)
        
        # 美股隔夜（前一日美股收盘 -> 今日A股开盘前）
        # 由于时区差异，美股T日收盘对应A股T+1日开盘
        us_cols = [c for c in ["SPX", "DJI", "IXIC"] if c in returns_df.columns]
        if us_cols:
            us_return = returns_df[us_cols].mean(axis=1)
            result["隔夜美股收益"] = us_return.shift(1)  # 前一日美股
        
        # 亚太早盘（同日）
        asia_cols = [c for c in ["HSI", "N225", "KS11", "TWII"] if c in returns_df.columns]
        if asia_cols:
            result["亚太早盘收益"] = returns_df[asia_cols].mean(axis=1)
        
        # 富时A50（夜盘+早盘，最直接的A股预期）
        if "XIN9" in returns_df.columns:
            result["富时A50收益"] = returns_df["XIN9"]
        
        # 综合隔夜情绪
        overnight_cols = []
        if "隔夜美股收益" in result.columns:
            overnight_cols.append("隔夜美股收益")
        if "亚太早盘收益" in result.columns:
            overnight_cols.append("亚太早盘收益")
        if overnight_cols:
            result["综合隔夜情绪"] = result[overnight_cols].mean(axis=1)
        
        return result
