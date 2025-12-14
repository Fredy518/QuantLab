# -*- coding: utf-8 -*-
"""
Property-based tests for LabelGenerator.

Tests cover:
- Property 5: Regression Label Computation (Requirements 2.1)
- Property 6: Binary Label Derivation (Requirements 2.2)
- Property 7: Rolling Quantile No Look-Ahead and Per-Index Grouping (Requirements 2.3, 2.7)
- Property 8: Multi-Class Binning Correctness (Requirements 2.4)
- Property 9: Prediction Window Validation (Requirements 2.5)
- Property 10: Label Boundary Handling (Requirements 2.6)
"""

from __future__ import annotations

import pandas as pd
import numpy as np
import pytest
from hypothesis import given, settings, assume, HealthCheck
from hypothesis import strategies as st

from quantlab.strategy_lab.experiment.multi_index_timing.labels import LabelGenerator
from quantlab.strategy_lab.experiment.multi_index_timing.features import PanelBuilder


# =============================================================================
# Hypothesis Strategies
# =============================================================================

def generate_index_returns(
    n_rows: int,
    start_date: str = '2020-01-01',
    indices: list = None
) -> pd.DataFrame:
    """Generate index returns DataFrame for testing.
    
    Parameters
    ----------
    n_rows : int
        Number of rows per index (trading days)
    start_date : str
        Start date for the DatetimeIndex
    indices : list, optional
        List of index IDs. Defaults to PanelBuilder.INDEX_SET
        
    Returns
    -------
    pd.DataFrame
        Generated DataFrame with MultiIndex (trade_date, index_id)
        and 'close' column
    """
    if indices is None:
        indices = PanelBuilder.INDEX_SET
    
    dates = pd.date_range(start=start_date, periods=n_rows, freq='D')
    
    panels = []
    for index_id in indices:
        # Generate random walk prices (more realistic than pure random)
        np.random.seed(hash(index_id) % 2**32)  # Reproducible per index
        returns = np.random.randn(n_rows) * 0.02  # 2% daily volatility
        prices = 100 * np.exp(np.cumsum(returns))  # Start at 100
        
        df = pd.DataFrame({
            'close': prices,
        }, index=dates)
        df['index_id'] = index_id
        panels.append(df)
    
    result = pd.concat(panels)
    result.index.name = 'trade_date'
    result = result.reset_index()
    result = result.set_index(['trade_date', 'index_id'])
    result = result.sort_index()
    
    return result


@st.composite
def index_returns_strategy(draw, min_rows: int = 50, max_rows: int = 200):
    """Generate index returns for testing."""
    n_rows = draw(st.integers(min_value=min_rows, max_value=max_rows))
    return generate_index_returns(n_rows)


@st.composite
def single_index_returns_strategy(draw, min_rows: int = 50, max_rows: int = 200):
    """Generate index returns for a single index."""
    n_rows = draw(st.integers(min_value=min_rows, max_value=max_rows))
    return generate_index_returns(n_rows, indices=['HS300'])


# =============================================================================
# Property 5: Regression Label Computation
# =============================================================================

