# -*- coding: utf-8 -*-
"""
Example: Using FeatureBuilder

This example demonstrates how to use FeatureBuilder to construct
features and labels from a DataFrame for model training.
"""

import pandas as pd
import numpy as np

from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig


def example_basic_usage():
    """Basic usage of FeatureBuilder with label column."""
    print("=" * 60)
    print("Example 1: Basic FeatureBuilder Usage")
    print("=" * 60)
    
    # Create sample data
    np.random.seed(2025)
    dates = pd.date_range('2020-01-01', periods=100, freq='D')
    df = pd.DataFrame({
        'date': dates,
        'feature_1': np.random.randn(100).cumsum(),
        'feature_2': np.random.randn(100).cumsum(),
        'feature_3': np.random.randn(100).cumsum(),
        'return': np.random.randn(100) * 0.02,  # Daily returns
    })
    df.set_index('date', inplace=True)
    
    # Define feature columns
    feature_cols = ['feature_1', 'feature_2', 'feature_3']
    
    # Configure label: use 'return' column shifted by 1 day (predict next day return)
    label_config = LabelConfig(
        label_col='return',
        horizon=1,  # Look ahead 1 period
    )
    
    # Create FeatureBuilder
    builder = FeatureBuilder(
        feature_cols=feature_cols,
        label_config=label_config,
        dropna=True,
    )
    
    # Build features and labels
    X, y = builder.build(df)
    
    print(f"Input DataFrame shape: {df.shape}")
    print(f"Feature matrix X shape: {X.shape}")
    print(f"Label vector y shape: {y.shape}")
    print(f"\nFirst 5 rows of X:\n{X.head()}")
    print(f"\nFirst 5 values of y:\n{y.head()}")


def example_custom_label_function():
    """Using a custom label function."""
    print("\n" + "=" * 60)
    print("Example 2: Custom Label Function")
    print("=" * 60)
    
    # Create sample data
    np.random.seed(2025)
    dates = pd.date_range('2020-01-01', periods=100, freq='D')
    df = pd.DataFrame({
        'date': dates,
        'close': 100 + np.random.randn(100).cumsum(),
        'volume': np.random.randint(1000, 10000, 100),
        'volatility': np.abs(np.random.randn(100)) * 0.02,
    })
    df.set_index('date', inplace=True)
    
    # Custom label function: binary classification (up/down)
    def binary_return_label(data: pd.DataFrame) -> pd.Series:
        """Create binary label: 1 if next day return > 0, else 0."""
        returns = data['close'].pct_change().shift(-1)
        return (returns > 0).astype(int)
    
    # Configure with custom function
    label_config = LabelConfig(
        label_fn=binary_return_label,
    )
    
    # Create builder
    builder = FeatureBuilder(
        feature_cols=['close', 'volume', 'volatility'],
        label_config=label_config,
        dropna=True,
    )
    
    X, y = builder.build(df)
    
    print(f"Feature matrix X shape: {X.shape}")
    print(f"Label distribution:\n{y.value_counts()}")


def example_latest_features():
    """Get latest features for inference."""
    print("\n" + "=" * 60)
    print("Example 3: Get Latest Features for Inference")
    print("=" * 60)
    
    # Create sample data
    np.random.seed(2025)
    dates = pd.date_range('2020-01-01', periods=100, freq='D')
    df = pd.DataFrame({
        'date': dates,
        'feature_1': np.random.randn(100).cumsum(),
        'feature_2': np.random.randn(100).cumsum(),
        'return': np.random.randn(100) * 0.02,
    })
    df.set_index('date', inplace=True)
    
    # Create builder
    builder = FeatureBuilder(
        feature_cols=['feature_1', 'feature_2'],
        label_config=LabelConfig(label_col='return', horizon=1),
    )
    
    # Get latest features (for making predictions on new data)
    latest = builder.latest_features(df)
    
    print(f"Latest features for inference:\n{latest}")
    print(f"\nThis can be used with model.predict(latest)")


if __name__ == '__main__':
    example_basic_usage()
    example_custom_label_function()
    example_latest_features()
