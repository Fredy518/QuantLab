# -*- coding: utf-8 -*-
"""
Property-based tests for ExtendedModelTrainer.

Tests cover:
- Property 2: Model Factory Correctness (Requirements 2.1, 2.2, 2.3, 2.7)
- Property 3: Time-Series CV Reuse (Requirements 2.4)
- Property 4: Hyperparameter Filtering (Requirements 2.5)
- Property 5: Feature Importance Consistency (Requirements 2.6)
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pandas as pd
import numpy as np
import pytest
import yaml
from hypothesis import given, settings, assume, HealthCheck
from hypothesis import strategies as st

from quantlab.strategy_lab.experiment.factor_combination.extended_trainer import ExtendedModelTrainer
from quantlab.strategy_lab.experiment.factor_combination.config_loader import ConfigLoader
from quantlab.strategy_lab.experiment.multi_index_timing.features import PanelBuilder


# =============================================================================
# Hypothesis Strategies
# =============================================================================

def generate_panel_data(
    n_rows: int,
    n_features: int,
    start_date: str = '2020-01-01',
    indices: list = None
) -> tuple[pd.DataFrame, pd.Series]:
    """Generate panel data (X, y) for testing.
    
    Parameters
    ----------
    n_rows : int
        Number of rows per index (trading days)
    n_features : int
        Number of feature columns
    start_date : str
        Start date for the DatetimeIndex
    indices : list, optional
        List of index IDs. Defaults to PanelBuilder.INDEX_SET
        
    Returns
    -------
    X : pd.DataFrame
        Feature matrix with MultiIndex (trade_date, index_id)
    y : pd.Series
        Target labels with same MultiIndex
    """
    if indices is None:
        indices = PanelBuilder.INDEX_SET
    
    dates = pd.date_range(start=start_date, periods=n_rows, freq='D')
    
    panels_X = []
    panels_y = []
    
    for index_id in indices:
        # Generate random features
        np.random.seed(hash(index_id) % 2**32)
        X_data = np.random.randn(n_rows, n_features)
        y_data = np.random.randn(n_rows) * 0.02  # Returns
        
        X_df = pd.DataFrame(
            X_data, 
            index=dates, 
            columns=[f'feature_{i}' for i in range(n_features)]
        )
        X_df['index_id'] = index_id
        
        y_df = pd.DataFrame({'y': y_data}, index=dates)
        y_df['index_id'] = index_id
        
        panels_X.append(X_df)
        panels_y.append(y_df)
    
    # Combine and set MultiIndex
    X = pd.concat(panels_X)
    X.index.name = 'trade_date'
    X = X.reset_index()
    X = X.set_index(['trade_date', 'index_id'])
    X = X.sort_index()
    
    y = pd.concat(panels_y)
    y.index.name = 'trade_date'
    y = y.reset_index()
    y = y.set_index(['trade_date', 'index_id'])
    y = y.sort_index()['y']
    
    return X, y


# =============================================================================
# Property 2: Model Factory Correctness
# =============================================================================

class TestModelFactoryCorrectness:
    """
    **Feature: factor-combination-lab, Property 2: Model Factory Correctness**
    **Validates: Requirements 2.1, 2.2, 2.3, 2.7**
    
    For any model_type in {'lightgbm', 'random_forest', 'decision_tree'}, the 
    ExtendedModelTrainer SHALL instantiate the correct model class and all models 
    SHALL provide unified fit/predict/feature_importance interface.
    """
    
    @given(
        model_type=st.sampled_from(['lightgbm', 'random_forest', 'decision_tree']),
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_model_factory_creates_correct_model_type(self, model_type, n_rows, n_features):
        """
        **Feature: factor-combination-lab, Property 2: Model Factory Correctness**
        **Validates: Requirements 2.1, 2.2, 2.3, 2.7**
        
        For each model_type, _create_model() SHALL instantiate the correct model class.
        """
        config = {
            'hyperparams': {
                'n_estimators': 10,
                'num_leaves': 8,
                'max_depth': 5,
            },
            'random_seed': 42,
        }
        trainer = ExtendedModelTrainer(config, model_type=model_type)
        
        # Create model
        model = trainer._create_model(task_type='regression')
        
        # Verify model type
        if model_type == 'lightgbm':
            from quantlab.strategy_lab.model import LGBMRegressorModel
            assert isinstance(model, LGBMRegressorModel), \
                f"Expected LGBMRegressorModel, got {type(model)}"
        elif model_type == 'random_forest':
            from quantlab.strategy_lab.model import SklearnRFRegressorModel
            assert isinstance(model, SklearnRFRegressorModel), \
                f"Expected SklearnRFRegressorModel, got {type(model)}"
        elif model_type == 'decision_tree':
            from quantlab.strategy_lab.model import SklearnDTRegressorModel
            assert isinstance(model, SklearnDTRegressorModel), \
                f"Expected SklearnDTRegressorModel, got {type(model)}"
    
    @given(
        model_type=st.sampled_from(['lightgbm', 'random_forest', 'decision_tree']),
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_all_models_have_unified_interface(self, model_type, n_rows, n_features):
        """
        **Feature: factor-combination-lab, Property 2: Model Factory Correctness**
        **Validates: Requirements 2.1, 2.2, 2.3, 2.7**
        
        All models SHALL provide unified fit/predict/feature_importance interface.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'hyperparams': {
                'n_estimators': 10,
                'num_leaves': 8,
                'max_depth': 5,
            },
            'random_seed': 42,
        }
        trainer = ExtendedModelTrainer(config, model_type=model_type)
        
        # Train model
        model, metrics = trainer.train(X, y, task_type='regression')
        
        # Verify unified interface
        assert hasattr(model, 'fit'), f"{model_type} model should have fit method"
        assert hasattr(model, 'predict'), f"{model_type} model should have predict method"
        assert hasattr(model, 'feature_importance'), f"{model_type} model should have feature_importance method"
        
        # Verify predictions work
        predictions = model.predict(X)
        assert len(predictions) == len(X), \
            f"Expected {len(X)} predictions, got {len(predictions)}"
        
        # Verify metrics are computed
        assert 'r2' in metrics, "Metrics should include r2"
        assert 'mse' in metrics, "Metrics should include mse"
        assert 'mae' in metrics, "Metrics should include mae"
    
    @given(
        model_type=st.sampled_from(['lightgbm', 'random_forest', 'decision_tree']),
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_train_method_uses_factory(self, model_type, n_rows, n_features):
        """
        **Feature: factor-combination-lab, Property 2: Model Factory Correctness**
        **Validates: Requirements 2.1, 2.2, 2.3, 2.7**
        
        The train() method SHALL use the model factory to create models.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'hyperparams': {
                'n_estimators': 10,
                'num_leaves': 8,
                'max_depth': 5,
            },
            'random_seed': 42,
        }
        trainer = ExtendedModelTrainer(config, model_type=model_type)
        
        # Train model
        model, metrics = trainer.train(X, y, task_type='regression')
        
        # Verify model is of correct type
        if model_type == 'lightgbm':
            from quantlab.strategy_lab.model import LGBMRegressorModel
            assert isinstance(model, LGBMRegressorModel)
        elif model_type == 'random_forest':
            from quantlab.strategy_lab.model import SklearnRFRegressorModel
            assert isinstance(model, SklearnRFRegressorModel)
        elif model_type == 'decision_tree':
            from quantlab.strategy_lab.model import SklearnDTRegressorModel
            assert isinstance(model, SklearnDTRegressorModel)


# =============================================================================
# Property 3: Time-Series CV Reuse
# =============================================================================

class TestTimeSeriesCVReuse:
    """
    **Feature: factor-combination-lab, Property 3: Time-Series CV Reuse**
    **Validates: Requirements 2.4**
    
    For any model type, the ExtendedModelTrainer SHALL use the same time_series_cv 
    method from ModelTrainer, ensuring temporal ordering.
    """
    
    @given(
        model_type=st.sampled_from(['lightgbm', 'random_forest', 'decision_tree']),
        n_rows=st.integers(min_value=150, max_value=300),
        n_features=st.integers(min_value=5, max_value=15),
        n_splits=st.integers(min_value=2, max_value=5)
    )
    @settings(max_examples=20, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_train_combination_uses_time_series_cv(self, model_type, n_rows, n_features, n_splits):
        """
        **Feature: factor-combination-lab, Property 3: Time-Series CV Reuse**
        **Validates: Requirements 2.4**
        
        train_combination() SHALL use time_series_cv() for temporal splitting.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'hyperparams': {
                'n_estimators': 5,
                'num_leaves': 8,
                'max_depth': 3,
            },
            'cv_strategy': 'expanding',
            'n_splits': n_splits,
            'min_train_size': 50,
            'random_seed': 42,
        }
        trainer = ExtendedModelTrainer(config, model_type=model_type)
        
        # Train combination
        final_model, train_metrics, oos_r2 = trainer.train_combination(X, y, task_type='regression')
        
        # Verify OOS R² is computed
        assert isinstance(oos_r2, (int, float)), "OOS R² should be a number"
        assert not np.isnan(oos_r2), "OOS R² should not be NaN"
        
        # Verify final model is trained
        assert final_model is not None, "Final model should not be None"
        
        # Verify train metrics are computed
        assert 'r2' in train_metrics, "Train metrics should include r2"
    
    @given(
        model_type=st.sampled_from(['lightgbm', 'random_forest', 'decision_tree']),
        n_rows=st.integers(min_value=150, max_value=300),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=20, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_train_combination_temporal_ordering(self, model_type, n_rows, n_features):
        """
        **Feature: factor-combination-lab, Property 3: Time-Series CV Reuse**
        **Validates: Requirements 2.4**
        
        All train dates in CV folds SHALL be strictly before validation dates.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'hyperparams': {
                'n_estimators': 5,
                'num_leaves': 8,
                'max_depth': 3,
            },
            'cv_strategy': 'expanding',
            'n_splits': 3,
            'min_train_size': 50,
            'random_seed': 42,
        }
        trainer = ExtendedModelTrainer(config, model_type=model_type)
        
        # Get CV splits
        splits = trainer.time_series_cv(X, y)
        
        # Verify temporal ordering
        for i, (train_idx, val_idx) in enumerate(splits):
            train_dates = X.iloc[train_idx].index.get_level_values('trade_date')
            val_dates = X.iloc[val_idx].index.get_level_values('trade_date')
            
            max_train_date = train_dates.max()
            min_val_date = val_dates.min()
            
            assert max_train_date < min_val_date, \
                f"Split {i}: max train date {max_train_date} should be < min val date {min_val_date}"


# =============================================================================
# Property 4: Hyperparameter Filtering
# =============================================================================

class TestHyperparameterFiltering:
    """
    **Feature: factor-combination-lab, Property 4: Hyperparameter Filtering**
    **Validates: Requirements 2.5**
    
    For any hyperparameter dictionary containing keys not recognized by the target 
    model, the ExtendedModelTrainer SHALL ignore those keys without raising errors.
    """
    
    @given(
        model_type=st.sampled_from(['lightgbm', 'random_forest', 'decision_tree']),
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_filter_hyperparams_handles_unsupported_keys(self, model_type, n_rows, n_features):
        """
        **Feature: factor-combination-lab, Property 4: Hyperparameter Filtering**
        **Validates: Requirements 2.5**
        
        _filter_hyperparams() SHALL handle unsupported keys gracefully without raising errors.
        """
        config = {
            'hyperparams': {
                'n_estimators': 10,
                'num_leaves': 8,
                'max_depth': 5,
                'learning_rate': 0.05,
                'unsupported_param_1': 123,
                'unsupported_param_2': 'value',
            },
            'random_seed': 42,
        }
        trainer = ExtendedModelTrainer(config, model_type=model_type)
        
        # Filter hyperparams - should not raise an error
        try:
            filtered = trainer._filter_hyperparams()
            # Filtering should succeed
            assert isinstance(filtered, dict), "Filtered hyperparams should be a dict"
        except Exception as e:
            pytest.fail(f"_filter_hyperparams() should not raise an error: {e}")
    
    @given(
        model_type=st.sampled_from(['lightgbm', 'random_forest', 'decision_tree']),
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_train_with_unsupported_hyperparams_does_not_fail(self, model_type, n_rows, n_features):
        """
        **Feature: factor-combination-lab, Property 4: Hyperparameter Filtering**
        **Validates: Requirements 2.5**
        
        train() SHALL not fail when hyperparams contain unsupported keys.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'hyperparams': {
                'n_estimators': 10,
                'num_leaves': 8,
                'max_depth': 5,
                'unsupported_param_1': 123,
                'unsupported_param_2': 'value',
            },
            'random_seed': 42,
        }
        trainer = ExtendedModelTrainer(config, model_type=model_type)
        
        # Train should not fail
        try:
            model, metrics = trainer.train(X, y, task_type='regression')
            assert model is not None, "Model should be trained successfully"
            assert 'r2' in metrics, "Metrics should be computed"
        except Exception as e:
            pytest.fail(f"train() should not fail with unsupported hyperparams: {e}")


