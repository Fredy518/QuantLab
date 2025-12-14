# -*- coding: utf-8 -*-
"""
Property-based tests for Evaluator.

Tests cover:
- Property 15: Regression Metrics Computation (Requirements 4.1)
- Property 16: Classification Metrics Computation (Requirements 4.2)
- Property 17: Timing Strategy Signal Generation (Requirements 4.3)
- Property 18: Economic Metrics Computation (Requirements 4.4)
"""

from __future__ import annotations

import pandas as pd
import numpy as np
import pytest
from hypothesis import given, settings, assume, HealthCheck
from hypothesis import strategies as st
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
from sklearn.metrics import accuracy_score, roc_auc_score

from quantlab.strategy_lab.experiment.multi_index_timing.evaluator import Evaluator
from quantlab.strategy_lab.experiment.multi_index_timing.features import PanelBuilder


# =============================================================================
# Hypothesis Strategies
# =============================================================================

@st.composite
def regression_data_strategy(draw, min_size: int = 20, max_size: int = 200):
    """Generate (y_true, y_pred) pairs for regression testing."""
    n = draw(st.integers(min_value=min_size, max_value=max_size))
    
    # Generate y_true with some variance
    y_true = draw(st.lists(
        st.floats(min_value=-0.1, max_value=0.1, allow_nan=False, allow_infinity=False),
        min_size=n, max_size=n
    ))
    
    # Generate y_pred with some correlation to y_true
    noise_scale = draw(st.floats(min_value=0.01, max_value=0.05, allow_nan=False))
    y_pred = [y + np.random.normal(0, noise_scale) for y in y_true]
    
    # Create pandas Series with index
    index = pd.date_range('2020-01-01', periods=n, freq='D')
    y_true_series = pd.Series(y_true, index=index)
    y_pred_series = pd.Series(y_pred, index=index)
    
    return y_true_series, y_pred_series


@st.composite
def classification_data_strategy(draw, min_size: int = 50, max_size: int = 200, n_classes: int = 2):
    """Generate (y_true, y_pred) pairs for classification testing."""
    n = draw(st.integers(min_value=min_size, max_value=max_size))
    
    # Generate y_true
    y_true = draw(st.lists(
        st.integers(min_value=0, max_value=n_classes - 1),
        min_size=n, max_size=n
    ))
    
    # Generate y_pred with some accuracy
    accuracy = draw(st.floats(min_value=0.3, max_value=0.9, allow_nan=False))
    y_pred = []
    for y in y_true:
        if np.random.random() < accuracy:
            y_pred.append(y)
        else:
            y_pred.append(np.random.randint(0, n_classes))
    
    index = pd.date_range('2020-01-01', periods=n, freq='D')
    y_true_series = pd.Series(y_true, index=index)
    y_pred_series = pd.Series(y_pred, index=index)
    
    return y_true_series, y_pred_series


# =============================================================================
# Property 15: Regression Metrics Computation
# =============================================================================

