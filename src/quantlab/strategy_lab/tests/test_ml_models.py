# -*- coding: utf-8 -*-
"""
Unit tests for ml_models module.

Tests cover:
- BaseMLModel interface
- LightGBM wrappers (if available)
- sklearn tree wrappers (if available)
- AutoGluon wrapper (if available)
- Save/load functionality
"""

import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantlab.strategy_lab.model import BaseMLModel


# =============================================================================
# Test Fixtures
# =============================================================================

@pytest.fixture
def sample_classification_data():
    """Generate sample classification data."""
    np.random.seed(42)
    n_samples = 200
    n_features = 5
    
    X = pd.DataFrame(
        np.random.randn(n_samples, n_features),
        columns=[f'feature_{i}' for i in range(n_features)]
    )
    # Create a simple classification target based on feature_0
    y = (X['feature_0'] + 0.5 * X['feature_1'] > 0).astype(int)
    
    return X, y


@pytest.fixture
def sample_regression_data():
    """Generate sample regression data."""
    np.random.seed(42)
    n_samples = 200
    n_features = 5
    
    X = pd.DataFrame(
        np.random.randn(n_samples, n_features),
        columns=[f'feature_{i}' for i in range(n_features)]
    )
    # Create a continuous target
    y = X['feature_0'] * 2 + X['feature_1'] + np.random.randn(n_samples) * 0.1
    
    return X, y


@pytest.fixture
def temp_model_path():
    """Provide a temporary path for model saving."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir) / "test_model.joblib"


# =============================================================================
# LightGBM Tests
# =============================================================================

class TestLGBMClassifierModel:
    """Tests for LGBMClassifierModel."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Skip if LightGBM is not installed."""
        try:
            from quantlab.strategy_lab.model import LGBMClassifierModel
            self.model_cls = LGBMClassifierModel
        except ImportError:
            pytest.skip("LightGBM not installed")
    
    def test_fit_predict(self, sample_classification_data):
        """Test basic fit and predict."""
        X, y = sample_classification_data
        
        model = self.model_cls(n_estimators=10, verbose=-1)
        model.fit(X, y)
        
        preds = model.predict(X)
        
        assert len(preds) == len(X)
        assert set(preds).issubset({0, 1})
    
    def test_predict_proba(self, sample_classification_data):
        """Test probability predictions."""
        X, y = sample_classification_data
        
        model = self.model_cls(n_estimators=10, verbose=-1)
        model.fit(X, y)
        
        proba = model.predict_proba(X)
        
        assert proba.shape == (len(X), 2)
        assert np.allclose(proba.sum(axis=1), 1.0)
        assert (proba >= 0).all() and (proba <= 1).all()
    
    def test_feature_importance(self, sample_classification_data):
        """Test feature importance extraction."""
        X, y = sample_classification_data
        
        model = self.model_cls(n_estimators=10, verbose=-1)
        model.fit(X, y)
        
        importance = model.feature_importance()
        
        assert importance is not None
        assert len(importance) == X.shape[1]
    
    def test_eval_set(self, sample_classification_data):
        """Test training with evaluation set."""
        X, y = sample_classification_data
        
        # Split data
        train_idx = int(len(X) * 0.8)
        X_train, X_val = X.iloc[:train_idx], X.iloc[train_idx:]
        y_train, y_val = y.iloc[:train_idx], y.iloc[train_idx:]
        
        model = self.model_cls(n_estimators=50, verbose=-1)
        model.fit(X_train, y_train, eval_set=(X_val, y_val))
        
        preds = model.predict(X_val)
        assert len(preds) == len(X_val)
    
    def test_save_load(self, sample_classification_data, temp_model_path):
        """Test model serialization."""
        X, y = sample_classification_data
        
        model = self.model_cls(n_estimators=10, verbose=-1)
        model.fit(X, y)
        
        original_preds = model.predict(X)
        
        # Save
        model.save(temp_model_path)
        assert temp_model_path.exists()
        
        # Load
        loaded_model = BaseMLModel.load(temp_model_path)
        loaded_preds = loaded_model.predict(X)
        
        np.testing.assert_array_equal(original_preds, loaded_preds)


