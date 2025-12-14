# -*- coding: utf-8 -*-
"""
Property-based tests for PanelBuilder.

Tests cover:
- Property 1: Panel Structure Validity (Requirements 1.1, 1.5)
- Property 4: Index-Specific Feature Mapping (Requirements 1.4)
- Property 11: One-Hot Encoding Correctness (Requirements 3.1)
"""

from __future__ import annotations

from typing import Dict, List, Optional

import pandas as pd
import numpy as np
import pytest
from hypothesis import given, settings, assume, HealthCheck
from hypothesis import strategies as st

from quantlab.strategy_lab.experiment.multi_index_timing.features import PanelBuilder


# =============================================================================
# Hypothesis Strategies
# =============================================================================

def generate_market_features(
    n_rows: int,
    n_cols: int,
    start_date: str = '2020-01-01'
) -> pd.DataFrame:
    """Generate market features DataFrame for testing.
    
    Parameters
    ----------
    n_rows : int
        Number of rows (trading days)
    n_cols : int
        Number of feature columns
    start_date : str
        Start date for the DatetimeIndex
        
    Returns
    -------
    pd.DataFrame
        Generated DataFrame with DatetimeIndex
    """
    dates = pd.date_range(start=start_date, periods=n_rows, freq='D')
    data = np.random.randn(n_rows, n_cols)
    columns = [f'market_feat_{i}' for i in range(n_cols)]
    return pd.DataFrame(data, index=dates, columns=columns)


def generate_index_features(
    n_rows: int,
    n_cols: int,
    index_id: str,
    start_date: str = '2020-01-01'
) -> pd.DataFrame:
    """Generate index-specific features DataFrame for testing.
    
    Parameters
    ----------
    n_rows : int
        Number of rows (trading days)
    n_cols : int
        Number of feature columns
    index_id : str
        Index identifier (e.g., 'HS300')
    start_date : str
        Start date for the DatetimeIndex
        
    Returns
    -------
    pd.DataFrame
        Generated DataFrame with DatetimeIndex
    """
    dates = pd.date_range(start=start_date, periods=n_rows, freq='D')
    data = np.random.randn(n_rows, n_cols)
    columns = [f'{index_id}_feat_{i}' for i in range(n_cols)]
    return pd.DataFrame(data, index=dates, columns=columns)


@st.composite
def market_features_strategy(draw, min_rows: int = 20, max_rows: int = 100):
    """Generate market features for testing."""
    n_rows = draw(st.integers(min_value=min_rows, max_value=max_rows))
    n_cols = draw(st.integers(min_value=1, max_value=10))
    return generate_market_features(n_rows, n_cols)


@st.composite
def index_features_strategy(draw, min_rows: int = 20, max_rows: int = 100):
    """Generate index-specific features dict for testing.
    
    Generates features for all 5 indices with the same date range.
    """
    n_rows = draw(st.integers(min_value=min_rows, max_value=max_rows))
    n_cols = draw(st.integers(min_value=1, max_value=5))
    
    index_features = {}
    for index_id in PanelBuilder.INDEX_SET:
        index_features[index_id] = generate_index_features(
            n_rows, n_cols, index_id
        )
    
    return index_features


@st.composite
def panel_input_strategy(draw, min_rows: int = 20, max_rows: int = 100):
    """Generate both market and index features for testing."""
    n_rows = draw(st.integers(min_value=min_rows, max_value=max_rows))
    market_cols = draw(st.integers(min_value=1, max_value=10))
    index_cols = draw(st.integers(min_value=0, max_value=5))
    
    market_features = generate_market_features(n_rows, market_cols)
    
    index_features = {}
    if index_cols > 0:
        for index_id in PanelBuilder.INDEX_SET:
            index_features[index_id] = generate_index_features(
                n_rows, index_cols, index_id
            )
    
    return market_features, index_features


# =============================================================================
# Property 1: Panel Structure Validity
# =============================================================================

