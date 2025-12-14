# -*- coding: utf-8 -*-
"""
IC/IR Evaluator for Factor Combination Lab

IC/IR 评估器，计算因子的信息系数和信息比率。

已迁移到使用统一的 MetricsCalculator 接口（用于基础指标计算）。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from scipy import stats

# Import unified MetricsCalculator from validation layer
from quantlab.strategy_lab.validation.metrics_calculator import (
    MetricsCalculator,
    RegressionMetrics,
)

logger = logging.getLogger(__name__)


@dataclass
class ICStats:
    """IC 统计结果"""
    ic_mean: float
    ic_std: float
    global_ir: float
    t_stat: float
    p_value: float
    sign_ratio: float
    n_periods: int


class ICEvaluator:
    """IC/IR 评估器
    
    与 analyzers/feature_evaluator.py 中 ICAnalyzer 的关系：
    - ICEvaluator 是独立实现，专为 factor_combination 设计
    - 核心逻辑（Spearman 相关、t-test）与 ICAnalyzer 一致
    - 不直接依赖 ICAnalyzer，避免两份逻辑不一致的风险
    """
    
    def __init__(
        self,
        rolling_window: int = 20,
        ic_threshold: float = 0.02,
        p_threshold: float = 0.10
    ):
        """
        Parameters
        ----------
        rolling_window : int
            滚动窗口大小（交易日）
        ic_threshold : float
            IC 阈值
        p_threshold : float
            p 值阈值
        """
        self.rolling_window = rolling_window
        self.ic_threshold = ic_threshold
        self.p_threshold = p_threshold
    
    def compute_cross_sectional_ic(
        self,
        factor_values: pd.Series,  # MultiIndex (trade_date, index_id)
        forward_returns: pd.Series  # 必须与 LabelGenerator 输出一致
    ) -> pd.Series:
        """计算横截面 IC 序列
        
        对每个 trade_date，计算所有 index_id 的因子值与收益的 Spearman 相关
        
        数据对齐与 NaN 处理（遵循 Cross-Module Constraints）：
        1. 对 factor_values 与 forward_returns 取 index 交集
        2. 在每个 trade_date 内过滤 NaN（factor 或 return 为 NaN 的样本）
        3. forward_returns 必须来自 LabelGenerator.generate_regression_labels()
        
        Parameters
        ----------
        factor_values : pd.Series
            因子值，MultiIndex (trade_date, index_id)
        forward_returns : pd.Series
            前向收益，MultiIndex (trade_date, index_id)
        
        Returns
        -------
        pd.Series
            IC 序列，index=trade_date, values=IC
        """
        # 取 index 交集
        common_index = factor_values.index.intersection(forward_returns.index)
        factor_values = factor_values.loc[common_index]
        forward_returns = forward_returns.loc[common_index]
        
        # 按 trade_date 分组计算 IC
        ic_series = {}
        
        for trade_date in factor_values.index.get_level_values('trade_date').unique():
            # 获取该日期的数据
            mask_factor = factor_values.index.get_level_values('trade_date') == trade_date
            mask_return = forward_returns.index.get_level_values('trade_date') == trade_date
            
            factor_day = factor_values[mask_factor]
            return_day = forward_returns[mask_return]
            
            # 对齐索引
            common_idx = factor_day.index.intersection(return_day.index)
            if len(common_idx) < 2:
                # 样本不足，跳过
                continue
            
            factor_day = factor_day.loc[common_idx]
            return_day = return_day.loc[common_idx]
            
            # 过滤 NaN
            mask = ~(factor_day.isna() | return_day.isna())
            factor_clean = factor_day[mask]
            return_clean = return_day[mask]
            
            if len(factor_clean) < 2:
                # 有效样本不足
                continue
            
            # 计算 Spearman 相关
            ic, _ = stats.spearmanr(factor_clean, return_clean)
            ic_series[trade_date] = ic
        
        result = pd.Series(ic_series)
        result.index.name = 'trade_date'
        
        logger.info(f"Computed IC for {len(result)} dates")
        
        return result
    
    def compute_ic_stats(
        self,
        ic_series: pd.Series
    ) -> ICStats:
        """计算 IC 统计量
        
        - IC_mean, IC_std
        - global_IR = IC_mean / IC_std
        - t_stat, p_value (Student t-test)
        - sign_ratio (正 IC 占比)
        
        Parameters
        ----------
        ic_series : pd.Series
            IC 序列
        
        Returns
        -------
        ICStats
            IC 统计结果
        """
        # 过滤 NaN
        ic_clean = ic_series.dropna()
        
        if len(ic_clean) == 0:
            logger.warning("No valid IC values")
            return ICStats(
                ic_mean=0.0,
                ic_std=0.0,
                global_ir=0.0,
                t_stat=0.0,
                p_value=1.0,
                sign_ratio=0.0,
                n_periods=0
            )
        
        ic_mean = ic_clean.mean()
        ic_std = ic_clean.std()
        
        # 计算 IR
        if ic_std > 0:
            global_ir = ic_mean / ic_std
        else:
            global_ir = 0.0
        
        # 计算 t-test
        # H0: IC_mean = 0
        # 使用 Student t-test（假设独立样本）
        t_stat, p_value = stats.ttest_1samp(ic_clean, 0)
        
        # 计算 sign_ratio
        sign_ratio = (ic_clean > 0).sum() / len(ic_clean)
        
        stats_result = ICStats(
            ic_mean=ic_mean,
            ic_std=ic_std,
            global_ir=global_ir,
            t_stat=t_stat,
            p_value=p_value,
            sign_ratio=sign_ratio,
            n_periods=len(ic_clean)
        )
        
        logger.info(
            f"IC Stats: mean={ic_mean:.4f}, std={ic_std:.4f}, IR={global_ir:.4f}, "
            f"t_stat={t_stat:.4f}, p_value={p_value:.4f}, sign_ratio={sign_ratio:.2%}"
        )
        
        return stats_result
    
    def compute_rolling_ir(
        self,
        ic_series: pd.Series,
        window: Optional[int] = None
    ) -> pd.Series:
        """计算滚动 IR
        
        Parameters
        ----------
        ic_series : pd.Series
            IC 序列
        window : int, optional
            滚动窗口大小，默认使用配置值
        
        Returns
        -------
        pd.Series
            滚动 IR 序列
        """
        if window is None:
            window = self.rolling_window
        
        # 计算滚动均值和标准差
        rolling_mean = ic_series.rolling(window=window).mean()
        rolling_std = ic_series.rolling(window=window).std()
        
        # 计算滚动 IR
        rolling_ir = rolling_mean / rolling_std
        
        return rolling_ir
    
    def filter_effective_factors(
        self,
        ic_stats_dict: Dict[str, ICStats]
    ) -> List[str]:
        """筛选有效因子
        
        Parameters
        ----------
        ic_stats_dict : Dict[str, ICStats]
            因子名 -> IC 统计结果的字典
        
        Returns
        -------
        List[str]
            有效因子列表
        """
        effective = []
        
        for factor_name, stats in ic_stats_dict.items():
            if stats.ic_mean >= self.ic_threshold and stats.p_value <= self.p_threshold:
                effective.append(factor_name)
                logger.info(
                    f"Factor '{factor_name}' is effective: "
                    f"IC_mean={stats.ic_mean:.4f}, p_value={stats.p_value:.4f}"
                )
            else:
                logger.info(
                    f"Factor '{factor_name}' is not effective: "
                    f"IC_mean={stats.ic_mean:.4f}, p_value={stats.p_value:.4f}"
                )
        
        return effective
