"""
指数因子专业版获取器

基于 tushare.index_factor_pro 表，提供丰富的指数技术指标。
支持多种标准化方式和衍生特征计算。

设计说明：
- 本模块提供 load_index_factor_pro() 共享数据加载函数
- 其他指数相关 fetcher（style.py, volatility.py 等）应复用此函数，避免重复 SQL
- 各衍生 Fetcher 只做纯 DataFrame 变换，不单独打 SQL
"""

from __future__ import annotations

from typing import List, Optional, Dict, Any, Callable
import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry
from data_infra.cleaners.transforms import (
    rolling_zscore, rolling_percentile, rolling_slope,
    price_acceleration, trend_strength_index,
)


# 核心指数定义（用于趋势、动量、波动率等特征）
CORE_INDEXES = {
    "000300.SH": "HS300",      # 沪深300
    "000905.SH": "ZZ500",      # 中证500
    "000985.CSI": "ZZQZ",      # 中证全指
    "399006.SZ": "CYB",        # 创业板指
    "000016.SH": "SZ50",       # 上证50
    "000001.SH": "SZZZ",       # 上证综指
    "000852.SH": "ZZ1000",     # 中证1000（添加）
}

# 风格指数（用于 style.py）
STYLE_INDEXES = {
    # 规模指数
    "000016.SH": "SZ50",
    "000300.SH": "HS300",
    "000905.SH": "ZZ500",
    "000852.SH": "ZZ1000",
    "399006.SZ": "CYB",
    # 红利指数
    "000922.CSI": "DIV",
    "H30269.CSI": "DIV_LV",
    "930955.CSI": "DIV_LV100",
    "399324.SZ": "SZ_DIV",
    # 价值/成长指数
    "000919.CSI": "HS300_VAL",
    "000918.CSI": "HS300_GRO",
    "399631.SZ": "ZZ1000_VAL",
    "399630.SZ": "ZZ1000_GRO",
    # 低波/质量
    "399645.SZ": "LV100",
    "932431.CSI": "HS300_Q",
}

# 所有指数合集（用于统一加载）
ALL_INDEXES = {**CORE_INDEXES, **STYLE_INDEXES}

# 技术指标分组
INDICATOR_GROUPS = {
    "trend": [
        # 注意：ma_bfq_120 不存在于 index_factor_pro 表，已移除
        "ma_bfq_5", "ma_bfq_10", "ma_bfq_20", "ma_bfq_60", "ma_bfq_90", "ma_bfq_250",
        "ema_bfq_5", "ema_bfq_10", "ema_bfq_20", "ema_bfq_60", "ema_bfq_90",
    ],
    "momentum": [
        "macd_bfq", "macd_dif_bfq", "macd_dea_bfq",
        "rsi_bfq_6", "rsi_bfq_12", "rsi_bfq_24",
        "kdj_k_bfq", "kdj_d_bfq", "kdj_j_bfq",
        "roc_bfq", "maroc_bfq",
        "mtm_bfq", "mtmma_bfq",
    ],
    "volatility": [
        "atr_bfq",
        "boll_upper_bfq", "boll_mid_bfq", "boll_lower_bfq",
        "ktn_upper_bfq", "ktn_mid_bfq", "ktn_down_bfq",
    ],
    "volume": [
        "obv_bfq",
        "vr_bfq",
        "mfi_bfq",
        "emv_bfq", "maemv_bfq",
    ],
    "sentiment": [
        "psy_bfq", "psyma_bfq",
        "cci_bfq",
        "wr_bfq", "wr1_bfq",
        "updays", "downdays", "topdays", "lowdays",
    ],
    "trend_strength": [
        "dmi_pdi_bfq", "dmi_mdi_bfq", "dmi_adx_bfq", "dmi_adxr_bfq",
        "trix_bfq", "trma_bfq",
        "cr_bfq",
        "brar_ar_bfq", "brar_br_bfq",
    ],
}


