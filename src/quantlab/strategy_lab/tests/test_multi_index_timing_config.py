# -*- coding: utf-8 -*-
"""
Property-based tests for Multi-Index Timing Configuration.

Tests cover:
- Config validation (Property 21)
- Config application to components
"""

import tempfile
from pathlib import Path

import pytest
import yaml
from hypothesis import given, settings, assume, HealthCheck
from hypothesis import strategies as st

from quantlab.strategy_lab.experiment.multi_index_timing.config import (
    ConfigLoader,
    ConfigValidationError,
    load_config,
)


# =============================================================================
# Hypothesis Strategies
# =============================================================================

# Valid prediction windows
valid_windows_strategy = st.sampled_from([1, 5, 10])

# Invalid prediction windows
invalid_windows_strategy = st.integers().filter(lambda x: x not in {1, 5, 10})

# Valid CV strategies
valid_cv_strategy = st.sampled_from(['expanding', 'rolling'])

# Invalid CV strategies
invalid_cv_strategy = st.text(min_size=1).filter(
    lambda x: x not in {'expanding', 'rolling'}
)

# Valid task types
valid_task_strategy = st.sampled_from(['regression', 'classification'])

# Invalid task types
invalid_task_strategy = st.text(min_size=1).filter(
    lambda x: x not in {'regression', 'classification'}
)

# Valid modes
valid_mode_strategy = st.sampled_from(['backtest', 'live'])

# Invalid modes
invalid_mode_strategy = st.text(min_size=1).filter(
    lambda x: x not in {'backtest', 'live'}
)

# Valid threshold (0-1)
valid_threshold_strategy = st.floats(min_value=0.0, max_value=1.0, allow_nan=False)

# Invalid threshold
invalid_threshold_strategy = st.one_of(
    st.floats(max_value=-0.01, allow_nan=False),
    st.floats(min_value=1.01, allow_nan=False),
)

# Valid positive integer
valid_positive_int_strategy = st.integers(min_value=1, max_value=10000)

# Invalid positive integer
invalid_positive_int_strategy = st.integers(max_value=0)

# Valid quantile thresholds (list of floats between 0 and 1)
# Use a simpler strategy with fixed-size lists for better performance
valid_quantile_thresholds_strategy = st.lists(
    st.floats(min_value=0.1, max_value=0.9, allow_nan=False, allow_infinity=False),
    min_size=2,
    max_size=4
)


# =============================================================================
# Property Tests for Config Validation (Property 21)
# =============================================================================

