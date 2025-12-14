"""
波动率指标获取器

包含指数实现波动率、波动率分位数等指标。

设计说明：
- 复用 index_factor_pro.py 中定义的 CORE_INDEXES
- 通过共享定义确保指数清单的一致性
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry
from data_infra.fetchers.index_factor_pro import CORE_INDEXES
from data_infra.cleaners.transforms import (
    rolling_percentile, rolling_zscore, price_acceleration,
)


@FetcherRegistry.register
class IndexVolatilityFetcher(BaseFetcher):
    """指数实现波动率获取器
    
    计算 20/60/252 日年化实现波动率。
    """
    
    name = "index_volatility"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取指数实现波动率"""
        # 使用共享的 CORE_INDEXES 定义（已包含 ZZ1000）
        codes_str = "', '".join(CORE_INDEXES.keys())
        
        query = f"""
        SELECT trade_date, ts_code, close
        FROM tushare.index_factor_pro
        WHERE ts_code IN ('{codes_str}')
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY ts_code, trade_date
        """
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No index data for volatility calculation")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df["close"] = df["close"].astype(float)
        
        results = {}
        
        for ts_code, alias in CORE_INDEXES.items():
            idx_df = df[df["ts_code"] == ts_code].copy()
            if idx_df.empty:
                self.logger.warning(f"No data for {ts_code}")
                continue
            
            idx_df = idx_df.set_index("trade_date").sort_index()
            
            # 计算日收益率
            returns = idx_df["close"].pct_change()
            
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
            results[f"{alias}_RV_20D_Pctl"] = rolling_percentile(rv_20, 252)
            
            # 波动率变化（短期/长期比）
            results[f"{alias}_RV_Ratio_20_60"] = (
                results[f"{alias}_RV_20D"] / (results[f"{alias}_RV_60D"] + 1e-8)
            )
        
        if not results:
            return pd.DataFrame()
        
        return pd.DataFrame(results)



@FetcherRegistry.register
class VolatilityAccelerationFetcher(BaseFetcher):
    """波动率加速度获取器
    
    计算波动率的加速度特征，用于：
    - 风险预警（波动率加速上升可能预示市场恐慌）
    - 波动率交易策略
    - 仓位管理信号
    
    核心逻辑：
    - 波动率加速度 = 短期波动率斜率 - 长期波动率斜率
    - 正加速度：波动率上升加速（风险升温）
    - 负加速度：波动率下降或上升减速（风险降温）
    """
    
    name = "volatility_acceleration"
    frequency = "daily"
    output_subdir = "daily"
    
    def __init__(
        self,
        connection=None,
        vol_window: int = 20,
        long_window: int = 120,
        short_window: int = 20,
    ):
        """
        Parameters
        ----------
        vol_window : int, default 20
            波动率计算窗口
        long_window : int, default 120
            加速度长期窗口
        short_window : int, default 20
            加速度短期窗口
        """
        super().__init__(connection)
        self.vol_window = vol_window
        self.long_window = long_window
        self.short_window = short_window
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取指数价格数据"""
        codes_str = "', '".join(CORE_INDEXES.keys())
        
        query = f"""
        SELECT trade_date, ts_code, close
        FROM tushare.index_factor_pro
        WHERE ts_code IN ('{codes_str}')
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY ts_code, trade_date
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No data for volatility acceleration")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        return df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算波动率加速度特征"""
        if df.empty:
            return pd.DataFrame()
        
        import numpy as np
        
        results = {}
        ann_factor = np.sqrt(252)
        
        for ts_code, alias in CORE_INDEXES.items():
            idx_df = df[df["ts_code"] == ts_code].copy()
            if idx_df.empty:
                continue
            
            idx_df = idx_df.set_index("trade_date").sort_index()
            price = idx_df["close"].astype(float)
            
            # 计算实现波动率序列
            returns = price.pct_change()
            realized_vol = returns.rolling(self.vol_window, min_periods=10).std() * ann_factor
            
            # 计算波动率的加速度（波动率本身作为"价格"输入）
            # 注意：这里 vol_adjusted=False，因为波动率本身已经是标准化的
            vol_accel_df = price_acceleration(
                realized_vol.dropna(),
                long_window=self.long_window,
                short_window=self.short_window,
                vol_adjusted=False,  # 波动率不需要再做波动率调整
            )
            
            # 重新对齐索引
            vol_accel_df = vol_accel_df.reindex(price.index)
            
            # 添加到结果
            for col in vol_accel_df.columns:
                results[f"{alias}_Vol_{col}"] = vol_accel_df[col]
            
            # 额外特征：波动率的 zscore 和 percentile
            results[f"{alias}_RV_{self.vol_window}D"] = realized_vol
            results[f"{alias}_RV_zscore"] = rolling_zscore(realized_vol, 250)
            results[f"{alias}_RV_pctl"] = rolling_percentile(realized_vol, 500)
        
        if not results:
            return pd.DataFrame()
        
        return pd.DataFrame(results)