class TestLGBMRegressorModel:
    """Tests for LGBMRegressorModel."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Skip if LightGBM is not installed."""
        try:
            from quantlab.strategy_lab.model import LGBMRegressorModel
            self.model_cls = LGBMRegressorModel
        except ImportError:
            pytest.skip("LightGBM not installed")
    
    def test_fit_predict(self, sample_regression_data):
        """Test basic fit and predict."""
        X, y = sample_regression_data
        
        model = self.model_cls(n_estimators=10, verbose=-1)
        model.fit(X, y)
        
        preds = model.predict(X)
        
        assert len(preds) == len(X)
        assert preds.dtype in [np.float32, np.float64]
    
    def test_predict_proba_not_supported(self, sample_regression_data):
        """Test that predict_proba raises for regressor."""
        X, y = sample_regression_data
        
        model = self.model_cls(n_estimators=10, verbose=-1)
        model.fit(X, y)
        
        with pytest.raises(NotImplementedError):
            model.predict_proba(X)


# =============================================================================
# Sklearn Tests
# =============================================================================

class TestSklearnRFModel:
    """Tests for SklearnRFModel (RandomForest Classifier)."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Skip if sklearn is not installed."""
        try:
            from quantlab.strategy_lab.model import SklearnRFModel
            self.model_cls = SklearnRFModel
        except ImportError:
            pytest.skip("scikit-learn not installed")
    
    def test_fit_predict(self, sample_classification_data):
        """Test basic fit and predict."""
        X, y = sample_classification_data
        
        model = self.model_cls(n_estimators=10, random_state=42)
        model.fit(X, y)
        
        preds = model.predict(X)
        
        assert len(preds) == len(X)
        assert set(preds).issubset({0, 1})
    
    def test_predict_proba(self, sample_classification_data):
        """Test probability predictions."""
        X, y = sample_classification_data
        
        model = self.model_cls(n_estimators=10, random_state=42)
        model.fit(X, y)
        
        proba = model.predict_proba(X)
        
        assert proba.shape == (len(X), 2)
        assert np.allclose(proba.sum(axis=1), 1.0)
    
    def test_feature_importance(self, sample_classification_data):
        """Test feature importance extraction."""
        X, y = sample_classification_data
        
        model = self.model_cls(n_estimators=10, random_state=42)
        model.fit(X, y)
        
        importance = model.feature_importance()
        
        assert importance is not None
        assert len(importance) == X.shape[1]
        assert np.isclose(importance.sum(), 1.0)  # sklearn RF importances sum to 1


class TestSklearnDTModel:
    """Tests for SklearnDTModel (DecisionTree Classifier)."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Skip if sklearn is not installed."""
        try:
            from quantlab.strategy_lab.model import SklearnDTModel
            self.model_cls = SklearnDTModel
        except ImportError:
            pytest.skip("scikit-learn not installed")
    
    def test_fit_predict(self, sample_classification_data):
        """Test basic fit and predict."""
        X, y = sample_classification_data
        
        model = self.model_cls(max_depth=5, random_state=42)
        model.fit(X, y)
        
        preds = model.predict(X)
        
        assert len(preds) == len(X)
        assert set(preds).issubset({0, 1})


class TestSklearnRFRegressorModel:
    """Tests for SklearnRFRegressorModel (RandomForest Regressor)."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Skip if sklearn is not installed."""
        try:
            from quantlab.strategy_lab.model import SklearnRFRegressorModel
            self.model_cls = SklearnRFRegressorModel
        except ImportError:
            pytest.skip("scikit-learn not installed or SklearnRFRegressorModel not available")
    
    def test_fit_predict(self, sample_regression_data):
        """Test basic fit and predict."""
        X, y = sample_regression_data
        
        model = self.model_cls(n_estimators=10, random_state=42)
        model.fit(X, y)
        
        preds = model.predict(X)
        
        assert len(preds) == len(X)
        assert preds.dtype in [np.float32, np.float64]
    
    def test_feature_importance(self, sample_regression_data):
        """Test feature importance extraction."""
        X, y = sample_regression_data
        
        model = self.model_cls(n_estimators=10, random_state=42)
        model.fit(X, y)
        
        importance = model.feature_importance()
        
        assert importance is not None
        assert len(importance) == X.shape[1]


# =============================================================================
# AutoGluon Tests (Optional)
# =============================================================================

