# -*- coding: utf-8 -*-
"""
Ensemble Builder for Factor Combination Lab

R²加权集成组件，支持多组合加权平均。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class EnsembleResult:
    """集成结果"""
    weights: Dict[str, float]  # {combo_name: weight}
    individual_r2: Dict[str, float]  # {combo_name: oos_r2}
    ensemble_predictions: pd.Series
    ensemble_r2: float


class EnsembleBuilder:
    """R²加权集成构建器"""
    
    def __init__(self):
        """初始化集成构建器"""
        self.combination_results: Dict[str, Tuple[pd.Series, float]] = {}
    
    def add_combination(
        self,
        name: str,
        predictions: pd.Series,
        oos_r2: float
    ):
        """添加单个组合的预测结果和 OOS R²
        
        Parameters
        ----------
        name : str
            组合名称
        predictions : pd.Series
            预测值，MultiIndex (trade_date, index_id)
        oos_r2 : float
            Out-of-sample R²
        """
        self.combination_results[name] = (predictions, oos_r2)
        logger.info(f"Added combination '{name}' with OOS R²={oos_r2:.4f}")
    
    def compute_weights(self) -> Dict[str, float]:
        """计算集成权重
        
        weight_i = max(R²_i, 0) / sum(max(R², 0))
        
        若所有 R² <= 0，则选择最高 R² 的组合，权重为 1.0
        
        Returns
        -------
        Dict[str, float]
            {combo_name: weight}
        """
        if not self.combination_results:
            raise ValueError("No combinations added")
        
        # 提取 OOS R²
        r2_scores = {
            name: oos_r2
            for name, (_, oos_r2) in self.combination_results.items()
        }
        
        # 计算正 R² 的和
        positive_r2_sum = sum(max(r2, 0) for r2 in r2_scores.values())
        
        if positive_r2_sum > 0:
            # 正常情况：至少有一个正 R²
            weights = {
                name: max(r2, 0) / positive_r2_sum
                for name, r2 in r2_scores.items()
            }
        else:
            # 所有 R² <= 0：选择最高 R² 的组合
            best_name = max(r2_scores, key=r2_scores.get)
            weights = {name: (1.0 if name == best_name else 0.0) for name in r2_scores}
            logger.warning(
                f"All R² <= 0, using single combination '{best_name}' with weight=1.0"
            )
        
        logger.info(f"Computed weights: {weights}")
        
        return weights
    
    def build_ensemble(self) -> EnsembleResult:
        """构建集成预测
        
        ensemble_pred = sum(weight_i * pred_i)
        
        索引对齐要求：
        - 所有组合的 predictions 必须具有相同的 MultiIndex (trade_date, index_id)
        - 若索引不完全一致，取交集后计算加权和
        - 调用方应确保传入前已完成对齐，避免隐式 NaN 导致有效样本不一致
        
        Returns
        -------
        EnsembleResult
            集成结果
        """
        if not self.combination_results:
            raise ValueError("No combinations added")
        
        # 计算权重
        weights = self.compute_weights()
        
        # 提取所有预测
        predictions_dict = {
            name: preds
            for name, (preds, _) in self.combination_results.items()
        }
        
        # 取所有预测的 index 交集
        common_index = None
        for preds in predictions_dict.values():
            if common_index is None:
                common_index = preds.index
            else:
                common_index = common_index.intersection(preds.index)
        
        if common_index is None or len(common_index) == 0:
            raise ValueError("No common index across all predictions")
        
        # 对齐所有预测到公共索引
        aligned_predictions = {
            name: preds.loc[common_index]
            for name, preds in predictions_dict.items()
        }
        
        # 计算加权和
        ensemble_pred = None
        for name, preds in aligned_predictions.items():
            weight = weights[name]
            if weight > 0:
                if ensemble_pred is None:
                    ensemble_pred = weight * preds
                else:
                    ensemble_pred = ensemble_pred + weight * preds
        
        if ensemble_pred is None:
            raise ValueError("Failed to compute ensemble prediction")
        
        # 计算集成 R²
        # 注意：这里计算的是集成预测与真实值的 R²
        # 但我们没有真实值，所以这里暂时设为 NaN
        # 调用方应在有真实值时计算
        ensemble_r2 = np.nan
        
        # 提取 OOS R²
        individual_r2 = {
            name: oos_r2
            for name, (_, oos_r2) in self.combination_results.items()
        }
        
        result = EnsembleResult(
            weights=weights,
            individual_r2=individual_r2,
            ensemble_predictions=ensemble_pred,
            ensemble_r2=ensemble_r2
        )
        
        logger.info(f"Built ensemble with {len(weights)} combinations")
        
        return result
