# -*- coding: utf-8 -*-
"""
Example: Using Transform Functions

This example demonstrates how to use the transform functions
from the data layer for feature engineering.
"""

import pandas as pd
import numpy as np

from quantlab.strategy_lab.data import (
    rolling_zscore,
    rolling_percentile,
    rolling_sum,
    zscore,
    minmax_scale,
    quantile_bins,
)


def example_rolling_transforms():
    """Demonstrate rolling transform functions."""
    print("=" * 60)
    print("Example 1: Rolling Transforms")
    print("=" * 60)
    
    # Create sample time series
    np.random.seed(2025)
    dates = pd.date_range('2020-01-01', periods=100, freq='D')
    series = pd.Series(
        100 + np.random.randn(100).cumsum(),
        index=dates,
        name='price'
    )
    
    print(f"Original series (first 10):\n{series.head(10)}\n")
    
    # Rolling z-score (standardize within rolling window)
    zscore_20 = rolling_zscore(series, window=20)
    print(f"Rolling Z-Score (window=20):\n{zscore_20.dropna().head(10)}\n")
    
    # Rolling percentile (rank within rolling window)
    pct_20 = rolling_percentile(series, window=20)
    print(f"Rolling Percentile (window=20):\n{pct_20.dropna().head(10)}\n")
    
    # Rolling sum
    sum_5 = rolling_sum(series, window=5)
    print(f"Rolling Sum (window=5):\n{sum_5.dropna().head(10)}\n")


def example_static_transforms():
    """Demonstrate static transform functions."""
    print("\n" + "=" * 60)
    print("Example 2: Static Transforms")
    print("=" * 60)
    
    # Create sample data
    np.random.seed(2025)
    data = np.random.randn(50) * 10 + 50  # Mean ~50, std ~10
    series = pd.Series(data, name='values')
    
    print(f"Original data stats:")
    print(f"  Mean: {series.mean():.2f}")
    print(f"  Std:  {series.std():.2f}")
    print(f"  Min:  {series.min():.2f}")
    print(f"  Max:  {series.max():.2f}\n")
    
    # Z-score normalization
    z_normalized = zscore(series)
    print(f"Z-Score Normalized:")
    print(f"  Mean: {z_normalized.mean():.4f}")
    print(f"  Std:  {z_normalized.std():.4f}\n")
    
    # Min-max scaling
    mm_scaled = minmax_scale(series)
    print(f"Min-Max Scaled:")
    print(f"  Min: {mm_scaled.min():.4f}")
    print(f"  Max: {mm_scaled.max():.4f}\n")


def example_quantile_binning():
    """Demonstrate quantile binning."""
    print("\n" + "=" * 60)
    print("Example 3: Quantile Binning")
    print("=" * 60)
    
    # Create sample data
    np.random.seed(2025)
    data = np.random.randn(100)
    series = pd.Series(data, name='values')
    
    # Bin into 5 quantiles
    bins = quantile_bins(series, n_bins=5)
    
    print(f"Quantile Bins (5 bins):")
    print(f"  Value counts:\n{bins.value_counts().sort_index()}\n")
    
    # Show mapping
    df = pd.DataFrame({'original': series, 'bin': bins})
    print(f"Sample mapping (first 10):\n{df.head(10)}")


def example_dataframe_transforms():
    """Apply transforms to DataFrame columns."""
    print("\n" + "=" * 60)
    print("Example 4: DataFrame Column Transforms")
    print("=" * 60)
    
    # Create sample DataFrame
    np.random.seed(2025)
    dates = pd.date_range('2020-01-01', periods=50, freq='D')
    df = pd.DataFrame({
        'date': dates,
        'price': 100 + np.random.randn(50).cumsum(),
        'volume': np.random.randint(1000, 10000, 50),
        'volatility': np.abs(np.random.randn(50)) * 0.02,
    })
    df.set_index('date', inplace=True)
    
    # Apply transforms to create new features
    df['price_zscore_20'] = rolling_zscore(df['price'], window=20)
    df['volume_pct_10'] = rolling_percentile(df['volume'], window=10)
    df['vol_normalized'] = zscore(df['volatility'])
    
    print(f"DataFrame with transformed features:\n{df.dropna().head(10)}")


if __name__ == '__main__':
    example_rolling_transforms()
    example_static_transforms()
    example_quantile_binning()
    example_dataframe_transforms()