class TestAutoGluonTabularModel:
    """Tests for AutoGluonTabularModel."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Skip if AutoGluon is not installed."""
        try:
            from quantlab.strategy_lab.model import AutoGluonTabularModel
            self.model_cls = AutoGluonTabularModel
        except ImportError:
            pytest.skip("AutoGluon not installed")
    
    @pytest.mark.slow
    def test_fit_predict_classification(self, sample_classification_data):
        """Test basic classification fit and predict."""
        X, y = sample_classification_data
        
        # Use minimal settings for speed
        model = self.model_cls(
            problem_type='binary',
            presets='medium_quality',
            time_limit=30,
            verbosity=0
        )
        model.fit(X, y)
        
        preds = model.predict(X)
        
        assert len(preds) == len(X)
    
    @pytest.mark.slow
    def test_predict_proba(self, sample_classification_data):
        """Test probability predictions."""
        X, y = sample_classification_data
        
        model = self.model_cls(
            problem_type='binary',
            presets='medium_quality',
            time_limit=30,
            verbosity=0
        )
        model.fit(X, y)
        
        proba = model.predict_proba(X)
        
        assert proba.shape[0] == len(X)
    
    def test_not_fitted_error(self, sample_classification_data):
        """Test that prediction before fit raises error."""
        X, y = sample_classification_data
        
        model = self.model_cls(presets='medium_quality')
        
        with pytest.raises(RuntimeError, match="not fitted"):
            model.predict(X)


# =============================================================================
# Feature Builder Tests
# =============================================================================

class TestFeatureBuilder:
    """Tests for FeatureBuilder."""
    
    def test_build_basic(self):
        """Test basic feature/label building."""
        from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
        
        df = pd.DataFrame({
            'f1': [1, 2, 3, 4, 5],
            'f2': [5, 4, 3, 2, 1],
            'target': [0, 1, 0, 1, 0]
        })
        
        builder = FeatureBuilder(
            feature_cols=['f1', 'f2'],
            label_config=LabelConfig(label_col='target', horizon=0)
        )
        
        X, y = builder.build(df)
        
        assert list(X.columns) == ['f1', 'f2']
        assert len(X) == 5
        assert len(y) == 5
    
    def test_build_with_horizon(self):
        """Test label with lookahead horizon."""
        from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
        
        df = pd.DataFrame({
            'f1': [1, 2, 3, 4, 5],
            'target': [10, 20, 30, 40, 50]
        })
        
        builder = FeatureBuilder(
            feature_cols=['f1'],
            label_config=LabelConfig(label_col='target', horizon=1),
            dropna=True
        )
        
        X, y = builder.build(df)
        
        # Last row should be dropped due to NaN in shifted label
        assert len(X) == 4
        assert len(y) == 4
        assert list(y) == [20, 30, 40, 50]
    
    def test_build_with_custom_label_fn(self):
        """Test custom label function."""
        from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
        
        df = pd.DataFrame({
            'f1': [1, 2, 3, 4, 5],
            'price': [100, 102, 101, 105, 103]
        })
        
        # Custom label: 1 if next price > current price
        # Note: shift(-1) makes last value NaN, comparison with NaN yields False
        # To properly drop the last row, return NaN explicitly for shifted NaN
        def label_fn(df):
            shifted = df['price'].shift(-1)
            # Use where to preserve NaN for proper dropna behavior
            return (shifted > df['price']).where(shifted.notna()).astype(float)
        
        builder = FeatureBuilder(
            feature_cols=['f1'],
            label_config=LabelConfig(label_fn=label_fn),
            dropna=True
        )
        
        X, y = builder.build(df)
        
        assert len(X) == 4  # Last row dropped due to NaN label
        assert list(y) == [1.0, 0.0, 1.0, 0.0]
    
    def test_latest_features(self):
        """Test latest feature extraction for inference."""
        from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
        
        df = pd.DataFrame({
            'f1': [1, 2, 3],
            'f2': [4, 5, 6],
            'target': [0, 1, 0]
        })
        
        builder = FeatureBuilder(
            feature_cols=['f1', 'f2'],
            label_config=LabelConfig(label_col='target')
        )
        
        latest = builder.latest_features(df)
        
        assert len(latest) == 1
        assert latest['f1'].values[0] == 3
        assert latest['f2'].values[0] == 6
    
    def test_missing_columns_error(self):
        """Test error when feature columns are missing."""
        from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
        
        df = pd.DataFrame({'f1': [1, 2, 3]})
        
        builder = FeatureBuilder(
            feature_cols=['f1', 'f2'],  # f2 doesn't exist
            label_config=LabelConfig(label_col='f1')
        )
        
        with pytest.raises(KeyError, match="Missing feature columns"):
            builder.build(df)


# =============================================================================
# Walk-Forward Trainer Tests
# =============================================================================

