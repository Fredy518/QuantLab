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
from hypothesis import given, settings, assume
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
    roc_auc_score,
)

from quantlab.strategy_lab.validation.metrics_calculator import (
    MetricsCalculator,
    RegressionMetrics,
    ClassificationMetrics,
)


# =============================================================================
# Strategies for generating test data
# =============================================================================

# Strategy for generating valid regression data
regression_data = st.tuples(
    # y_true: array of floats, length 2-100
    arrays(
        dtype=np.float64,
        shape=st.integers(min_value=2, max_value=100),
        elements=st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
    ),
    # y_pred: will be generated based on y_true length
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


# Strategy for generating valid classification data (binary)
classification_data = st.tuples(
    # y_true: array of 0s and 1s, length 2-100
    arrays(
        dtype=np.int64,
        shape=st.integers(min_value=2, max_value=100),
        elements=st.integers(min_value=0, max_value=1),
    ),
).flatmap(
    lambda t: st.tuples(
        st.just(t[0]),
        # y_pred: same length as y_true
        arrays(
            dtype=np.int64,
            shape=len(t[0]),
            elements=st.integers(min_value=0, max_value=1),
        ),
        # y_prob: probabilities for positive class
        arrays(
            dtype=np.float64,
            shape=len(t[0]),
            elements=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        ),
    )
)


# =============================================================================
# Property Tests for Regression Metrics
# =============================================================================

class TestRegressionMetricsProperties:
    """Property-based tests for regression metrics.
    
    **Feature: strategy-lab-restructuring, Property 4: Metrics Calculation Consistency**
    **Validates: Requirements 4.1, 4.2**
    """
    
    @given(regression_data)
    @settings(max_examples=100, deadline=None)
    def test_regression_metrics_consistency(self, data):
        """
        **Feature: strategy-lab-restructuring, Property 4: Metrics Calculation Consistency**
        **Validates: Requirements 4.1, 4.2**
        
        Property: For any (y_true, y_pred) pair, computing regression metrics
        produces identical results across multiple invocations.
        """
        y_true, y_pred = data
        
        # Compute metrics twice
        metrics1 = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        metrics2 = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        
        # Results should be identical
        assert metrics1.r2 == metrics2.r2
        assert metrics1.mse == metrics2.mse
        assert metrics1.rmse == metrics2.rmse
        assert metrics1.mae == metrics2.mae
        assert metrics1.directional_accuracy == metrics2.directional_accuracy
        assert metrics1.mape == metrics2.mape
    
    @given(regression_data)
    @settings(max_examples=100, deadline=None)
    def test_regression_metrics_match_sklearn(self, data):
        """
        **Feature: strategy-lab-restructuring, Property 4: Metrics Calculation Consistency**
        **Validates: Requirements 4.1, 4.2**
        
        Property: For any (y_true, y_pred) pair, regression metrics match
        standard sklearn implementations.
        """
        y_true, y_pred = data
        
        # Compute using MetricsCalculator
        metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        
        # Compute using sklearn directly
        expected_r2 = r2_score(y_true, y_pred)
        expected_mse = mean_squared_error(y_true, y_pred)
        expected_mae = mean_absolute_error(y_true, y_pred)
        
        # Compare with tolerance for floating point
        assert np.isclose(metrics.r2, expected_r2, rtol=1e-10)
        assert np.isclose(metrics.mse, expected_mse, rtol=1e-10)
        assert np.isclose(metrics.rmse, np.sqrt(expected_mse), rtol=1e-10)
        assert np.isclose(metrics.mae, expected_mae, rtol=1e-10)
    
    @given(regression_data)
    @settings(max_examples=100, deadline=None)
    def test_regression_metrics_valid_ranges(self, data):
        """
        **Feature: strategy-lab-restructuring, Property 4: Metrics Calculation Consistency**
        **Validates: Requirements 4.1, 4.2**
        
        Property: Regression metrics are within valid ranges.
        """
        y_true, y_pred = data
        
        metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        
        # MSE, RMSE, MAE should be non-negative
        assert metrics.mse >= 0
        assert metrics.rmse >= 0
        assert metrics.mae >= 0
        
        # Directional accuracy should be between 0 and 1
        assert 0 <= metrics.directional_accuracy <= 1
        
        # MAPE should be non-negative if present
        if metrics.mape is not None:
            assert metrics.mape >= 0


# =============================================================================
# Property Tests for Classification Metrics
# =============================================================================

class TestClassificationMetricsProperties:
    """Property-based tests for classification metrics.
    
    **Feature: strategy-lab-restructuring, Property 4: Metrics Calculation Consistency**
    **Validates: Requirements 4.1, 4.2**
    """
    
    @given(classification_data)
    @settings(max_examples=100, deadline=None)
    def test_classification_metrics_consistency(self, data):
        """
        **Feature: strategy-lab-restructuring, Property 4: Metrics Calculation Consistency**
        **Validates: Requirements 4.1, 4.2**
        
        Property: For any (y_true, y_pred, y_prob) tuple, computing classification
        metrics produces identical results across multiple invocations.
        """
        y_true, y_pred, y_prob = data
        
        # Compute metrics twice
        metrics1 = MetricsCalculator.compute_classification_metrics(y_true, y_pred, y_prob)
        metrics2 = MetricsCalculator.compute_classification_metrics(y_true, y_pred, y_prob)
        
        # Results should be identical
        assert metrics1.accuracy == metrics2.accuracy
        assert metrics1.precision == metrics2.precision
        assert metrics1.recall == metrics2.recall
        assert metrics1.f1 == metrics2.f1
        assert metrics1.auc == metrics2.auc
    
    @given(classification_data)
    @settings(max_examples=100, deadline=None)
    def test_classification_metrics_match_sklearn(self, data):
        """
        **Feature: strategy-lab-restructuring, Property 4: Metrics Calculation Consistency**
        **Validates: Requirements 4.1, 4.2**
        
        Property: For any (y_true, y_pred) pair, classification metrics match
        standard sklearn implementations.
        """
        y_true, y_pred, y_prob = data
        
        # Compute using MetricsCalculator
        metrics = MetricsCalculator.compute_classification_metrics(y_true, y_pred, y_prob)
        
        # Compute using sklearn directly
        expected_accuracy = accuracy_score(y_true, y_pred)
        expected_precision = precision_score(y_true, y_pred, zero_division=0)
        expected_recall = recall_score(y_true, y_pred, zero_division=0)
        expected_f1 = f1_score(y_true, y_pred, zero_division=0)
        
        # Compare with tolerance for floating point
        assert np.isclose(metrics.accuracy, expected_accuracy, rtol=1e-10)
        assert np.isclose(metrics.precision, expected_precision, rtol=1e-10)
        assert np.isclose(metrics.recall, expected_recall, rtol=1e-10)
        assert np.isclose(metrics.f1, expected_f1, rtol=1e-10)
        
        # Check AUC if both classes are present
        unique_classes = np.unique(y_true)
        if len(unique_classes) >= 2 and metrics.auc is not None:
            try:
                expected_auc = roc_auc_score(y_true, y_prob)
                assert np.isclose(metrics.auc, expected_auc, rtol=1e-10)
            except ValueError:
                # AUC computation can fail in edge cases
                pass
    
    @given(classification_data)
    @settings(max_examples=100, deadline=None)
    def test_classification_metrics_valid_ranges(self, data):
        """
        **Feature: strategy-lab-restructuring, Property 4: Metrics Calculation Consistency**
        **Validates: Requirements 4.1, 4.2**
        
        Property: Classification metrics are within valid ranges [0, 1].
        """
        y_true, y_pred, y_prob = data
        
        metrics = MetricsCalculator.compute_classification_metrics(y_true, y_pred, y_prob)
        
        # All metrics should be between 0 and 1
        assert 0 <= metrics.accuracy <= 1
        assert 0 <= metrics.precision <= 1
        assert 0 <= metrics.recall <= 1
        assert 0 <= metrics.f1 <= 1
        
        if metrics.auc is not None:
            assert 0 <= metrics.auc <= 1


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
    
    def test_classification_mismatched_lengths_raises(self):
        """Mismatched array lengths should raise ValueError."""
        with pytest.raises(ValueError, match="same length"):
            MetricsCalculator.compute_classification_metrics([0, 1, 1], [0, 1])
    
    def test_classification_without_prob(self):
        """Classification metrics should work without probabilities."""
        y_true = np.array([0, 1, 1, 0, 1])
        y_pred = np.array([0, 1, 0, 0, 1])
        
        metrics = MetricsCalculator.compute_classification_metrics(y_true, y_pred)
        
        assert metrics.auc is None
        assert metrics.accuracy == 0.8
    
    def test_regression_with_nan_values(self):
        """NaN values should be filtered out."""
        y_true = np.array([1.0, 2.0, np.nan, 4.0, 5.0])
        y_pred = np.array([1.1, np.nan, 3.0, 4.1, 4.8])
        
        # Should not raise, NaN values are filtered
        metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        
        # Only 3 valid pairs: (1.0, 1.1), (4.0, 4.1), (5.0, 4.8)
        assert metrics.mse >= 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
