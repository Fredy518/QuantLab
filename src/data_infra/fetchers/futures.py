"""
期货指标获取器

包含股指期货基差、会员持仓等期货相关指标。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry
from data_infra.cleaners.transforms import (
    rolling_zscore, rolling_percentile, price_acceleration, ema,
)


@FetcherRegistry.register
class FuturesBasisFetcher(BaseFetcher):
    """股指期货基差获取器"""
    
    name = "futures_basis"
    frequency = "daily"
    output_subdir = "daily"
    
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
            
            # 现货指数收盘价序列（用于归一化基差）
            idx_close = i_data.set_index("trade_date")["close"].astype(float)
            # 非年化贴水率：Basis / 现货指数点位（正值代表期货贴水）
            daily_basis_ratio = (daily_basis / idx_close).astype(float)
            
            basis_results[f"{fut_type}_Basis"] = daily_basis
            basis_results[f"{fut_type}_Basis_Ratio"] = daily_basis_ratio
        
        if not basis_results:
            return pd.DataFrame()
        
        return pd.DataFrame(basis_results)


@FetcherRegistry.register
class MemberPositionFetcher(BaseFetcher):
    """股指期货会员持仓获取器"""
    
    name = "member_position"
    frequency = "daily"
    output_subdir = "daily"
    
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
    output_subdir = "daily"
    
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


@FetcherRegistry.register
class FuturesBasisAccelerationFetcher(BaseFetcher):
    """股指期货基差加速度获取器
    
    计算基差的加速度特征，用于：
    - 基差收敛/发散预警
    - 期现套利时机判断
    - 市场情绪变化监测
    
    核心逻辑：
    - 基差加速度 = 短期基差斜率 - 长期基差斜率
    - 正加速度：基差扩大加速（贴水加深或升水扩大）
    - 负加速度：基差收敛加速
    """
    
    name = "futures_basis_acceleration"
    frequency = "daily"
    output_subdir = "daily"
    
    INDEX_MAP = {
        "IF": "000300.SH",
        "IC": "000905.SH",
        "IM": "000852.SH",
    }
    
    def __init__(
        self,
        connection=None,
        long_window: int = 60,
        short_window: int = 10,
    ):
        super().__init__(connection)
        self.long_window = long_window
        self.short_window = short_window
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取期货和指数数据并计算基差加速度特征"""
        # 期货数据
        fut_query = f"""
        SELECT trade_date, ts_code, close, oi
        FROM tushare.future_daily
        WHERE (ts_code LIKE 'IF%' OR ts_code LIKE 'IC%' OR ts_code LIKE 'IM%')
          AND trade_date >= '{start_date}' 
          AND trade_date <= '{end_date}'
        """
        fut_df = self.query(fut_query)
        
        # 指数数据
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
        
        return self._compute_acceleration(fut_df, idx_df)
    
    def _compute_acceleration(self, fut_df: pd.DataFrame, idx_df: pd.DataFrame) -> pd.DataFrame:
        """计算基差加速度特征"""
        if fut_df.empty or idx_df.empty:
            return pd.DataFrame()
        
        results = {}
        
        for fut_type, idx_code in self.INDEX_MAP.items():
            f_data = fut_df[fut_df["ts_code"].str.startswith(fut_type)].copy()
            i_data = idx_df[idx_df["ts_code"] == idx_code].copy()
            
            if f_data.empty or i_data.empty:
                continue
            
            # 合并计算基差
            merged = pd.merge(
                f_data, i_data,
                on="trade_date",
                suffixes=("_fut", "_idx")
            )
            merged["basis"] = merged["close_idx"] - merged["close_fut"]
            
            # 加权平均基差（按持仓量）
            def weighted_avg(x):
                if x["oi"].sum() == 0:
                    return np.nan
                return (x["basis"] * x["oi"]).sum() / x["oi"].sum()
            
            daily_basis = merged.groupby("trade_date").apply(weighted_avg)
            daily_basis = daily_basis.astype(float).sort_index()
            
            if daily_basis.empty or len(daily_basis) < self.long_window:
                continue
            
            # 计算基差加速度
            accel_df = price_acceleration(
                daily_basis,
                long_window=self.long_window,
                short_window=self.short_window,
                vol_adjusted=False,  # 基差本身已是差值，不需要波动率调整
            )
            
            # 添加到结果
            for col in accel_df.columns:
                results[f"{fut_type}_Basis_{col}"] = accel_df[col]
            
            # 额外特征
            results[f"{fut_type}_Basis"] = daily_basis
            results[f"{fut_type}_Basis_EMA_10"] = ema(daily_basis, span=10)
            results[f"{fut_type}_Basis_ZScore"] = rolling_zscore(daily_basis, 60)
            results[f"{fut_type}_Basis_Pctl"] = rolling_percentile(daily_basis, 252)
        
        if not results:
            return pd.DataFrame()
        
        return pd.DataFrame(results)
    
    def clean(self, data: pd.DataFrame) -> pd.DataFrame:
        """清洗数据（fetch 已完成计算，此处直接返回）"""
        return data


