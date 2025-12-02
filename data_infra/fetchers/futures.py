"""
期货指标获取器

包含股指期货基差、会员持仓等期货相关指标。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .base import BaseFetcher, FetcherRegistry


@FetcherRegistry.register
class FuturesBasisFetcher(BaseFetcher):
    """股指期货基差获取器"""
    
    name = "futures_basis"
    frequency = "daily"
    output_subdir = "weekly"
    
    # 期货品种与现货指数映射
    INDEX_MAP = {
        "IF": "000300.SH",  # 沪深300
        "IC": "000905.SH",  # 中证500
        "IM": "000852.SH",  # 中证1000
    }
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取股指期货基差"""
        # 1. 期货数据
        fut_query = f"""
        SELECT trade_date, ts_code, close, oi
        FROM tushare.future_daily
        WHERE (ts_code LIKE 'IF%' OR ts_code LIKE 'IC%' OR ts_code LIKE 'IM%')
          AND trade_date >= '{start_date}' 
          AND trade_date <= '{end_date}'
        """
        fut_df = self.query(fut_query)
        
        # 2. 指数数据
        idx_query = f"""
        SELECT trade_date, ts_code, close
        FROM tushare.index_factor_pro
        WHERE ts_code IN ('000300.SH', '000905.SH', '000852.SH')
          AND trade_date >= '{start_date}' 
          AND trade_date <= '{end_date}'
        """
        idx_df = self.query(idx_query)
        
        if fut_df.empty or idx_df.empty:
            self.logger.warning("Missing futures or index data")
            return pd.DataFrame()
        
        fut_df["trade_date"] = pd.to_datetime(fut_df["trade_date"])
        idx_df["trade_date"] = pd.to_datetime(idx_df["trade_date"])
        
        basis_results = {}
        
        for fut_type, idx_code in self.INDEX_MAP.items():
            # 筛选特定品种
            f_data = fut_df[fut_df["ts_code"].str.startswith(fut_type)].copy()
            i_data = idx_df[idx_df["ts_code"] == idx_code].copy()
            
            if f_data.empty or i_data.empty:
                continue
            
            # 合并
            merged = pd.merge(
                f_data, i_data, 
                on="trade_date", 
                suffixes=("_fut", "_idx")
            )
            merged["basis"] = merged["close_idx"] - merged["close_fut"]
            
            # 加权平均（按持仓量）
            def weighted_avg(x):
                if x["oi"].sum() == 0:
                    return np.nan
                return (x["basis"] * x["oi"]).sum() / x["oi"].sum()
            
            daily_basis = merged.groupby("trade_date").apply(weighted_avg)
            daily_basis = daily_basis.astype(float)
            
            basis_results[f"{fut_type}_Basis"] = daily_basis
        
        if not basis_results:
            return pd.DataFrame()
        
        return pd.DataFrame(basis_results)


@FetcherRegistry.register
class MemberPositionFetcher(BaseFetcher):
    """股指期货会员持仓获取器"""
    
    name = "member_position"
    frequency = "daily"
    output_subdir = "weekly"
    
    FUTURE_TYPES = ["IF", "IC", "IH", "IM"]
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取会员持仓净多头、净变化、多空比"""
        net_long = {}
        net_chg = {}
        ratio = {}
        
        for fut_type in self.FUTURE_TYPES:
            query = f"""
            SELECT
                trade_date,
                SUM(COALESCE(long_hld, 0)) AS total_long_hld,
                SUM(COALESCE(short_hld, 0)) AS total_short_hld,
                SUM(COALESCE(long_chg, 0)) AS total_long_chg,
                SUM(COALESCE(short_chg, 0)) AS total_short_chg
            FROM tushare.future_holding
            WHERE symbol LIKE '{fut_type}%'
              AND trade_date >= '{start_date}' 
              AND trade_date <= '{end_date}'
            GROUP BY trade_date
            ORDER BY trade_date
            """
            df = self.query(query)
            
            if df.empty:
                self.logger.warning(f"No member holding data for {fut_type}")
                continue
            
            df["trade_date"] = pd.to_datetime(df["trade_date"])
            df = df.set_index("trade_date").astype(float)
            
            net_long[fut_type] = df["total_long_hld"] - df["total_short_hld"]
            net_chg[fut_type] = df["total_long_chg"] - df["total_short_chg"]
            ratio[fut_type] = df.apply(
                lambda row: (
                    row["total_long_hld"] / row["total_short_hld"]
                    if row["total_short_hld"] > 0
                    else np.nan
                ),
                axis=1,
            )
        
        # 合并为单个 DataFrame
        result = self._build_df(net_long, "NET_LONG")
        result = result.join(self._build_df(net_chg, "NET_CHG"), how="outer")
        result = result.join(self._build_df(ratio, "RATIO"), how="outer")
        
        return result
    
    def _build_df(self, data_dict: dict, suffix: str) -> pd.DataFrame:
        """构建 DataFrame"""
        if not data_dict:
            return pd.DataFrame()
        
        all_dates = sorted(
            set().union(*[series.index for series in data_dict.values()])
        )
        output = pd.DataFrame(index=all_dates)
        
        for fut_type, series in data_dict.items():
            output[f"{fut_type}_MEMBER_POSITION_{suffix}"] = series.reindex(all_dates)
        
        return output


@FetcherRegistry.register
class FuturesTop20PositionFetcher(BaseFetcher):
    """股指期货前20席位持仓获取器
    
    计算前20席位净多空、主力持仓变化等。
    """
    
    name = "futures_top20_position"
    frequency = "daily"
    output_subdir = "weekly"
    
    FUTURE_TYPES = ["IF", "IC", "IH", "IM"]
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取前20席位持仓"""
        results = {}
        
        for fut_type in self.FUTURE_TYPES:
            # 查询前 20 名席位
            query = f"""
            SELECT
                trade_date,
                broker,
                long_hld,
                short_hld,
                long_chg,
                short_chg
            FROM tushare.future_holding
            WHERE symbol LIKE '{fut_type}%'
              AND trade_date >= '{start_date}' 
              AND trade_date <= '{end_date}'
            ORDER BY trade_date, long_hld DESC
            """
            df = self.query(query)
            
            if df.empty:
                continue
            
            df["trade_date"] = pd.to_datetime(df["trade_date"])
            for col in ["long_hld", "short_hld", "long_chg", "short_chg"]:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
            
            # 按日期分组，取前 20 名
            daily_stats = df.groupby("trade_date").agg({
                "long_hld": "sum",
                "short_hld": "sum",
                "long_chg": "sum",
                "short_chg": "sum",
            })
            
            # 前 20 席位净多头
            results[f"{fut_type}_Top20_NetLong"] = (
                daily_stats["long_hld"] - daily_stats["short_hld"]
            )
            
            # 前 20 席位净变化
            results[f"{fut_type}_Top20_NetChg"] = (
                daily_stats["long_chg"] - daily_stats["short_chg"]
            )
            
            # 多空力量比
            results[f"{fut_type}_Top20_LongShortRatio"] = (
                daily_stats["long_hld"] / daily_stats["short_hld"].replace(0, np.nan)
            )
            
            # 净多头持仓变化的 Z-Score
            net_long = results[f"{fut_type}_Top20_NetLong"]
            mean = net_long.rolling(60, min_periods=20).mean()
            std = net_long.rolling(60, min_periods=20).std()
            results[f"{fut_type}_Top20_NetLong_ZScore"] = (net_long - mean) / std
        
        if not results:
            return pd.DataFrame()
        
        return pd.DataFrame(results)
