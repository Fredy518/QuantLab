# -*- coding: utf-8 -*-
"""
Property-based tests for TrainerFactory.

**Feature: strategy-lab-restructuring, Property 3: Trainer Interface Uniformity**
**Validates: Requirements 3.1, 3.2**

Tests verify that:
1. All trainers created through TrainerFactory return TrainResult with consistent fields
2. TrainResult contains model, metrics, feature_importance, cv_scores
3. All supported trainer types produce valid results
"""

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from quantlab.strategy_lab.model.base_trainer import BaseTrainer, TrainResult
from quantlab.strategy_lab.model.trainer_factory import (
    TrainerFactory,
    LGBMTrainer,
    RFTrainer,
    DTTrainer,
    TrainerCreationError,
)


# =============================================================================
# Strategies for generating test data
# =============================================================================

# Strategy for generating valid training data
@st.composite
def training_data(draw, min_samples=20, max_samples=100, min_features=2, max_features=10):
    """Generate valid training data (X, y) for regression."""
    n_samples = draw(st.integers(min_value=min_samples, max_value=max_samples))
    n_features = draw(st.integers(min_value=min_features, max_value=max_features))
    
    # Generate feature matrix
    X_data = draw(arrays(
        dtype=np.float64,
        shape=(n_samples, n_features),
        elements=st.floats(min_value=-10.0, max_value=10.0, allow_nan=False, allow_infinity=False),
    ))
    
    # Generate target variable (regression)
    y_data = draw(arrays(
        dtype=np.float64,
        shape=n_samples,
        elements=st.floats(min_value=-10.0, max_value=10.0, allow_nan=False, allow_infinity=False),
    ))
    
    # Create DataFrame and Series
    feature_names = [f'feature_{i}' for i in range(n_features)]
    X = pd.DataFrame(X_data, columns=feature_names)
    y = pd.Series(y_data, name='target')
    
    return X, y


# Strategy for generating valid classification data
@st.composite
def classification_data(draw, min_samples=20, max_samples=100, min_features=2, max_features=10):
    """Generate valid training data (X, y) for classification."""
    n_samples = draw(st.integers(min_value=min_samples, max_value=max_samples))
    n_features = draw(st.integers(min_value=min_features, max_value=max_features))
    
    # Generate feature matrix
    X_data = draw(arrays(
        dtype=np.float64,
        shape=(n_samples, n_features),
        elements=st.floats(min_value=-10.0, max_value=10.0, allow_nan=False, allow_infinity=False),
    ))
    
    # Generate target variable (binary classification)
    y_data = draw(arrays(
        dtype=np.int64,
        shape=n_samples,
        elements=st.integers(min_value=0, max_value=1),
    ))
    
    # Ensure both classes are present
    assume(len(np.unique(y_data)) >= 2)
    
    # Create DataFrame and Series
    feature_names = [f'feature_{i}' for i in range(n_features)]
    X = pd.DataFrame(X_data, columns=feature_names)
    y = pd.Series(y_data, name='target')
    
    return X, y


# Strategy for generating valid trainer config
@st.composite
def trainer_config(draw):
    """Generate valid trainer configuration."""
    return {
        'hyperparams': {},
        'cv_strategy': draw(st.sampled_from(['expanding', 'rolling'])),
        'n_splits': draw(st.integers(min_value=2, max_value=5)),
        'min_train_size': draw(st.integers(min_value=5, max_value=20)),
        'random_seed': draw(st.integers(min_value=0, max_value=10000)),
    }


# Strategy for supported trainer types
trainer_types = st.sampled_from(['lightgbm', 'random_forest', 'decision_tree'])


# =============================================================================
# Property Tests for Trainer Interface Uniformity
# =============================================================================