class TestPanelStructureValidity:
    """
    **Feature: multi-index-timing, Property 1: Panel Structure Validity**
    **Validates: Requirements 1.1, 1.5**
    
    For any valid input data from DataRegistry, the output DataFrame SHALL 
    have a MultiIndex with exactly two levels (trade_date, index_id), and 
    grouping by trade_date SHALL yield exactly 5 rows (one per index in Index_Set).
    """
    
    @given(inputs=panel_input_strategy(min_rows=20, max_rows=100))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_multiindex_has_two_levels(self, inputs):
        """
        **Feature: multi-index-timing, Property 1: Panel Structure Validity**
        **Validates: Requirements 1.1**
        
        The output DataFrame SHALL have a MultiIndex with exactly two levels.
        """
        market_features, index_features = inputs
        
        builder = PanelBuilder()
        panel = builder.build_panel(market_features, index_features)
        
        # Verify MultiIndex with 2 levels
        assert isinstance(panel.index, pd.MultiIndex), \
            "Panel index should be MultiIndex"
        assert panel.index.nlevels == 2, \
            f"Panel should have 2 index levels, got {panel.index.nlevels}"
    
    @given(inputs=panel_input_strategy(min_rows=20, max_rows=100))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_multiindex_level_names(self, inputs):
        """
        **Feature: multi-index-timing, Property 1: Panel Structure Validity**
        **Validates: Requirements 1.1**
        
        The MultiIndex levels SHALL be named 'trade_date' and 'index_id'.
        """
        market_features, index_features = inputs
        
        builder = PanelBuilder()
        panel = builder.build_panel(market_features, index_features)
        
        # Verify level names
        assert panel.index.names[0] == 'trade_date', \
            f"First level should be 'trade_date', got {panel.index.names[0]}"
        assert panel.index.names[1] == 'index_id', \
            f"Second level should be 'index_id', got {panel.index.names[1]}"
    
    @given(inputs=panel_input_strategy(min_rows=20, max_rows=100))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_each_date_has_five_indices(self, inputs):
        """
        **Feature: multi-index-timing, Property 1: Panel Structure Validity**
        **Validates: Requirements 1.5**
        
        Grouping by trade_date SHALL yield exactly 5 rows (one per index).
        """
        market_features, index_features = inputs
        
        builder = PanelBuilder()
        panel = builder.build_panel(market_features, index_features)
        
        # Group by trade_date and count
        date_counts = panel.groupby(level='trade_date').size()
        
        # Each date should have exactly 5 rows
        assert (date_counts == 5).all(), \
            f"Each date should have 5 rows, got counts: {date_counts.unique()}"
    
    @given(inputs=panel_input_strategy(min_rows=20, max_rows=100))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_all_indices_present(self, inputs):
        """
        **Feature: multi-index-timing, Property 1: Panel Structure Validity**
        **Validates: Requirements 1.5**
        
        All 5 indices in INDEX_SET SHALL be present in the panel.
        """
        market_features, index_features = inputs
        
        builder = PanelBuilder()
        panel = builder.build_panel(market_features, index_features)
        
        # Get unique index_ids
        unique_indices = panel.index.get_level_values('index_id').unique()
        
        # Verify all indices are present
        assert set(unique_indices) == set(PanelBuilder.INDEX_SET), \
            f"Expected indices {set(PanelBuilder.INDEX_SET)}, got {set(unique_indices)}"
    
    @given(inputs=panel_input_strategy(min_rows=20, max_rows=100))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_panel_is_sorted(self, inputs):
        """
        **Feature: multi-index-timing, Property 1: Panel Structure Validity**
        **Validates: Requirements 1.1**
        
        The panel SHALL be sorted by (trade_date, index_id).
        """
        market_features, index_features = inputs
        
        builder = PanelBuilder()
        panel = builder.build_panel(market_features, index_features)
        
        # Verify index is sorted
        assert panel.index.is_monotonic_increasing, \
            "Panel index should be sorted"


# =============================================================================
# Property 4: Index-Specific Feature Mapping
# =============================================================================

