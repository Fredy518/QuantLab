# -*- coding: utf-8 -*-
"""
Property-based tests for LayeredBacktester.

Tests cover:
- Property 9: Layered Backtest Grouping (Requirements 4.1, 4.3)
- Property 10: Layered Return Computation (Requirements 4.2, 4.4)
- Property 11: Layered Output Completeness (Requirements 4.5, 4.6, 4.7)
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings, assume, HealthCheck
from hypothesis import strategies as st
from scipy import stats as scipy_stats

from quantlab.strategy_lab.experiment.factor_combination.layered_backtest import LayeredBacktester, LayeredResult


# =============================================================================
# Hypothesis Strategies
# =============================================================================

@st.composite
def multiindex_factor_returns_strategy(
    draw,
    min_dates: int = 10,
    max_dates: int = 50,
    min_assets: int = 10,
    max_assets: int = 30,
):
    """Generate MultiIndex (trade_date, index_id) factor values and returns."""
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

    # Generate factor values and returns
    factor_values = pd.Series(
        np.random.normal(0, 1, len(index)),
        index=index,
        name='factor'
    )

    forward_returns = pd.Series(
        np.random.normal(0, 0.02, len(index)),
        index=index,
        name='forward_return'
    )

    return factor_values, forward_returns, dates, asset_ids


# =============================================================================
# Property 9: Layered Backtest Grouping
# =============================================================================

class TestLayeredBacktestGrouping:
    """
    **Feature: factor-combination-lab, Property 9: Layered Backtest Grouping**
    **Validates: Requirements 4.1, 4.3**

    For any factor values and N groups, the LayeredBacktester SHALL sort samples
    by factor value per trade_date and divide into N equal groups (with remainder
    distributed to last groups). Dates with fewer than min_samples_per_date valid
    samples SHALL be skipped.
    """

    @given(data=multiindex_factor_returns_strategy())
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_grouping_creates_n_groups(self, data):
        """
        **Feature: factor-combination-lab, Property 9: Layered Backtest Grouping**
        **Validates: Requirements 4.1, 4.3**

        Layered backtest SHALL create exactly N groups.
        """
        factor_values, forward_returns, dates, asset_ids = data

        n_groups = 5
        backtester = LayeredBacktester(n_groups=n_groups, min_samples_per_date=5)
        result = backtester.run(factor_values, forward_returns)

        # Verify exactly N groups are created
        assert result.daily_returns.shape[1] == n_groups
        assert list(result.daily_returns.columns) == [f'layer_{i}' for i in range(1, n_groups + 1)]

    @given(data=multiindex_factor_returns_strategy())
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_grouping_skips_insufficient_dates(self, data):
        """
        **Feature: factor-combination-lab, Property 9: Layered Backtest Grouping**
        **Validates: Requirements 4.1, 4.3**

        Dates with fewer than min_samples_per_date valid samples SHALL be skipped.
        """
        factor_values, forward_returns, dates, asset_ids = data

        min_samples = 20
        n_groups = 5
        backtester = LayeredBacktester(n_groups=n_groups, min_samples_per_date=min_samples)
        result = backtester.run(factor_values, forward_returns)

        # All returned dates should have at least min_samples valid samples
        # (or be skipped entirely)
        for trade_date in result.daily_returns.index:
            mask = factor_values.index.get_level_values('trade_date') == trade_date
            n_samples = mask.sum()
            # If date is in result, it must have had >= min_samples
            assert n_samples >= min_samples


# =============================================================================
# Property 10: Layered Return Computation
# =============================================================================

class TestLayeredReturnComputation:
    """
    **Feature: factor-combination-lab, Property 10: Layered Return Computation**
    **Validates: Requirements 4.2, 4.4**

    For any layered grouping, the group return SHALL be the equal-weighted mean
    of forward returns (identical to LabelGenerator's regression labels) for
    samples in that group.
    """

    @given(data=multiindex_factor_returns_strategy())
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_layer_returns_are_equal_weighted_mean(self, data):
        """
        **Feature: factor-combination-lab, Property 10: Layered Return Computation**
        **Validates: Requirements 4.2, 4.4**

        Each layer's return SHALL be the equal-weighted mean of its constituent returns.
        """
        factor_values, forward_returns, dates, asset_ids = data

        n_groups = 5
        backtester = LayeredBacktester(n_groups=n_groups, min_samples_per_date=10)
        result = backtester.run(factor_values, forward_returns)

        # For each date in result, verify layer returns are correct
        for trade_date in result.daily_returns.index:
            # Get data for this date
            mask_factor = factor_values.index.get_level_values('trade_date') == trade_date
            mask_return = forward_returns.index.get_level_values('trade_date') == trade_date

            factor_day = factor_values[mask_factor]
            return_day = forward_returns[mask_return]

            # Align indices
            common_idx = factor_day.index.intersection(return_day.index)
            factor_day = factor_day.loc[common_idx]
            return_day = return_day.loc[common_idx]

            # Filter NaN
            mask = ~(factor_day.isna() | return_day.isna())
            factor_clean = factor_day[mask]
            return_clean = return_day[mask]

            if len(factor_clean) < backtester.min_samples_per_date:
                continue

            # Sort by factor descending
            sorted_idx = factor_clean.argsort()[::-1]
            sorted_returns = return_clean.iloc[sorted_idx]

            # Split into groups
            groups = np.array_split(sorted_returns.values, n_groups)

            # Verify each layer's return
            for i, group in enumerate(groups):
                layer_name = f'layer_{i + 1}'
                expected_return = group.mean()
                actual_return = result.daily_returns.loc[trade_date, layer_name]

                # Allow small floating point differences
                np.testing.assert_almost_equal(actual_return, expected_return, decimal=10)


# =============================================================================
# Property 11: Layered Output Completeness
# =============================================================================

class TestLayeredOutputCompleteness:
    """
    **Feature: factor-combination-lab, Property 11: Layered Output Completeness**
    **Validates: Requirements 4.5, 4.6, 4.7**

    For any layered backtest result, the output SHALL include daily returns and
    cumulative returns for each layer, plus monotonicity correlation (Spearman
    between layer rank and layer mean return) and long-short return (top layer
    minus bottom layer).
    """

    @given(data=multiindex_factor_returns_strategy())
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_output_contains_all_required_fields(self, data):
        """
        **Feature: factor-combination-lab, Property 11: Layered Output Completeness**
        **Validates: Requirements 4.5, 4.6, 4.7**

        LayeredResult SHALL contain daily_returns, cumulative_returns, layer_mean_returns,
        monotonicity_corr, and long_short_return.
        """
        factor_values, forward_returns, dates, asset_ids = data

        n_groups = 5
        backtester = LayeredBacktester(n_groups=n_groups, min_samples_per_date=5)
        result = backtester.run(factor_values, forward_returns)

        # Verify all required fields exist
        assert isinstance(result, LayeredResult)
        assert isinstance(result.daily_returns, pd.DataFrame)
        assert isinstance(result.cumulative_returns, pd.DataFrame)
        assert isinstance(result.layer_mean_returns, pd.Series)
        assert isinstance(result.monotonicity_corr, (float, np.floating))
        assert isinstance(result.long_short_return, pd.Series)

    @given(data=multiindex_factor_returns_strategy())
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_cumulative_returns_computed_correctly(self, data):
        """
        **Feature: factor-combination-lab, Property 11: Layered Output Completeness**
        **Validates: Requirements 4.5, 4.6, 4.7**

        Cumulative returns SHALL be computed as (1 + daily_returns).cumprod() - 1.
        """
        factor_values, forward_returns, dates, asset_ids = data

        n_groups = 5
        backtester = LayeredBacktester(n_groups=n_groups, min_samples_per_date=5)
        result = backtester.run(factor_values, forward_returns)

        # Verify cumulative returns computation
        expected_cumulative = (1 + result.daily_returns).cumprod() - 1
        pd.testing.assert_frame_equal(result.cumulative_returns, expected_cumulative)

    @given(data=multiindex_factor_returns_strategy())
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_long_short_return_is_top_minus_bottom(self, data):
        """
        **Feature: factor-combination-lab, Property 11: Layered Output Completeness**
        **Validates: Requirements 4.5, 4.6, 4.7**

        Long-short return SHALL be top layer minus bottom layer.
        """
        factor_values, forward_returns, dates, asset_ids = data

        n_groups = 5
        backtester = LayeredBacktester(n_groups=n_groups, min_samples_per_date=5)
        result = backtester.run(factor_values, forward_returns)

        # Verify long-short return
        expected_long_short = result.daily_returns.iloc[:, -1] - result.daily_returns.iloc[:, 0]
        pd.testing.assert_series_equal(result.long_short_return, expected_long_short)

    @given(data=multiindex_factor_returns_strategy())
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_monotonicity_is_spearman_correlation(self, data):
        """
        **Feature: factor-combination-lab, Property 11: Layered Output Completeness**
        **Validates: Requirements 4.5, 4.6, 4.7**

        Monotonicity correlation SHALL be Spearman correlation between layer rank
        and layer mean return.
        """
        factor_values, forward_returns, dates, asset_ids = data

        n_groups = 5
        backtester = LayeredBacktester(n_groups=n_groups, min_samples_per_date=5)
        result = backtester.run(factor_values, forward_returns)

        # Compute expected monotonicity
        layer_ranks = np.arange(1, len(result.layer_mean_returns) + 1)
        expected_corr, _ = scipy_stats.spearmanr(layer_ranks, result.layer_mean_returns.values)

        # Verify monotonicity
        np.testing.assert_almost_equal(result.monotonicity_corr, expected_corr, decimal=10)