class TestTrainerInterfaceUniformity:
    """Property-based tests for trainer interface uniformity.
    
    **Feature: strategy-lab-restructuring, Property 3: Trainer Interface Uniformity**
    **Validates: Requirements 3.1, 3.2**
    """
    
    @given(trainer_types, trainer_config())
    @settings(max_examples=100, deadline=None)
    def test_trainer_creation_returns_base_trainer(self, model_type, config):
        """
        **Feature: strategy-lab-restructuring, Property 3: Trainer Interface Uniformity**
        **Validates: Requirements 3.1, 3.2**
        
        Property: For any supported trainer type, TrainerFactory.create_trainer()
        returns an instance of BaseTrainer.
        """
        trainer = TrainerFactory.create_trainer(model_type, config)
        
        assert isinstance(trainer, BaseTrainer)
        assert hasattr(trainer, 'train')
        assert hasattr(trainer, 'predict')
        assert hasattr(trainer, 'time_series_cv')
        assert hasattr(trainer, 'get_feature_importance')
    
    @given(trainer_types, training_data())
    @settings(max_examples=30, deadline=None)
    def test_train_returns_train_result_with_consistent_fields(self, model_type, data):
        """
        **Feature: strategy-lab-restructuring, Property 3: Trainer Interface Uniformity**
        **Validates: Requirements 3.1, 3.2**
        
        Property: For any trainer created through TrainerFactory, calling train(X, y)
        returns a TrainResult object with consistent fields (model, metrics,
        feature_importance, cv_scores).
        """
        X, y = data
        config = {'hyperparams': {}, 'random_seed': 42}
        
        trainer = TrainerFactory.create_trainer(model_type, config)
        result = trainer.train(X, y, task_type='regression')
        
        # Verify result is TrainResult
        assert isinstance(result, TrainResult)
        
        # Verify all required fields are present
        assert result.model is not None
        assert isinstance(result.metrics, dict)
        assert isinstance(result.feature_importance, pd.DataFrame)
        assert isinstance(result.cv_scores, list)
        assert isinstance(result.config, dict)
    
    @given(trainer_types, training_data())
    @settings(max_examples=30, deadline=None)
    def test_train_result_metrics_have_standard_keys(self, model_type, data):
        """
        **Feature: strategy-lab-restructuring, Property 3: Trainer Interface Uniformity**
        **Validates: Requirements 3.1, 3.2**
        
        Property: For any trainer, regression metrics contain standard keys
        (r2, mse, mae, direction_accuracy).
        """
        X, y = data
        config = {'hyperparams': {}, 'random_seed': 42}
        
        trainer = TrainerFactory.create_trainer(model_type, config)
        result = trainer.train(X, y, task_type='regression')
        
        # Verify standard regression metric keys
        assert 'r2' in result.metrics
        assert 'mse' in result.metrics
        assert 'mae' in result.metrics
        assert 'direction_accuracy' in result.metrics
        
        # Verify metric values are valid
        assert isinstance(result.metrics['r2'], float)
        assert result.metrics['mse'] >= 0
        assert result.metrics['mae'] >= 0
        assert 0 <= result.metrics['direction_accuracy'] <= 1
    
    @given(trainer_types, training_data())
    @settings(max_examples=30, deadline=None)
    def test_feature_importance_has_correct_structure(self, model_type, data):
        """
        **Feature: strategy-lab-restructuring, Property 3: Trainer Interface Uniformity**
        **Validates: Requirements 3.1, 3.2**
        
        Property: For any trainer, feature_importance DataFrame has columns
        ['feature', 'importance'] and correct number of features.
        """
        X, y = data
        config = {'hyperparams': {}, 'random_seed': 42}
        
        trainer = TrainerFactory.create_trainer(model_type, config)
        result = trainer.train(X, y, task_type='regression')
        
        # Verify feature importance structure
        assert 'feature' in result.feature_importance.columns
        assert 'importance' in result.feature_importance.columns
        
        # Verify number of features matches input
        assert len(result.feature_importance) == X.shape[1]
        
        # Verify importance values are non-negative
        assert (result.feature_importance['importance'] >= 0).all()
    
    @given(trainer_types, training_data())
    @settings(max_examples=30, deadline=None)
    def test_predict_returns_array_with_correct_shape(self, model_type, data):
        """
        **Feature: strategy-lab-restructuring, Property 3: Trainer Interface Uniformity**
        **Validates: Requirements 3.1, 3.2**
        
        Property: For any trainer, predict() returns an array with the same
        length as the input.
        """
        X, y = data
        config = {'hyperparams': {}, 'random_seed': 42}
        
        trainer = TrainerFactory.create_trainer(model_type, config)
        result = trainer.train(X, y, task_type='regression')
        
        # Make predictions
        predictions = trainer.predict(result.model, X)
        
        # Verify predictions shape
        assert isinstance(predictions, np.ndarray)
        assert len(predictions) == len(X)
    
    @given(trainer_types, classification_data())
    @settings(max_examples=30, deadline=None)
    def test_classification_train_result_has_correct_metrics(self, model_type, data):
        """
        **Feature: strategy-lab-restructuring, Property 3: Trainer Interface Uniformity**
        **Validates: Requirements 3.1, 3.2**
        
        Property: For any trainer, classification metrics contain standard keys
        (accuracy, precision, recall, f1).
        """
        X, y = data
        config = {'hyperparams': {}, 'random_seed': 42}
        
        trainer = TrainerFactory.create_trainer(model_type, config)
        result = trainer.train(X, y, task_type='classification')
        
        # Verify standard classification metric keys
        assert 'accuracy' in result.metrics
        assert 'precision' in result.metrics
        assert 'recall' in result.metrics
        assert 'f1' in result.metrics
        
        # Verify metric values are in valid range [0, 1]
        assert 0 <= result.metrics['accuracy'] <= 1
        assert 0 <= result.metrics['precision'] <= 1
        assert 0 <= result.metrics['recall'] <= 1
        assert 0 <= result.metrics['f1'] <= 1


