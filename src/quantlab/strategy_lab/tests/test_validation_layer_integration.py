# -*- coding: utf-8 -*-
"""
Integration tests for the Validation Layer.

Tests the integration between:
- MetricsCalculator for various metric calculations
- TimeSeriesCV for cross-validation strategies

Requirements: 4.1, 4.2
"""

import numpy as np
import pandas as pd
import pytest

from quantlab.strategy_lab.validation import (
    # Metrics Calculator
    MetricsCalculator,
    RegressionMetrics,
    ClassificationMetrics,
    MetricsComputationError,
    # Time Series CV
    TimeSeriesCV,
    ExpandingWindowCV,
    SlidingWindowCV,
    CVStrategy,
    CVSplit,
    CVError,
    create_cv,
    # Significance Tests
    SignificanceTest,
    SignificanceResult,
    bootstrap_test,
    t_test_returns,
)


# =============================================================================
# MetricsCalculator Integration Tests
# =============================================================================

class TestMetricsCalculatorIntegration:
    """Integration tests for MetricsCalculator.
    
    Requirements: 4.1, 4.2
    """
    
    def test_regression_metrics_with_numpy_arrays(self):
        """Test regression metrics with numpy arrays."""
        y_true = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        y_pred = np.array([1.1, 2.2, 2.9, 4.1, 4.8])
        
        metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        
        assert isinstance(metrics, RegressionMetrics)
        assert metrics.r2 > 0.9  # High correlation expected
        assert metrics.mse > 0
        assert metrics.rmse > 0
        assert metrics.mae > 0
        assert 0 <= metrics.directional_accuracy <= 1
    
    def test_regression_metrics_with_pandas_series(self):
        """Test regression metrics with pandas Series."""
        y_true = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        y_pred = pd.Series([1.1, 2.2, 2.9, 4.1, 4.8])
        
        metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        
        assert isinstance(metrics, RegressionMetrics)
        assert metrics.r2 > 0.9
    
    def test_regression_metrics_with_lists(self):
        """Test regression metrics with Python lists."""
        y_true = [1.0, 2.0, 3.0, 4.0, 5.0]
        y_pred = [1.1, 2.2, 2.9, 4.1, 4.8]
        
        metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        
        assert isinstance(metrics, RegressionMetrics)
        assert metrics.r2 > 0.9
    
    def test_regression_metrics_to_dict(self):
        """Test regression metrics conversion to dictionary."""
        y_true = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        y_pred = np.array([1.1, 2.2, 2.9, 4.1, 4.8])
        
        metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        metrics_dict = metrics.to_dict()
        
        assert 'r2' in metrics_dict
        assert 'mse' in metrics_dict
        assert 'rmse' in metrics_dict
        assert 'mae' in metrics_dict
        assert 'directional_accuracy' in metrics_dict

    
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
        assert 0 <= metrics.f1 <= 1
        assert metrics.auc is not None
        assert 0 <= metrics.auc <= 1
    
    def test_classification_metrics_without_probabilities(self):
        """Test classification metrics without probability predictions."""
        y_true = np.array([0, 1, 1, 0, 1])
        y_pred = np.array([0, 1, 0, 0, 1])
        
        metrics = MetricsCalculator.compute_classification_metrics(y_true, y_pred)
        
        assert isinstance(metrics, ClassificationMetrics)
        assert metrics.auc is None  # No probabilities provided
        assert metrics.accuracy == 0.8  # 4/5 correct
    
    def test_classification_metrics_to_dict(self):
        """Test classification metrics conversion to dictionary."""
        y_true = np.array([0, 1, 1, 0, 1])
        y_pred = np.array([0, 1, 0, 0, 1])
        
        metrics = MetricsCalculator.compute_classification_metrics(y_true, y_pred)
        metrics_dict = metrics.to_dict()
        
        assert 'accuracy' in metrics_dict
        assert 'precision' in metrics_dict
        assert 'recall' in metrics_dict
        assert 'f1' in metrics_dict
        assert 'auc' in metrics_dict
    
    def test_metrics_with_perfect_predictions(self):
        """Test metrics with perfect predictions."""
        y_true = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        y_pred = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        
        metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        
        assert metrics.r2 == 1.0
        assert metrics.mse == 0.0
        assert metrics.rmse == 0.0
        assert metrics.mae == 0.0
        assert metrics.directional_accuracy == 1.0
    
    def test_metrics_error_handling(self):
        """Test error handling for invalid inputs."""
        # Empty arrays
        with pytest.raises(ValueError, match="cannot be empty"):
            MetricsCalculator.compute_regression_metrics([], [])
        
        # Mismatched lengths
        with pytest.raises(ValueError, match="same length"):
            MetricsCalculator.compute_regression_metrics([1, 2, 3], [1, 2])


