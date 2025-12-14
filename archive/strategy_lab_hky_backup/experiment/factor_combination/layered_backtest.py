# -*- coding: utf-8 -*-
"""
Layered Backtest for Factor Combination Lab

分层回测组件，按因子值分层计算各层收益。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

logger = logging.getLogger(__name__)


@dataclass
class LayeredResult:
    """分层回测结果"""
    daily_returns: pd.DataFrame  # columns = ['layer_1', ..., 'layer_N']
    cumulative_returns: pd.DataFrame
    layer_mean_returns: pd.Series  # 各层平均收益
    monotonicity_corr: float  # 层级与收益的 Spearman 相关
    long_short_return: pd.Series  # 多空收益序列


class LayeredBacktester:
    """分层回测器
    
    按因子值分层计算各层收益。
    
    注意：当 min_samples_per_date < n_groups 时，某些日期可能出现空层（NaN）。
    建议保持 min_samples_per_date >= n_groups 以避免此情况。
    """
    
    def __init__(
        self,
        n_groups: int = 5,
        min_samples_per_date: int = 5
    ):
        """
        Parameters
        ----------
        n_groups : int
            分层数量
        min_samples_per_date : int
            每日最少样本数，低于此值的日期将被跳过
        """
        self.n_groups = n_groups
        self.min_samples_per_date = min_samples_per_date
        
        # 检查配置合理性
        if min_samples_per_date < n_groups:
            logger.warning(
                f"min_samples_per_date ({min_samples_per_date}) < n_groups ({n_groups}). "
                f"Some dates may have empty layers (NaN values). "
                f"Consider increasing min_samples_per_date to >= {n_groups}."
            )
    
    def run(
        self,
        factor_values: pd.Series,  # MultiIndex (trade_date, index_id)
        forward_returns: pd.Series  # 必须与 LabelGenerator 输出一致
    ) -> LayeredResult:
        """执行分层回测
        
        数据对齐与 NaN 处理（遵循 Cross-Module Constraints）：
        1. 对 factor_values 与 forward_returns 取 index 交集
        2. 在每个 trade_date 内过滤 NaN
        3. forward_returns 必须来自 LabelGenerator.generate_regression_labels()
        
        分层逻辑：
        1. 按 trade_date 分组
        2. 每日按因子值降序排序，等分为 N 组
        3. 余数分配：若样本数不能整除 N，余数样本依次分配给前几组
           （类似 np.array_split 的行为，保证各组大小差异最多为 1）
        4. 计算各组等权平均收益
        5. 计算单调性和多空收益
        
        Parameters
        ----------
        factor_values : pd.Series
            因子值，MultiIndex (trade_date, index_id)
        forward_returns : pd.Series
            前向收益，MultiIndex (trade_date, index_id)
        
        Returns
        -------
        LayeredResult
            分层回测结果
        """
        # 取 index 交集
        common_index = factor_values.index.intersection(forward_returns.index)
        factor_values = factor_values.loc[common_index]
        forward_returns = forward_returns.loc[common_index]
        
        # 计算每日各层收益
        daily_returns = self._compute_daily_layer_returns(factor_values, forward_returns)
        
        # 计算累计收益
        cumulative_returns = (1 + daily_returns).cumprod() - 1
        
        # 计算各层平均收益
        layer_mean_returns = daily_returns.mean()
        
        # 计算单调性
        monotonicity_corr = self._compute_monotonicity(layer_mean_returns)
        
        # 计算多空收益
        long_short_return = daily_returns.iloc[:, -1] - daily_returns.iloc[:, 0]
        
        result = LayeredResult(
            daily_returns=daily_returns,
            cumulative_returns=cumulative_returns,
            layer_mean_returns=layer_mean_returns,
            monotonicity_corr=monotonicity_corr,
            long_short_return=long_short_return
        )
        
        logger.info(
            f"Layered backtest completed: {len(daily_returns)} dates, "
            f"monotonicity_corr={monotonicity_corr:.4f}"
        )
        
        return result
    
    def _compute_daily_layer_returns(
        self,
        factor_values: pd.Series,
        forward_returns: pd.Series
    ) -> pd.DataFrame:
        """计算每日各层收益
        
        Parameters
        ----------
        factor_values : pd.Series
            因子值，MultiIndex (trade_date, index_id)
        forward_returns : pd.Series
            前向收益，MultiIndex (trade_date, index_id)
        
        Returns
        -------
        pd.DataFrame
            每日各层收益，columns=['layer_1', ..., 'layer_N']
        """
        daily_returns_dict = {}
        
        for trade_date in factor_values.index.get_level_values('trade_date').unique():
            # 获取该日期的数据
            mask_factor = factor_values.index.get_level_values('trade_date') == trade_date
            mask_return = forward_returns.index.get_level_values('trade_date') == trade_date
            
            factor_day = factor_values[mask_factor]
            return_day = forward_returns[mask_return]
            
            # 对齐索引
            common_idx = factor_day.index.intersection(return_day.index)
            if len(common_idx) < self.min_samples_per_date:
                logger.debug(
                    f"Date {trade_date}: only {len(common_idx)} samples, "
                    f"skipping (min_samples={self.min_samples_per_date})"
                )
                continue
            
            factor_day = factor_day.loc[common_idx]
            return_day = return_day.loc[common_idx]
            
            # 过滤 NaN
            mask = ~(factor_day.isna() | return_day.isna())
            factor_clean = factor_day[mask]
            return_clean = return_day[mask]
            
            if len(factor_clean) < self.min_samples_per_date:
                logger.debug(
                    f"Date {trade_date}: only {len(factor_clean)} valid samples after NaN filtering, "
                    f"skipping"
                )
                continue
            
            # 按因子值降序排序
            sorted_idx = factor_clean.argsort()[::-1]  # argsort returns ascending, reverse for descending
            sorted_returns = return_clean.iloc[sorted_idx]
            
            # 等分为 N 组（使用 np.array_split）
            groups = np.array_split(sorted_returns.values, self.n_groups)
            
            # 计算各组等权平均收益
            layer_returns = {}
            for i, group in enumerate(groups):
                layer_name = f'layer_{i + 1}'
                layer_returns[layer_name] = group.mean()
            
            daily_returns_dict[trade_date] = layer_returns
        
        # 转换为 DataFrame
        daily_returns = pd.DataFrame.from_dict(daily_returns_dict, orient='index')
        daily_returns.index.name = 'trade_date'
        
        # 确保所有列都存在（即使某些日期缺失）
        for i in range(1, self.n_groups + 1):
            col_name = f'layer_{i}'
            if col_name not in daily_returns.columns:
                daily_returns[col_name] = np.nan
        
        # 按列名排序
        daily_returns = daily_returns[[f'layer_{i}' for i in range(1, self.n_groups + 1)]]
        
        return daily_returns
    
    def _compute_monotonicity(
        self,
        layer_mean_returns: pd.Series
    ) -> float:
        """计算单调性
        
        Spearman(layer_rank, layer_mean_return)
        
        Parameters
        ----------
        layer_mean_returns : pd.Series
            各层平均收益
        
        Returns
        -------
        float
            单调性相关系数
        """
        # 层级排名（1 到 N）
        layer_ranks = np.arange(1, len(layer_mean_returns) + 1)
        
        # 计算 Spearman 相关
        corr, _ = stats.spearmanr(layer_ranks, layer_mean_returns.values)
        
        return corr
