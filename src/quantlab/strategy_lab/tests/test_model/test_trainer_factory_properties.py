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

@st.composite
def training_data(draw, min_samples=20, max_samples=100, min_features=2, max_features=10):
    """Generate valid training data (X, y) for regression."""
    n_samples = draw(st.integers(min_value=min_samples, max_value=max_samples))
    n_features = draw(st.integers(min_value=min_features, max_value=max_features))
    
    X_data = draw(arrays(
        dtype=np.float64,
        shape=(n_samples, n_features),
        elements=st.floats(min_value=-10.0, max_value=10.0, allow_nan=False, allow_infinity=False),
    ))
    
    y_data = draw(arrays(
        dtype=np.float64,
        shape=n_samples,
        elements=st.floats(min_value=-10.0, max_value=10.0, allow_nan=False, allow_infinity=False),
    ))

    feature_names = [f'feature_{i}' for i in range(n_features)]
    X = pd.DataFrame(X_data, columns=feature_names)
    y = pd.Series(y_data, name='target')
    
    return X, y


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


trainer_types = st.sampled_from(['lightgbm', 'random_forest', 'decision_tree'])


# =============================================================================
# Property Tests for Trainer Interface Uniformity
# =============================================================================

class TestTrainerInterfaceUniformity:
    """Property-based tests for trainer interface uniformity."""
    
    @given(trainer_types, trainer_config())
    @settings(max_examples=100, deadline=None)
    def test_trainer_creation_returns_base_trainer(self, model_type, config):
        """All trainers should inherit from BaseTrainer."""
        trainer = TrainerFactory.create_trainer(model_type, config)
        
        assert isinstance(trainer, BaseTrainer)
        assert hasattr(trainer, 'train')
        assert hasattr(trainer, 'predict')
    
    @given(trainer_types, training_data())
    @settings(max_examples=30, deadline=None)
    def test_train_returns_train_result_with_consistent_fields(self, model_type, data):
        """Train should return TrainResult with consistent fields."""
        X, y = data
        config = {'hyperparams': {}, 'random_seed': 42}
        
        trainer = TrainerFactory.create_trainer(model_type, config)
        result = trainer.train(X, y, task_type='regression')
        
        assert isinstance(result, TrainResult)
        assert result.model is not None
        assert isinstance(result.metrics, dict)
        assert isinstance(result.feature_importance, pd.DataFrame)
        assert isinstance(result.cv_scores, list)


class TestTrainerFactoryRegistration:
    """Tests for TrainerFactory registration."""
    
    @given(trainer_types)
    @settings(max_examples=100, deadline=None)
    def test_supported_types_are_registered(self, model_type):
        """All supported types should be registered."""
        assert TrainerFactory.is_supported(model_type)
        assert model_type in TrainerFactory.get_supported_types()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