@FetcherRegistry.register
class IndexFactorProFetcher(BaseFetcher):
    """指数因子专业版获取器
    
    从 tushare.index_factor_pro 表获取丰富的技术指标。
    
    Attributes
    ----------
    indexes : dict
        要获取的指数代码和别名映射
    indicators : list
        要获取的指标列表
    """
    
    name = "index_factor_pro"
    frequency = "daily"
    output_subdir = "daily"
    
    def __init__(
        self,
        connection=None,
        indexes: Optional[Dict[str, str]] = None,
        indicator_groups: Optional[List[str]] = None,
    ):
        """
        Parameters
        ----------
        connection : ConnectionManager, optional
            数据库连接
        indexes : dict, optional
            指数代码和别名映射，默认使用 CORE_INDEXES
        indicator_groups : list, optional
            要获取的指标组名，如 ["momentum", "volatility"]，默认全部
        """
        super().__init__(connection)
        self.indexes = indexes or CORE_INDEXES
        
        # 构建指标列表
        if indicator_groups is None:
            indicator_groups = list(INDICATOR_GROUPS.keys())
        
        self.indicators = []
        for group in indicator_groups:
            if group in INDICATOR_GROUPS:
                self.indicators.extend(INDICATOR_GROUPS[group])
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取指数因子数据
        
        注意：index_factor_pro 表无 ma_bfq_120 字段，已从指标列表中移除。
        """
        # 构建 SQL 查询
        index_codes = "', '".join(self.indexes.keys())
        
        # 基础列
        base_cols = ["ts_code", "trade_date", "open", "high", "low", "close", "volume", "amount", "pct_change"]
        
        # 过滤存在的指标列（移除不存在的 ma_bfq_120）
        valid_indicators = [ind for ind in self.indicators if ind and ind != "ma_bfq_120"]
        all_cols = base_cols + valid_indicators
        cols_str = ", ".join(all_cols)
        
        query = f"""
        SELECT {cols_str}
        FROM tushare.index_factor_pro
        WHERE ts_code IN ('{index_codes}')
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY ts_code, trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No data fetched from index_factor_pro")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        
        # 转换为宽表格式（每个指数的每个指标一列）
        result_frames = []
        
        for ts_code, alias in self.indexes.items():
            idx_df = df[df["ts_code"] == ts_code].copy()
            if idx_df.empty:
                self.logger.warning(f"No data for index {ts_code}")
                continue
            
            idx_df = idx_df.set_index("trade_date").drop(columns=["ts_code"])
            
            # 重命名列（添加指数别名前缀）
            rename_dict = {col: f"{alias}_{col}" for col in idx_df.columns}
            idx_df = idx_df.rename(columns=rename_dict)
            
            result_frames.append(idx_df)
        
        if not result_frames:
            return pd.DataFrame()
        
        result = pd.concat(result_frames, axis=1).sort_index()
        return result


@FetcherRegistry.register
class IndexTrendFeaturesFetcher(BaseFetcher):
    """指数趋势特征获取器
    
    计算价格相对于各均线的位置、均线斜率等趋势特征。
    """
    
    name = "index_trend_features"
    frequency = "daily"
    output_subdir = "daily"
    
    def __init__(self, connection=None, indexes: Optional[Dict[str, str]] = None):
        super().__init__(connection)
        self.indexes = indexes or CORE_INDEXES
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取趋势特征"""
        index_codes = "', '".join(self.indexes.keys())
        
        query = f"""
        SELECT ts_code, trade_date, close, 
               ma_bfq_5, ma_bfq_10, ma_bfq_20, ma_bfq_60, ma_bfq_90, ma_bfq_250
        FROM tushare.index_factor_pro
        WHERE ts_code IN ('{index_codes}')
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY ts_code, trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        
        result_frames = []
        
        for ts_code, alias in self.indexes.items():
            idx_df = df[df["ts_code"] == ts_code].copy()
            if idx_df.empty:
                continue
            
            idx_df = idx_df.set_index("trade_date")
            idx_df = idx_df.apply(pd.to_numeric, errors="coerce")
            
            features = pd.DataFrame(index=idx_df.index)
            
            # 1. 价格相对各均线的偏离度
            for ma in [5, 10, 20, 60, 90, 250]:
                ma_col = f"ma_bfq_{ma}"
                if ma_col in idx_df.columns:
                    features[f"{alias}_price_to_MA{ma}"] = (
                        (idx_df["close"] - idx_df[ma_col]) / idx_df[ma_col] * 100
                    )
            
            # 2. 均线斜率（20日变化率）
            for ma in [20, 60, 250]:
                ma_col = f"ma_bfq_{ma}"
                if ma_col in idx_df.columns:
                    features[f"{alias}_MA{ma}_slope_20d"] = (
                        idx_df[ma_col].pct_change(20) * 100
                    )
            
            # 3. 均线多头排列评分
            def ma_alignment_score(row):
                mas = [row.get("ma_bfq_5"), row.get("ma_bfq_10"), row.get("ma_bfq_20"), 
                       row.get("ma_bfq_60"), row.get("ma_bfq_90")]
                mas = [m for m in mas if pd.notna(m)]
                if len(mas) < 2:
                    return np.nan
                # 计算多头排列比例
                bullish = sum(1 for i in range(len(mas)-1) if mas[i] > mas[i+1])
                return bullish / (len(mas) - 1)
            
            features[f"{alias}_MA_alignment_score"] = idx_df.apply(ma_alignment_score, axis=1)
            
            # 4. 价格所在位置（相对 250 日高低点）
            high_250 = idx_df["close"].rolling(250, min_periods=60).max()
            low_250 = idx_df["close"].rolling(250, min_periods=60).min()
            features[f"{alias}_price_position_250d"] = (
                (idx_df["close"] - low_250) / (high_250 - low_250 + 1e-8)
            )
            
            result_frames.append(features)
        
        if not result_frames:
            return pd.DataFrame()
        
        return pd.concat(result_frames, axis=1).sort_index()


