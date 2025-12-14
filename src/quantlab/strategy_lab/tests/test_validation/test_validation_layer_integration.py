# -*- coding: utf-8 -*-
"""
Integration tests for the Validation Layer.

Tests the integration between:
- MetricsCalculator for various metric calculations
- TimeSeriesCV for cross-validation strategies

Requirements: 4.1, 4.2, 7.1, 7.3
"""

import numpy as np
import pandas as pd
import pytest

from quantlab.strategy_lab.validation import (
    MetricsCalculator,
    RegressionMetrics,
    ClassificationMetrics,
    TimeSeriesCV,
    ExpandingWindowCV,
    SlidingWindowCV,
    CVStrategy,
    CVSplit,
    CVError,
    create_cv,
    SignificanceTest,
    SignificanceResult,
    bootstrap_test,
    t_test_returns,
)


# =============================================================================
# MetricsCalculator Integration Tests
# =============================================================================

class TestMetricsCalculatorIntegration:
    """Integration tests for MetricsCalculator."""
    
    def test_regression_metrics_with_numpy_arrays(self):
        """Test regression metrics with numpy arrays."""
        y_true = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        y_pred = np.array([1.1, 2.2, 2.9, 4.1, 4.8])
        
        metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        
        assert isinstance(metrics, RegressionMetrics)
        assert metrics.r2 > 0.9
        assert metrics.mse > 0
        assert metrics.rmse > 0
        assert metrics.mae > 0
    
    def test_classification_metrics_with_numpy_arrays(self):
        """Test classification metrics with numpy arrays."""
        y_true = np.array([0, 1, 1, 0, 1, 0, 1, 1])
        y_pred = np.array([0, 1, 0, 0, 1, 1, 1, 1])
        y_prob = np.array([0.2, 0.8, 0.4, 0.3, 0.9, 0.6, 0.85, 0.95])
        
        metrics = MetricsCalculator.compute_classification_metrics(y_true, y_pred, y_prob)
        
        assert isinstance(metrics, ClassificationMetrics)
        assert 0 <= metrics.accuracy <= 1
        assert 0 <= metrics.precision <= 1
        assert 0 <= metrics.recall <= 1


# =============================================================================
# TimeSeriesCV Integration Tests
# =============================================================================

class TestTimeSeriesCVIntegration:
    """Integration tests for TimeSeriesCV."""
    
    def test_expanding_window_cv_basic(self):
        """Test basic expanding window cross-validation."""
        X = np.arange(100).reshape(-1, 1)
        cv = ExpandingWindowCV(n_splits=3)
        
        splits = list(cv.split(X))
        
        assert len(splits) == 3
        
        for i, split in enumerate(splits):
            assert isinstance(split, CVSplit)
            assert split.fold_id == i + 1
            assert split.train_start == 0
    
    def test_expanding_window_cv_no_overlap(self):
        """Test that train and test sets don't overlap."""
        X = np.arange(100).reshape(-1, 1)
        cv = ExpandingWindowCV(n_splits=5)
        
        for split in cv.split(X):
            train_set = set(split.train_indices)
            test_set = set(split.test_indices)
            
            assert len(train_set & test_set) == 0
            assert split.test_start > split.train_end
    
    def test_create_cv_factory_expanding(self):
        """Test create_cv factory for expanding strategy."""
        cv = create_cv('expanding', n_splits=5)
        
        assert isinstance(cv, ExpandingWindowCV)
        assert cv.n_splits == 5
    
    def test_create_cv_factory_sliding(self):
        """Test create_cv factory for sliding strategy."""
        cv = create_cv(CVStrategy.SLIDING, n_splits=3)
        
        assert isinstance(cv, SlidingWindowCV)
        assert cv.n_splits == 3


# =============================================================================
# SignificanceTest Integration Tests
# =============================================================================

class TestSignificanceTestIntegration:
    """Integration tests for SignificanceTest."""
    
    def test_significance_test_basic(self):
        """Test basic significance testing."""
        np.random.seed(42)
        strategy_returns = np.random.randn(252) * 0.02 + 0.001
        
        test = SignificanceTest(
            strategy_returns=strategy_returns,
            confidence_level=0.95,
            n_bootstrap=1000,
            seed=42,
        )
        
        results = test.run_all()
        
        assert 't_test' in results
        assert 'bootstrap_mean' in results
        
        for name, result in results.items():
            assert isinstance(result, SignificanceResult)
            assert 0 <= result.p_value <= 1
    
    def test_bootstrap_test_function(self):
        """Test bootstrap_test function directly."""
        np.random.seed(42)
        returns = np.random.randn(100) * 0.02 + 0.005
        
        result = bootstrap_test(
            strategy_returns=returns,
            metric='mean',
            n_bootstrap=500,
            seed=42,
        )
        
        assert isinstance(result, SignificanceResult)
        assert 0 <= result.p_value <= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
