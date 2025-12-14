# -*- coding: utf-8 -*-
"""
Model Evaluation

模型评估器，包装 validation 模块进行评估。

已迁移到使用统一的 MetricsCalculator 接口。
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Any

import pandas as pd
import numpy as np

# Import unified MetricsCalculator from validation layer
from quantlab.strategy_lab.validation.metrics_calculator import (
    MetricsCalculator,
    RegressionMetrics,
    ClassificationMetrics,
)

logger = logging.getLogger(__name__)


class Evaluator:
    """模型评估器 - 包装 validation 模块进行评估
    
    负责：
    1. 计算回归指标（R², MSE, MAE, 方向准确率）
    2. 计算分类指标（accuracy, AUC, extreme_recall）
    3. 计算经济指标（年化收益、夏普比率、最大回撤）
    """
    
    def __init__(self, config: Optional[dict] = None):
        """
        Parameters
        ----------
        config : dict, optional
            配置字典，包含：
            - timing_threshold: 择时阈值（默认 0.55）
            - transaction_cost: 交易成本（默认 0）
        """
        self.config = config or {}
        self.timing_threshold = self.config.get('timing_threshold', 0.55)
        self.transaction_cost = self.config.get('transaction_cost', 0.0)
    
    def evaluate_regression(
        self,
        y_true: pd.Series,
        y_pred: pd.Series
    ) -> Dict[str, float]:
        """评估回归模型
        
        使用统一的 MetricsCalculator 计算回归指标。
        
        Parameters
        ----------
        y_true : pd.Series
            真实值
        y_pred : pd.Series
            预测值
        
        Returns
        -------
        dict
            评估指标：r2, mse, mae, direction_accuracy
        """
        # 对齐索引并过滤 NaN
        y_true, y_pred = self._align_and_filter(y_true, y_pred)
        
        if len(y_true) == 0:
            return {'r2': np.nan, 'mse': np.nan, 'mae': np.nan, 'direction_accuracy': np.nan}
        
        # Use unified MetricsCalculator
        try:
            metrics: RegressionMetrics = MetricsCalculator.compute_regression_metrics(
                y_true.values, y_pred.values
            )
            return {
                'r2': metrics.r2,
                'mse': metrics.mse,
                'mae': metrics.mae,
                'direction_accuracy': metrics.directional_accuracy
            }
        except Exception as e:
            logger.warning(f"MetricsCalculator failed, falling back to manual calculation: {e}")
            # Fallback to manual calculation for backward compatibility
            from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
            
            r2 = r2_score(y_true, y_pred)
            mse = mean_squared_error(y_true, y_pred)
            mae = mean_absolute_error(y_true, y_pred)
            direction_accuracy = np.mean(np.sign(y_true) == np.sign(y_pred))
            
            return {
                'r2': r2,
                'mse': mse,
                'mae': mae,
                'direction_accuracy': direction_accuracy
            }
    
    def evaluate_classification(
        self,
        y_true: pd.Series,
        y_pred: pd.Series,
        y_prob: Optional[pd.DataFrame] = None
    ) -> Dict[str, float]:
        """评估分类模型
        
        使用统一的 MetricsCalculator 计算分类指标。
        
        Parameters
        ----------
        y_true : pd.Series
            真实标签
        y_pred : pd.Series
            预测标签
        y_prob : pd.DataFrame, optional
            预测概率
        
        Returns
        -------
        dict
            评估指标：accuracy, auc, extreme_recall_0, extreme_recall_4
        """
        # 对齐索引并过滤 NaN
        y_true, y_pred = self._align_and_filter(y_true, y_pred)
        
        if len(y_true) == 0:
            return {'accuracy': np.nan, 'auc': np.nan}
        
        # Prepare probability array for MetricsCalculator
        y_prob_array = None
        if y_prob is not None and len(y_prob.columns) == 2:
            try:
                y_prob_aligned = y_prob.loc[y_true.index]
                y_prob_array = y_prob_aligned.iloc[:, 1].values
            except Exception as e:
                logger.warning(f"Failed to align probabilities: {e}")
        
        # Use unified MetricsCalculator
        try:
            metrics: ClassificationMetrics = MetricsCalculator.compute_classification_metrics(
                y_true.values, y_pred.values, y_prob_array
            )
            result = {
                'accuracy': metrics.accuracy,
                'auc': metrics.auc if metrics.auc is not None else np.nan,
                'precision': metrics.precision,
                'recall': metrics.recall,
                'f1': metrics.f1,
            }
        except Exception as e:
            logger.warning(f"MetricsCalculator failed, falling back to manual calculation: {e}")
            from sklearn.metrics import accuracy_score, roc_auc_score
            
            accuracy = accuracy_score(y_true, y_pred)
            result = {'accuracy': accuracy}
            
            if y_prob_array is not None:
                try:
                    auc = roc_auc_score(y_true, y_prob_array)
                    result['auc'] = auc
                except Exception:
                    result['auc'] = np.nan
        
        # 计算极端类别召回率（多分类）- 保留原有逻辑
        unique_classes = y_true.unique()
        if 0 in unique_classes:
            extreme_0_mask = y_true == 0
            if extreme_0_mask.sum() > 0:
                result['extreme_recall_0'] = (y_pred[extreme_0_mask] == 0).mean()
        
        if 4 in unique_classes:
            extreme_4_mask = y_true == 4
            if extreme_4_mask.sum() > 0:
                result['extreme_recall_4'] = (y_pred[extreme_4_mask] == 4).mean()
        
        return result
    
    def evaluate_economic(
        self,
        predictions: pd.DataFrame,
        index_returns: pd.DataFrame,
        threshold: Optional[float] = None
    ) -> Dict[str, Dict[str, float]]:
        """评估经济指标
        
        Parameters
        ----------
        predictions : pd.DataFrame
            预测结果，MultiIndex (trade_date, index_id)，
            必须包含 'prediction' 列
        index_returns : pd.DataFrame
            指数收益数据，MultiIndex (trade_date, index_id)，
            必须包含 'close' 列
        threshold : float, optional
            择时阈值，默认使用配置值
        
        Returns
        -------
        dict
            每个指数和聚合的经济指标
        """
        if threshold is None:
            threshold = self.timing_threshold
        
        results = {}
        all_strategy_returns = []
        all_benchmark_returns = []
        
        # 按指数评估
        for index_id in predictions.index.get_level_values('index_id').unique():
            # 获取该指数的预测和收益
            pred_idx = predictions.xs(index_id, level='index_id')
            ret_idx = index_returns.xs(index_id, level='index_id')
            
            # 对齐日期
            common_dates = pred_idx.index.intersection(ret_idx.index)
            if len(common_dates) == 0:
                continue
            
            pred_aligned = pred_idx.loc[common_dates, 'prediction']
            
            # 计算日收益
            close = ret_idx.loc[common_dates, 'close']
            daily_returns = close.pct_change().fillna(0)
            
            # 生成择时信号
            signals = self._generate_timing_signals(pred_aligned, threshold)
            
            # 计算策略收益
            strategy_returns = signals.shift(1).fillna(0) * daily_returns
            
            # 计算指标
            metrics = self._compute_economic_metrics(
                strategy_returns, 
                daily_returns,
                index_id
            )
            results[index_id] = metrics
            
            all_strategy_returns.append(strategy_returns)
            all_benchmark_returns.append(daily_returns)
        
        # 计算聚合指标（等权组合）
        if all_strategy_returns:
            agg_strategy = pd.concat(all_strategy_returns, axis=1).mean(axis=1)
            agg_benchmark = pd.concat(all_benchmark_returns, axis=1).mean(axis=1)
            results['aggregate'] = self._compute_economic_metrics(
                agg_strategy,
                agg_benchmark,
                'aggregate'
            )
        
        return results
    
    def _generate_timing_signals(
        self,
        predictions: pd.Series,
        threshold: float
    ) -> pd.Series:
        """生成择时信号
        
        Parameters
        ----------
        predictions : pd.Series
            预测值
        threshold : float
            阈值
        
        Returns
        -------
        pd.Series
            仓位信号（1.0 或 0.0）
        """
        return (predictions > threshold).astype(float)
    
    def _compute_economic_metrics(
        self,
        strategy_returns: pd.Series,
        benchmark_returns: pd.Series,
        name: str
    ) -> Dict[str, float]:
        """计算经济指标
        
        Parameters
        ----------
        strategy_returns : pd.Series
            策略日收益
        benchmark_returns : pd.Series
            基准日收益
        name : str
            指数名称
        
        Returns
        -------
        dict
            经济指标
        """
        n_days = len(strategy_returns)
        
        # 年化收益
        total_return = (1 + strategy_returns).prod() - 1
        annualized_return = (1 + total_return) ** (252 / n_days) - 1 if n_days > 0 else 0
        
        # 夏普比率
        # Use a small epsilon to handle floating point precision issues
        std = strategy_returns.std()
        if std > 1e-10:
            sharpe = strategy_returns.mean() / std * np.sqrt(252)
        else:
            sharpe = 0
        
        # 最大回撤
        cumulative = (1 + strategy_returns).cumprod()
        running_max = cumulative.cummax()
        drawdown = (cumulative - running_max) / running_max
        max_drawdown = drawdown.min()
        
        # 基准指标
        benchmark_total = (1 + benchmark_returns).prod() - 1
        benchmark_annual = (1 + benchmark_total) ** (252 / n_days) - 1 if n_days > 0 else 0
        
        return {
            'annualized_return': annualized_return,
            'sharpe_ratio': sharpe,
            'max_drawdown': max_drawdown,
            'total_return': total_return,
            'benchmark_return': benchmark_annual,
            'excess_return': annualized_return - benchmark_annual,
            'n_days': n_days
        }
    
    def _align_and_filter(
        self,
        y_true: pd.Series,
        y_pred: pd.Series
    ) -> tuple:
        """对齐索引并过滤 NaN"""
        # 对齐索引
        common_idx = y_true.index.intersection(y_pred.index)
        y_true = y_true.loc[common_idx]
        y_pred = y_pred.loc[common_idx]
        
        # 过滤 NaN
        mask = ~(y_true.isna() | y_pred.isna())
        
        return y_true[mask], y_pred[mask]