class TestIndexSpecificFeatureMapping:
    """
    **Feature: multi-index-timing, Property 4: Index-Specific Feature Mapping**
    **Validates: Requirements 1.4**
    
    For any index-specific feature column (e.g., prefixed with index code), 
    the non-NaN values SHALL only appear in rows where index_id matches 
    the feature's target index.
    """
    
    @given(inputs=panel_input_strategy(min_rows=20, max_rows=100))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_index_features_mapped_correctly(self, inputs):
        """
        **Feature: multi-index-timing, Property 4: Index-Specific Feature Mapping**
        **Validates: Requirements 1.4**
        
        Index-specific features SHALL be mapped to the correct index_id rows.
        """
        market_features, index_features = inputs
        
        # Skip if no index features
        if not index_features:
            return
        
        builder = PanelBuilder()
        panel = builder.build_panel(market_features, index_features)
        
        # For each index, verify its features are present in its rows
        for index_id in PanelBuilder.INDEX_SET:
            if index_id not in index_features:
                continue
            
            idx_df = index_features[index_id]
            idx_cols = idx_df.columns.tolist()
            
            # Get rows for this index
            idx_rows = panel.xs(index_id, level='index_id')
            
            # Verify index-specific columns exist and have values
            for col in idx_cols:
                assert col in panel.columns, \
                    f"Index feature column '{col}' not found in panel"
                
                # Values should be present for this index
                assert not idx_rows[col].isna().all(), \
                    f"Column '{col}' should have values for index '{index_id}'"
    
    @given(inputs=panel_input_strategy(min_rows=20, max_rows=100))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_market_features_shared_across_indices(self, inputs):
        """
        **Feature: multi-index-timing, Property 4: Index-Specific Feature Mapping**
        **Validates: Requirements 1.4**
        
        Market features SHALL be shared across all indices (same values for same date).
        """
        market_features, index_features = inputs
        
        builder = PanelBuilder()
        panel = builder.build_panel(market_features, index_features)
        
        market_cols = market_features.columns.tolist()
        
        # For each date, all indices should have the same market feature values
        for date in panel.index.get_level_values('trade_date').unique()[:10]:  # Sample 10 dates
            date_rows = panel.loc[date]
            
            for col in market_cols:
                if col in panel.columns:
                    values = date_rows[col].values
                    # All values should be the same for market features
                    assert len(set(values)) == 1, \
                        f"Market feature '{col}' should have same value across indices on {date}"


# =============================================================================
# Property 11: One-Hot Encoding Correctness
# =============================================================================

