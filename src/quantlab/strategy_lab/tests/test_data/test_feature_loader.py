# -*- coding: utf-8 -*-
"""
Tests for FeatureLoader.

Tests cover:
- Feature loading from registry
- Missing value filtering
- Feature alignment

Requirements: 1.2, 1.3, 7.1, 7.3
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings, assume, HealthCheck
from hypothesis import strategies as st


# =============================================================================
# Mock DataRegistry for Testing
# =============================================================================

class MockDataRegistry:
    """Mock DataRegistry for property-based testing."""
    
    def __init__(self, datasets: Dict[str, pd.DataFrame]):
        self._datasets = datasets
    
    def list_datasets(self) -> List[str]:
        return list(self._datasets.keys())
    
    def get(
        self,
        name: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        columns: Optional[List[str]] = None,
        force_reload: bool = False,
    ) -> pd.DataFrame:
        if name not in self._datasets:
            raise KeyError(f"Unknown dataset: '{name}'")
        
        df = self._datasets[name].copy()
        
        if start_date:
            df = df[df.index >= start_date]
        if end_date:
            df = df[df.index <= end_date]
        if columns:
            existing = [c for c in columns if c in df.columns]
            df = df[existing]
        
        return df


# =============================================================================
# Hypothesis Strategies
# =============================================================================

def generate_feature_dataframe(
    n_rows: int,
    n_cols: int,
    missing_rate: float = 0.0,
    col_prefix: str = 'feat'
) -> pd.DataFrame:
    """Generate a feature DataFrame for testing."""
    dates = pd.date_range(start='2020-01-01', periods=n_rows, freq='D')
    data = np.random.randn(n_rows, n_cols)
    
    if missing_rate > 0:
        mask = np.random.random((n_rows, n_cols)) < missing_rate
        data[mask] = np.nan
    
    columns = [f'{col_prefix}_{i}' for i in range(n_cols)]
    return pd.DataFrame(data, index=dates, columns=columns)


@st.composite
def dataset_dict_strategy(draw, min_datasets: int = 1, max_datasets: int = 5):
    """Generate a dictionary of datasets for testing."""
    n_datasets = draw(st.integers(min_value=min_datasets, max_value=max_datasets))
    n_rows = draw(st.integers(min_value=20, max_value=100))
    
    datasets = {}
    for i in range(n_datasets):
        n_cols = draw(st.integers(min_value=1, max_value=10))
        missing_rate = draw(st.floats(min_value=0.0, max_value=0.2))
        
        df = generate_feature_dataframe(
            n_rows=n_rows,
            n_cols=n_cols,
            missing_rate=missing_rate,
            col_prefix=f'ds{i}'
        )
        datasets[f'dataset_{i}'] = df
    
    return datasets


# =============================================================================
# Property Tests
# =============================================================================

class TestFeatureLoadingCompleteness:
    """Tests for feature loading completeness."""
    
    @given(datasets=dataset_dict_strategy(min_datasets=1, max_datasets=5))
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_loads_all_available_datasets(self, datasets):
        """For any DataRegistry with N datasets, FeatureLoader loads exactly N."""
        from quantlab.strategy_lab.experiment.multi_index_timing.features import FeatureLoader
        
        registry = MockDataRegistry(datasets)
        
        config = {
            'exclude_datasets': [],
            'missing_col_threshold': 0.3,
            'missing_row_threshold': 0.5,
        }
        loader = FeatureLoader(config)
        
        features = loader.load_all_features(registry=registry)
        
        loaded = loader.get_loaded_datasets()
        assert len(loaded) == len(datasets)


class TestFeatureAlignmentConsistency:
    """Tests for feature alignment consistency."""
    
    @given(datasets=dataset_dict_strategy(min_datasets=2, max_datasets=4))
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_merged_dates_are_unique(self, datasets):
        """Merged dataset should have unique dates."""
        from quantlab.strategy_lab.experiment.multi_index_timing.features import FeatureLoader
        
        registry = MockDataRegistry(datasets)
        
        config = {
            'exclude_datasets': [],
            'missing_col_threshold': 0.3,
            'missing_row_threshold': 0.5,
        }
        loader = FeatureLoader(config)
        
        features = loader.load_all_features(registry=registry)
        
        assert not features.index.duplicated().any()
    
    @given(datasets=dataset_dict_strategy(min_datasets=2, max_datasets=4))
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_index_is_sorted(self, datasets):
        """Merged dataset index should be sorted."""
        from quantlab.strategy_lab.experiment.multi_index_timing.features import FeatureLoader
        
        registry = MockDataRegistry(datasets)
        
        config = {
            'exclude_datasets': [],
            'missing_col_threshold': 0.3,
            'missing_row_threshold': 0.5,
        }
        loader = FeatureLoader(config)
        
        features = loader.load_all_features(registry=registry)
        
        assert features.index.is_monotonic_increasing


class TestMissingValueFiltering:
    """Tests for missing value filtering."""
    
    def test_high_missing_columns_filtered(self):
        """Columns with high missing rate should be filtered."""
        from quantlab.strategy_lab.experiment.multi_index_timing.features import FeatureLoader
        
        dates = pd.date_range(start='2020-01-01', periods=100, freq='D')
        data = {
            'good_col': np.random.randn(100),
            'bad_col': [np.nan] * 50 + list(np.random.randn(50)),
        }
        df = pd.DataFrame(data, index=dates)
        
        registry = MockDataRegistry({'test': df})
        
        config = {
            'exclude_datasets': [],
            'missing_col_threshold': 0.3,
            'missing_row_threshold': 0.5,
        }
        loader = FeatureLoader(config)
        
        features = loader.load_all_features(registry=registry)
        
        assert 'good_col' in features.columns
        assert 'bad_col' not in features.columns


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