@FetcherRegistry.register
class FuturesPositionAdvancedFetcher(BaseFetcher):
    """期货持仓深化特征获取器
    
    基于 future_holding 表计算高级持仓指标：
    
    1. 席位集中度：
       - Top5/Top10 持仓占比
       - 集中度变化
    
    2. 主力/散户分层：
       - 头部席位（Top5）净多空
       - 尾部席位（Bottom5）净多空
       - 主力散户分歧度
    
    3. 净多空趋势特征：
       - 净多空 Z-Score
       - Z-Score 变化率（趋势方向）
       - Z-Score 加速度（趋势强度变化）
    
    4. 拐点检测：
       - Z-Score 极值信号
       - 反转信号（连续 N 日方向变化）
    """
    
    name = "futures_position_advanced"
    frequency = "daily"
    output_subdir = "daily"
    
    FUTURE_TYPES = ["IF", "IC", "IH", "IM"]
    ZSCORE_WINDOW = 60
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取期货持仓数据并计算高级特征"""
        query = f"""
        SELECT
            trade_date,
            symbol,
            broker,
            long_hld,
            short_hld,
            long_chg,
            short_chg,
            ROW_NUMBER() OVER (PARTITION BY trade_date, symbol ORDER BY long_hld DESC) as long_rank,
            ROW_NUMBER() OVER (PARTITION BY trade_date, symbol ORDER BY short_hld DESC) as short_rank
        FROM tushare.future_holding
        WHERE (symbol LIKE 'IF%' OR symbol LIKE 'IC%' OR symbol LIKE 'IH%' OR symbol LIKE 'IM%')
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY trade_date, symbol, long_hld DESC
        """
        
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No futures holding data found")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        for col in ["long_hld", "short_hld", "long_chg", "short_chg"]:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
        
        df["fut_type"] = df["symbol"].str[:2]
        
        return self._compute_features(df)
    
    def _compute_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算所有高级特征"""
        results = {}
        
        for fut_type in self.FUTURE_TYPES:
            type_df = df[df["fut_type"] == fut_type].copy()
            if type_df.empty:
                continue
            
            daily_features = self._compute_daily_features(type_df, fut_type)
            results.update(daily_features)
        
        if not results:
            return pd.DataFrame()
        
        result_df = pd.DataFrame(results)
        return self._compute_trend_features(result_df)
    
    def _compute_daily_features(self, df: pd.DataFrame, fut_type: str) -> dict:
        """计算单个品种的日度特征"""
        results = {}
        grouped = df.groupby("trade_date")
        
        daily_data = []
        for date, day_df in grouped:
            total_long = day_df["long_hld"].sum()
            total_short = day_df["short_hld"].sum()
            total_long_chg = day_df["long_chg"].sum()
            total_short_chg = day_df["short_chg"].sum()
            
            # Top5 席位
            top5 = day_df[day_df["long_rank"] <= 5]
            top5_long_hld = top5["long_hld"].sum()
            top5_short_hld = top5["short_hld"].sum()
            
            # Top10 席位
            top10 = day_df[day_df["long_rank"] <= 10]
            top10_long_hld = top10["long_hld"].sum()
            
            # Bottom5 席位（散户）
            n_brokers = len(day_df)
            if n_brokers >= 10:
                bottom5 = day_df[day_df["long_rank"] > n_brokers - 5]
                bottom5_long_hld = bottom5["long_hld"].sum()
                bottom5_short_hld = bottom5["short_hld"].sum()
            else:
                bottom5_long_hld = np.nan
                bottom5_short_hld = np.nan
            
            daily_data.append({
                "trade_date": date,
                "total_long": total_long,
                "total_short": total_short,
                "total_long_chg": total_long_chg,
                "total_short_chg": total_short_chg,
                "top5_long_hld": top5_long_hld,
                "top5_short_hld": top5_short_hld,
                "top10_long_hld": top10_long_hld,
                "bottom5_long_hld": bottom5_long_hld,
                "bottom5_short_hld": bottom5_short_hld,
            })
        
        if not daily_data:
            return {}
        
        daily_df = pd.DataFrame(daily_data).set_index("trade_date").sort_index()
        
        # 基础指标
        net_long = daily_df["total_long"] - daily_df["total_short"]
        results[f"{fut_type}_NetLong"] = net_long
        results[f"{fut_type}_NetChg"] = daily_df["total_long_chg"] - daily_df["total_short_chg"]
        results[f"{fut_type}_LongShortRatio"] = daily_df["total_long"] / daily_df["total_short"].replace(0, np.nan)
        
        # 席位集中度
        results[f"{fut_type}_Top5_Long_Conc"] = daily_df["top5_long_hld"] / daily_df["total_long"].replace(0, np.nan)
        results[f"{fut_type}_Top5_Short_Conc"] = daily_df["top5_short_hld"] / daily_df["total_short"].replace(0, np.nan)
        results[f"{fut_type}_Top10_Long_Conc"] = daily_df["top10_long_hld"] / daily_df["total_long"].replace(0, np.nan)
        results[f"{fut_type}_Top5_Long_Conc_Chg5D"] = results[f"{fut_type}_Top5_Long_Conc"].diff(5)
        
        # 主力/散户分层
        top5_net = daily_df["top5_long_hld"] - daily_df["top5_short_hld"]
        bottom5_net = daily_df["bottom5_long_hld"] - daily_df["bottom5_short_hld"]
        results[f"{fut_type}_Top5_NetLong"] = top5_net
        results[f"{fut_type}_Bottom5_NetLong"] = bottom5_net
        divergence = top5_net - bottom5_net
        results[f"{fut_type}_MainRetail_Divergence"] = divergence
        results[f"{fut_type}_MainRetail_Div_ZScore"] = rolling_zscore(divergence, self.ZSCORE_WINDOW)
        
        # 净多空 Z-Score
        results[f"{fut_type}_NetLong_ZScore"] = rolling_zscore(net_long, self.ZSCORE_WINDOW)
        results[f"{fut_type}_NetLong_Pctl"] = rolling_percentile(net_long, 252)
        
        return results
    
    def _compute_trend_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算趋势和拐点特征"""
        for fut_type in self.FUTURE_TYPES:
            zscore_col = f"{fut_type}_NetLong_ZScore"
            if zscore_col not in df.columns:
                continue
            
            zscore = df[zscore_col]
            
            # Z-Score 趋势
            df[f"{fut_type}_ZScore_Chg1D"] = zscore.diff(1)
            df[f"{fut_type}_ZScore_Chg5D"] = zscore.diff(5)
            chg1d = df[f"{fut_type}_ZScore_Chg1D"]
            df[f"{fut_type}_ZScore_Accel"] = chg1d.diff(1)
            df[f"{fut_type}_ZScore_EMA10"] = ema(zscore, span=10)
            
            # 拐点检测
            df[f"{fut_type}_ZScore_Extreme_High"] = (zscore > 2).astype(int)
            df[f"{fut_type}_ZScore_Extreme_Low"] = (zscore < -2).astype(int)
            
            prev_zscore = zscore.shift(1)
            df[f"{fut_type}_Reversal_From_High"] = (
                (prev_zscore > 1.5) & (zscore < 1.5) & (chg1d < 0)
            ).astype(int)
            df[f"{fut_type}_Reversal_From_Low"] = (
                (prev_zscore < -1.5) & (zscore > -1.5) & (chg1d > 0)
            ).astype(int)
            
            chg_sign = np.sign(chg1d)
            df[f"{fut_type}_Trend_Strength_3D"] = chg_sign.rolling(3, min_periods=3).sum().abs() / 3
        
        return df