# =============================================================================
# Property Tests for TrainerFactory Registration
# =============================================================================

class TestTrainerFactoryRegistration:
    """Property-based tests for TrainerFactory registration.
    
    **Feature: strategy-lab-restructuring, Property 3: Trainer Interface Uniformity**
    **Validates: Requirements 3.1, 3.2**
    """
    
    @given(trainer_types)
    @settings(max_examples=100, deadline=None)
    def test_supported_types_are_registered(self, model_type):
        """
        **Feature: strategy-lab-restructuring, Property 3: Trainer Interface Uniformity**
        **Validates: Requirements 3.1, 3.2**
        
        Property: All supported trainer types are registered in the factory.
        """
        assert TrainerFactory.is_supported(model_type)
        assert model_type in TrainerFactory.get_supported_types()
    
    @given(st.text(min_size=1, max_size=20).filter(
        lambda x: x not in ['lightgbm', 'random_forest', 'decision_tree']
    ))
    @settings(max_examples=50, deadline=None)
    def test_unsupported_types_raise_error(self, model_type):
        """
        **Feature: strategy-lab-restructuring, Property 3: Trainer Interface Uniformity**
        **Validates: Requirements 3.1, 3.2**
        
        Property: Unsupported trainer types raise TrainerCreationError.
        """
        config = {'hyperparams': {}, 'random_seed': 42}
        
        with pytest.raises(TrainerCreationError):
            TrainerFactory.create_trainer(model_type, config)


# =============================================================================
# Edge Case Tests
# =============================================================================

class TestTrainerEdgeCases:
    """Edge case tests for trainers."""
    
    def test_empty_dataframe_raises(self):
        """Empty DataFrame should raise ValueError."""
        config = {'hyperparams': {}, 'random_seed': 42}
        trainer = TrainerFactory.create_trainer('lightgbm', config)
        
        X = pd.DataFrame()
        y = pd.Series(dtype=float)
        
        with pytest.raises(ValueError, match="cannot be None or empty"):
            trainer.train(X, y)
    
    def test_mismatched_lengths_raises(self):
        """Mismatched X and y lengths should raise ValueError."""
        config = {'hyperparams': {}, 'random_seed': 42}
        trainer = TrainerFactory.create_trainer('lightgbm', config)
        
        X = pd.DataFrame({'a': [1, 2, 3], 'b': [4, 5, 6]})
        y = pd.Series([1, 2])
        
        with pytest.raises(ValueError, match="same length"):
            trainer.train(X, y)
    
    def test_train_result_to_dict(self):
        """TrainResult.to_dict() should work correctly."""
        X = pd.DataFrame({'a': [1, 2, 3, 4, 5], 'b': [5, 4, 3, 2, 1]})
        y = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        
        config = {'hyperparams': {}, 'random_seed': 42}
        trainer = TrainerFactory.create_trainer('decision_tree', config)
        result = trainer.train(X, y)
        
        result_dict = result.to_dict()
        
        assert 'metrics' in result_dict
        assert 'feature_importance' in result_dict
        assert 'cv_scores' in result_dict
        assert 'config' in result_dict
        # model should not be in dict (not serializable)
        assert 'model' not in result_dict


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