@FetcherRegistry.register
class IndexMomentumFeaturesFetcher(BaseFetcher):
    """指数动量特征获取器
    
    计算 RSI、MACD 等动量指标的衍生特征。
    """
    
    name = "index_momentum_features"
    frequency = "daily"
    output_subdir = "daily"
    
    def __init__(self, connection=None, indexes: Optional[Dict[str, str]] = None):
        super().__init__(connection)
        self.indexes = indexes or CORE_INDEXES
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取动量特征"""
        index_codes = "', '".join(self.indexes.keys())
        
        query = f"""
        SELECT ts_code, trade_date, close, pct_change,
               rsi_bfq_6, rsi_bfq_12, rsi_bfq_24,
               macd_bfq, macd_dif_bfq, macd_dea_bfq,
               kdj_k_bfq, kdj_d_bfq, kdj_j_bfq
        FROM tushare.index_factor_pro
        WHERE ts_code IN ('{index_codes}')
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY ts_code, trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        
        result_frames = []
        
        for ts_code, alias in self.indexes.items():
            idx_df = df[df["ts_code"] == ts_code].copy()
            if idx_df.empty:
                continue
            
            idx_df = idx_df.set_index("trade_date")
            idx_df = idx_df.apply(pd.to_numeric, errors="coerce")
            
            features = pd.DataFrame(index=idx_df.index)
            
            # 1. RSI 特征
            if "rsi_bfq_6" in idx_df.columns:
                rsi6 = idx_df["rsi_bfq_6"]
                features[f"{alias}_RSI6"] = rsi6
                features[f"{alias}_RSI6_zscore"] = rolling_zscore(rsi6, 250)
                features[f"{alias}_RSI6_pctl"] = rolling_percentile(rsi6, 1000)
                features[f"{alias}_RSI6_overbought"] = (rsi6 > 80).astype(int)
                features[f"{alias}_RSI6_oversold"] = (rsi6 < 20).astype(int)
            
            # 2. MACD 特征
            if "macd_bfq" in idx_df.columns:
                macd = idx_df["macd_bfq"]
                dif = idx_df["macd_dif_bfq"]
                dea = idx_df["macd_dea_bfq"]
                
                features[f"{alias}_MACD"] = macd
                features[f"{alias}_MACD_zscore"] = rolling_zscore(macd, 250)
                features[f"{alias}_MACD_signal"] = (dif > dea).astype(int)  # 金叉=1
                features[f"{alias}_MACD_zero_cross"] = (dif > 0).astype(int)  # 零轴上方
                
                # MACD 柱状图趋势
                features[f"{alias}_MACD_trend"] = macd.diff(5).apply(np.sign)
            
            # 3. KDJ 特征
            if "kdj_k_bfq" in idx_df.columns:
                k = idx_df["kdj_k_bfq"]
                d = idx_df["kdj_d_bfq"]
                j = idx_df["kdj_j_bfq"]
                
                features[f"{alias}_KDJ_J"] = j
                features[f"{alias}_KDJ_J_zscore"] = rolling_zscore(j, 250)
                features[f"{alias}_KDJ_golden_cross"] = ((k > d) & (k.shift(1) <= d.shift(1))).astype(int)
                features[f"{alias}_KDJ_overbought"] = ((k > 80) & (d > 80)).astype(int)
                features[f"{alias}_KDJ_oversold"] = ((k < 20) & (d < 20)).astype(int)
            
            # 4. 动量（收益率）特征
            if "pct_change" in idx_df.columns:
                ret = idx_df["pct_change"] / 100
                
                # 多周期收益
                for n in [5, 10, 20, 60]:
                    features[f"{alias}_ret_{n}d"] = idx_df["close"].pct_change(n)
                
                # 收益的 zscore
                features[f"{alias}_ret_5d_zscore"] = rolling_zscore(
                    idx_df["close"].pct_change(5), 250
                )
            
            result_frames.append(features)
        
        if not result_frames:
            return pd.DataFrame()
        
        return pd.concat(result_frames, axis=1).sort_index()


