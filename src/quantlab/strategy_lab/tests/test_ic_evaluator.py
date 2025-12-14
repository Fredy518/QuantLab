# -*- coding: utf-8 -*-
"""
Property-based tests for ICEvaluator.

Tests cover:
- Property 6: Cross-Sectional IC Computation (Requirements 3.1, 3.2)
- Property 7: IC Statistics Completeness (Requirements 3.4, 3.6, 3.7)
- Property 8: Rolling IC/IR Computation (Requirements 3.3, 3.5)
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings, assume, HealthCheck
from hypothesis import strategies as st
from scipy import stats as scipy_stats

from quantlab.strategy_lab.experiment.factor_combination.ic_evaluator import ICEvaluator, ICStats


# =============================================================================
# Hypothesis Strategies
# =============================================================================

@st.composite
def multiindex_data_strategy(
    draw,
    min_dates: int = 10,
    max_dates: int = 50,
    min_assets: int = 5,
    max_assets: int = 20,
):
    """Generate MultiIndex (trade_date, index_id) data."""
    n_dates = draw(st.integers(min_value=min_dates, max_value=max_dates))
    n_assets = draw(st.integers(min_value=min_assets, max_value=max_assets))
    
    # Generate dates
    dates = pd.date_range('2020-01-01', periods=n_dates, freq='D')
    
    # Generate asset IDs
    asset_ids = [f'asset_{i}' for i in range(n_assets)]
    
    # Create MultiIndex
    index = pd.MultiIndex.from_product(
        [dates, asset_ids],
        names=['trade_date', 'index_id']
    )
    
    return index, dates, asset_ids


@st.composite
def factor_and_returns_strategy(
    draw,
    min_dates: int = 10,
    max_dates: int = 50,
    min_assets: int = 5,
    max_assets: int = 20,
    correlation: float = 0.3,
):
    """Generate factor values and forward returns with optional correlation."""
    index, dates, asset_ids = draw(
        multiindex_data_strategy(
            min_dates=min_dates,
            max_dates=max_dates,
            min_assets=min_assets,
            max_assets=max_assets,
        )
    )
    
    # Generate factor values
    factor_values = pd.Series(
        np.random.normal(0, 1, len(index)),
        index=index,
        name='factor'
    )
    
    # Generate forward returns with correlation to factor
    forward_returns = pd.Series(
        correlation * factor_values.values + np.random.normal(0, 1 - correlation, len(index)),
        index=index,
        name='forward_return'
    )
    
    return factor_values, forward_returns, dates, asset_ids


# =============================================================================
# Property 6: Cross-Sectional IC Computation
# =============================================================================

class TestCrossSectionalICComputation:
    """
    **Feature: factor-combination-lab, Property 6: Cross-Sectional IC Computation**
    **Validates: Requirements 3.1, 3.2**
    
    For any factor values and forward returns with MultiIndex (trade_date, index_id),
    the ICEvaluator SHALL compute Spearman correlation per trade_date across all
    index_id, using forward returns identical to LabelGenerator's regression labels.
    """
    
    @given(data=factor_and_returns_strategy())
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_ic_computed_per_trade_date(self, data):
        """
        **Feature: factor-combination-lab, Property 6: Cross-Sectional IC Computation**
        **Validates: Requirements 3.1, 3.2**
        
        IC SHALL be computed separately for each trade_date.
        """
        factor_values, forward_returns, dates, asset_ids = data
        
        evaluator = ICEvaluator()
        ic_series = evaluator.compute_cross_sectional_ic(factor_values, forward_returns)
        
        # Verify IC is computed for each date
        assert len(ic_series) > 0, "IC series should not be empty"
        assert ic_series.index.name == 'trade_date'
        
        # Verify each IC is between -1 and 1 (Spearman correlation bounds)
        assert (ic_series >= -1.0).all() or ic_series.isna().all()
        assert (ic_series <= 1.0).all() or ic_series.isna().all()
    
    @given(data=factor_and_returns_strategy())
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_ic_uses_index_intersection(self, data):
        """
        **Feature: factor-combination-lab, Property 6: Cross-Sectional IC Computation**
        **Validates: Requirements 3.1, 3.2**
        
        IC computation SHALL use index intersection of factor_values and forward_returns.
        """
        factor_values, forward_returns, dates, asset_ids = data
        
        # Remove some indices from forward_returns to create mismatch
        mask = np.random.random(len(forward_returns)) > 0.3
        forward_returns_subset = forward_returns[mask]
        
        evaluator = ICEvaluator()
        ic_series = evaluator.compute_cross_sectional_ic(factor_values, forward_returns_subset)
        
        # Should still compute IC for dates with sufficient data
        assert len(ic_series) > 0
    
    @given(data=factor_and_returns_strategy())
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_ic_filters_nan_per_date(self, data):
        """
        **Feature: factor-combination-lab, Property 6: Cross-Sectional IC Computation**
        **Validates: Requirements 3.1, 3.2**
        
        NaN values SHALL be filtered per trade_date before computing IC.
        """
        factor_values, forward_returns, dates, asset_ids = data
        
        # Introduce NaN values
        nan_mask = np.random.random(len(factor_values)) > 0.8
        factor_values_with_nan = factor_values.copy()
        factor_values_with_nan[nan_mask] = np.nan
        
        evaluator = ICEvaluator()
        ic_series = evaluator.compute_cross_sectional_ic(factor_values_with_nan, forward_returns)
        
        # Should still compute IC for dates with sufficient non-NaN data
        assert len(ic_series) > 0
    
    @given(
        n_dates=st.integers(min_value=10, max_value=30),
        n_assets=st.integers(min_value=5, max_value=15),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_ic_matches_spearman_correlation(self, n_dates, n_assets):
        """
        **Feature: factor-combination-lab, Property 6: Cross-Sectional IC Computation**
        **Validates: Requirements 3.1, 3.2**
        
        IC for each date SHALL match Spearman correlation computed manually.
        """
        np.random.seed(42)
        
        dates = pd.date_range('2020-01-01', periods=n_dates, freq='D')
        asset_ids = [f'asset_{i}' for i in range(n_assets)]
        
        index = pd.MultiIndex.from_product(
            [dates, asset_ids],
            names=['trade_date', 'index_id']
        )
        
        # Generate data
        factor_values = pd.Series(np.random.normal(0, 1, len(index)), index=index)
        forward_returns = pd.Series(np.random.normal(0, 1, len(index)), index=index)
        
        evaluator = ICEvaluator()
        ic_series = evaluator.compute_cross_sectional_ic(factor_values, forward_returns)
        
        # Verify against manual Spearman computation
        for date in dates:
            if date not in ic_series.index:
                continue
            
            mask_factor = factor_values.index.get_level_values('trade_date') == date
            mask_return = forward_returns.index.get_level_values('trade_date') == date
            
            factor_day = factor_values[mask_factor]
            return_day = forward_returns[mask_return]
            
            # Align indices
            common_idx = factor_day.index.intersection(return_day.index)
            if len(common_idx) < 2:
                continue
            
            factor_day = factor_day.loc[common_idx]
            return_day = return_day.loc[common_idx]
            
            # Filter NaN
            mask = ~(factor_day.isna() | return_day.isna())
            factor_clean = factor_day[mask]
            return_clean = return_day[mask]
            
            if len(factor_clean) < 2:
                continue
            
            # Compute expected IC
            expected_ic, _ = scipy_stats.spearmanr(factor_clean, return_clean)
            
            # Compare
            assert np.isclose(ic_series[date], expected_ic, rtol=1e-5), \
                f"IC mismatch for date {date}: got {ic_series[date]}, expected {expected_ic}"
    
    @given(data=factor_and_returns_strategy())
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_ic_series_index_is_trade_date(self, data):
        """
        **Feature: factor-combination-lab, Property 6: Cross-Sectional IC Computation**
        **Validates: Requirements 3.1, 3.2**
        
        IC series index SHALL be trade_date.
        """
        factor_values, forward_returns, dates, asset_ids = data
        
        evaluator = ICEvaluator()
        ic_series = evaluator.compute_cross_sectional_ic(factor_values, forward_returns)
        
        # Verify index is trade_date
        assert ic_series.index.name == 'trade_date'
        # All index values should be dates
        assert all(isinstance(d, (pd.Timestamp, np.datetime64)) for d in ic_series.index)


# =============================================================================
# Property 7: IC Statistics Completeness
# =============================================================================

class TestICStatisticsCompleteness:
    """
    **Feature: factor-combination-lab, Property 7: IC Statistics Completeness**
    **Validates: Requirements 3.4, 3.6, 3.7**
    
    For any IC series, the computed statistics SHALL include IC_mean, IC_std,
    global_IR (= IC_mean/IC_std), t_stat, p_value (Student t-test), and
    sign_ratio (proportion of positive IC days).
    """
    
    @given(
        n_periods=st.integers(min_value=20, max_value=100),
        ic_mean=st.floats(min_value=-0.1, max_value=0.1, allow_nan=False),
        ic_std=st.floats(min_value=0.01, max_value=0.1, allow_nan=False),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_ic_stats_contains_all_fields(self, n_periods, ic_mean, ic_std):
        """
        **Feature: factor-combination-lab, Property 7: IC Statistics Completeness**
        **Validates: Requirements 3.4, 3.6, 3.7**
        
        ICStats SHALL contain all required fields.
        """
        np.random.seed(42)
        
        # Generate IC series
        ic_series = pd.Series(np.random.normal(ic_mean, ic_std, n_periods))
        
        evaluator = ICEvaluator()
        stats = evaluator.compute_ic_stats(ic_series)
        
        # Verify all fields exist
        assert isinstance(stats, ICStats)
        assert hasattr(stats, 'ic_mean')
        assert hasattr(stats, 'ic_std')
        assert hasattr(stats, 'global_ir')
        assert hasattr(stats, 't_stat')
        assert hasattr(stats, 'p_value')
        assert hasattr(stats, 'sign_ratio')
        assert hasattr(stats, 'n_periods')
    
    @given(
        n_periods=st.integers(min_value=20, max_value=100),
        ic_mean=st.floats(min_value=-0.1, max_value=0.1, allow_nan=False),
        ic_std=st.floats(min_value=0.01, max_value=0.1, allow_nan=False),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_ic_mean_matches_series_mean(self, n_periods, ic_mean, ic_std):
        """
        **Feature: factor-combination-lab, Property 7: IC Statistics Completeness**
        **Validates: Requirements 3.4, 3.6, 3.7**
        
        IC_mean SHALL match the mean of the IC series.
        """
        np.random.seed(42)
        
        ic_series = pd.Series(np.random.normal(ic_mean, ic_std, n_periods))
        
        evaluator = ICEvaluator()
        stats = evaluator.compute_ic_stats(ic_series)
        
        expected_mean = ic_series.mean()
        assert np.isclose(stats.ic_mean, expected_mean, rtol=1e-5)
    
    @given(
        n_periods=st.integers(min_value=20, max_value=100),
        ic_mean=st.floats(min_value=-0.1, max_value=0.1, allow_nan=False),
        ic_std=st.floats(min_value=0.01, max_value=0.1, allow_nan=False),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_ic_std_matches_series_std(self, n_periods, ic_mean, ic_std):
        """
        **Feature: factor-combination-lab, Property 7: IC Statistics Completeness**
        **Validates: Requirements 3.4, 3.6, 3.7**
        
        IC_std SHALL match the standard deviation of the IC series.
        """
        np.random.seed(42)
        
        ic_series = pd.Series(np.random.normal(ic_mean, ic_std, n_periods))
        
        evaluator = ICEvaluator()
        stats = evaluator.compute_ic_stats(ic_series)
        
        expected_std = ic_series.std()
        assert np.isclose(stats.ic_std, expected_std, rtol=1e-5)
    
    @given(
        n_periods=st.integers(min_value=20, max_value=100),
        ic_mean=st.floats(min_value=-0.1, max_value=0.1, allow_nan=False),
        ic_std=st.floats(min_value=0.01, max_value=0.1, allow_nan=False),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_global_ir_formula(self, n_periods, ic_mean, ic_std):
        """
        **Feature: factor-combination-lab, Property 7: IC Statistics Completeness**
        **Validates: Requirements 3.4, 3.6, 3.7**
        
        global_IR SHALL equal IC_mean / IC_std.
        """
        np.random.seed(42)
        
        ic_series = pd.Series(np.random.normal(ic_mean, ic_std, n_periods))
        
        evaluator = ICEvaluator()
        stats = evaluator.compute_ic_stats(ic_series)
        
        if stats.ic_std > 0:
            expected_ir = stats.ic_mean / stats.ic_std
        else:
            expected_ir = 0.0
        
        assert np.isclose(stats.global_ir, expected_ir, rtol=1e-5)
    
    @given(
        n_periods=st.integers(min_value=20, max_value=100),
        ic_mean=st.floats(min_value=-0.1, max_value=0.1, allow_nan=False),
        ic_std=st.floats(min_value=0.01, max_value=0.1, allow_nan=False),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_sign_ratio_formula(self, n_periods, ic_mean, ic_std):
        """
        **Feature: factor-combination-lab, Property 7: IC Statistics Completeness**
        **Validates: Requirements 3.4, 3.6, 3.7**
        
        sign_ratio SHALL equal the proportion of positive IC days.
        """
        np.random.seed(42)
        
        ic_series = pd.Series(np.random.normal(ic_mean, ic_std, n_periods))
        
        evaluator = ICEvaluator()
        stats = evaluator.compute_ic_stats(ic_series)
        
        expected_sign_ratio = (ic_series > 0).sum() / len(ic_series)
        assert np.isclose(stats.sign_ratio, expected_sign_ratio, rtol=1e-5)
    
    @given(
        n_periods=st.integers(min_value=20, max_value=100),
        ic_mean=st.floats(min_value=-0.1, max_value=0.1, allow_nan=False),
        ic_std=st.floats(min_value=0.01, max_value=0.1, allow_nan=False),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_t_stat_and_p_value_from_ttest(self, n_periods, ic_mean, ic_std):
        """
        **Feature: factor-combination-lab, Property 7: IC Statistics Completeness**
        **Validates: Requirements 3.4, 3.6, 3.7**
        
        t_stat and p_value SHALL come from Student t-test.
        """
        np.random.seed(42)
        
        ic_series = pd.Series(np.random.normal(ic_mean, ic_std, n_periods))
        
        evaluator = ICEvaluator()
        stats = evaluator.compute_ic_stats(ic_series)
        
        # Compute expected t-test
        expected_t_stat, expected_p_value = scipy_stats.ttest_1samp(ic_series, 0)
        
        assert np.isclose(stats.t_stat, expected_t_stat, rtol=1e-5)
        assert np.isclose(stats.p_value, expected_p_value, rtol=1e-5)
    
    @given(n_periods=st.integers(min_value=20, max_value=100))
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_n_periods_matches_input(self, n_periods):
        """
        **Feature: factor-combination-lab, Property 7: IC Statistics Completeness**
        **Validates: Requirements 3.4, 3.6, 3.7**
        
        n_periods SHALL match the input series length.
        """
        np.random.seed(42)
        
        ic_series = pd.Series(np.random.normal(0, 0.05, n_periods))
        
        evaluator = ICEvaluator()
        stats = evaluator.compute_ic_stats(ic_series)
        
        assert stats.n_periods == n_periods
    
    def test_empty_ic_series_returns_defaults(self):
        """
        **Feature: factor-combination-lab, Property 7: IC Statistics Completeness**
        **Validates: Requirements 3.4, 3.6, 3.7**
        
        Empty IC series SHALL return default values.
        """
        ic_series = pd.Series([], dtype=float)
        
        evaluator = ICEvaluator()
        stats = evaluator.compute_ic_stats(ic_series)
        
        assert stats.ic_mean == 0.0
        assert stats.ic_std == 0.0
        assert stats.global_ir == 0.0
        assert stats.p_value == 1.0
        assert stats.n_periods == 0


# =============================================================================
# Property 8: Rolling IC/IR Computation
# =============================================================================

class TestRollingICIRComputation:
    """
    **Feature: factor-combination-lab, Property 8: Rolling IC/IR Computation**
    **Validates: Requirements 3.3, 3.5**
    
    For any IC series and rolling window W, the rolling IR SHALL be computed as
    rolling_mean(IC, W) / rolling_std(IC, W) for each window.
    """
    
    @given(
        n_periods=st.integers(min_value=50, max_value=200),
        window=st.integers(min_value=5, max_value=30),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_rolling_ir_length_matches_input(self, n_periods, window):
        """
        **Feature: factor-combination-lab, Property 8: Rolling IC/IR Computation**
        **Validates: Requirements 3.3, 3.5**
        
        Rolling IR series length SHALL match input IC series length.
        """
        np.random.seed(42)
        
        ic_series = pd.Series(np.random.normal(0, 0.05, n_periods))
        
        evaluator = ICEvaluator()
        rolling_ir = evaluator.compute_rolling_ir(ic_series, window=window)
        
        assert len(rolling_ir) == len(ic_series)
    
    @given(
        n_periods=st.integers(min_value=50, max_value=200),
        window=st.integers(min_value=5, max_value=30),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_rolling_ir_formula(self, n_periods, window):
        """
        **Feature: factor-combination-lab, Property 8: Rolling IC/IR Computation**
        **Validates: Requirements 3.3, 3.5**
        
        Rolling IR SHALL equal rolling_mean(IC) / rolling_std(IC).
        """
        np.random.seed(42)
        
        ic_series = pd.Series(np.random.normal(0, 0.05, n_periods))
        
        evaluator = ICEvaluator()
        rolling_ir = evaluator.compute_rolling_ir(ic_series, window=window)
        
        # Compute expected rolling IR
        rolling_mean = ic_series.rolling(window=window).mean()
        rolling_std = ic_series.rolling(window=window).std()
        expected_rolling_ir = rolling_mean / rolling_std
        
        # Compare (allowing for NaN in early periods)
        mask = ~(rolling_ir.isna() | expected_rolling_ir.isna())
        assert np.allclose(
            rolling_ir[mask],
            expected_rolling_ir[mask],
            rtol=1e-5,
            equal_nan=True
        )
    
    @given(
        n_periods=st.integers(min_value=50, max_value=200),
        window=st.integers(min_value=5, max_value=30),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_rolling_ir_preserves_index(self, n_periods, window):
        """
        **Feature: factor-combination-lab, Property 8: Rolling IC/IR Computation**
        **Validates: Requirements 3.3, 3.5**
        
        Rolling IR series SHALL preserve the same index as input IC series.
        """
        np.random.seed(42)
        
        dates = pd.date_range('2020-01-01', periods=n_periods, freq='D')
        ic_series = pd.Series(np.random.normal(0, 0.05, n_periods), index=dates)
        
        evaluator = ICEvaluator()
        rolling_ir = evaluator.compute_rolling_ir(ic_series, window=window)
        
        assert rolling_ir.index.equals(ic_series.index)
    
    @given(
        n_periods=st.integers(min_value=50, max_value=200),
        window=st.integers(min_value=5, max_value=30),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_rolling_ir_first_periods_are_nan(self, n_periods, window):
        """
        **Feature: factor-combination-lab, Property 8: Rolling IC/IR Computation**
        **Validates: Requirements 3.3, 3.5**
        
        First (window-1) rolling IR values SHALL be NaN.
        """
        np.random.seed(42)
        
        ic_series = pd.Series(np.random.normal(0, 0.05, n_periods))
        
        evaluator = ICEvaluator()
        rolling_ir = evaluator.compute_rolling_ir(ic_series, window=window)
        
        # First window-1 values should be NaN
        assert rolling_ir.iloc[:window-1].isna().all()
    
    @given(
        n_periods=st.integers(min_value=50, max_value=200),
        window=st.integers(min_value=5, max_value=30),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_rolling_ir_uses_default_window(self, n_periods, window):
        """
        **Feature: factor-combination-lab, Property 8: Rolling IC/IR Computation**
        **Validates: Requirements 3.3, 3.5**
        
        When window is None, rolling IR SHALL use default window from config.
        """
        np.random.seed(42)
        
        ic_series = pd.Series(np.random.normal(0, 0.05, n_periods))
        
        evaluator = ICEvaluator(rolling_window=20)
        rolling_ir = evaluator.compute_rolling_ir(ic_series, window=None)
        
        # Should use default window=20
        rolling_mean = ic_series.rolling(window=20).mean()
        rolling_std = ic_series.rolling(window=20).std()
        expected_rolling_ir = rolling_mean / rolling_std
        
        mask = ~(rolling_ir.isna() | expected_rolling_ir.isna())
        assert np.allclose(
            rolling_ir[mask],
            expected_rolling_ir[mask],
            rtol=1e-5,
            equal_nan=True
        )
