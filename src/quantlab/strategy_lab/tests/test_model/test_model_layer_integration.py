# -*- coding: utf-8 -*-
"""
Integration tests for the Model Layer.

Tests the integration between:
- TrainerFactory and different trainer types
- Trainers and their unified interface
- Model persistence and loading

Requirements: 3.1, 3.2, 7.1, 7.3
"""

import numpy as np
import pandas as pd
import pytest
import tempfile
from pathlib import Path


# =============================================================================
# Test Fixtures
# =============================================================================

@pytest.fixture
def sample_regression_data():
    """Generate sample regression data."""
    np.random.seed(42)
    n_samples = 100
    n_features = 5
    
    X = pd.DataFrame(
        np.random.randn(n_samples, n_features),
        columns=[f'feature_{i}' for i in range(n_features)]
    )
    y = pd.Series(np.random.randn(n_samples), name='target')
    
    return X, y


@pytest.fixture
def sample_classification_data():
    """Generate sample classification data."""
    np.random.seed(42)
    n_samples = 100
    n_features = 5
    
    X = pd.DataFrame(
        np.random.randn(n_samples, n_features),
        columns=[f'feature_{i}' for i in range(n_features)]
    )
    y = pd.Series(np.random.randint(0, 2, n_samples), name='target')
    
    return X, y


@pytest.fixture
def trainer_config():
    """Default trainer configuration."""
    return {
        'hyperparams': {'max_depth': 3},
        'random_seed': 42,
        'n_splits': 2,
        'min_train_size': 20,
    }


# =============================================================================
# TrainerFactory Integration Tests
# =============================================================================

class TestTrainerFactoryIntegration:
    """Integration tests for TrainerFactory."""
    
    def test_create_lightgbm_trainer(self, trainer_config):
        """Test creating LightGBM trainer through factory."""
        from quantlab.strategy_lab.model import TrainerFactory, LGBMTrainer
        
        trainer = TrainerFactory.create_trainer('lightgbm', trainer_config)
        
        assert isinstance(trainer, LGBMTrainer)
        assert trainer.random_seed == 42
    
    def test_create_random_forest_trainer(self, trainer_config):
        """Test creating Random Forest trainer through factory."""
        from quantlab.strategy_lab.model import TrainerFactory, RFTrainer
        
        trainer = TrainerFactory.create_trainer('random_forest', trainer_config)
        
        assert isinstance(trainer, RFTrainer)
        assert trainer.random_seed == 42
    
    def test_create_decision_tree_trainer(self, trainer_config):
        """Test creating Decision Tree trainer through factory."""
        from quantlab.strategy_lab.model import TrainerFactory, DTTrainer
        
        trainer = TrainerFactory.create_trainer('decision_tree', trainer_config)
        
        assert isinstance(trainer, DTTrainer)
        assert trainer.random_seed == 42
    
    def test_unsupported_trainer_type(self, trainer_config):
        """Test that unsupported trainer type raises error."""
        from quantlab.strategy_lab.model import TrainerFactory, TrainerCreationError
        
        with pytest.raises(TrainerCreationError):
            TrainerFactory.create_trainer('unsupported_type', trainer_config)


# =============================================================================
# Trainer Unified Interface Tests
# =============================================================================

class TestTrainerUnifiedInterface:
    """Tests for the unified trainer interface."""
    
    @pytest.mark.parametrize('model_type', ['lightgbm', 'random_forest', 'decision_tree'])
    def test_train_returns_train_result(self, model_type, sample_regression_data, trainer_config):
        """Test that all trainers return TrainResult with consistent fields."""
        from quantlab.strategy_lab.model import TrainerFactory, TrainResult
        
        X, y = sample_regression_data
        trainer = TrainerFactory.create_trainer(model_type, trainer_config)
        
        result = trainer.train(X, y, task_type='regression')
        
        assert isinstance(result, TrainResult)
        assert result.model is not None
        assert isinstance(result.metrics, dict)
        assert isinstance(result.feature_importance, pd.DataFrame)
        assert isinstance(result.cv_scores, list)
    
    @pytest.mark.parametrize('model_type', ['lightgbm', 'random_forest', 'decision_tree'])
    def test_predict_returns_array(self, model_type, sample_regression_data, trainer_config):
        """Test that predict returns numpy array."""
        from quantlab.strategy_lab.model import TrainerFactory
        
        X, y = sample_regression_data
        trainer = TrainerFactory.create_trainer(model_type, trainer_config)
        
        result = trainer.train(X, y, task_type='regression')
        predictions = trainer.predict(result.model, X)
        
        assert isinstance(predictions, np.ndarray)
        assert len(predictions) == len(X)


# =============================================================================
# Model Layer Import Tests
# =============================================================================

class TestModelLayerImports:
    """Tests for model layer imports."""
    
    def test_import_from_model(self):
        """Test importing from quantlab.strategy_lab.model."""
        from quantlab.strategy_lab.model import (
            BaseMLModel,
            ModelManager,
            BaseTrainer,
            TrainResult,
            TrainerFactory,
            LGBMTrainer,
            RFTrainer,
            DTTrainer,
        )
        
        assert BaseMLModel is not None
        assert TrainerFactory is not None
    
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