class TestWalkForwardTrainer:
    """Tests for WalkForwardTrainer."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Skip if sklearn is not installed."""
        try:
            from quantlab.strategy_lab.model import SklearnDTModel
            self.model_cls = SklearnDTModel
        except ImportError:
            pytest.skip("scikit-learn not installed")
    
    def test_walk_forward_basic(self):
        """Test basic walk-forward training."""
        from quantlab.strategy_lab.ml_pipeline import WalkForwardTrainer
        from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
        
        # Create sample data
        np.random.seed(42)
        df = pd.DataFrame({
            'f1': np.random.randn(100),
            'f2': np.random.randn(100),
            'target': np.random.randint(0, 2, 100)
        })
        
        feature_builder = FeatureBuilder(
            feature_cols=['f1', 'f2'],
            label_config=LabelConfig(label_col='target', horizon=0)
        )
        
        trainer = WalkForwardTrainer(train_span=50, test_span=10, step=10)
        
        result = trainer.run(
            data=df,
            feature_builder=feature_builder,
            model_factory=lambda: self.model_cls(max_depth=3, random_state=42)
        )
        
        assert len(result.folds) > 0
        assert result.last_model is not None
        
        # Check fold structure
        for fold in result.folds:
            assert fold.train_size > 0
            assert fold.test_size > 0
            assert fold.metric is not None
    
    def test_custom_metric(self):
        """Test walk-forward with custom metric."""
        from quantlab.strategy_lab.ml_pipeline import WalkForwardTrainer
        from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
        
        df = pd.DataFrame({
            'f1': np.random.randn(100),
            'target': np.random.randint(0, 2, 100)
        })
        
        feature_builder = FeatureBuilder(
            feature_cols=['f1'],
            label_config=LabelConfig(label_col='target', horizon=0)
        )
        
        # Custom F1-like metric
        def custom_metric(y_true, y_pred):
            tp = ((y_true == 1) & (y_pred == 1)).sum()
            fp = ((y_true == 0) & (y_pred == 1)).sum()
            fn = ((y_true == 1) & (y_pred == 0)).sum()
            precision = tp / (tp + fp) if (tp + fp) > 0 else 0
            recall = tp / (tp + fn) if (tp + fn) > 0 else 0
            return 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
        
        trainer = WalkForwardTrainer(train_span=50, test_span=10, step=10)
        
        result = trainer.run(
            data=df,
            feature_builder=feature_builder,
            model_factory=lambda: self.model_cls(max_depth=3),
            metric_fn=custom_metric
        )
        
        assert len(result.folds) > 0
        for fold in result.folds:
            assert 0 <= fold.metric <= 1


# =============================================================================
# Strategy Wrappers Tests
# =============================================================================

class TestStrategyWrappers:
    """Tests for strategy wrapper classes."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Skip if sklearn is not installed."""
        try:
            from quantlab.strategy_lab.model import SklearnRFModel
            self.model_cls = SklearnRFModel
        except ImportError:
            pytest.skip("scikit-learn not installed")
    
    def test_weekly_regime_model(self, sample_classification_data):
        """Test WeeklyRegimeModel wrapper."""
        from quantlab.strategy_lab.ml_pipeline import WeeklyRegimeModel
        from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
        
        X, y = sample_classification_data
        
        # Train a model
        model = self.model_cls(n_estimators=10, random_state=42)
        model.fit(X, y)
        
        # Create wrapper
        feature_builder = FeatureBuilder(
            feature_cols=list(X.columns),
            label_config=LabelConfig(label_col='dummy', horizon=0)
        )
        
        regime_model = WeeklyRegimeModel(
            model=model,
            feature_builder=feature_builder,
            bullish_threshold=0.6,
            bearish_threshold=0.4
        )
        
        # Make prediction
        result = regime_model.predict(X)
        
        assert 'regime' in result
        assert 'position_cap' in result
        assert result['regime'] in ['bull', 'neutral', 'bear']
        assert 0 <= result['position_cap'] <= 1
    
    def test_daily_signal_model(self, sample_classification_data):
        """Test DailySignalModel wrapper."""
        from quantlab.strategy_lab.ml_pipeline import DailySignalModel
        from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
        
        X, y = sample_classification_data
        
        # Train a model
        model = self.model_cls(n_estimators=10, random_state=42)
        model.fit(X, y)
        
        # Create wrapper
        feature_builder = FeatureBuilder(
            feature_cols=list(X.columns),
            label_config=LabelConfig(label_col='dummy', horizon=0)
        )
        
        signal_model = DailySignalModel(
            model=model,
            feature_builder=feature_builder,
            buy_threshold=0.6,
            sell_threshold=0.4
        )
        
        # Make prediction
        result = signal_model.predict(X)
        
        assert 'action' in result
        assert result['action'] in ['buy', 'sell', 'hold']


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