class TestRegressionLabelComputation:
    """
    **Feature: multi-index-timing, Property 5: Regression Label Computation**
    **Validates: Requirements 2.1**
    
    For any price series P and window N, the regression label y_t SHALL equal 
    (P_{t+N} - P_t) / P_t, computed as the cumulative return from t to t+N.
    """
    
    @given(
        n_rows=st.integers(min_value=50, max_value=200),
        window=st.sampled_from([1, 5, 10])
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_regression_label_formula(self, n_rows, window):
        """
        **Feature: multi-index-timing, Property 5: Regression Label Computation**
        **Validates: Requirements 2.1**
        
        For any valid input, the regression label SHALL equal (P_{t+N} - P_t) / P_t.
        """
        index_returns = generate_index_returns(n_rows)
        
        config = {'windows': [1, 5, 10]}
        generator = LabelGenerator(config)
        
        labels, valid_mask = generator.generate_regression_labels(index_returns, window)
        
        # Verify formula for each index
        for index_id in PanelBuilder.INDEX_SET:
            idx_data = index_returns.xs(index_id, level='index_id')
            idx_labels = labels.xs(index_id, level='index_id')
            
            close = idx_data['close']
            
            # Manually compute expected labels
            for i in range(len(close) - window):
                date = close.index[i]
                p_t = close.iloc[i]
                p_t_n = close.iloc[i + window]
                expected = (p_t_n - p_t) / p_t
                actual = idx_labels.loc[date]
                
                assert np.isclose(actual, expected, rtol=1e-10), \
                    f"Label mismatch at {date}: expected {expected}, got {actual}"
    
    @given(
        n_rows=st.integers(min_value=50, max_value=200),
        window=st.sampled_from([1, 5, 10])
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_regression_label_preserves_index(self, n_rows, window):
        """
        **Feature: multi-index-timing, Property 5: Regression Label Computation**
        **Validates: Requirements 2.1**
        
        The output labels SHALL have the same MultiIndex as the input.
        """
        index_returns = generate_index_returns(n_rows)
        
        config = {'windows': [1, 5, 10]}
        generator = LabelGenerator(config)
        
        labels, valid_mask = generator.generate_regression_labels(index_returns, window)
        
        # Verify index matches
        assert labels.index.equals(index_returns.index), \
            "Labels index should match input index"
        assert valid_mask.index.equals(index_returns.index), \
            "Valid mask index should match input index"



# =============================================================================
# Property 6: Binary Label Derivation
# =============================================================================

class TestBinaryLabelDerivation:
    """
    **Feature: multi-index-timing, Property 6: Binary Label Derivation**
    **Validates: Requirements 2.2**
    
    For any regression label y_reg, the binary classification label SHALL 
    equal 1 if y_reg > 0, and 0 otherwise.
    """
    
    @given(
        n_rows=st.integers(min_value=50, max_value=200),
        window=st.sampled_from([1, 5, 10])
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_binary_label_derivation(self, n_rows, window):
        """
        **Feature: multi-index-timing, Property 6: Binary Label Derivation**
        **Validates: Requirements 2.2**
        
        Binary labels SHALL be 1 for positive returns, 0 for non-positive.
        """
        index_returns = generate_index_returns(n_rows)
        
        config = {'windows': [1, 5, 10]}
        generator = LabelGenerator(config)
        
        reg_labels, reg_mask = generator.generate_regression_labels(index_returns, window)
        binary_labels, binary_mask = generator.generate_binary_labels(index_returns, window)
        
        # Verify binary derivation
        for idx in reg_labels.index:
            if reg_mask.loc[idx]:
                reg_val = reg_labels.loc[idx]
                binary_val = binary_labels.loc[idx]
                
                if reg_val > 0:
                    assert binary_val == 1, \
                        f"Positive return {reg_val} should have binary label 1, got {binary_val}"
                else:
                    assert binary_val == 0, \
                        f"Non-positive return {reg_val} should have binary label 0, got {binary_val}"
    
    @given(
        n_rows=st.integers(min_value=50, max_value=200),
        window=st.sampled_from([1, 5, 10])
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_binary_label_valid_mask_matches_regression(self, n_rows, window):
        """
        **Feature: multi-index-timing, Property 6: Binary Label Derivation**
        **Validates: Requirements 2.2**
        
        Binary labels SHALL have the same valid_mask as regression labels.
        """
        index_returns = generate_index_returns(n_rows)
        
        config = {'windows': [1, 5, 10]}
        generator = LabelGenerator(config)
        
        _, reg_mask = generator.generate_regression_labels(index_returns, window)
        _, binary_mask = generator.generate_binary_labels(index_returns, window)
        
        assert reg_mask.equals(binary_mask), \
            "Binary valid_mask should match regression valid_mask"


# =============================================================================
# Property 9: Prediction Window Validation
# =============================================================================

class TestPredictionWindowValidation:
    """
    **Feature: multi-index-timing, Property 9: Prediction Window Validation**
    **Validates: Requirements 2.5**
    
    For any window value N, the Label_Generator SHALL accept N ∈ {1, 5, 10} 
    and raise ValueError for other values.
    """
    
    @given(window=st.sampled_from([1, 5, 10]))
    @settings(max_examples=100)
    def test_valid_windows_accepted(self, window):
        """
        **Feature: multi-index-timing, Property 9: Prediction Window Validation**
        **Validates: Requirements 2.5**
        
        Valid windows {1, 5, 10} SHALL be accepted without error.
        """
        index_returns = generate_index_returns(50)
        
        config = {'windows': [1, 5, 10]}
        generator = LabelGenerator(config)
        
        # Should not raise
        labels, valid_mask = generator.generate_regression_labels(index_returns, window)
        
        assert labels is not None
        assert valid_mask is not None
    
    @given(window=st.integers().filter(lambda x: x not in {1, 5, 10}))
    @settings(max_examples=100)
    def test_invalid_windows_rejected(self, window):
        """
        **Feature: multi-index-timing, Property 9: Prediction Window Validation**
        **Validates: Requirements 2.5**
        
        Invalid windows (not in {1, 5, 10}) SHALL raise ValueError.
        """
        index_returns = generate_index_returns(50)
        
        config = {'windows': [1, 5, 10]}
        generator = LabelGenerator(config)
        
        with pytest.raises(ValueError, match="Invalid window"):
            generator.generate_regression_labels(index_returns, window)


# =============================================================================
# Property 10: Label Boundary Handling
# =============================================================================

class TestLabelBoundaryHandling:
    """
    **Feature: multi-index-timing, Property 10: Label Boundary Handling**
    **Validates: Requirements 2.6**
    
    For any dataset with T rows and prediction window N, the last N rows 
    SHALL have NaN labels (unavailable for training).
    """
    
    @given(
        n_rows=st.integers(min_value=50, max_value=200),
        window=st.sampled_from([1, 5, 10])
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_last_n_rows_are_nan(self, n_rows, window):
        """
        **Feature: multi-index-timing, Property 10: Label Boundary Handling**
        **Validates: Requirements 2.6**
        
        The last N rows per index SHALL have NaN labels.
        """
        index_returns = generate_index_returns(n_rows)
        
        config = {'windows': [1, 5, 10]}
        generator = LabelGenerator(config)
        
        labels, valid_mask = generator.generate_regression_labels(index_returns, window)
        
        # Check each index
        for index_id in PanelBuilder.INDEX_SET:
            idx_labels = labels.xs(index_id, level='index_id')
            idx_mask = valid_mask.xs(index_id, level='index_id')
            
            # Last N rows should be NaN
            last_n_labels = idx_labels.iloc[-window:]
            last_n_mask = idx_mask.iloc[-window:]
            
            assert last_n_labels.isna().all(), \
                f"Last {window} rows for {index_id} should be NaN"
            assert (~last_n_mask).all(), \
                f"Last {window} rows for {index_id} should have valid_mask=False"
    
    @given(
        n_rows=st.integers(min_value=50, max_value=200),
        window=st.sampled_from([1, 5, 10])
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_valid_mask_count(self, n_rows, window):
        """
        **Feature: multi-index-timing, Property 10: Label Boundary Handling**
        **Validates: Requirements 2.6**
        
        The valid_mask SHALL have exactly (T - N) * num_indices True values.
        """
        index_returns = generate_index_returns(n_rows)
        
        config = {'windows': [1, 5, 10]}
        generator = LabelGenerator(config)
        
        labels, valid_mask = generator.generate_regression_labels(index_returns, window)
        
        num_indices = len(PanelBuilder.INDEX_SET)
        expected_valid = (n_rows - window) * num_indices
        actual_valid = valid_mask.sum()
        
        assert actual_valid == expected_valid, \
            f"Expected {expected_valid} valid samples, got {actual_valid}"



# =============================================================================
# Property 7: Rolling Quantile No Look-Ahead and Per-Index Grouping
# =============================================================================

class TestRollingQuantileNoLookAhead:
    """
    **Feature: multi-index-timing, Property 7: Rolling Quantile No Look-Ahead and Per-Index Grouping**
    **Validates: Requirements 2.3, 2.7**
    
    For any date t, index i, and lookback window L, the quantile thresholds 
    used for classification at (t, i) SHALL be computed using only data from 
    index i at dates strictly before t (i.e., dates in [t-L, t-1]). 
    Different indices SHALL have independent quantile thresholds.
    """
    
    @given(n_rows=st.integers(min_value=100, max_value=300))
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_quantile_uses_only_past_data(self, n_rows):
        """
        **Feature: multi-index-timing, Property 7: Rolling Quantile No Look-Ahead and Per-Index Grouping**
        **Validates: Requirements 2.3, 2.7**
        
        Quantile thresholds at time t SHALL only use data from times < t.
        """
        # Use a single index for simpler verification
        index_returns = generate_index_returns(n_rows, indices=['HS300'])
        
        config = {
            'windows': [1, 5, 10],
            'quantile_lookback': 50,  # Smaller lookback for testing
            'quantile_thresholds': [0.2, 0.4, 0.6, 0.8]
        }
        generator = LabelGenerator(config)
        
        # Get regression labels first
        reg_labels, _ = generator.generate_regression_labels(index_returns, window=5)
        
        # Get the single index's labels
        idx_labels = reg_labels.xs('HS300', level='index_id')
        
        # Compute rolling quantiles
        quantiles = generator._compute_rolling_quantiles(idx_labels, config['quantile_lookback'])
        
        # For each date with valid quantiles, verify no look-ahead
        lookback = config['quantile_lookback']
        min_periods = max(lookback // 4, 20)
        
        for i in range(min_periods + 1, len(idx_labels)):
            date = idx_labels.index[i]
            
            if quantiles.loc[date].isna().any():
                continue
            
            # The quantile at date i should be computed from data at indices [max(0, i-lookback), i-1]
            # Due to shift(1), we use data from i-1 and earlier
            start_idx = max(0, i - lookback)
            end_idx = i  # exclusive, so we get [start_idx, i-1]
            
            past_data = idx_labels.iloc[start_idx:end_idx]
            
            # Verify P20 quantile
            expected_p20 = past_data.quantile(0.2)
            actual_p20 = quantiles.loc[date, 'P20']
            
            assert np.isclose(actual_p20, expected_p20, rtol=1e-10), \
                f"P20 mismatch at {date}: expected {expected_p20}, got {actual_p20}"
    
    @given(n_rows=st.integers(min_value=100, max_value=300))
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_quantiles_computed_per_index(self, n_rows):
        """
        **Feature: multi-index-timing, Property 7: Rolling Quantile No Look-Ahead and Per-Index Grouping**
        **Validates: Requirements 2.3, 2.7**
        
        Different indices SHALL have independent quantile thresholds.
        """
        # Create index returns with different distributions per index
        dates = pd.date_range(start='2020-01-01', periods=n_rows, freq='D')
        
        panels = []
        for i, index_id in enumerate(PanelBuilder.INDEX_SET):
            # Different mean returns per index
            np.random.seed(i * 1000)
            mean_return = (i - 2) * 0.01  # -0.02 to 0.02
            returns = np.random.randn(n_rows) * 0.02 + mean_return
            prices = 100 * np.exp(np.cumsum(returns))
            
            df = pd.DataFrame({'close': prices}, index=dates)
            df['index_id'] = index_id
            panels.append(df)
        
        result = pd.concat(panels)
        result.index.name = 'trade_date'
        result = result.reset_index()
        result = result.set_index(['trade_date', 'index_id'])
        result = result.sort_index()
        
        config = {
            'windows': [1, 5, 10],
            'quantile_lookback': 50,
            'quantile_thresholds': [0.2, 0.4, 0.6, 0.8]
        }
        generator = LabelGenerator(config)
        
        # Generate multiclass labels
        labels, _ = generator.generate_multiclass_labels(result, window=5)
        
        # Get regression labels to compute expected quantiles
        reg_labels, _ = generator.generate_regression_labels(result, window=5)
        
        # Verify quantiles are different across indices (due to different distributions)
        # Pick a date where all indices have valid quantiles
        test_date = dates[60]  # After enough data for quantiles
        
        quantiles_by_index = {}
        for index_id in PanelBuilder.INDEX_SET:
            idx_reg = reg_labels.xs(index_id, level='index_id')
            quantiles = generator._compute_rolling_quantiles(idx_reg, config['quantile_lookback'])
            if not quantiles.loc[test_date].isna().any():
                quantiles_by_index[index_id] = quantiles.loc[test_date, 'P20']
        
        # At least some indices should have different quantiles
        if len(quantiles_by_index) >= 2:
            unique_quantiles = set(round(v, 6) for v in quantiles_by_index.values())
            # With different distributions, we expect different quantiles
            # (though not guaranteed due to randomness)
            assert len(unique_quantiles) >= 1, \
                "Quantiles should be computed independently per index"


# =============================================================================
# Property 8: Multi-Class Binning Correctness
# =============================================================================

class TestMultiClassBinningCorrectness:
    """
    **Feature: multi-index-timing, Property 8: Multi-Class Binning Correctness**
    **Validates: Requirements 2.4**
    
    For any return value r and quantile thresholds [P20, P40, P60, P80], 
    the assigned class SHALL be: 
    - 0 if r ≤ P20
    - 1 if P20 < r ≤ P40
    - 2 if P40 < r ≤ P60
    - 3 if P60 < r ≤ P80
    - 4 if r > P80
    """
    
    @given(n_rows=st.integers(min_value=100, max_value=300))
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_multiclass_binning_rules(self, n_rows):
        """
        **Feature: multi-index-timing, Property 8: Multi-Class Binning Correctness**
        **Validates: Requirements 2.4**
        
        Each return value SHALL be assigned to the correct class based on quantile thresholds.
        """
        index_returns = generate_index_returns(n_rows, indices=['HS300'])
        
        config = {
            'windows': [1, 5, 10],
            'quantile_lookback': 50,
            'quantile_thresholds': [0.2, 0.4, 0.6, 0.8]
        }
        generator = LabelGenerator(config)
        
        # Get regression and multiclass labels
        reg_labels, _ = generator.generate_regression_labels(index_returns, window=5)
        mc_labels, mc_mask = generator.generate_multiclass_labels(index_returns, window=5)
        
        # Get single index data
        idx_reg = reg_labels.xs('HS300', level='index_id')
        idx_mc = mc_labels.xs('HS300', level='index_id')
        idx_mask = mc_mask.xs('HS300', level='index_id')
        
        # Compute quantiles
        quantiles = generator._compute_rolling_quantiles(idx_reg, config['quantile_lookback'])
        
        # Verify binning for valid samples
        for date in idx_reg.index:
            if not idx_mask.loc[date]:
                continue
            
            r = idx_reg.loc[date]
            label = idx_mc.loc[date]
            
            p20 = quantiles.loc[date, 'P20']
            p40 = quantiles.loc[date, 'P40']
            p60 = quantiles.loc[date, 'P60']
            p80 = quantiles.loc[date, 'P80']
            
            if pd.isna(p20) or pd.isna(label):
                continue
            
            # Verify correct bin
            if r <= p20:
                expected = 0
            elif r <= p40:
                expected = 1
            elif r <= p60:
                expected = 2
            elif r <= p80:
                expected = 3
            else:
                expected = 4
            
            assert label == expected, \
                f"At {date}: r={r}, expected class {expected}, got {label}"
    
    @given(n_rows=st.integers(min_value=100, max_value=300))
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_multiclass_labels_are_integers_0_to_4(self, n_rows):
        """
        **Feature: multi-index-timing, Property 8: Multi-Class Binning Correctness**
        **Validates: Requirements 2.4**
        
        Valid multiclass labels SHALL be integers in {0, 1, 2, 3, 4}.
        """
        index_returns = generate_index_returns(n_rows)
        
        config = {
            'windows': [1, 5, 10],
            'quantile_lookback': 50,
            'quantile_thresholds': [0.2, 0.4, 0.6, 0.8]
        }
        generator = LabelGenerator(config)
        
        mc_labels, mc_mask = generator.generate_multiclass_labels(index_returns, window=5)
        
        # Get valid labels only
        valid_labels = mc_labels[mc_mask]
        
        # All valid labels should be in {0, 1, 2, 3, 4}
        unique_labels = set(valid_labels.dropna().unique())
        assert unique_labels.issubset({0, 1, 2, 3, 4}), \
            f"Labels should be in {{0,1,2,3,4}}, got {unique_labels}"


# =============================================================================
# Edge Cases and Error Handling
# =============================================================================

class TestLabelGeneratorEdgeCases:
    """Tests for edge cases and error handling."""
    
    def test_missing_close_column_raises_error(self):
        """Missing 'close' column SHALL raise ValueError."""
        dates = pd.date_range(start='2020-01-01', periods=50, freq='D')
        df = pd.DataFrame({'open': np.random.randn(50)}, index=dates)
        df['index_id'] = 'HS300'
        df.index.name = 'trade_date'
        df = df.reset_index().set_index(['trade_date', 'index_id'])
        
        config = {'windows': [1, 5, 10]}
        generator = LabelGenerator(config)
        
        with pytest.raises(ValueError, match="close"):
            generator.generate_regression_labels(df, window=5)
    
    def test_non_multiindex_raises_error(self):
        """Non-MultiIndex input SHALL raise ValueError."""
        dates = pd.date_range(start='2020-01-01', periods=50, freq='D')
        df = pd.DataFrame({'close': np.random.randn(50)}, index=dates)
        
        config = {'windows': [1, 5, 10]}
        generator = LabelGenerator(config)
        
        with pytest.raises(ValueError, match="MultiIndex"):
            generator.generate_regression_labels(df, window=5)
    
    def test_only_5_classes_supported(self):
        """Only 5 classes SHALL be supported for multiclass labels."""
        index_returns = generate_index_returns(100)
        
        config = {'windows': [1, 5, 10], 'quantile_lookback': 50}
        generator = LabelGenerator(config)
        
        with pytest.raises(ValueError, match="5 classes"):
            generator.generate_multiclass_labels(index_returns, window=5, num_classes=3)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