# =============================================================================
# TimeSeriesCV Integration Tests
# =============================================================================

class TestTimeSeriesCVIntegration:
    """Integration tests for TimeSeriesCV.
    
    Requirements: 4.1, 4.2
    """
    
    def test_expanding_window_cv_basic(self):
        """Test basic expanding window cross-validation."""
        X = np.arange(100).reshape(-1, 1)
        cv = ExpandingWindowCV(n_splits=3)
        
        splits = list(cv.split(X))
        
        assert len(splits) == 3
        
        # Check that training sets expand
        for i, split in enumerate(splits):
            assert isinstance(split, CVSplit)
            assert split.fold_id == i + 1
            assert split.train_start == 0  # Always starts from 0
            
            # Training set should expand with each fold
            if i > 0:
                assert len(split.train_indices) > len(splits[i-1].train_indices)
    
    def test_expanding_window_cv_no_overlap(self):
        """Test that train and test sets don't overlap."""
        X = np.arange(100).reshape(-1, 1)
        cv = ExpandingWindowCV(n_splits=5)
        
        for split in cv.split(X):
            train_set = set(split.train_indices)
            test_set = set(split.test_indices)
            
            # No overlap between train and test
            assert len(train_set & test_set) == 0
            
            # Test comes after train
            assert split.test_start > split.train_end
    
    def test_expanding_window_cv_with_gap(self):
        """Test expanding window CV with gap between train and test."""
        X = np.arange(400).reshape(-1, 1)  # Enough samples to accommodate gap
        gap = 5
        cv = ExpandingWindowCV(n_splits=3, gap=gap)
        
        for split in cv.split(X):
            # Gap should exist between train end and test start
            assert split.test_start - split.train_end - 1 >= gap
    
    def test_sliding_window_cv_basic(self):
        """Test basic sliding window cross-validation."""
        X = np.arange(100).reshape(-1, 1)
        cv = SlidingWindowCV(n_splits=3)
        
        splits = list(cv.split(X))
        
        assert len(splits) == 3
        
        # Check that windows slide
        for i, split in enumerate(splits):
            assert isinstance(split, CVSplit)
            assert split.fold_id == i + 1
            
            # Training start should increase with each fold
            if i > 0:
                assert split.train_start > splits[i-1].train_start
    
    def test_sliding_window_cv_fixed_train_size(self):
        """Test sliding window CV with fixed training size."""
        X = np.arange(100).reshape(-1, 1)
        train_size = 30
        cv = SlidingWindowCV(n_splits=3, train_size=train_size)
        
        for split in cv.split(X):
            # Training size should be fixed
            assert len(split.train_indices) == train_size
    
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
    
    def test_cv_with_pandas_dataframe(self):
        """Test CV with pandas DataFrame."""
        X = pd.DataFrame({'feature': np.arange(100)})
        cv = ExpandingWindowCV(n_splits=3)
        
        splits = list(cv.split(X))
        
        assert len(splits) == 3
        
        # Should work with DataFrame indexing
        for split in splits:
            X_train = X.iloc[split.train_indices]
            X_test = X.iloc[split.test_indices]
            
            assert len(X_train) > 0
            assert len(X_test) > 0
    
    def test_cv_error_handling(self):
        """Test CV error handling for invalid inputs."""
        # Too few samples
        X = np.arange(5).reshape(-1, 1)
        cv = ExpandingWindowCV(n_splits=10)
        
        with pytest.raises(CVError):
            list(cv.split(X))
        
        # Empty data
        X_empty = np.array([]).reshape(0, 1)
        cv = ExpandingWindowCV(n_splits=3)
        
        with pytest.raises(CVError, match="cannot be empty"):
            list(cv.split(X_empty))
    
    def test_cv_n_splits_validation(self):
        """Test that n_splits must be at least 2."""
        with pytest.raises(ValueError, match="at least 2"):
            ExpandingWindowCV(n_splits=1)
    
    def test_cv_gap_validation(self):
        """Test that gap must be non-negative."""
        with pytest.raises(ValueError, match="non-negative"):
            ExpandingWindowCV(n_splits=3, gap=-1)


# =============================================================================
# Integration: MetricsCalculator + TimeSeriesCV
# =============================================================================

