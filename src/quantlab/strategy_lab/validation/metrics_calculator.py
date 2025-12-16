# -*- coding: utf-8 -*-
"""
统一指标计算器

为计算回归和分类指标提供统一接口。
本模块确保整个 strategy_lab_hky 的指标计算一致性。

需求: 4.1, 4.2, 4.3
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)


__all__ = [
    "RegressionMetrics",
    "ClassificationMetrics",
    "MetricsCalculator",
    "MetricsComputationError",
]


class MetricsComputationError(Exception):
    """指标计算失败时抛出的异常。
    
    属性
    ----------
    metric_name : str
        计算失败的指标名称。
    reason : str
        失败的原因。
    """
    
    def __init__(
        self,
        metric_name: str,
        reason: str,
        message: Optional[str] = None,
    ):
        self.metric_name = metric_name
        self.reason = reason
        if message is None:
            message = f"Failed to compute metric '{metric_name}': {reason}"
        super().__init__(message)


@dataclass
class RegressionMetrics:
    """回归指标容器。
    
    属性
    ----------
    r2 : float
        R 平方（决定系数）。
    mse : float
        均方误差。
    rmse : float
        根均方误差。
    mae : float
        平均绝对误差。
    directional_accuracy : float
        预测方向正确的百分比。
    mape : Optional[float]
        平均绝对百分比误差（如果 y_true 包含零则为 None）。
    """
    r2: float
    mse: float
    rmse: float
    mae: float
    directional_accuracy: float
    mape: Optional[float] = None
    
    def to_dict(self) -> Dict[str, float]:
        """转换为字典。"""
        result = {
            "r2": self.r2,
            "mse": self.mse,
            "rmse": self.rmse,
            "mae": self.mae,
            "directional_accuracy": self.directional_accuracy,
        }
        if self.mape is not None:
            result["mape"] = self.mape
        return result
    
    def __str__(self) -> str:
        lines = [
            "RegressionMetrics:",
            f"  R²: {self.r2:.4f}",
            f"  MSE: {self.mse:.6f}",
            f"  RMSE: {self.rmse:.6f}",
            f"  MAE: {self.mae:.6f}",
            f"  Directional Accuracy: {self.directional_accuracy:.2%}",
        ]
        if self.mape is not None:
            lines.append(f"  MAPE: {self.mape:.2%}")
        return "\n".join(lines)


@dataclass
class ClassificationMetrics:
    """分类指标容器。
    
    属性
    ----------
    accuracy : float
        分类准确率。
    auc : Optional[float]
        ROC 曲线下面积（需要概率预测）。
    precision : float
        精确率。
    recall : float
        召回率。
    f1 : float
        F1 分数（精确率和召回率的调和平均数）。
    """
    accuracy: float
    auc: Optional[float]
    precision: float
    recall: float
    f1: float
    
    def to_dict(self) -> Dict[str, Optional[float]]:
        """转换为字典。"""
        return {
            "accuracy": self.accuracy,
            "auc": self.auc,
            "precision": self.precision,
            "recall": self.recall,
            "f1": self.f1,
        }
    
    def __str__(self) -> str:
        lines = [
            "ClassificationMetrics:",
            f"  Accuracy: {self.accuracy:.4f}",
            f"  Precision: {self.precision:.4f}",
            f"  Recall: {self.recall:.4f}",
            f"  F1: {self.f1:.4f}",
        ]
        if self.auc is not None:
            lines.append(f"  AUC: {self.auc:.4f}")
        return "\n".join(lines)


class MetricsCalculator:
    """统一指标计算器。
    
    为计算回归和分类指标提供静态方法。
    所有方法都使用 sklearn 实现以确保与标准实现的一致性。
    
    示例
    --------
    >>> y_true = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    >>> y_pred = np.array([1.1, 2.2, 2.9, 4.1, 4.8])
    >>> metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
    >>> print(metrics.r2)
    
    >>> y_true = np.array([0, 1, 1, 0, 1])
    >>> y_pred = np.array([0, 1, 0, 0, 1])
    >>> y_prob = np.array([0.2, 0.8, 0.4, 0.3, 0.9])
    >>> metrics = MetricsCalculator.compute_classification_metrics(y_true, y_pred, y_prob)
    >>> print(metrics.accuracy)
    """
    
    @staticmethod
    def compute_regression_metrics(
        y_true: Union[np.ndarray, pd.Series, List[float]],
        y_pred: Union[np.ndarray, pd.Series, List[float]],
    ) -> RegressionMetrics:
        """计算回归指标。
        
        参数
        ----------
        y_true : array-like
            真实值（实际）值。
        y_pred : array-like
            预测值。
        
        返回值
        -------
        RegressionMetrics
            包含计算的回归指标的容器。
        
        Raises
        ------
        MetricsComputationError
            If metrics computation fails.
        ValueError
            If input arrays have different lengths or are empty.
        """
        # Convert to numpy arrays
        y_true = np.asarray(y_true, dtype=np.float64)
        y_pred = np.asarray(y_pred, dtype=np.float64)
        
        # Validate inputs
        if len(y_true) != len(y_pred):
            raise ValueError(
                f"y_true and y_pred must have the same length. "
                f"Got {len(y_true)} and {len(y_pred)}."
            )
        
        if len(y_true) == 0:
            raise ValueError("Input arrays cannot be empty.")
        
        # Remove NaN values (paired removal)
        mask = ~(np.isnan(y_true) | np.isnan(y_pred))
        y_true = y_true[mask]
        y_pred = y_pred[mask]
        
        if len(y_true) == 0:
            raise ValueError("All values are NaN after filtering.")
        
        try:
            # Compute standard metrics using sklearn
            r2 = r2_score(y_true, y_pred)
            mse = mean_squared_error(y_true, y_pred)
            rmse = np.sqrt(mse)
            mae = mean_absolute_error(y_true, y_pred)
            
            # Compute directional accuracy
            # Compare signs of changes (or values if comparing to zero)
            if len(y_true) > 1:
                # Use sign of values for directional accuracy
                true_signs = np.sign(y_true)
                pred_signs = np.sign(y_pred)
                directional_accuracy = np.mean(true_signs == pred_signs)
            else:
                directional_accuracy = 1.0 if np.sign(y_true[0]) == np.sign(y_pred[0]) else 0.0
            
            # Compute MAPE if no zeros in y_true
            mape = None
            if not np.any(y_true == 0):
                mape = np.mean(np.abs((y_true - y_pred) / y_true))
            
            return RegressionMetrics(
                r2=float(r2),
                mse=float(mse),
                rmse=float(rmse),
                mae=float(mae),
                directional_accuracy=float(directional_accuracy),
                mape=float(mape) if mape is not None else None,
            )
            
        except Exception as e:
            raise MetricsComputationError(
                metric_name="regression_metrics",
                reason=str(e),
            ) from e
    
    @staticmethod
    def compute_classification_metrics(
        y_true: Union[np.ndarray, pd.Series, List[int]],
        y_pred: Union[np.ndarray, pd.Series, List[int]],
        y_prob: Optional[Union[np.ndarray, pd.Series, List[float]]] = None,
    ) -> ClassificationMetrics:
        """Compute classification metrics.
        
        Parameters
        ----------
        y_true : array-like
            Ground truth (actual) labels.
        y_pred : array-like
            Predicted labels.
        y_prob : array-like, optional
            Predicted probabilities for the positive class.
            Required for AUC computation.
        
        Returns
        -------
        ClassificationMetrics
            Container with computed classification metrics.
        
        Raises
        ------
        MetricsComputationError
            If metrics computation fails.
        ValueError
            If input arrays have different lengths or are empty.
        """
        # Convert to numpy arrays
        y_true = np.asarray(y_true)
        y_pred = np.asarray(y_pred)
        
        # Validate inputs
        if len(y_true) != len(y_pred):
            raise ValueError(
                f"y_true and y_pred must have the same length. "
                f"Got {len(y_true)} and {len(y_pred)}."
            )
        
        if len(y_true) == 0:
            raise ValueError("Input arrays cannot be empty.")
        
        if y_prob is not None:
            y_prob = np.asarray(y_prob)
            if len(y_prob) != len(y_true):
                raise ValueError(
                    f"y_prob must have the same length as y_true. "
                    f"Got {len(y_prob)} and {len(y_true)}."
                )
        
        try:
            # Compute standard metrics using sklearn
            accuracy = accuracy_score(y_true, y_pred)
            
            # Use zero_division=0 to handle edge cases
            precision = precision_score(y_true, y_pred, zero_division=0)
            recall = recall_score(y_true, y_pred, zero_division=0)
            f1 = f1_score(y_true, y_pred, zero_division=0)
            
            # Compute AUC if probabilities are provided
            auc = None
            if y_prob is not None:
                # AUC requires at least 2 classes in y_true
                unique_classes = np.unique(y_true)
                if len(unique_classes) >= 2:
                    try:
                        auc = roc_auc_score(y_true, y_prob)
                    except ValueError:
                        # AUC computation can fail in edge cases
                        auc = None
            
            return ClassificationMetrics(
                accuracy=float(accuracy),
                auc=float(auc) if auc is not None else None,
                precision=float(precision),
                recall=float(recall),
                f1=float(f1),
            )
            
        except Exception as e:
            raise MetricsComputationError(
                metric_name="classification_metrics",
                reason=str(e),
            ) from e