@FetcherRegistry.register
class IndexVolatilityFeaturesFetcher(BaseFetcher):
    """指数波动率特征获取器
    
    计算历史波动率、ATR、布林带宽度等波动率特征。
    """
    
    name = "index_volatility_features"
    frequency = "daily"
    output_subdir = "daily"
    
    def __init__(self, connection=None, indexes: Optional[Dict[str, str]] = None):
        super().__init__(connection)
        self.indexes = indexes or CORE_INDEXES
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取波动率特征"""
        index_codes = "', '".join(self.indexes.keys())
        
        query = f"""
        SELECT ts_code, trade_date, open, high, low, close, pct_change,
               atr_bfq, boll_upper_bfq, boll_mid_bfq, boll_lower_bfq
        FROM tushare.index_factor_pro
        WHERE ts_code IN ('{index_codes}')
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY ts_code, trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        
        result_frames = []
        
        for ts_code, alias in self.indexes.items():
            idx_df = df[df["ts_code"] == ts_code].copy()
            if idx_df.empty:
                continue
            
            idx_df = idx_df.set_index("trade_date")
            idx_df = idx_df.apply(pd.to_numeric, errors="coerce")
            
            features = pd.DataFrame(index=idx_df.index)
            
            # 1. 历史波动率（年化）
            if "pct_change" in idx_df.columns:
                ret = idx_df["pct_change"] / 100
                for window in [20, 60, 120]:
                    features[f"{alias}_HV_{window}d"] = (
                        ret.rolling(window).std() * np.sqrt(252) * 100
                    )
                
                # 波动率变化
                hv20 = ret.rolling(20).std() * np.sqrt(252)
                hv60 = ret.rolling(60).std() * np.sqrt(252)
                features[f"{alias}_HV_ratio_20_60"] = hv20 / (hv60 + 1e-8)
            
            # 2. ATR 特征
            if "atr_bfq" in idx_df.columns:
                atr = idx_df["atr_bfq"]
                features[f"{alias}_ATR"] = atr
                features[f"{alias}_ATR_pct"] = atr / idx_df["close"] * 100
                features[f"{alias}_ATR_zscore"] = rolling_zscore(atr, 250)
            
            # 3. 布林带特征
            if "boll_upper_bfq" in idx_df.columns:
                upper = idx_df["boll_upper_bfq"]
                mid = idx_df["boll_mid_bfq"]
                lower = idx_df["boll_lower_bfq"]
                close = idx_df["close"]
                
                # 带宽
                bandwidth = (upper - lower) / mid * 100
                features[f"{alias}_BOLL_bandwidth"] = bandwidth
                features[f"{alias}_BOLL_bandwidth_zscore"] = rolling_zscore(bandwidth, 250)
                
                # %B 指标（价格在布林带中的位置）
                features[f"{alias}_BOLL_pctB"] = (close - lower) / (upper - lower + 1e-8)
                
                # 突破信号
                features[f"{alias}_BOLL_upper_break"] = (close > upper).astype(int)
                features[f"{alias}_BOLL_lower_break"] = (close < lower).astype(int)
            
            # 4. 日内波动
            if all(col in idx_df.columns for col in ["high", "low", "close"]):
                features[f"{alias}_intraday_range"] = (
                    (idx_df["high"] - idx_df["low"]) / idx_df["close"] * 100
                )
                features[f"{alias}_intraday_range_zscore"] = rolling_zscore(
                    features[f"{alias}_intraday_range"], 250
                )
            
            # 5. 下行波动率（风险特征）
            if "pct_change" in idx_df.columns:
                ret = idx_df["pct_change"] / 100
                neg_ret = ret.where(ret < 0, 0)
                for window in [20, 60]:
                    features[f"{alias}_downside_vol_{window}d"] = (
                        neg_ret.rolling(window).std() * np.sqrt(252) * 100
                    )
            
            result_frames.append(features)
        
        if not result_frames:
            return pd.DataFrame()
        
        return pd.concat(result_frames, axis=1).sort_index()


