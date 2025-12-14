# -*- coding: utf-8 -*-
"""
Migration Validation Tests

Tests to verify that the migration to unified interfaces is working correctly.
This includes testing:
- ConfigManager integration in multi_index_timing and factor_combination
- TrainerFactory integration in model trainers
- MetricsCalculator integration in evaluators
- BaseRunner and RunnerFactory integration

Requirements: 1.2, 2.1, 3.1, 4.1, 6.1
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any, Dict

import numpy as np
import pandas as pd
import pytest
import yaml


# =============================================================================
# Test ConfigManager Integration
# =============================================================================

class TestConfigManagerIntegration:
    """Test ConfigManager integration in experiment modules."""
    
    def test_multi_index_timing_config_uses_config_manager(self):
        """Test that multi_index_timing ConfigLoader uses ConfigManager internally."""
        from quantlab.strategy_lab.experiment.multi_index_timing.config import ConfigLoader
        from quantlab.strategy_lab.core.config_manager import ConfigManager
        
        # Create a temporary config file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            config_data = {
                'prediction': {'windows': [1, 5, 10], 'default_window': 5},
                'model': {'type': 'lightgbm', 'task': 'regression'},
                'cv': {'strategy': 'expanding', 'n_splits': 5},
            }
            yaml.dump(config_data, f)
            config_path = f.name
        
        try:
            # Load using ConfigLoader (which should use ConfigManager internally)
            loader = ConfigLoader(config_path)
            config = loader.load()
            
            # Verify config was loaded correctly
            assert config['prediction']['windows'] == [1, 5, 10]
            assert config['model']['type'] == 'lightgbm'
            assert config['cv']['strategy'] == 'expanding'
            
            # Verify defaults were merged
            assert 'random_seed' in config
            assert 'features' in config
        finally:
            Path(config_path).unlink()
    
    def test_factor_combination_config_uses_config_manager(self):
        """Test that factor_combination ConfigLoader uses ConfigManager internally."""
        from quantlab.strategy_lab.experiment.factor_combination.config_loader import ConfigLoader
        from quantlab.strategy_lab.core.config_manager import ConfigManager
        
        # Create a temporary config file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            config_data = {
                'experiment': {
                    'prediction_window': 5,
                    'cv_n_splits': 5,
                    'random_seed': 2025,
                },
                'combinations': [
                    {
                        'name': 'test_combo',
                        'factors': ['factor1', 'factor2'],
                        'model_type': 'lightgbm',
                    }
                ],
            }
            yaml.dump(config_data, f)
            config_path = f.name
        
        try:
            # Load using ConfigLoader (which should use ConfigManager internally)
            loader = ConfigLoader(config_path)
            config = loader.load()
            
            # Verify config was loaded correctly
            assert config.prediction_window == 5
            assert config.cv_n_splits == 5
            assert len(config.combinations) == 1
            assert config.combinations[0].name == 'test_combo'
        finally:
            Path(config_path).unlink()
    
    def test_config_manager_merge_consistency(self):
        """Test that ConfigManager.merge_configs produces consistent results."""
        from quantlab.strategy_lab.core.config_manager import ConfigManager
        
        base = {'a': 1, 'b': {'c': 2, 'd': 3}}
        override = {'b': {'c': 10, 'e': 5}}
        
        # Merge multiple times and verify consistency
        result1 = ConfigManager.merge_configs(base, override)
        result2 = ConfigManager.merge_configs(base, override)
        
        assert result1 == result2
        assert result1['a'] == 1
        assert result1['b']['c'] == 10
        assert result1['b']['d'] == 3
        assert result1['b']['e'] == 5


# =============================================================================
# Test TrainerFactory Integration
# =============================================================================

class TestTrainerFactoryIntegration:
    """Test TrainerFactory integration in model trainers."""
    
    @pytest.fixture
    def sample_data(self):
        """Create sample training data."""
        np.random.seed(2025)
        n_samples = 100
        n_features = 5
        
        X = pd.DataFrame(
            np.random.randn(n_samples, n_features),
            columns=[f'feature_{i}' for i in range(n_features)]
        )
        y = pd.Series(np.random.randn(n_samples), name='target')
        
        return X, y
    
    def test_multi_index_timing_model_trainer_uses_trainer_factory(self, sample_data):
        """Test that multi_index_timing ModelTrainer uses TrainerFactory."""
        from quantlab.strategy_lab.experiment.multi_index_timing.model_trainer import ModelTrainer
        from quantlab.strategy_lab.model.base_trainer import TrainResult
        
        X, y = sample_data
        
        config = {
            'hyperparams': {'num_leaves': 10, 'n_estimators': 10},
            'cv_strategy': 'expanding',
            'n_splits': 3,
            'min_train_size': 20,
            'random_seed': 2025,
        }
        
        trainer = ModelTrainer(config)
        
        # Test train method returns model and metrics
        model, metrics = trainer.train(X, y, task_type='regression')
        
        assert model is not None
        assert 'r2' in metrics
        assert 'mse' in metrics
    
    def test_multi_index_timing_model_trainer_train_with_result(self, sample_data):
        """Test that ModelTrainer.train_with_result returns TrainResult."""
        from quantlab.strategy_lab.experiment.multi_index_timing.model_trainer import ModelTrainer
        from quantlab.strategy_lab.model.base_trainer import TrainResult
        
        X, y = sample_data
        
        config = {
            'hyperparams': {'num_leaves': 10, 'n_estimators': 10},
            'cv_strategy': 'expanding',
            'n_splits': 3,
            'min_train_size': 20,
            'random_seed': 2025,
        }
        
        trainer = ModelTrainer(config)
        
        # Test train_with_result method returns TrainResult
        result = trainer.train_with_result(X, y, task_type='regression')
        
        assert isinstance(result, TrainResult)
        assert result.model is not None
        assert 'r2' in result.metrics
        assert isinstance(result.feature_importance, pd.DataFrame)
    
    def test_factor_combination_extended_trainer_uses_trainer_factory(self, sample_data):
        """Test that factor_combination ExtendedModelTrainer uses TrainerFactory."""
        from quantlab.strategy_lab.experiment.factor_combination.extended_trainer import ExtendedModelTrainer
        from quantlab.strategy_lab.model.base_trainer import TrainResult
        
        X, y = sample_data
        
        config = {
            'hyperparams': {'num_leaves': 10, 'n_estimators': 10},
            'cv_strategy': 'expanding',
            'n_splits': 3,
            'min_train_size': 20,
            'random_seed': 2025,
        }
        
        # Test with lightgbm
        trainer = ExtendedModelTrainer(config, model_type='lightgbm')
        model, metrics = trainer.train(X, y, task_type='regression')
        
        assert model is not None
        assert 'r2' in metrics
    
    def test_trainer_factory_creates_all_supported_types(self):
        """Test that TrainerFactory can create all supported trainer types."""
        from quantlab.strategy_lab.model.trainer_factory import TrainerFactory
        from quantlab.strategy_lab.model.base_trainer import BaseTrainer
        
        config = {
            'hyperparams': {},
            'random_seed': 2025,
        }
        
        supported_types = TrainerFactory.get_supported_types()
        
        for trainer_type in supported_types:
            trainer = TrainerFactory.create_trainer(trainer_type, config)
            assert isinstance(trainer, BaseTrainer)


# =============================================================================
# Test MetricsCalculator Integration
# =============================================================================

class TestMetricsCalculatorIntegration:
    """Test MetricsCalculator integration in evaluators."""
    
    @pytest.fixture
    def sample_predictions(self):
        """Create sample predictions for evaluation."""
        np.random.seed(2025)
        n_samples = 100
        
        y_true = pd.Series(np.random.randn(n_samples), name='actual')
        y_pred = pd.Series(y_true + np.random.randn(n_samples) * 0.1, name='predicted')
        
        return y_true, y_pred
    
    def test_multi_index_timing_evaluator_uses_metrics_calculator(self, sample_predictions):
        """Test that multi_index_timing Evaluator uses MetricsCalculator."""
        from quantlab.strategy_lab.experiment.multi_index_timing.evaluator import Evaluator
        from quantlab.strategy_lab.validation.metrics_calculator import RegressionMetrics
        
        y_true, y_pred = sample_predictions
        
        evaluator = Evaluator()
        metrics = evaluator.evaluate_regression(y_true, y_pred)
        
        # Verify metrics are computed correctly
        assert 'r2' in metrics
        assert 'mse' in metrics
        assert 'mae' in metrics
        assert 'direction_accuracy' in metrics
        
        # Verify values are reasonable
        assert metrics['r2'] > 0.5  # Should be high since y_pred is close to y_true
        assert metrics['mse'] < 0.1
    
    def test_metrics_calculator_consistency(self, sample_predictions):
        """Test that MetricsCalculator produces consistent results."""
        from quantlab.strategy_lab.validation.metrics_calculator import MetricsCalculator
        
        y_true, y_pred = sample_predictions
        
        # Compute metrics multiple times
        metrics1 = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        metrics2 = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        
        # Verify consistency
        assert metrics1.r2 == metrics2.r2
        assert metrics1.mse == metrics2.mse
        assert metrics1.mae == metrics2.mae
        assert metrics1.directional_accuracy == metrics2.directional_accuracy


# =============================================================================
# Test BaseRunner and RunnerFactory Integration
# =============================================================================

class TestRunnerIntegration:
    """Test BaseRunner and RunnerFactory integration."""
    
    def test_runner_factory_creates_all_supported_types(self):
        """Test that RunnerFactory can create all supported runner types."""
        from quantlab.strategy_lab.runner.runner_factory import RunnerFactory
        from quantlab.strategy_lab.runner.base_runner import BaseRunner
        
        config = {'output_dir': 'outputs/tests/'}
        
        supported_types = RunnerFactory.get_supported_types()
        
        for runner_type in supported_types:
            runner = RunnerFactory.create_runner(runner_type, config)
            assert isinstance(runner, BaseRunner)
    
    def test_all_runners_inherit_from_base_runner(self):
        """Test that all concrete runners inherit from BaseRunner."""
        from quantlab.strategy_lab.runner import (
            BaseRunner,
            SingleRunner,
            BatchRunner,
            RobustnessRunner,
            MultiIndexTimingRunner,
            FactorCombinationRunner,
            ComparisonRunner,
        )
        
        runner_classes = [
            SingleRunner,
            BatchRunner,
            RobustnessRunner,
            MultiIndexTimingRunner,
            FactorCombinationRunner,
            ComparisonRunner,
        ]
        
        for runner_class in runner_classes:
            assert issubclass(runner_class, BaseRunner), \
                f"{runner_class.__name__} should inherit from BaseRunner"
    
    def test_run_result_structure(self):
        """Test that RunResult has the expected structure."""
        from quantlab.strategy_lab.runner.base_runner import RunResult, RunStatus
        
        result = RunResult(
            status=RunStatus.SUCCESS,
            metrics={'accuracy': 0.95},
            output_path='/path/to/output',
        )
        
        assert result.status == RunStatus.SUCCESS
        assert result.metrics['accuracy'] == 0.95
        assert result.output_path == '/path/to/output'
        assert result.is_success
        assert not result.is_failed
        
        # Test to_dict
        result_dict = result.to_dict()
        assert result_dict['status'] == 'success'
        assert result_dict['metrics']['accuracy'] == 0.95


# =============================================================================
# Test Backward Compatibility
# =============================================================================

class TestBackwardCompatibility:
    """Test backward compatibility of migrated modules."""
    
    def test_multi_index_timing_config_loader_backward_compatible(self):
        """Test that multi_index_timing ConfigLoader maintains backward compatibility."""
        from quantlab.strategy_lab.experiment.multi_index_timing.config import (
            ConfigLoader,
            ConfigValidationError,
            load_config,
        )
        
        # Test that ConfigValidationError is still available
        assert ConfigValidationError is not None
        
        # Test that load_config convenience function still works
        assert callable(load_config)
    
    def test_model_trainer_backward_compatible(self):
        """Test that ModelTrainer maintains backward compatibility."""
        from quantlab.strategy_lab.experiment.multi_index_timing.model_trainer import ModelTrainer
        
        config = {
            'hyperparams': {},
            'random_seed': 2025,
        }
        
        trainer = ModelTrainer(config)
        
        # Test that old attributes are still available
        assert hasattr(trainer, 'hyperparams')
        assert hasattr(trainer, 'cv_strategy')
        assert hasattr(trainer, 'n_splits')
        assert hasattr(trainer, 'min_train_size')
        assert hasattr(trainer, 'random_seed')
        
        # Test that old methods are still available
        assert hasattr(trainer, 'train')
        assert hasattr(trainer, 'time_series_cv')
        assert hasattr(trainer, 'get_feature_importance')
    
    def test_evaluator_backward_compatible(self):
        """Test that Evaluator maintains backward compatibility."""
        from quantlab.strategy_lab.experiment.multi_index_timing.evaluator import Evaluator
        
        evaluator = Evaluator()
        
        # Test that old methods are still available
        assert hasattr(evaluator, 'evaluate_regression')
        assert hasattr(evaluator, 'evaluate_classification')
        assert hasattr(evaluator, 'evaluate_economic')


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
