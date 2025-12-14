# -*- coding: utf-8 -*-
"""
Property-based tests for MetricsCalculator.

**Feature: strategy-lab-restructuring, Property 4: Metrics Calculation Consistency**
**Validates: Requirements 4.1, 4.2**

Tests verify that:
1. Computing metrics produces identical results across multiple invocations
2. Results match standard sklearn implementations
"""

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
)

from quantlab.strategy_lab.validation.metrics_calculator import (
    MetricsCalculator,
    RegressionMetrics,
    ClassificationMetrics,
)


# =============================================================================
# Strategies for generating test data
# =============================================================================

regression_data = st.tuples(
    arrays(
        dtype=np.float64,
        shape=st.integers(min_value=2, max_value=100),
        elements=st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
    ),
).flatmap(
    lambda t: st.tuples(
        st.just(t[0]),
        arrays(
            dtype=np.float64,
            shape=len(t[0]),
            elements=st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
        ),
    )
)


# =============================================================================
# Property Tests for Regression Metrics
# =============================================================================

class TestRegressionMetricsProperties:
    """Property-based tests for regression metrics."""
    
    @given(regression_data)
    @settings(max_examples=100, deadline=None)
    def test_regression_metrics_consistency(self, data):
        """Computing regression metrics produces identical results across invocations."""
        y_true, y_pred = data
        
        metrics1 = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        metrics2 = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        
        assert metrics1.r2 == metrics2.r2
        assert metrics1.mse == metrics2.mse
        assert metrics1.rmse == metrics2.rmse
        assert metrics1.mae == metrics2.mae
    
    @given(regression_data)
    @settings(max_examples=100, deadline=None)
    def test_regression_metrics_match_sklearn(self, data):
        """Regression metrics match standard sklearn implementations."""
        y_true, y_pred = data
        
        metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        
        expected_r2 = r2_score(y_true, y_pred)
        expected_mse = mean_squared_error(y_true, y_pred)
        expected_mae = mean_absolute_error(y_true, y_pred)
        
        assert np.isclose(metrics.r2, expected_r2, rtol=1e-10)
        assert np.isclose(metrics.mse, expected_mse, rtol=1e-10)
        assert np.isclose(metrics.mae, expected_mae, rtol=1e-10)
    
    @given(regression_data)
    @settings(max_examples=100, deadline=None)
    def test_regression_metrics_valid_ranges(self, data):
        """Regression metrics are within valid ranges."""
        y_true, y_pred = data
        
        metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        
        assert metrics.mse >= 0
        assert metrics.rmse >= 0
        assert metrics.mae >= 0
        assert 0 <= metrics.directional_accuracy <= 1


# =============================================================================
# Edge Case Tests
# =============================================================================

class TestMetricsEdgeCases:
    """Edge case tests for MetricsCalculator."""
    
    def test_regression_empty_array_raises(self):
        """Empty arrays should raise ValueError."""
        with pytest.raises(ValueError, match="cannot be empty"):
            MetricsCalculator.compute_regression_metrics([], [])
    
    def test_regression_mismatched_lengths_raises(self):
        """Mismatched array lengths should raise ValueError."""
        with pytest.raises(ValueError, match="same length"):
            MetricsCalculator.compute_regression_metrics([1, 2, 3], [1, 2])
    
    def test_classification_empty_array_raises(self):
        """Empty arrays should raise ValueError."""
        with pytest.raises(ValueError, match="cannot be empty"):
            MetricsCalculator.compute_classification_metrics([], [])


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