@FetcherRegistry.register
class IndexSentimentFeaturesFetcher(BaseFetcher):
    """指数情绪特征获取器
    
    计算 PSY、CCI、连续涨跌天数等情绪特征。
    """
    
    name = "index_sentiment_features"
    frequency = "daily"
    output_subdir = "daily"
    
    def __init__(self, connection=None, indexes: Optional[Dict[str, str]] = None):
        super().__init__(connection)
        self.indexes = indexes or CORE_INDEXES
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取情绪特征"""
        index_codes = "', '".join(self.indexes.keys())
        
        query = f"""
        SELECT ts_code, trade_date, close, pct_change,
               psy_bfq, cci_bfq, wr_bfq,
               updays, downdays, topdays, lowdays
        FROM tushare.index_factor_pro
        WHERE ts_code IN ('{index_codes}')
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY ts_code, trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        
        result_frames = []
        
        for ts_code, alias in self.indexes.items():
            idx_df = df[df["ts_code"] == ts_code].copy()
            if idx_df.empty:
                continue
            
            idx_df = idx_df.set_index("trade_date")
            idx_df = idx_df.apply(pd.to_numeric, errors="coerce")
            
            features = pd.DataFrame(index=idx_df.index)
            
            # 1. PSY 心理线
            if "psy_bfq" in idx_df.columns:
                psy = idx_df["psy_bfq"]
                features[f"{alias}_PSY"] = psy
                features[f"{alias}_PSY_zscore"] = rolling_zscore(psy, 250)
                features[f"{alias}_PSY_extreme_high"] = (psy > 75).astype(int)
                features[f"{alias}_PSY_extreme_low"] = (psy < 25).astype(int)
            
            # 2. CCI 顺势指标
            if "cci_bfq" in idx_df.columns:
                cci = idx_df["cci_bfq"]
                features[f"{alias}_CCI"] = cci
                features[f"{alias}_CCI_zscore"] = rolling_zscore(cci, 250)
                features[f"{alias}_CCI_overbought"] = (cci > 100).astype(int)
                features[f"{alias}_CCI_oversold"] = (cci < -100).astype(int)
            
            # 3. WR 威廉指标
            if "wr_bfq" in idx_df.columns:
                wr = idx_df["wr_bfq"]
                features[f"{alias}_WR"] = wr
                features[f"{alias}_WR_zscore"] = rolling_zscore(wr, 250)
            
            # 4. 连续涨跌天数
            if "updays" in idx_df.columns:
                features[f"{alias}_updays"] = idx_df["updays"]
                features[f"{alias}_downdays"] = idx_df["downdays"]
                features[f"{alias}_updown_diff"] = idx_df["updays"] - idx_df["downdays"]
            
            if "topdays" in idx_df.columns:
                features[f"{alias}_topdays"] = idx_df["topdays"]
                features[f"{alias}_lowdays"] = idx_df["lowdays"]
            
            # 5. 收益率偏度（20 日滚动）
            if "pct_change" in idx_df.columns:
                ret = idx_df["pct_change"]
                features[f"{alias}_ret_skew_20d"] = ret.rolling(20).skew()
                features[f"{alias}_ret_kurt_20d"] = ret.rolling(20).kurt()
            
            result_frames.append(features)
        
        if not result_frames:
            return pd.DataFrame()
        
        return pd.concat(result_frames, axis=1).sort_index()