class TestOneHotEncodingCorrectness:
    """
    **Feature: multi-index-timing, Property 11: One-Hot Encoding Correctness**
    **Validates: Requirements 3.1**
    
    For any row in the feature matrix, the 5 one-hot columns (is_HS300, 
    is_ZZ500, is_ZZ1000, is_CYB, is_ZZQZ) SHALL sum to exactly 1, and 
    the column with value 1 SHALL match the row's index_id.
    """
    
    @given(inputs=panel_input_strategy(min_rows=20, max_rows=100))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_onehot_columns_exist(self, inputs):
        """
        **Feature: multi-index-timing, Property 11: One-Hot Encoding Correctness**
        **Validates: Requirements 3.1**
        
        All 5 one-hot columns SHALL exist in the panel.
        """
        market_features, index_features = inputs
        
        builder = PanelBuilder()
        panel = builder.build_panel(market_features, index_features)
        
        # Verify all one-hot columns exist
        expected_cols = [f'is_{idx}' for idx in PanelBuilder.INDEX_SET]
        for col in expected_cols:
            assert col in panel.columns, \
                f"One-hot column '{col}' not found in panel"
    
    @given(inputs=panel_input_strategy(min_rows=20, max_rows=100))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_onehot_sum_equals_one(self, inputs):
        """
        **Feature: multi-index-timing, Property 11: One-Hot Encoding Correctness**
        **Validates: Requirements 3.1**
        
        The 5 one-hot columns SHALL sum to exactly 1 for each row.
        """
        market_features, index_features = inputs
        
        builder = PanelBuilder()
        panel = builder.build_panel(market_features, index_features)
        
        # Get one-hot columns
        onehot_cols = [f'is_{idx}' for idx in PanelBuilder.INDEX_SET]
        onehot_sum = panel[onehot_cols].sum(axis=1)
        
        # Each row should sum to 1
        assert (onehot_sum == 1).all(), \
            f"One-hot columns should sum to 1, got sums: {onehot_sum.unique()}"
    
    @given(inputs=panel_input_strategy(min_rows=20, max_rows=100))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_onehot_matches_index_id(self, inputs):
        """
        **Feature: multi-index-timing, Property 11: One-Hot Encoding Correctness**
        **Validates: Requirements 3.1**
        
        The column with value 1 SHALL match the row's index_id.
        """
        market_features, index_features = inputs
        
        builder = PanelBuilder()
        panel = builder.build_panel(market_features, index_features)
        
        # For each index, verify the correct one-hot column is 1
        for index_id in PanelBuilder.INDEX_SET:
            idx_rows = panel.xs(index_id, level='index_id')
            onehot_col = f'is_{index_id}'
            
            # This index's one-hot column should be 1
            assert (idx_rows[onehot_col] == 1).all(), \
                f"Column '{onehot_col}' should be 1 for index '{index_id}'"
            
            # Other one-hot columns should be 0
            other_cols = [f'is_{idx}' for idx in PanelBuilder.INDEX_SET if idx != index_id]
            for col in other_cols:
                assert (idx_rows[col] == 0).all(), \
                    f"Column '{col}' should be 0 for index '{index_id}'"
    
    @given(inputs=panel_input_strategy(min_rows=20, max_rows=100))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_onehot_values_are_binary(self, inputs):
        """
        **Feature: multi-index-timing, Property 11: One-Hot Encoding Correctness**
        **Validates: Requirements 3.1**
        
        One-hot column values SHALL be either 0 or 1.
        """
        market_features, index_features = inputs
        
        builder = PanelBuilder()
        panel = builder.build_panel(market_features, index_features)
        
        # Get one-hot columns
        onehot_cols = [f'is_{idx}' for idx in PanelBuilder.INDEX_SET]
        
        for col in onehot_cols:
            unique_values = panel[col].unique()
            assert set(unique_values).issubset({0, 1}), \
                f"One-hot column '{col}' should only contain 0 or 1, got {unique_values}"


# =============================================================================
# Edge Cases and Error Handling
# =============================================================================

class TestPanelBuilderEdgeCases:
    """Tests for edge cases and error handling."""
    
    def test_empty_market_features_raises_error(self):
        """Empty market features SHALL raise ValueError."""
        market_features = pd.DataFrame()
        
        builder = PanelBuilder()
        
        with pytest.raises(ValueError, match="No common trading dates"):
            builder.build_panel(market_features)
    
    def test_no_index_features_works(self):
        """Panel can be built with only market features."""
        market_features = generate_market_features(50, 5)
        
        builder = PanelBuilder()
        panel = builder.build_panel(market_features)
        
        # Should have 50 dates * 5 indices = 250 rows
        assert len(panel) == 50 * 5
    
    def test_partial_index_features_works(self):
        """Panel can be built with features for only some indices."""
        market_features = generate_market_features(50, 5)
        
        # Only provide features for 2 indices
        index_features = {
            'HS300': generate_index_features(50, 3, 'HS300'),
            'ZZ500': generate_index_features(50, 3, 'ZZ500'),
        }
        
        builder = PanelBuilder()
        panel = builder.build_panel(market_features, index_features)
        
        # Should still have all 5 indices
        unique_indices = panel.index.get_level_values('index_id').unique()
        assert len(unique_indices) == 5
    
    def test_misaligned_dates_uses_inner_join(self):
        """Misaligned dates SHALL use inner join."""
        # Market features: 50 days starting 2020-01-01
        market_features = generate_market_features(50, 5, '2020-01-01')
        
        # Index features: 40 days starting 2020-01-10 (10 days later)
        index_features = {
            'HS300': generate_index_features(40, 3, 'HS300', '2020-01-10'),
        }
        
        builder = PanelBuilder()
        panel = builder.build_panel(market_features, index_features)
        
        # Should only have 40 common dates (inner join)
        unique_dates = panel.index.get_level_values('trade_date').unique()
        assert len(unique_dates) == 40


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