# =============================================================================
# Property 5: Feature Importance Consistency
# =============================================================================

class TestFeatureImportanceConsistency:
    """
    **Feature: factor-combination-lab, Property 5: Feature Importance Consistency**
    **Validates: Requirements 2.6**
    
    For any trained model of supported type, the get_feature_importance method 
    SHALL return a DataFrame with 'feature' and 'importance' columns sorted by 
    importance descending, or empty DataFrame if unavailable.
    """
    
    @given(
        model_type=st.sampled_from(['lightgbm', 'random_forest', 'decision_tree']),
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_feature_importance_has_correct_columns(self, model_type, n_rows, n_features):
        """
        **Feature: factor-combination-lab, Property 5: Feature Importance Consistency**
        **Validates: Requirements 2.6**
        
        Feature importance DataFrame SHALL have 'feature' and 'importance' columns.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'hyperparams': {
                'n_estimators': 10,
                'num_leaves': 8,
                'max_depth': 5,
            },
            'random_seed': 42,
        }
        trainer = ExtendedModelTrainer(config, model_type=model_type)
        
        model, _ = trainer.train(X, y, task_type='regression')
        importance_df = trainer.get_feature_importance(model)
        
        # Verify columns
        assert 'feature' in importance_df.columns, \
            "Feature importance should have 'feature' column"
        assert 'importance' in importance_df.columns, \
            "Feature importance should have 'importance' column"
    
    @given(
        model_type=st.sampled_from(['lightgbm', 'random_forest', 'decision_tree']),
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_feature_importance_sorted_descending(self, model_type, n_rows, n_features):
        """
        **Feature: factor-combination-lab, Property 5: Feature Importance Consistency**
        **Validates: Requirements 2.6**
        
        Feature importance values SHALL be sorted in descending order.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'hyperparams': {
                'n_estimators': 10,
                'num_leaves': 8,
                'max_depth': 5,
            },
            'random_seed': 42,
        }
        trainer = ExtendedModelTrainer(config, model_type=model_type)
        
        model, _ = trainer.train(X, y, task_type='regression')
        importance_df = trainer.get_feature_importance(model)
        
        # Verify sorted descending
        if len(importance_df) > 1:
            importance_values = importance_df['importance'].values
            assert all(importance_values[i] >= importance_values[i+1] 
                      for i in range(len(importance_values)-1)), \
                "Feature importance should be sorted in descending order"
    
    @given(
        model_type=st.sampled_from(['lightgbm', 'random_forest', 'decision_tree']),
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_feature_importance_count_matches_features(self, model_type, n_rows, n_features):
        """
        **Feature: factor-combination-lab, Property 5: Feature Importance Consistency**
        **Validates: Requirements 2.6**
        
        Number of features in importance output SHALL match input feature count.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'hyperparams': {
                'n_estimators': 10,
                'num_leaves': 8,
                'max_depth': 5,
            },
            'random_seed': 42,
        }
        trainer = ExtendedModelTrainer(config, model_type=model_type)
        
        model, _ = trainer.train(X, y, task_type='regression')
        importance_df = trainer.get_feature_importance(model)
        
        assert len(importance_df) == n_features, \
            f"Expected {n_features} features, got {len(importance_df)}"
    
    @given(
        model_type=st.sampled_from(['lightgbm', 'random_forest', 'decision_tree']),
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_feature_importance_non_negative(self, model_type, n_rows, n_features):
        """
        **Feature: factor-combination-lab, Property 5: Feature Importance Consistency**
        **Validates: Requirements 2.6**
        
        Feature importance values SHALL be non-negative.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'hyperparams': {
                'n_estimators': 10,
                'num_leaves': 8,
                'max_depth': 5,
            },
            'random_seed': 42,
        }
        trainer = ExtendedModelTrainer(config, model_type=model_type)
        
        model, _ = trainer.train(X, y, task_type='regression')
        importance_df = trainer.get_feature_importance(model)
        
        assert (importance_df['importance'] >= 0).all(), \
            "Feature importance values should be non-negative"