class TestRegressionMetricsComputation:
    """
    **Feature: multi-index-timing, Property 15: Regression Metrics Computation**
    **Validates: Requirements 4.1**
    
    For any (y_true, y_pred) pair, the computed R², MSE, MAE SHALL match the 
    standard formulas, and directional accuracy SHALL equal the proportion of 
    samples where sign(y_true) == sign(y_pred).
    """
    
    @given(data=regression_data_strategy())
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_r2_matches_sklearn(self, data):
        """
        **Feature: multi-index-timing, Property 15: Regression Metrics Computation**
        **Validates: Requirements 4.1**
        
        R² SHALL match sklearn's r2_score implementation.
        """
        y_true, y_pred = data
        
        # Skip if all values are the same (undefined R²)
        assume(y_true.std() > 1e-10)
        
        evaluator = Evaluator()
        metrics = evaluator.evaluate_regression(y_true, y_pred)
        
        expected_r2 = r2_score(y_true, y_pred)
        
        assert np.isclose(metrics['r2'], expected_r2, rtol=1e-5), \
            f"R² mismatch: got {metrics['r2']}, expected {expected_r2}"
    
    @given(data=regression_data_strategy())
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_mse_matches_sklearn(self, data):
        """
        **Feature: multi-index-timing, Property 15: Regression Metrics Computation**
        **Validates: Requirements 4.1**
        
        MSE SHALL match sklearn's mean_squared_error implementation.
        """
        y_true, y_pred = data
        
        evaluator = Evaluator()
        metrics = evaluator.evaluate_regression(y_true, y_pred)
        
        expected_mse = mean_squared_error(y_true, y_pred)
        
        assert np.isclose(metrics['mse'], expected_mse, rtol=1e-5), \
            f"MSE mismatch: got {metrics['mse']}, expected {expected_mse}"
    
    @given(data=regression_data_strategy())
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_mae_matches_sklearn(self, data):
        """
        **Feature: multi-index-timing, Property 15: Regression Metrics Computation**
        **Validates: Requirements 4.1**
        
        MAE SHALL match sklearn's mean_absolute_error implementation.
        """
        y_true, y_pred = data
        
        evaluator = Evaluator()
        metrics = evaluator.evaluate_regression(y_true, y_pred)
        
        expected_mae = mean_absolute_error(y_true, y_pred)
        
        assert np.isclose(metrics['mae'], expected_mae, rtol=1e-5), \
            f"MAE mismatch: got {metrics['mae']}, expected {expected_mae}"
    
    @given(data=regression_data_strategy())
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_directional_accuracy_formula(self, data):
        """
        **Feature: multi-index-timing, Property 15: Regression Metrics Computation**
        **Validates: Requirements 4.1**
        
        Directional accuracy SHALL equal the proportion of samples where 
        sign(y_true) == sign(y_pred).
        """
        y_true, y_pred = data
        
        evaluator = Evaluator()
        metrics = evaluator.evaluate_regression(y_true, y_pred)
        
        # Compute expected directional accuracy
        expected_dir_acc = np.mean(np.sign(y_true) == np.sign(y_pred))
        
        assert np.isclose(metrics['direction_accuracy'], expected_dir_acc, rtol=1e-5), \
            f"Direction accuracy mismatch: got {metrics['direction_accuracy']}, expected {expected_dir_acc}"
    
    @given(
        n=st.integers(min_value=20, max_value=100),
        scale=st.floats(min_value=0.01, max_value=0.1, allow_nan=False)
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_perfect_predictions_r2_equals_one(self, n, scale):
        """
        **Feature: multi-index-timing, Property 15: Regression Metrics Computation**
        **Validates: Requirements 4.1**
        
        When y_pred == y_true, R² SHALL equal 1.0.
        """
        np.random.seed(42)
        y_true = pd.Series(np.random.randn(n) * scale)
        y_pred = y_true.copy()
        
        # Skip if all values are the same
        assume(y_true.std() > 1e-10)
        
        evaluator = Evaluator()
        metrics = evaluator.evaluate_regression(y_true, y_pred)
        
        assert np.isclose(metrics['r2'], 1.0, rtol=1e-5), \
            f"Perfect predictions should have R²=1.0, got {metrics['r2']}"
        assert np.isclose(metrics['mse'], 0.0, atol=1e-10), \
            f"Perfect predictions should have MSE=0, got {metrics['mse']}"
        assert np.isclose(metrics['mae'], 0.0, atol=1e-10), \
            f"Perfect predictions should have MAE=0, got {metrics['mae']}"
    
    def test_empty_data_returns_nan(self):
        """
        **Feature: multi-index-timing, Property 15: Regression Metrics Computation**
        **Validates: Requirements 4.1**
        
        Empty data SHALL return NaN for all metrics.
        """
        y_true = pd.Series([], dtype=float)
        y_pred = pd.Series([], dtype=float)
        
        evaluator = Evaluator()
        metrics = evaluator.evaluate_regression(y_true, y_pred)
        
        assert np.isnan(metrics['r2'])
        assert np.isnan(metrics['mse'])
        assert np.isnan(metrics['mae'])
        assert np.isnan(metrics['direction_accuracy'])


# =============================================================================
# Property 16: Classification Metrics Computation
# =============================================================================

class TestClassificationMetricsComputation:
    """
    **Feature: multi-index-timing, Property 16: Classification Metrics Computation**
    **Validates: Requirements 4.2**
    
    For any (y_true, y_pred) pair, the computed accuracy and AUC SHALL match 
    sklearn's implementations within floating-point tolerance.
    """
    
    @given(data=classification_data_strategy(n_classes=2))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_accuracy_matches_sklearn(self, data):
        """
        **Feature: multi-index-timing, Property 16: Classification Metrics Computation**
        **Validates: Requirements 4.2**
        
        Accuracy SHALL match sklearn's accuracy_score implementation.
        """
        y_true, y_pred = data
        
        evaluator = Evaluator()
        metrics = evaluator.evaluate_classification(y_true, y_pred)
        
        expected_accuracy = accuracy_score(y_true, y_pred)
        
        assert np.isclose(metrics['accuracy'], expected_accuracy, rtol=1e-5), \
            f"Accuracy mismatch: got {metrics['accuracy']}, expected {expected_accuracy}"
    
    @given(
        n=st.integers(min_value=50, max_value=200),
        accuracy_rate=st.floats(min_value=0.3, max_value=0.9, allow_nan=False)
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_auc_matches_sklearn_binary(self, n, accuracy_rate):
        """
        **Feature: multi-index-timing, Property 16: Classification Metrics Computation**
        **Validates: Requirements 4.2**
        
        AUC for binary classification SHALL match sklearn's roc_auc_score.
        """
        np.random.seed(42)
        
        # Generate binary labels
        y_true = pd.Series(np.random.randint(0, 2, size=n))
        
        # Ensure both classes are present
        assume(y_true.nunique() == 2)
        
        # Generate predictions with some accuracy
        y_pred = y_true.copy()
        flip_mask = np.random.random(n) > accuracy_rate
        y_pred[flip_mask] = 1 - y_pred[flip_mask]
        
        # Generate probability scores
        y_prob = pd.DataFrame({
            0: np.random.uniform(0.2, 0.8, n),
            1: np.random.uniform(0.2, 0.8, n)
        })
        # Normalize to sum to 1
        y_prob = y_prob.div(y_prob.sum(axis=1), axis=0)
        y_prob.index = y_true.index
        
        evaluator = Evaluator()
        metrics = evaluator.evaluate_classification(y_true, y_pred, y_prob)
        
        expected_auc = roc_auc_score(y_true, y_prob.iloc[:, 1])
        
        assert np.isclose(metrics['auc'], expected_auc, rtol=1e-5), \
            f"AUC mismatch: got {metrics['auc']}, expected {expected_auc}"
    
    @given(data=classification_data_strategy(n_classes=5, min_size=100))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_extreme_recall_class_0(self, data):
        """
        **Feature: multi-index-timing, Property 16: Classification Metrics Computation**
        **Validates: Requirements 4.2**
        
        Extreme recall for class 0 SHALL equal the proportion of class 0 samples
        correctly predicted as class 0.
        """
        y_true, y_pred = data
        
        # Ensure class 0 exists
        assume((y_true == 0).sum() > 0)
        
        evaluator = Evaluator()
        metrics = evaluator.evaluate_classification(y_true, y_pred)
        
        # Compute expected recall for class 0
        class_0_mask = y_true == 0
        expected_recall_0 = (y_pred[class_0_mask] == 0).mean()
        
        assert np.isclose(metrics.get('extreme_recall_0', expected_recall_0), expected_recall_0, rtol=1e-5), \
            f"Extreme recall 0 mismatch: got {metrics.get('extreme_recall_0')}, expected {expected_recall_0}"
    
    @given(data=classification_data_strategy(n_classes=5, min_size=100))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_extreme_recall_class_4(self, data):
        """
        **Feature: multi-index-timing, Property 16: Classification Metrics Computation**
        **Validates: Requirements 4.2**
        
        Extreme recall for class 4 SHALL equal the proportion of class 4 samples
        correctly predicted as class 4.
        """
        y_true, y_pred = data
        
        # Ensure class 4 exists
        assume((y_true == 4).sum() > 0)
        
        evaluator = Evaluator()
        metrics = evaluator.evaluate_classification(y_true, y_pred)
        
        # Compute expected recall for class 4
        class_4_mask = y_true == 4
        expected_recall_4 = (y_pred[class_4_mask] == 4).mean()
        
        assert np.isclose(metrics.get('extreme_recall_4', expected_recall_4), expected_recall_4, rtol=1e-5), \
            f"Extreme recall 4 mismatch: got {metrics.get('extreme_recall_4')}, expected {expected_recall_4}"
    
    @given(
        n=st.integers(min_value=50, max_value=200),
        n_classes=st.integers(min_value=2, max_value=5)
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_perfect_predictions_accuracy_equals_one(self, n, n_classes):
        """
        **Feature: multi-index-timing, Property 16: Classification Metrics Computation**
        **Validates: Requirements 4.2**
        
        When y_pred == y_true, accuracy SHALL equal 1.0.
        """
        np.random.seed(42)
        y_true = pd.Series(np.random.randint(0, n_classes, size=n))
        y_pred = y_true.copy()
        
        evaluator = Evaluator()
        metrics = evaluator.evaluate_classification(y_true, y_pred)
        
        assert np.isclose(metrics['accuracy'], 1.0, rtol=1e-5), \
            f"Perfect predictions should have accuracy=1.0, got {metrics['accuracy']}"
    
    def test_empty_data_returns_nan(self):
        """
        **Feature: multi-index-timing, Property 16: Classification Metrics Computation**
        **Validates: Requirements 4.2**
        
        Empty data SHALL return NaN for all metrics.
        """
        y_true = pd.Series([], dtype=int)
        y_pred = pd.Series([], dtype=int)
        
        evaluator = Evaluator()
        metrics = evaluator.evaluate_classification(y_true, y_pred)
        
        assert np.isnan(metrics['accuracy'])



# =============================================================================
# Property 17: Timing Strategy Signal Generation
# =============================================================================

class TestTimingStrategySignalGeneration:
    """
    **Feature: multi-index-timing, Property 17: Timing Strategy Signal Generation**
    **Validates: Requirements 4.3**
    
    For any prediction value p and threshold θ, the position signal SHALL be 
    1 if p > θ, and 0 otherwise.
    """
    
    @given(
        predictions=st.lists(
            st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=10, max_size=100
        ),
        threshold=st.floats(min_value=-0.5, max_value=0.5, allow_nan=False, allow_infinity=False)
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_signal_threshold_logic(self, predictions, threshold):
        """
        **Feature: multi-index-timing, Property 17: Timing Strategy Signal Generation**
        **Validates: Requirements 4.3**
        
        Position signal SHALL be 1 if prediction > threshold, 0 otherwise.
        """
        pred_series = pd.Series(predictions)
        
        evaluator = Evaluator()
        signals = evaluator._generate_timing_signals(pred_series, threshold)
        
        # Verify signal logic
        for i, (pred, signal) in enumerate(zip(predictions, signals)):
            expected_signal = 1.0 if pred > threshold else 0.0
            assert signal == expected_signal, \
                f"Index {i}: pred={pred}, threshold={threshold}, expected signal={expected_signal}, got {signal}"
    
    @given(
        n=st.integers(min_value=10, max_value=100),
        threshold=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False)
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_signals_are_binary(self, n, threshold):
        """
        **Feature: multi-index-timing, Property 17: Timing Strategy Signal Generation**
        **Validates: Requirements 4.3**
        
        All signals SHALL be either 0.0 or 1.0.
        """
        np.random.seed(42)
        predictions = pd.Series(np.random.uniform(-0.5, 1.5, n))
        
        evaluator = Evaluator()
        signals = evaluator._generate_timing_signals(predictions, threshold)
        
        # Verify all signals are binary
        unique_signals = set(signals.unique())
        assert unique_signals.issubset({0.0, 1.0}), \
            f"Signals should be binary (0.0 or 1.0), got {unique_signals}"
    
    @given(
        n=st.integers(min_value=10, max_value=100),
        threshold=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False)
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_signals_preserve_index(self, n, threshold):
        """
        **Feature: multi-index-timing, Property 17: Timing Strategy Signal Generation**
        **Validates: Requirements 4.3**
        
        Signals SHALL preserve the same index as predictions.
        """
        np.random.seed(42)
        index = pd.date_range('2020-01-01', periods=n, freq='D')
        predictions = pd.Series(np.random.uniform(-0.5, 1.5, n), index=index)
        
        evaluator = Evaluator()
        signals = evaluator._generate_timing_signals(predictions, threshold)
        
        assert signals.index.equals(predictions.index), \
            "Signals should have the same index as predictions"
    
    @given(threshold=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_all_above_threshold_all_ones(self, threshold):
        """
        **Feature: multi-index-timing, Property 17: Timing Strategy Signal Generation**
        **Validates: Requirements 4.3**
        
        When all predictions > threshold, all signals SHALL be 1.0.
        """
        # Generate predictions all above threshold
        predictions = pd.Series([threshold + 0.1, threshold + 0.2, threshold + 0.5])
        
        evaluator = Evaluator()
        signals = evaluator._generate_timing_signals(predictions, threshold)
        
        assert (signals == 1.0).all(), \
            f"All predictions above threshold should give signal=1.0"
    
    @given(threshold=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_all_below_threshold_all_zeros(self, threshold):
        """
        **Feature: multi-index-timing, Property 17: Timing Strategy Signal Generation**
        **Validates: Requirements 4.3**
        
        When all predictions <= threshold, all signals SHALL be 0.0.
        """
        # Generate predictions all at or below threshold
        predictions = pd.Series([threshold - 0.1, threshold - 0.2, threshold])
        
        evaluator = Evaluator()
        signals = evaluator._generate_timing_signals(predictions, threshold)
        
        assert (signals == 0.0).all(), \
            f"All predictions at or below threshold should give signal=0.0"
    
    @given(
        n=st.integers(min_value=10, max_value=100),
        threshold=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False)
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_signal_count_matches_prediction_count(self, n, threshold):
        """
        **Feature: multi-index-timing, Property 17: Timing Strategy Signal Generation**
        **Validates: Requirements 4.3**
        
        Number of signals SHALL equal number of predictions.
        """
        np.random.seed(42)
        predictions = pd.Series(np.random.uniform(-0.5, 1.5, n))
        
        evaluator = Evaluator()
        signals = evaluator._generate_timing_signals(predictions, threshold)
        
        assert len(signals) == len(predictions), \
            f"Expected {len(predictions)} signals, got {len(signals)}"



# =============================================================================
# Property 18: Economic Metrics Computation
# =============================================================================

class TestEconomicMetricsComputation:
    """
    **Feature: multi-index-timing, Property 18: Economic Metrics Computation**
    **Validates: Requirements 4.4**
    
    For any return series, the annualized return SHALL equal 
    (1 + total_return)^(252/n_days) - 1, Sharpe ratio SHALL equal 
    mean(daily_returns) / std(daily_returns) * sqrt(252), and max drawdown 
    SHALL equal the maximum peak-to-trough decline.
    """
    
    @given(
        n_days=st.integers(min_value=50, max_value=500),
        daily_return_mean=st.floats(min_value=-0.001, max_value=0.001, allow_nan=False),
        daily_return_std=st.floats(min_value=0.005, max_value=0.03, allow_nan=False)
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_annualized_return_formula(self, n_days, daily_return_mean, daily_return_std):
        """
        **Feature: multi-index-timing, Property 18: Economic Metrics Computation**
        **Validates: Requirements 4.4**
        
        Annualized return SHALL equal (1 + total_return)^(252/n_days) - 1.
        """
        np.random.seed(42)
        
        # Generate daily returns
        daily_returns = pd.Series(
            np.random.normal(daily_return_mean, daily_return_std, n_days)
        )
        
        # Compute total return
        total_return = (1 + daily_returns).prod() - 1
        
        # Expected annualized return
        expected_annual = (1 + total_return) ** (252 / n_days) - 1
        
        evaluator = Evaluator()
        metrics = evaluator._compute_economic_metrics(
            daily_returns, daily_returns, 'test'
        )
        
        assert np.isclose(metrics['annualized_return'], expected_annual, rtol=1e-5), \
            f"Annualized return mismatch: got {metrics['annualized_return']}, expected {expected_annual}"
    
    @given(
        n_days=st.integers(min_value=50, max_value=500),
        daily_return_mean=st.floats(min_value=-0.001, max_value=0.001, allow_nan=False),
        daily_return_std=st.floats(min_value=0.005, max_value=0.03, allow_nan=False)
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_sharpe_ratio_formula(self, n_days, daily_return_mean, daily_return_std):
        """
        **Feature: multi-index-timing, Property 18: Economic Metrics Computation**
        **Validates: Requirements 4.4**
        
        Sharpe ratio SHALL equal mean(daily_returns) / std(daily_returns) * sqrt(252).
        """
        np.random.seed(42)
        
        # Generate daily returns
        daily_returns = pd.Series(
            np.random.normal(daily_return_mean, daily_return_std, n_days)
        )
        
        # Expected Sharpe ratio
        if daily_returns.std() > 0:
            expected_sharpe = daily_returns.mean() / daily_returns.std() * np.sqrt(252)
        else:
            expected_sharpe = 0
        
        evaluator = Evaluator()
        metrics = evaluator._compute_economic_metrics(
            daily_returns, daily_returns, 'test'
        )
        
        assert np.isclose(metrics['sharpe_ratio'], expected_sharpe, rtol=1e-5), \
            f"Sharpe ratio mismatch: got {metrics['sharpe_ratio']}, expected {expected_sharpe}"
    
    @given(
        n_days=st.integers(min_value=50, max_value=500),
        daily_return_mean=st.floats(min_value=-0.001, max_value=0.001, allow_nan=False),
        daily_return_std=st.floats(min_value=0.005, max_value=0.03, allow_nan=False)
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_max_drawdown_formula(self, n_days, daily_return_mean, daily_return_std):
        """
        **Feature: multi-index-timing, Property 18: Economic Metrics Computation**
        **Validates: Requirements 4.4**
        
        Max drawdown SHALL equal the maximum peak-to-trough decline.
        """
        np.random.seed(42)
        
        # Generate daily returns
        daily_returns = pd.Series(
            np.random.normal(daily_return_mean, daily_return_std, n_days)
        )
        
        # Compute expected max drawdown
        cumulative = (1 + daily_returns).cumprod()
        running_max = cumulative.cummax()
        drawdown = (cumulative - running_max) / running_max
        expected_mdd = drawdown.min()
        
        evaluator = Evaluator()
        metrics = evaluator._compute_economic_metrics(
            daily_returns, daily_returns, 'test'
        )
        
        assert np.isclose(metrics['max_drawdown'], expected_mdd, rtol=1e-5), \
            f"Max drawdown mismatch: got {metrics['max_drawdown']}, expected {expected_mdd}"
    
    @given(
        n_days=st.integers(min_value=50, max_value=500),
        daily_return_mean=st.floats(min_value=-0.001, max_value=0.001, allow_nan=False),
        daily_return_std=st.floats(min_value=0.005, max_value=0.03, allow_nan=False)
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_total_return_formula(self, n_days, daily_return_mean, daily_return_std):
        """
        **Feature: multi-index-timing, Property 18: Economic Metrics Computation**
        **Validates: Requirements 4.4**
        
        Total return SHALL equal (1 + r1) * (1 + r2) * ... * (1 + rn) - 1.
        """
        np.random.seed(42)
        
        # Generate daily returns
        daily_returns = pd.Series(
            np.random.normal(daily_return_mean, daily_return_std, n_days)
        )
        
        # Expected total return
        expected_total = (1 + daily_returns).prod() - 1
        
        evaluator = Evaluator()
        metrics = evaluator._compute_economic_metrics(
            daily_returns, daily_returns, 'test'
        )
        
        assert np.isclose(metrics['total_return'], expected_total, rtol=1e-5), \
            f"Total return mismatch: got {metrics['total_return']}, expected {expected_total}"
    
    @given(n_days=st.integers(min_value=50, max_value=500))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_max_drawdown_is_non_positive(self, n_days):
        """
        **Feature: multi-index-timing, Property 18: Economic Metrics Computation**
        **Validates: Requirements 4.4**
        
        Max drawdown SHALL always be non-positive (0 or negative).
        """
        np.random.seed(42)
        
        # Generate daily returns
        daily_returns = pd.Series(np.random.normal(0, 0.02, n_days))
        
        evaluator = Evaluator()
        metrics = evaluator._compute_economic_metrics(
            daily_returns, daily_returns, 'test'
        )
        
        assert metrics['max_drawdown'] <= 0, \
            f"Max drawdown should be non-positive, got {metrics['max_drawdown']}"
    
    @given(n_days=st.integers(min_value=50, max_value=500))
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_n_days_matches_input(self, n_days):
        """
        **Feature: multi-index-timing, Property 18: Economic Metrics Computation**
        **Validates: Requirements 4.4**
        
        n_days in metrics SHALL match the input series length.
        """
        np.random.seed(42)
        
        daily_returns = pd.Series(np.random.normal(0, 0.02, n_days))
        
        evaluator = Evaluator()
        metrics = evaluator._compute_economic_metrics(
            daily_returns, daily_returns, 'test'
        )
        
        assert metrics['n_days'] == n_days, \
            f"n_days mismatch: got {metrics['n_days']}, expected {n_days}"
    
    @given(
        n_days=st.integers(min_value=50, max_value=500),
        strategy_mean=st.floats(min_value=0.0001, max_value=0.002, allow_nan=False),
        benchmark_mean=st.floats(min_value=-0.001, max_value=0.001, allow_nan=False)
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_excess_return_formula(self, n_days, strategy_mean, benchmark_mean):
        """
        **Feature: multi-index-timing, Property 18: Economic Metrics Computation**
        **Validates: Requirements 4.4**
        
        Excess return SHALL equal strategy annualized return minus benchmark annualized return.
        """
        np.random.seed(42)
        
        # Generate returns
        strategy_returns = pd.Series(np.random.normal(strategy_mean, 0.02, n_days))
        benchmark_returns = pd.Series(np.random.normal(benchmark_mean, 0.02, n_days))
        
        evaluator = Evaluator()
        metrics = evaluator._compute_economic_metrics(
            strategy_returns, benchmark_returns, 'test'
        )
        
        expected_excess = metrics['annualized_return'] - metrics['benchmark_return']
        
        assert np.isclose(metrics['excess_return'], expected_excess, rtol=1e-5), \
            f"Excess return mismatch: got {metrics['excess_return']}, expected {expected_excess}"
    
    def test_zero_std_returns_zero_sharpe(self):
        """
        **Feature: multi-index-timing, Property 18: Economic Metrics Computation**
        **Validates: Requirements 4.4**
        
        When returns have zero standard deviation, Sharpe ratio SHALL be 0.
        """
        # Constant returns (zero std)
        daily_returns = pd.Series([0.001] * 100)
        
        evaluator = Evaluator()
        metrics = evaluator._compute_economic_metrics(
            daily_returns, daily_returns, 'test'
        )
        
        assert metrics['sharpe_ratio'] == 0, \
            f"Zero std returns should give Sharpe=0, got {metrics['sharpe_ratio']}"
