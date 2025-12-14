# -*- coding: utf-8 -*-
"""
Integration tests for the Model Layer.

Tests the integration between:
- TrainerFactory and different trainer types
- Trainers and their unified interface
- Model persistence and loading

Requirements: 3.1, 3.2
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
    """Default trainer configuration.
    
    Note: Only includes hyperparams that work across all model types.
    n_estimators is not valid for DecisionTree, so we only use max_depth.
    """
    return {
        'hyperparams': {
            'max_depth': 3,
        },
        'random_seed': 42,
        'n_splits': 2,
        'min_train_size': 20,
    }


# =============================================================================
# TrainerFactory Integration Tests
# =============================================================================

class TestTrainerFactoryIntegration:
    """Integration tests for TrainerFactory creating different trainer types."""
    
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
    
    def test_get_supported_types(self):
        """Test getting list of supported trainer types."""
        from quantlab.strategy_lab.model import TrainerFactory
        
        supported = TrainerFactory.get_supported_types()
        
        assert 'lightgbm' in supported
        assert 'random_forest' in supported
        assert 'decision_tree' in supported


# =============================================================================
# Trainer Unified Interface Tests
# =============================================================================

class TestTrainerUnifiedInterface:
    """Tests for the unified trainer interface across all trainer types."""
    
    @pytest.mark.parametrize('model_type', ['lightgbm', 'random_forest', 'decision_tree'])
    def test_train_returns_train_result(self, model_type, sample_regression_data, trainer_config):
        """Test that all trainers return TrainResult with consistent fields."""
        from quantlab.strategy_lab.model import TrainerFactory, TrainResult
        
        X, y = sample_regression_data
        trainer = TrainerFactory.create_trainer(model_type, trainer_config)
        
        result = trainer.train(X, y, task_type='regression')
        
        # Verify result type
        assert isinstance(result, TrainResult)
        
        # Verify required fields
        assert result.model is not None
        assert isinstance(result.metrics, dict)
        assert isinstance(result.feature_importance, pd.DataFrame)
        assert isinstance(result.cv_scores, list)
        assert isinstance(result.config, dict)
    
    @pytest.mark.parametrize('model_type', ['lightgbm', 'random_forest', 'decision_tree'])
    def test_train_metrics_contain_expected_keys(self, model_type, sample_regression_data, trainer_config):
        """Test that regression metrics contain expected keys."""
        from quantlab.strategy_lab.model import TrainerFactory
        
        X, y = sample_regression_data
        trainer = TrainerFactory.create_trainer(model_type, trainer_config)
        
        result = trainer.train(X, y, task_type='regression')
        
        # Verify regression metrics
        assert 'r2' in result.metrics
        assert 'mse' in result.metrics
        assert 'mae' in result.metrics
        assert 'direction_accuracy' in result.metrics
    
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
    
    @pytest.mark.parametrize('model_type', ['lightgbm', 'random_forest', 'decision_tree'])
    def test_feature_importance_has_correct_columns(self, model_type, sample_regression_data, trainer_config):
        """Test that feature importance DataFrame has correct columns."""
        from quantlab.strategy_lab.model import TrainerFactory
        
        X, y = sample_regression_data
        trainer = TrainerFactory.create_trainer(model_type, trainer_config)
        
        result = trainer.train(X, y, task_type='regression')
        
        if not result.feature_importance.empty:
            assert 'feature' in result.feature_importance.columns
            assert 'importance' in result.feature_importance.columns


# =============================================================================
# Model Layer Import Tests
# =============================================================================

class TestModelLayerImports:
    """Tests for model layer imports and exports."""
    
    def test_import_from_model(self):
        """Test importing from quantlab.strategy_lab.model."""
        from quantlab.strategy_lab.model import (
            BaseMLModel,
            LGBMClassifierModel,
            LGBMRegressorModel,
            SklearnRFModel,
            SklearnDTModel,
            SklearnRFRegressorModel,
            SklearnDTRegressorModel,
            ModelManager,
            ModelMetadata,
            BaseTrainer,
            TrainResult,
            TrainerFactory,
            LGBMTrainer,
            RFTrainer,
            DTTrainer,
        )
        
        # Just verify imports work
        assert BaseMLModel is not None
        assert TrainerFactory is not None
    
# =============================================================================
# Model Persistence Integration Tests
# =============================================================================

class TestModelPersistenceIntegration:
    """Integration tests for model persistence."""
    
    def test_train_and_save_model(self, sample_regression_data):
        """Test training a model and saving it."""
        from quantlab.strategy_lab.model import TrainerFactory, BaseMLModel
        
        X, y = sample_regression_data
        # Use a simple config without n_estimators for decision tree
        config = {'hyperparams': {'max_depth': 3}, 'random_seed': 42}
        trainer = TrainerFactory.create_trainer('decision_tree', config)
        
        result = trainer.train(X, y, task_type='regression')
        
        with tempfile.TemporaryDirectory() as tmpdir:
            model_path = Path(tmpdir) / 'test_model.pkl'
            result.model.save(model_path)
            
            assert model_path.exists()
            
            # Load and verify
            loaded_model = BaseMLModel.load(model_path)
            
            original_preds = trainer.predict(result.model, X)
            loaded_preds = loaded_model.predict(X)
            
            np.testing.assert_array_almost_equal(original_preds, loaded_preds)
    
    def test_model_manager_integration(self, sample_classification_data):
        """Test ModelManager with trained models."""
        from quantlab.strategy_lab.model import ModelManager, LGBMClassifierModel
        
        X, y = sample_classification_data
        
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = ModelManager(base_path=tmpdir)
            
            # Train a model
            model = LGBMClassifierModel(n_estimators=10, verbose=-1)
            model.fit(X, y)
            
            # Save through manager
            model_id = manager.save_model(model, 'test_classifier')
            
            assert model_id is not None
            
            # List models
            models = manager.list_models()
            assert len(models) == 1
            assert models[0]['model_name'] == 'test_classifier'
            
            # Load model
            loaded_model = manager.load_model(model_id)
            
            original_preds = model.predict(X)
            loaded_preds = loaded_model.predict(X)
            
            np.testing.assert_array_equal(original_preds, loaded_preds)