class TestConfigValidationProperty:
    """
    **Feature: multi-index-timing, Property 21: Config Application**
    **Validates: Requirements 6.1, 6.2, 6.3, 6.4**
    
    For any valid configuration file, the loaded config values SHALL be applied
    to the corresponding components (Label_Generator uses config.prediction_windows,
    Model_Trainer uses config.hyperparams, etc.).
    """
    
    @given(
        windows=st.lists(valid_windows_strategy, min_size=1, max_size=3, unique=True),
        default_window=valid_windows_strategy,
        quantile_lookback=st.integers(min_value=100, max_value=1000),
        quantile_thresholds=valid_quantile_thresholds_strategy,
        cv_strategy=valid_cv_strategy,
        n_splits=st.integers(min_value=2, max_value=10),
        min_train_size=st.integers(min_value=100, max_value=1000),
        timing_threshold=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        missing_col_threshold=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        missing_row_threshold=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        task=valid_task_strategy,
        mode=valid_mode_strategy,
        random_seed=st.integers(min_value=0, max_value=2**31 - 1),
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_valid_config_loads_successfully(
        self,
        windows,
        default_window,
        quantile_lookback,
        quantile_thresholds,
        cv_strategy,
        n_splits,
        min_train_size,
        timing_threshold,
        missing_col_threshold,
        missing_row_threshold,
        task,
        mode,
        random_seed,
    ):
        """
        **Feature: multi-index-timing, Property 21: Config Application**
        **Validates: Requirements 6.1, 6.2, 6.3, 6.4**
        
        For any valid configuration values, the ConfigLoader SHALL:
        1. Load the configuration without errors
        2. Return a dict containing all specified values
        """
        # Ensure default_window is in windows
        if default_window not in windows:
            windows = list(windows) + [default_window]
        
        # Create a valid config
        config = {
            'prediction': {
                'windows': windows,
                'default_window': default_window,
            },
            'labels': {
                'quantile_lookback': quantile_lookback,
                'quantile_thresholds': sorted(quantile_thresholds),
            },
            'model': {
                'type': 'lightgbm',
                'task': task,
                'hyperparams': {
                    'num_leaves': 31,
                    'learning_rate': 0.05,
                },
            },
            'cv': {
                'strategy': cv_strategy,
                'n_splits': n_splits,
                'min_train_size': min_train_size,
            },
            'evaluation': {
                'timing_threshold': timing_threshold,
            },
            'features': {
                'missing_col_threshold': missing_col_threshold,
                'missing_row_threshold': missing_row_threshold,
            },
            'random_seed': random_seed,
            'mode': mode,
        }
        
        # Write to temp file
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.yaml', delete=False, encoding='utf-8'
        ) as f:
            yaml.dump(config, f)
            temp_path = f.name
        
        try:
            # Load config
            loader = ConfigLoader(temp_path)
            loaded_config = loader.load()
            
            # Verify values are applied correctly
            assert loaded_config['prediction']['windows'] == windows
            assert loaded_config['prediction']['default_window'] == default_window
            assert loaded_config['labels']['quantile_lookback'] == quantile_lookback
            assert loaded_config['cv']['strategy'] == cv_strategy
            assert loaded_config['cv']['n_splits'] == n_splits
            assert loaded_config['cv']['min_train_size'] == min_train_size
            assert loaded_config['evaluation']['timing_threshold'] == timing_threshold
            assert loaded_config['features']['missing_col_threshold'] == missing_col_threshold
            assert loaded_config['features']['missing_row_threshold'] == missing_row_threshold
            assert loaded_config['model']['task'] == task
            assert loaded_config['mode'] == mode
            assert loaded_config['random_seed'] == random_seed
            
        finally:
            Path(temp_path).unlink()
    
    @given(invalid_window=invalid_windows_strategy)
    @settings(max_examples=100)
    def test_invalid_window_raises_error(self, invalid_window):
        """
        **Feature: multi-index-timing, Property 21: Config Application**
        **Validates: Requirements 6.2**
        
        For any invalid prediction window, the ConfigLoader SHALL raise
        ConfigValidationError with a clear error message.
        """
        config = {
            'prediction': {
                'windows': [invalid_window],
            },
        }
        
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.yaml', delete=False, encoding='utf-8'
        ) as f:
            yaml.dump(config, f)
            temp_path = f.name
        
        try:
            loader = ConfigLoader(temp_path)
            with pytest.raises(ConfigValidationError) as exc_info:
                loader.load()
            
            assert "Invalid prediction window" in str(exc_info.value)
            
        finally:
            Path(temp_path).unlink()
    
    @given(invalid_strategy=invalid_cv_strategy)
    @settings(max_examples=100)
    def test_invalid_cv_strategy_raises_error(self, invalid_strategy):
        """
        **Feature: multi-index-timing, Property 21: Config Application**
        **Validates: Requirements 6.2**
        
        For any invalid CV strategy, the ConfigLoader SHALL raise
        ConfigValidationError with a clear error message.
        """
        # Filter out empty strings and strings that might cause YAML issues
        assume(len(invalid_strategy) > 0)
        assume(invalid_strategy.isprintable())
        
        config = {
            'cv': {
                'strategy': invalid_strategy,
            },
        }
        
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.yaml', delete=False, encoding='utf-8'
        ) as f:
            yaml.dump(config, f)
            temp_path = f.name
        
        try:
            loader = ConfigLoader(temp_path)
            with pytest.raises(ConfigValidationError) as exc_info:
                loader.load()
            
            assert "Invalid cv strategy" in str(exc_info.value)
            
        finally:
            Path(temp_path).unlink()
    
    @given(invalid_task=invalid_task_strategy)
    @settings(max_examples=100)
    def test_invalid_task_raises_error(self, invalid_task):
        """
        **Feature: multi-index-timing, Property 21: Config Application**
        **Validates: Requirements 6.2**
        
        For any invalid task type, the ConfigLoader SHALL raise
        ConfigValidationError with a clear error message.
        """
        assume(len(invalid_task) > 0)
        assume(invalid_task.isprintable())
        
        config = {
            'model': {
                'task': invalid_task,
            },
        }
        
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.yaml', delete=False, encoding='utf-8'
        ) as f:
            yaml.dump(config, f)
            temp_path = f.name
        
        try:
            loader = ConfigLoader(temp_path)
            with pytest.raises(ConfigValidationError) as exc_info:
                loader.load()
            
            assert "Invalid task" in str(exc_info.value)
            
        finally:
            Path(temp_path).unlink()
    
    @given(invalid_threshold=invalid_threshold_strategy)
    @settings(max_examples=100)
    def test_invalid_threshold_raises_error(self, invalid_threshold):
        """
        **Feature: multi-index-timing, Property 21: Config Application**
        **Validates: Requirements 6.2**
        
        For any invalid timing threshold (outside 0-1), the ConfigLoader SHALL
        raise ConfigValidationError with a clear error message.
        """
        assume(not (invalid_threshold != invalid_threshold))  # Filter NaN
        
        config = {
            'evaluation': {
                'timing_threshold': invalid_threshold,
            },
        }
        
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.yaml', delete=False, encoding='utf-8'
        ) as f:
            yaml.dump(config, f)
            temp_path = f.name
        
        try:
            loader = ConfigLoader(temp_path)
            with pytest.raises(ConfigValidationError) as exc_info:
                loader.load()
            
            assert "Invalid timing_threshold" in str(exc_info.value)
            
        finally:
            Path(temp_path).unlink()
    
    @given(invalid_n_splits=invalid_positive_int_strategy)
    @settings(max_examples=100)
    def test_invalid_n_splits_raises_error(self, invalid_n_splits):
        """
        **Feature: multi-index-timing, Property 21: Config Application**
        **Validates: Requirements 6.2**
        
        For any invalid n_splits (non-positive), the ConfigLoader SHALL
        raise ConfigValidationError with a clear error message.
        """
        config = {
            'cv': {
                'n_splits': invalid_n_splits,
            },
        }
        
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.yaml', delete=False, encoding='utf-8'
        ) as f:
            yaml.dump(config, f)
            temp_path = f.name
        
        try:
            loader = ConfigLoader(temp_path)
            with pytest.raises(ConfigValidationError) as exc_info:
                loader.load()
            
            assert "Invalid n_splits" in str(exc_info.value)
            
        finally:
            Path(temp_path).unlink()