class TestMetricsAndCVIntegration:
    """Integration tests combining MetricsCalculator and TimeSeriesCV.
    
    Requirements: 4.1, 4.2
    """
    
    def test_cv_with_metrics_calculation(self):
        """Test computing metrics across CV folds."""
        # Generate synthetic data
        np.random.seed(42)
        n_samples = 100
        X = np.random.randn(n_samples, 5)
        y = X[:, 0] * 2 + X[:, 1] * 0.5 + np.random.randn(n_samples) * 0.1
        
        cv = ExpandingWindowCV(n_splits=3)
        fold_metrics = []
        
        for split in cv.split(X):
            # Simple linear model (mean prediction for simplicity)
            y_train = y[split.train_indices]
            y_test = y[split.test_indices]
            
            # Predict using training mean
            y_pred = np.full_like(y_test, y_train.mean())
            
            # Compute metrics
            metrics = MetricsCalculator.compute_regression_metrics(y_test, y_pred)
            fold_metrics.append(metrics)
        
        assert len(fold_metrics) == 3
        
        # All metrics should be valid
        for metrics in fold_metrics:
            assert isinstance(metrics, RegressionMetrics)
            assert not np.isnan(metrics.mse)
            assert not np.isnan(metrics.mae)
    
    def test_cv_classification_metrics(self):
        """Test computing classification metrics across CV folds."""
        # Generate synthetic classification data
        np.random.seed(42)
        n_samples = 100
        X = np.random.randn(n_samples, 5)
        y = (X[:, 0] + X[:, 1] > 0).astype(int)
        
        cv = ExpandingWindowCV(n_splits=3)
        fold_metrics = []
        
        for split in cv.split(X):
            y_train = y[split.train_indices]
            y_test = y[split.test_indices]
            
            # Simple majority class prediction
            majority_class = int(y_train.mean() > 0.5)
            y_pred = np.full_like(y_test, majority_class)
            
            # Compute metrics
            metrics = MetricsCalculator.compute_classification_metrics(y_test, y_pred)
            fold_metrics.append(metrics)
        
        assert len(fold_metrics) == 3
        
        # All metrics should be valid
        for metrics in fold_metrics:
            assert isinstance(metrics, ClassificationMetrics)
            assert 0 <= metrics.accuracy <= 1


# =============================================================================
# SignificanceTest Integration Tests
# =============================================================================

class TestSignificanceTestIntegration:
    """Integration tests for SignificanceTest.
    
    Requirements: 4.1, 4.2
    """
    
    def test_significance_test_basic(self):
        """Test basic significance testing."""
        np.random.seed(42)
        # Generate returns with positive mean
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
        assert 'sharpe_test' in results
        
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
        assert result.test_name == "Bootstrap检验 (mean)"
        assert 0 <= result.p_value <= 1
        assert 'ci_lower' in result.details
        assert 'ci_upper' in result.details
    
    def test_t_test_function(self):
        """Test t_test_returns function directly."""
        np.random.seed(42)
        returns = np.random.randn(100) * 0.02 + 0.005
        
        result = t_test_returns(
            strategy_returns=returns,
            confidence_level=0.95,
        )
        
        assert isinstance(result, SignificanceResult)
        assert result.test_name == "t检验"
        assert 0 <= result.p_value <= 1
    
    def test_significance_test_with_benchmark(self):
        """Test significance testing with benchmark comparison."""
        np.random.seed(42)
        strategy_returns = np.random.randn(252) * 0.02 + 0.002
        benchmark_returns = np.random.randn(252) * 0.02 + 0.001
        
        test = SignificanceTest(
            strategy_returns=strategy_returns,
            benchmark_returns=benchmark_returns,
            n_bootstrap=500,
            seed=42,
        )
        
        results = test.run_all()
        
        # Should include permutation test when benchmark is provided
        assert 'permutation_mean' in results
    
    def test_significance_test_summary(self):
        """Test significance test summary generation."""
        np.random.seed(42)
        returns = np.random.randn(100) * 0.02 + 0.005
        
        test = SignificanceTest(
            strategy_returns=returns,
            n_bootstrap=500,
            seed=42,
        )
        
        summary = test.summary()
        
        assert isinstance(summary, str)
        assert "统计显著性检验摘要" in summary
        assert "样本量" in summary
    
    def test_significance_test_to_dataframe(self):
        """Test significance test results to DataFrame conversion."""
        np.random.seed(42)
        returns = np.random.randn(100) * 0.02 + 0.005
        
        test = SignificanceTest(
            strategy_returns=returns,
            n_bootstrap=500,
            seed=42,
        )
        
        df = test.to_dataframe()
        
        assert isinstance(df, pd.DataFrame)
        assert 'test' in df.columns
        assert 'p_value' in df.columns
        assert 'is_significant' in df.columns


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
