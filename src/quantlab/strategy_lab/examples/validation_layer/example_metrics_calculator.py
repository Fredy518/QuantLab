# -*- coding: utf-8 -*-
"""
示例：使用 MetricsCalculator

本示例演示如何使用 MetricsCalculator 统一计算回归和分类指标。
"""

import numpy as np
import pandas as pd

from quantlab.strategy_lab.validation import (
    MetricsCalculator,
    RegressionMetrics,
    ClassificationMetrics,
)


def example_regression_metrics():
    """计算回归指标。"""
    print("=" * 60)
    print("示例 1：回归指标")
    print("=" * 60)
    
    # 创建示例预测
    np.random.seed(2025)
    n_samples = 100
    
    # 真实值
    y_true = np.random.randn(n_samples)
    
    # 带有噪声的预测
    y_pred = y_true + np.random.randn(n_samples) * 0.3
    
    # 计算指标
    metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
    
    print(f"回归指标:")
    print(f"  R²: {metrics.r2:.4f}")
    print(f"  MSE: {metrics.mse:.6f}")
    print(f"  RMSE: {metrics.rmse:.6f}")
    print(f"  MAE: {metrics.mae:.6f}")
    print(f"  方向准确率: {metrics.directional_accuracy:.2%}")
    if metrics.mape is not None:
        print(f"  MAPE: {metrics.mape:.2%}")
    
    # 转换为字典
    print(f"\n作为字典: {metrics.to_dict()}")


def example_classification_metrics():
    """计算分类指标。"""
    print("\n" + "=" * 60)
    print("示例 2：分类指标")
    print("=" * 60)
    
    # 创建示例预测
    np.random.seed(2025)
    n_samples = 100
    
    # 真实标签（二分类）
    y_true = np.random.randint(0, 2, n_samples)
    
    # 预测标签（存在一些错误）
    y_pred = y_true.copy()
    error_indices = np.random.choice(n_samples, size=15, replace=False)
    y_pred[error_indices] = 1 - y_pred[error_indices]
    
    # 预测概率
    y_prob = np.clip(y_true + np.random.randn(n_samples) * 0.3, 0, 1)
    
    # 计算不含概率的指标
    metrics_no_prob = MetricsCalculator.compute_classification_metrics(y_true, y_pred)
    
    print(f"分类指标（不含概率）:")
    print(f"  准确率: {metrics_no_prob.accuracy:.4f}")
    print(f"  精确率: {metrics_no_prob.precision:.4f}")
    print(f"  召回率: {metrics_no_prob.recall:.4f}")
    print(f"  F1: {metrics_no_prob.f1:.4f}")
    print(f"  AUC: {metrics_no_prob.auc}")
    
    # 计算含概率的指标
    metrics_with_prob = MetricsCalculator.compute_classification_metrics(
        y_true, y_pred, y_prob
    )
    
    print(f"\n分类指标（含概率）:")
    print(f"  准确率: {metrics_with_prob.accuracy:.4f}")
    print(f"  AUC: {metrics_with_prob.auc:.4f}")


def example_with_pandas():
    """使用 MetricsCalculator 处理 pandas Series。"""
    print("\n" + "=" * 60)
    print("示例 3：使用 pandas Series")
    print("=" * 60)
    
    # 创建 pandas Series
    np.random.seed(2025)
    dates = pd.date_range('2020-01-01', periods=50, freq='D')
    
    y_true = pd.Series(np.random.randn(50), index=dates, name='actual')
    y_pred = pd.Series(y_true + np.random.randn(50) * 0.2, index=dates, name='predicted')
    
    # MetricsCalculator 支持 pandas Series
    metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
    
    print(f"从 pandas Series 计算的指标:")
    print(metrics)


def example_model_comparison():
    """使用指标比较多个模型。"""
    print("\n" + "=" * 60)
    print("示例 4：模型比较")
    print("=" * 60)
    
    np.random.seed(2025)
    n_samples = 100
    
    # 真实值
    y_true = np.random.randn(n_samples)
    
    # 模拟不同模型的预测
    models = {
        '模型 A（优秀）': y_true + np.random.randn(n_samples) * 0.2,
        '模型 B（中等）': y_true + np.random.randn(n_samples) * 0.5,
        '模型 C（差劲）': y_true + np.random.randn(n_samples) * 1.0,
    }
    
    print("模型比较:")
    print("-" * 50)
    print(f"{'模型':<20} {'R²':>10} {'RMSE':>10} {'方向准确':>10}")
    print("-" * 50)
    
    for model_name, y_pred in models.items():
        metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        print(f"{model_name:<20} {metrics.r2:>10.4f} {metrics.rmse:>10.4f} {metrics.directional_accuracy:>10.2%}")


if __name__ == '__main__':
    example_regression_metrics()
    example_classification_metrics()
    example_with_pandas()
    example_model_comparison()
