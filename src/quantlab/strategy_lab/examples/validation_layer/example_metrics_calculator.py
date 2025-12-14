# -*- coding: utf-8 -*-
"""
Example: Using MetricsCalculator

This example demonstrates how to use MetricsCalculator to compute
regression and classification metrics in a unified way.
"""

import numpy as np
import pandas as pd

from quantlab.strategy_lab.validation import (
    MetricsCalculator,
    RegressionMetrics,
    ClassificationMetrics,
)


def example_regression_metrics():
    """Compute regression metrics."""
    print("=" * 60)
    print("Example 1: Regression Metrics")
    print("=" * 60)
    
    # Create sample predictions
    np.random.seed(2025)
    n_samples = 100
    
    # True values
    y_true = np.random.randn(n_samples)
    
    # Predictions with some noise
    y_pred = y_true + np.random.randn(n_samples) * 0.3
    
    # Compute metrics
    metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
    
    print(f"Regression Metrics:")
    print(f"  R²: {metrics.r2:.4f}")
    print(f"  MSE: {metrics.mse:.6f}")
    print(f"  RMSE: {metrics.rmse:.6f}")
    print(f"  MAE: {metrics.mae:.6f}")
    print(f"  Directional Accuracy: {metrics.directional_accuracy:.2%}")
    if metrics.mape is not None:
        print(f"  MAPE: {metrics.mape:.2%}")
    
    # Convert to dictionary
    print(f"\nAs dictionary: {metrics.to_dict()}")


def example_classification_metrics():
    """Compute classification metrics."""
    print("\n" + "=" * 60)
    print("Example 2: Classification Metrics")
    print("=" * 60)
    
    # Create sample predictions
    np.random.seed(2025)
    n_samples = 100
    
    # True labels (binary)
    y_true = np.random.randint(0, 2, n_samples)
    
    # Predicted labels (with some errors)
    y_pred = y_true.copy()
    error_indices = np.random.choice(n_samples, size=15, replace=False)
    y_pred[error_indices] = 1 - y_pred[error_indices]
    
    # Predicted probabilities
    y_prob = np.clip(y_true + np.random.randn(n_samples) * 0.3, 0, 1)
    
    # Compute metrics without probabilities
    metrics_no_prob = MetricsCalculator.compute_classification_metrics(y_true, y_pred)
    
    print(f"Classification Metrics (without probabilities):")
    print(f"  Accuracy: {metrics_no_prob.accuracy:.4f}")
    print(f"  Precision: {metrics_no_prob.precision:.4f}")
    print(f"  Recall: {metrics_no_prob.recall:.4f}")
    print(f"  F1: {metrics_no_prob.f1:.4f}")
    print(f"  AUC: {metrics_no_prob.auc}")
    
    # Compute metrics with probabilities
    metrics_with_prob = MetricsCalculator.compute_classification_metrics(
        y_true, y_pred, y_prob
    )
    
    print(f"\nClassification Metrics (with probabilities):")
    print(f"  Accuracy: {metrics_with_prob.accuracy:.4f}")
    print(f"  AUC: {metrics_with_prob.auc:.4f}")


def example_with_pandas():
    """Use MetricsCalculator with pandas Series."""
    print("\n" + "=" * 60)
    print("Example 3: Using with Pandas Series")
    print("=" * 60)
    
    # Create pandas Series
    np.random.seed(2025)
    dates = pd.date_range('2020-01-01', periods=50, freq='D')
    
    y_true = pd.Series(np.random.randn(50), index=dates, name='actual')
    y_pred = pd.Series(y_true + np.random.randn(50) * 0.2, index=dates, name='predicted')
    
    # MetricsCalculator works with pandas Series
    metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
    
    print(f"Metrics from pandas Series:")
    print(metrics)


def example_model_comparison():
    """Compare multiple models using metrics."""
    print("\n" + "=" * 60)
    print("Example 4: Model Comparison")
    print("=" * 60)
    
    np.random.seed(2025)
    n_samples = 100
    
    # True values
    y_true = np.random.randn(n_samples)
    
    # Simulate predictions from different models
    models = {
        'Model A (good)': y_true + np.random.randn(n_samples) * 0.2,
        'Model B (medium)': y_true + np.random.randn(n_samples) * 0.5,
        'Model C (poor)': y_true + np.random.randn(n_samples) * 1.0,
    }
    
    print("Model Comparison:")
    print("-" * 50)
    print(f"{'Model':<20} {'R²':>10} {'RMSE':>10} {'Dir Acc':>10}")
    print("-" * 50)
    
    for model_name, y_pred in models.items():
        metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        print(f"{model_name:<20} {metrics.r2:>10.4f} {metrics.rmse:>10.4f} {metrics.directional_accuracy:>10.2%}")


if __name__ == '__main__':
    example_regression_metrics()
    example_classification_metrics()
    example_with_pandas()
    example_model_comparison()