@FetcherRegistry.register
class IndexDivergenceFeaturesFetcher(BaseFetcher):
    """指数背离特征获取器
    
    基于价格与技术指标的斜率差，构造连续的背离强度指标：
    Divergence_Score = Slope_Indicator - Slope_Price
    
    当前实现：
    - 使用收盘价 close 作为价格基准
    - 使用 6 日 RSI 和 MACD 柱（macd_bfq）作为指标
    - 斜率窗口：20 日、60 日（可根据需要扩展）
    """
    
    name = "index_divergence_features"
    frequency = "daily"
    output_subdir = "daily"
    
    def __init__(self, connection=None, indexes: Optional[Dict[str, str]] = None):
        super().__init__(connection)
        self.indexes = indexes or CORE_INDEXES
        self.windows = [20, 60]
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取用于背离计算的基础数据"""
        index_codes = "', '".join(self.indexes.keys())
        
        query = f"""
        SELECT 
            ts_code,
            trade_date,
            close,
            pct_change,
            rsi_bfq_6,
            macd_bfq
        FROM tushare.index_factor_pro
        WHERE ts_code IN ('{index_codes}')
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY ts_code, trade_date
        """
        df = self.query(query)
        
        if df.empty:
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        return df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算价格与指标的斜率差（背离强度）"""
        if df.empty:
            return pd.DataFrame()
        
        result_frames = []
        
        for ts_code, alias in self.indexes.items():
            idx_df = df[df["ts_code"] == ts_code].copy()
            if idx_df.empty:
                continue
            
            idx_df = idx_df.set_index("trade_date")
            idx_df = idx_df.apply(pd.to_numeric, errors="coerce")
            
            # 价格基准：使用收盘价
            price = idx_df["close"]
            
            features = pd.DataFrame(index=idx_df.index)
            
            for window in self.windows:
                slope_price = rolling_slope(price, window=window, method="ols")
                
                # RSI 背离
                if "rsi_bfq_6" in idx_df.columns:
                    ind = idx_df["rsi_bfq_6"]
                    slope_ind = rolling_slope(ind, window=window, method="ols")
                    div_score = slope_ind - slope_price
                    col = f"{alias}_RSI6_DivScore_{window}d"
                    features[col] = div_score
                    features[f"{col}_zscore"] = rolling_zscore(div_score, 250)
                
                # MACD 柱背离
                if "macd_bfq" in idx_df.columns:
                    ind = idx_df["macd_bfq"]
                    slope_ind = rolling_slope(ind, window=window, method="ols")
                    div_score = slope_ind - slope_price
                    col = f"{alias}_MACD_DivScore_{window}d"
                    features[col] = div_score
                    features[f"{col}_zscore"] = rolling_zscore(div_score, 250)
            
            if not features.empty:
                result_frames.append(features)
        
        if not result_frames:
            return pd.DataFrame()
        
        return pd.concat(result_frames, axis=1).sort_index()


@FetcherRegistry.register
class IndexAccelerationFeaturesFetcher(BaseFetcher):
    """指数价格加速度特征获取器
    
    计算指数价格的加速度特征，用于：
    - 趋势反转预警（加速度由正转负可能见顶）
    - 动量因子增强
    - 择时信号辅助
    
    核心逻辑：
    - 加速度 = 短期斜率 - 长期斜率
    - 正加速度：趋势加强（上涨加速或下跌减速）
    - 负加速度：趋势减弱（上涨减速或下跌加速）
    """
    
    name = "index_acceleration_features"
    frequency = "daily"
    output_subdir = "daily"
    
    def __init__(
        self,
        connection=None,
        indexes: Optional[Dict[str, str]] = None,
        long_window: int = 252,
        short_window: int = 63,
    ):
        """
        Parameters
        ----------
        indexes : dict, optional
            指数代码和别名映射，默认使用 CORE_INDEXES
        long_window : int, default 252
            长期窗口（约1年）
        short_window : int, default 63
            短期窗口（约3个月）
        """
        super().__init__(connection)
        self.indexes = indexes or CORE_INDEXES
        self.long_window = long_window
        self.short_window = short_window
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取指数价格数据"""
        index_codes = "', '".join(self.indexes.keys())
        
        query = f"""
        SELECT ts_code, trade_date, close
        FROM tushare.index_factor_pro
        WHERE ts_code IN ('{index_codes}')
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY ts_code, trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No data for acceleration calculation")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        return df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算价格加速度特征"""
        if df.empty:
            return pd.DataFrame()
        
        result_frames = []
        
        for ts_code, alias in self.indexes.items():
            idx_df = df[df["ts_code"] == ts_code].copy()
            if idx_df.empty:
                continue
            
            idx_df = idx_df.set_index("trade_date").sort_index()
            price = idx_df["close"].astype(float)
            
            # 使用 price_acceleration 计算加速度特征
            accel_df = price_acceleration(
                price,
                long_window=self.long_window,
                short_window=self.short_window,
                vol_adjusted=True,
            )
            
            # 使用 trend_strength_index 计算多周期趋势强度
            trend_df = trend_strength_index(price, windows=[20, 60, 120, 252])
            
            # 重命名列，添加指数别名前缀
            accel_renamed = accel_df.add_prefix(f"{alias}_")
            trend_renamed = trend_df.add_prefix(f"{alias}_")
            
            # 合并
            features = pd.concat([accel_renamed, trend_renamed], axis=1)
            result_frames.append(features)
        
        if not result_frames:
            return pd.DataFrame()
        
        return pd.concat(result_frames, axis=1).sort_index()