# =============================================================================
# Unit Tests
# =============================================================================

class TestExtendedTrainerUnit:
    """Unit tests for ExtendedModelTrainer."""
    
    def test_unsupported_model_type_raises_error(self):
        """Unsupported model type SHALL raise ValueError."""
        config = {'random_seed': 42}
        
        with pytest.raises(ValueError, match="Unsupported model type"):
            ExtendedModelTrainer(config, model_type='unsupported_model')
    
    def test_all_supported_model_types_work(self):
        """All supported model types SHALL be instantiable."""
        config = {'random_seed': 42}
        
        for model_type in ['lightgbm', 'random_forest', 'decision_tree']:
            trainer = ExtendedModelTrainer(config, model_type=model_type)
            assert trainer.model_type == model_type
    
    def test_train_combination_returns_three_values(self):
        """train_combination() SHALL return (model, metrics, oos_r2)."""
        X, y = generate_panel_data(150, 5)
        
        config = {
            'hyperparams': {
                'n_estimators': 5,
                'num_leaves': 8,
                'max_depth': 3,
            },
            'cv_strategy': 'expanding',
            'n_splits': 2,
            'min_train_size': 50,
            'random_seed': 42,
        }
        trainer = ExtendedModelTrainer(config, model_type='lightgbm')
        
        result = trainer.train_combination(X, y, task_type='regression')
        
        assert isinstance(result, tuple), "train_combination should return tuple"
        assert len(result) == 3, "train_combination should return 3 values"
        
        final_model, train_metrics, oos_r2 = result
        assert final_model is not None
        assert isinstance(train_metrics, dict)
        assert isinstance(oos_r2, (int, float))
    
    def test_random_seed_auto_injection(self):
        """random_state SHALL be auto-injected if model supports it and not explicitly set."""
        config = {
            'hyperparams': {
                'n_estimators': 5,
                'max_depth': 3,
                # Note: random_state NOT explicitly set
            },
            'random_seed': 12345,
        }
        
        # Test with random_forest (supports random_state)
        trainer = ExtendedModelTrainer(config, model_type='random_forest')
        filtered = trainer._filter_hyperparams()
        
        # random_state should be auto-injected
        assert 'random_state' in filtered, "random_state should be auto-injected"
        assert filtered['random_state'] == 12345, "random_state should match random_seed"
    
    def test_random_seed_not_overridden_if_explicit(self):
        """random_state SHALL NOT be overridden if explicitly set in hyperparams."""
        config = {
            'hyperparams': {
                'n_estimators': 5,
                'max_depth': 3,
                'random_state': 999,  # Explicitly set
            },
            'random_seed': 12345,
        }
        
        trainer = ExtendedModelTrainer(config, model_type='random_forest')
        filtered = trainer._filter_hyperparams()
        
        # Explicit random_state should be preserved
        assert filtered['random_state'] == 999, "Explicit random_state should not be overridden"
    
    def test_config_loader_validates_model_type(self):
        """ConfigLoader.load() SHALL validate model_type against supported types."""
        import tempfile
        
        config_dict = {
            'experiment': {
                'prediction_window': 5,
                'cv_n_splits': 5,
                'cv_strategy': 'expanding',
                'random_seed': 2025,
            },
            'ic_evaluation': {
                'rolling_window': 20,
                'ic_threshold': 0.02,
                'p_threshold': 0.10,
            },
            'layered_backtest': {
                'n_groups': 5,
                'min_samples_per_date': 5,
            },
            'combinations': [
                {
                    'name': 'invalid_combo',
                    'factors': ['f1', 'f2'],
                    'model_type': 'invalid_model_type',  # Invalid!
                    'hyperparams': {},
                },
            ],
        }
        
        with tempfile.NamedTemporaryFile(
            mode='w',
            suffix='.yaml',
            delete=False,
            encoding='utf-8'
        ) as f:
            yaml.dump(config_dict, f)
            config_path = f.name
        
        try:
            loader = ConfigLoader(config_path)
            # Should raise ValueError for invalid model_type
            with pytest.raises(ValueError, match="unsupported model_type"):
                loader.load()
        finally:
            Path(config_path).unlink()


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
