# -*- coding: utf-8 -*-
"""
Example: Using TimeSeriesCV

This example demonstrates how to use time series cross-validation
strategies for model validation.
"""

import numpy as np
import pandas as pd

from quantlab.strategy_lab.validation import (
    TimeSeriesCV,
    ExpandingWindowCV,
    SlidingWindowCV,
    CVSplit,
    create_cv,
)


def example_expanding_window():
    """Demonstrate expanding window cross-validation."""
    print("=" * 60)
    print("Example 1: Expanding Window CV")
    print("=" * 60)
    
    # Create sample data
    np.random.seed(2025)
    n_samples = 100
    X = np.random.randn(n_samples, 5)
    y = np.random.randn(n_samples)
    
    # Create expanding window CV
    cv = ExpandingWindowCV(n_splits=5)
    
    print(f"Data: {n_samples} samples")
    print(f"CV Strategy: Expanding Window, {cv.n_splits} splits\n")
    
    print("Splits:")
    print("-" * 50)
    for split in cv.split(X):
        print(f"Fold {split.fold_id}: "
              f"Train [{split.train_start}:{split.train_end}] ({len(split.train_indices)} samples), "
              f"Test [{split.test_start}:{split.test_end}] ({len(split.test_indices)} samples)")


def example_sliding_window():
    """Demonstrate sliding window cross-validation."""
    print("\n" + "=" * 60)
    print("Example 2: Sliding Window CV")
    print("=" * 60)
    
    # Create sample data
    np.random.seed(2025)
    n_samples = 100
    X = np.random.randn(n_samples, 5)
    
    # Create sliding window CV with fixed train size
    cv = SlidingWindowCV(n_splits=4, train_size=30, test_size=15)
    
    print(f"Data: {n_samples} samples")
    print(f"CV Strategy: Sliding Window, train_size=30, test_size=15\n")
    
    print("Splits:")
    print("-" * 50)
    for split in cv.split(X):
        print(f"Fold {split.fold_id}: "
              f"Train [{split.train_start}:{split.train_end}] ({len(split.train_indices)} samples), "
              f"Test [{split.test_start}:{split.test_end}] ({len(split.test_indices)} samples)")


def example_with_gap():
    """Demonstrate CV with gap between train and test."""
    print("\n" + "=" * 60)
    print("Example 3: CV with Gap (Avoid Data Leakage)")
    print("=" * 60)
    
    # Create sample data
    np.random.seed(2025)
    n_samples = 100
    X = np.random.randn(n_samples, 5)
    
    # Create CV with gap to avoid data leakage
    cv = ExpandingWindowCV(n_splits=4, gap=5)
    
    print(f"Data: {n_samples} samples")
    print(f"CV Strategy: Expanding Window with gap=5\n")
    
    print("Splits (note the gap between train_end and test_start):")
    print("-" * 60)
    for split in cv.split(X):
        gap_size = split.test_start - split.train_end - 1
        print(f"Fold {split.fold_id}: "
              f"Train [{split.train_start}:{split.train_end}], "
              f"Gap={gap_size}, "
              f"Test [{split.test_start}:{split.test_end}]")


def example_factory_function():
    """Use the create_cv factory function."""
    print("\n" + "=" * 60)
    print("Example 4: Using create_cv Factory")
    print("=" * 60)
    
    # Create sample data
    X = np.random.randn(100, 5)
    
    # Create CV using factory function
    cv_expanding = create_cv('expanding', n_splits=3)
    cv_sliding = create_cv('sliding', n_splits=3, train_size=30)
    
    print("Expanding CV splits:")
    for split in cv_expanding.split(X):
        print(f"  Fold {split.fold_id}: Train {len(split.train_indices)}, Test {len(split.test_indices)}")
    
    print("\nSliding CV splits:")
    for split in cv_sliding.split(X):
        print(f"  Fold {split.fold_id}: Train {len(split.train_indices)}, Test {len(split.test_indices)}")


def example_model_validation():
    """Complete example: validate a model using time series CV."""
    print("\n" + "=" * 60)
    print("Example 5: Model Validation with Time Series CV")
    print("=" * 60)
    
    from sklearn.linear_model import Ridge
    from quantlab.strategy_lab.validation import MetricsCalculator
    
    # Create sample time series data
    np.random.seed(2025)
    n_samples = 200
    
    # Features with some autocorrelation
    X = pd.DataFrame({
        'feature_1': np.random.randn(n_samples).cumsum(),
        'feature_2': np.random.randn(n_samples).cumsum(),
        'feature_3': np.random.randn(n_samples),
    })
    
    # Target
    y = pd.Series(0.3 * X['feature_1'] + 0.2 * X['feature_2'] + np.random.randn(n_samples) * 0.5)
    
    # Create CV with gap to avoid leakage
    cv = ExpandingWindowCV(n_splits=5, gap=1)
    
    print(f"Validating Ridge regression with {cv.n_splits}-fold time series CV\n")
    
    fold_metrics = []
    for split in cv.split(X):
        # Split data
        X_train = X.iloc[split.train_indices]
        X_test = X.iloc[split.test_indices]
        y_train = y.iloc[split.train_indices]
        y_test = y.iloc[split.test_indices]
        
        # Train model
        model = Ridge(alpha=1.0)
        model.fit(X_train, y_train)
        
        # Predict
        y_pred = model.predict(X_test)
        
        # Compute metrics
        metrics = MetricsCalculator.compute_regression_metrics(y_test, y_pred)
        fold_metrics.append({
            'fold': split.fold_id,
            'r2': metrics.r2,
            'rmse': metrics.rmse,
        })
        
        print(f"Fold {split.fold_id}: R²={metrics.r2:.4f}, RMSE={metrics.rmse:.4f}")
    
    # Summary
    avg_r2 = np.mean([m['r2'] for m in fold_metrics])
    avg_rmse = np.mean([m['rmse'] for m in fold_metrics])
    print(f"\nAverage: R²={avg_r2:.4f}, RMSE={avg_rmse:.4f}")


if __name__ == '__main__':
    example_expanding_window()
    example_sliding_window()
    example_with_gap()
    example_factory_function()
    example_model_validation()