class TestConfigApplicationToComponents:
    """
    **Feature: multi-index-timing, Property 21: Config Application**
    **Validates: Requirements 6.3, 6.4**
    
    Tests that config values are correctly applied to components.
    """
    
    @given(
        windows=st.lists(valid_windows_strategy, min_size=1, max_size=3, unique=True),
        quantile_lookback=valid_positive_int_strategy,
    )
    @settings(max_examples=100)
    def test_config_applied_to_label_generator(self, windows, quantile_lookback):
        """
        **Feature: multi-index-timing, Property 21: Config Application**
        **Validates: Requirements 6.3**
        
        For any valid config, the LabelGenerator SHALL use the configured
        prediction_windows and quantile_lookback values.
        """
        from quantlab.strategy_lab.experiment.multi_index_timing.labels import LabelGenerator
        
        config = {
            'windows': windows,
            'quantile_lookback': quantile_lookback,
            'quantile_thresholds': [0.2, 0.4, 0.6, 0.8],
        }
        
        generator = LabelGenerator(config)
        
        assert generator.prediction_windows == windows
        assert generator.quantile_lookback == quantile_lookback
    
    @given(
        cv_strategy=valid_cv_strategy,
        n_splits=st.integers(min_value=2, max_value=10),
        min_train_size=valid_positive_int_strategy,
        random_seed=st.integers(min_value=0, max_value=2**31 - 1),
    )
    @settings(max_examples=100)
    def test_config_applied_to_model_trainer(
        self, cv_strategy, n_splits, min_train_size, random_seed
    ):
        """
        **Feature: multi-index-timing, Property 21: Config Application**
        **Validates: Requirements 6.4**
        
        For any valid config, the ModelTrainer SHALL use the configured
        cv_strategy, n_splits, min_train_size, and random_seed values.
        """
        from quantlab.strategy_lab.experiment.multi_index_timing.model_trainer import ModelTrainer
        
        config = {
            'cv_strategy': cv_strategy,
            'n_splits': n_splits,
            'min_train_size': min_train_size,
            'random_seed': random_seed,
            'hyperparams': {},
        }
        
        trainer = ModelTrainer(config)
        
        assert trainer.cv_strategy == cv_strategy
        assert trainer.n_splits == n_splits
        assert trainer.min_train_size == min_train_size
        assert trainer.random_seed == random_seed
    
    @given(
        timing_threshold=valid_threshold_strategy,
    )
    @settings(max_examples=100)
    def test_config_applied_to_evaluator(self, timing_threshold):
        """
        **Feature: multi-index-timing, Property 21: Config Application**
        **Validates: Requirements 6.4**
        
        For any valid config, the Evaluator SHALL use the configured
        timing_threshold value.
        """
        from quantlab.strategy_lab.experiment.multi_index_timing.evaluator import Evaluator
        
        config = {
            'timing_threshold': timing_threshold,
        }
        
        evaluator = Evaluator(config)
        
        assert evaluator.timing_threshold == timing_threshold
    
    @given(
        missing_col_threshold=valid_threshold_strategy,
        missing_row_threshold=valid_threshold_strategy,
    )
    @settings(max_examples=100)
    def test_config_applied_to_feature_loader(
        self, missing_col_threshold, missing_row_threshold
    ):
        """
        **Feature: multi-index-timing, Property 21: Config Application**
        **Validates: Requirements 6.4**
        
        For any valid config, the FeatureLoader SHALL use the configured
        missing thresholds.
        """
        from quantlab.strategy_lab.experiment.multi_index_timing.features import FeatureLoader
        
        config = {
            'missing_col_threshold': missing_col_threshold,
            'missing_row_threshold': missing_row_threshold,
        }
        
        loader = FeatureLoader(config)
        
        assert loader.missing_col_threshold == missing_col_threshold
        assert loader.missing_row_threshold == missing_row_threshold


class TestDefaultConfigLoading:
    """Tests for default config loading behavior."""
    
    def test_default_config_loads_when_file_missing(self):
        """When config file is missing, default values should be used."""
        loader = ConfigLoader('/nonexistent/path/config.yaml')
        config = loader.load()
        
        # Check default values
        assert config['prediction']['windows'] == [1, 5, 10]
        assert config['prediction']['default_window'] == 5
        assert config['labels']['quantile_lookback'] == 756
        assert config['cv']['strategy'] == 'expanding'
        assert config['cv']['n_splits'] == 5
        assert config['evaluation']['timing_threshold'] == 0.55
        assert config['random_seed'] == 2025
        assert config['mode'] == 'backtest'
    
    def test_get_nested_config_value(self):
        """Test getting nested config values with dot notation."""
        loader = ConfigLoader('/nonexistent/path/config.yaml')
        loader.load()
        
        assert loader.get('prediction.windows') == [1, 5, 10]
        assert loader.get('model.hyperparams.num_leaves') == 31
        assert loader.get('nonexistent.key', 'default') == 'default'


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
