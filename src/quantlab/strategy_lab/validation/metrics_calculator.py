# -*- coding: utf-8 -*-
"""
Unified Metrics Calculator

Provides a unified interface for computing regression and classification metrics.
This module ensures consistent metric calculation across all modules in strategy_lab_hky.

Requirements: 4.1, 4.2, 4.3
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
    """Raised when metrics computation fails.
    
    Attributes
    ----------
    metric_name : str
        The name of the metric that failed to compute.
    reason : str
        The reason for the failure.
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
    """Regression metrics container.
    
    Attributes
    ----------
    r2 : float
        R-squared (coefficient of determination).
    mse : float
        Mean Squared Error.
    rmse : float
        Root Mean Squared Error.
    mae : float
        Mean Absolute Error.
    directional_accuracy : float
        Percentage of predictions with correct direction (sign).
    mape : Optional[float]
        Mean Absolute Percentage Error (None if y_true contains zeros).
    """
    r2: float
    mse: float
    rmse: float
    mae: float
    directional_accuracy: float
    mape: Optional[float] = None
    
    def to_dict(self) -> Dict[str, float]:
        """Convert to dictionary."""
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
    """Classification metrics container.
    
    Attributes
    ----------
    accuracy : float
        Classification accuracy.
    auc : Optional[float]
        Area Under ROC Curve (requires probability predictions).
    precision : float
        Precision score.
    recall : float
        Recall score.
    f1 : float
        F1 score (harmonic mean of precision and recall).
    """
    accuracy: float
    auc: Optional[float]
    precision: float
    recall: float
    f1: float
    
    def to_dict(self) -> Dict[str, Optional[float]]:
        """Convert to dictionary."""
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
    """Unified metrics calculator.
    
    Provides static methods for computing regression and classification metrics.
    All methods use sklearn implementations to ensure consistency with standard
    implementations.
    
    Examples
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
        """Compute regression metrics.
        
        Parameters
        ----------
        y_true : array-like
            Ground truth (actual) values.
        y_pred : array-like
            Predicted values.
        
        Returns
        -------
        RegressionMetrics
            Container with computed regression metrics.
        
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
