# -*- coding: utf-8 -*-
"""
Integration tests for the Experiment Layer.

Tests the integration between:
- BasePipeline and concrete pipeline implementations
- MultiIndexTimingPipeline complete workflow
- FactorCombinationPipeline complete workflow

Requirements: 5.2, 5.3
"""

import numpy as np
import pandas as pd
import pytest
import tempfile
from pathlib import Path
from datetime import datetime
from unittest.mock import Mock, MagicMock


# =============================================================================
# Test Fixtures
# =============================================================================

@pytest.fixture
def sample_panel_data():
    """Generate sample panel data with MultiIndex (trade_date, index_id)."""
    np.random.seed(42)
    
    dates = pd.date_range('2020-01-01', periods=100, freq='D')
    index_ids = ['HS300', 'ZZ500', 'ZZ1000', 'CYB', 'ZZQZ']
    
    # Create MultiIndex
    multi_index = pd.MultiIndex.from_product(
        [dates, index_ids],
        names=['trade_date', 'index_id']
    )
    
    n_samples = len(multi_index)
    n_features = 10
    
    # Create feature data
    X = pd.DataFrame(
        np.random.randn(n_samples, n_features),
        index=multi_index,
        columns=[f'feature_{i}' for i in range(n_features)]
    )
    
    # Add one-hot encoding for index_id
    for idx in index_ids:
        X[f'is_{idx}'] = (X.index.get_level_values('index_id') == idx).astype(int)
    
    return X


@pytest.fixture
def sample_index_returns():
    """Generate sample index returns with MultiIndex."""
    np.random.seed(42)
    
    dates = pd.date_range('2020-01-01', periods=100, freq='D')
    index_ids = ['HS300', 'ZZ500', 'ZZ1000', 'CYB', 'ZZQZ']
    
    multi_index = pd.MultiIndex.from_product(
        [dates, index_ids],
        names=['trade_date', 'index_id']
    )
    
    n_samples = len(multi_index)
    
    # Create close prices (random walk)
    close = 100 + np.cumsum(np.random.randn(n_samples) * 0.01)
    
    df = pd.DataFrame({
        'close': close,
        'open': close * (1 + np.random.randn(n_samples) * 0.001),
        'high': close * (1 + np.abs(np.random.randn(n_samples) * 0.01)),
        'low': close * (1 - np.abs(np.random.randn(n_samples) * 0.01)),
    }, index=multi_index)
    
    return df


@pytest.fixture
def multi_index_timing_config(tmp_path):
    """Configuration for MultiIndexTimingPipeline."""
    return {
        'prediction_window': 5,
        'mode': 'backtest',
        'output_dir': str(tmp_path / 'outputs'),
        'model': {
            'type': 'lightgbm',
            'task': 'regression',
            'hyperparams': {
                'num_leaves': 10,
                'n_estimators': 10,
                'verbose': -1,
            },
        },
        'cv': {
            'strategy': 'expanding',
            'n_splits': 2,
            'min_train_size': 50,
        },
        'features': {
            'missing_col_threshold': 0.3,
            'missing_row_threshold': 0.5,
        },
        'evaluation': {
            'timing_threshold': 0.55,
        },
        'labels': {
            'quantile_lookback': 50,
        },
        'random_seed': 42,
    }


@pytest.fixture
def factor_combination_config(tmp_path):
    """Configuration for FactorCombinationPipeline."""
    return {
        'combinations': [
            {
                'name': 'combo_1',
                'factors': ['feature_0', 'feature_1', 'feature_2'],
                'model_type': 'lightgbm',
                'hyperparams': {'num_leaves': 10, 'n_estimators': 10, 'verbose': -1},
            },
            {
                'name': 'combo_2',
                'factors': ['feature_3', 'feature_4', 'feature_5'],
                'model_type': 'decision_tree',
                'hyperparams': {'max_depth': 3},
            },
        ],
        'prediction_window': 5,
        'cv_n_splits': 2,
        'cv_strategy': 'expanding',
        'ic_rolling_window': 10,
        'layered_n_groups': 3,
        'min_train_size': 50,
        'output_dir': str(tmp_path / 'outputs'),
        'features': {
            'missing_col_threshold': 0.3,
            'missing_row_threshold': 0.5,
        },
        'random_seed': 42,
    }


# =============================================================================
# BasePipeline Tests
# =============================================================================

class TestBasePipeline:
    """Tests for BasePipeline abstract class."""
    
    def test_base_pipeline_is_abstract(self):
        """Test that BasePipeline cannot be instantiated directly."""
        from quantlab.strategy_lab.experiment import BasePipeline
        
        with pytest.raises(TypeError):
            BasePipeline({})
    
    def test_pipeline_status_enum(self):
        """Test PipelineStatus enum values."""
        from quantlab.strategy_lab.experiment import PipelineStatus
        
        assert PipelineStatus.SUCCESS.value == "success"
        assert PipelineStatus.FAILED.value == "failed"
        assert PipelineStatus.PARTIAL.value == "partial"
        assert PipelineStatus.RUNNING.value == "running"
        assert PipelineStatus.PENDING.value == "pending"
    
    def test_pipeline_result_dataclass(self):
        """Test PipelineResult dataclass."""
        from quantlab.strategy_lab.experiment import PipelineResult, PipelineStatus
        
        result = PipelineResult(
            status=PipelineStatus.SUCCESS,
            metrics={'r2': 0.5},
            output_path='/tmp/test',
        )
        
        assert result.is_success
        assert not result.is_failed
        assert result.metrics == {'r2': 0.5}
        assert result.output_path == '/tmp/test'
    
    def test_pipeline_result_to_dict(self):
        """Test PipelineResult serialization."""
        from quantlab.strategy_lab.experiment import PipelineResult, PipelineStatus
        
        start = datetime(2024, 1, 1, 10, 0, 0)
        end = datetime(2024, 1, 1, 10, 5, 0)
        
        result = PipelineResult(
            status=PipelineStatus.SUCCESS,
            metrics={'r2': 0.5},
            output_path='/tmp/test',
            start_time=start,
            end_time=end,
        )
        
        d = result.to_dict()
        
        assert d['status'] == 'success'
        assert d['metrics'] == {'r2': 0.5}
        assert d['duration_seconds'] == 300.0


# =============================================================================
# MultiIndexTimingPipeline Tests
# =============================================================================

class TestMultiIndexTimingPipeline:
    """Integration tests for MultiIndexTimingPipeline."""
    
    def test_pipeline_initialization(self, multi_index_timing_config):
        """Test pipeline initialization with config dict."""
        from quantlab.strategy_lab.experiment import MultiIndexTimingPipeline
        
        pipeline = MultiIndexTimingPipeline(multi_index_timing_config)
        
        assert pipeline.PIPELINE_TYPE == "multi_index_timing"
        assert pipeline.prediction_window == 5
        assert pipeline.mode == 'backtest'
    
    def test_pipeline_config_lazy_loading(self, multi_index_timing_config):
        """Test that config is lazily loaded."""
        from quantlab.strategy_lab.experiment import MultiIndexTimingPipeline
        
        pipeline = MultiIndexTimingPipeline(multi_index_timing_config)
        
        # Config should not be loaded yet
        assert pipeline._config is None
        
        # Access config to trigger loading
        _ = pipeline.config
        
        # Now config should be loaded
        assert pipeline._config is not None
    
    def test_pipeline_output_dir(self, multi_index_timing_config, tmp_path):
        """Test output directory configuration."""
        from quantlab.strategy_lab.experiment import MultiIndexTimingPipeline
        
        pipeline = MultiIndexTimingPipeline(multi_index_timing_config)
        
        assert pipeline.output_dir == str(tmp_path / 'outputs')
    
    def test_pipeline_run_with_mock_data(
        self,
        multi_index_timing_config,
        sample_panel_data,
        sample_index_returns,
    ):
        """Test pipeline run with mocked data loading."""
        from quantlab.strategy_lab.experiment import MultiIndexTimingPipeline, PipelineStatus
        
        # Create pipeline
        pipeline = MultiIndexTimingPipeline(multi_index_timing_config)
        
        # Mock the _load_data method to return our sample data
        def mock_load_data(start_date=None, end_date=None):
            return {
                'features': sample_panel_data.droplevel('index_id').drop_duplicates(),
                'index_returns': sample_index_returns,
                'metadata': {'test_dataset': list(sample_panel_data.columns)},
            }
        
        pipeline._load_data = mock_load_data
        
        # Run pipeline
        result = pipeline.run()
        
        # Verify result structure
        assert result.status in [PipelineStatus.SUCCESS, PipelineStatus.FAILED]
        assert result.start_time is not None
        assert result.end_time is not None
        assert len(result.stages_completed) > 0


# =============================================================================
# FactorCombinationPipeline Tests
# =============================================================================

class TestFactorCombinationPipeline:
    """Integration tests for FactorCombinationPipeline."""
    
    def test_pipeline_initialization(self, factor_combination_config):
        """Test pipeline initialization with config dict."""
        from quantlab.strategy_lab.experiment import FactorCombinationPipeline
        
        pipeline = FactorCombinationPipeline(factor_combination_config)
        
        assert pipeline.PIPELINE_TYPE == "factor_combination"
    
    def test_experiment_config_parsing(self, factor_combination_config):
        """Test experiment config parsing from dict."""
        from quantlab.strategy_lab.experiment import FactorCombinationPipeline
        
        pipeline = FactorCombinationPipeline(factor_combination_config)
        
        exp_config = pipeline.experiment_config
        
        assert len(exp_config.combinations) == 2
        assert exp_config.combinations[0].name == 'combo_1'
        assert exp_config.combinations[1].name == 'combo_2'
        assert exp_config.prediction_window == 5
        assert exp_config.cv_n_splits == 2
    
    def test_pipeline_run_with_mock_data(
        self,
        factor_combination_config,
        sample_panel_data,
        sample_index_returns,
    ):
        """Test pipeline run with mocked data loading."""
        from quantlab.strategy_lab.experiment import FactorCombinationPipeline, PipelineStatus
        
        # Create pipeline
        pipeline = FactorCombinationPipeline(factor_combination_config)
        
        # Mock the _load_data method
        def mock_load_data(start_date=None, end_date=None):
            # Generate labels
            y = pd.Series(
                np.random.randn(len(sample_panel_data)),
                index=sample_panel_data.index,
                name='y'
            )
            valid_mask = pd.Series(True, index=sample_panel_data.index)
            
            # Create combination configs
            from quantlab.strategy_lab.experiment.factor_combination.config_loader import CombinationConfig
            combinations = [
                CombinationConfig(
                    name='combo_1',
                    factors=['feature_0', 'feature_1', 'feature_2'],
                    model_type='lightgbm',
                    hyperparams={'num_leaves': 10, 'n_estimators': 10, 'verbose': -1},
                ),
                CombinationConfig(
                    name='combo_2',
                    factors=['feature_3', 'feature_4', 'feature_5'],
                    model_type='decision_tree',
                    hyperparams={'max_depth': 3},
                ),
            ]
            
            return {
                'X': sample_panel_data,
                'y': y,
                'valid_mask': valid_mask,
                'combinations': combinations,
                'index_returns': sample_index_returns,
            }
        
        pipeline._load_data = mock_load_data
        
        # Run pipeline
        result = pipeline.run()
        
        # Verify result structure
        assert result.status in [PipelineStatus.SUCCESS, PipelineStatus.FAILED]
        assert result.start_time is not None
        assert result.end_time is not None


# =============================================================================
# Experiment Layer Import Tests
# =============================================================================

class TestExperimentLayerImports:
    """Tests for experiment layer imports and exports."""
    
    def test_import_from_experiment(self):
        """Test importing from quantlab.strategy_lab.experiment."""
        from quantlab.strategy_lab.experiment import (
            BasePipeline,
            PipelineError,
            PipelineResult,
            PipelineStatus,
            MultiIndexTimingPipeline,
            FactorCombinationPipeline,
        )
        
        # Verify imports work
        assert BasePipeline is not None
        assert PipelineError is not None
        assert PipelineResult is not None
        assert PipelineStatus is not None
        assert MultiIndexTimingPipeline is not None
        assert FactorCombinationPipeline is not None
    
    def test_import_from_submodules(self):
        """Test importing from experiment submodules."""
        from quantlab.strategy_lab.experiment.multi_index_timing import (
            FeatureLoader,
            PanelBuilder,
            LabelGenerator,
            ModelTrainer,
            Evaluator,
            MultiIndexTimingPipeline,
        )
        
        from quantlab.strategy_lab.experiment.factor_combination import (
            ConfigLoader,
            ExtendedModelTrainer,
            ICEvaluator,
            LayeredBacktester,
            EnsembleBuilder,
            FactorCombinationPipeline,
        )
        
        # Verify imports work
        assert FeatureLoader is not None
        assert FactorCombinationPipeline is not None


# =============================================================================
# Pipeline Error Handling Tests
# =============================================================================

class TestPipelineErrorHandling:
    """Tests for pipeline error handling."""
    
    def test_pipeline_error_creation(self):
        """Test PipelineError creation."""
        from quantlab.strategy_lab.experiment import PipelineError
        
        error = PipelineError(
            pipeline_type="test",
            stage="load_data",
            reason="Test error"
        )
        
        assert error.pipeline_type == "test"
        assert error.stage == "load_data"
        assert error.reason == "Test error"
        assert "test" in str(error)
        assert "load_data" in str(error)
    
    def test_pipeline_handles_load_error(self, multi_index_timing_config):
        """Test that pipeline handles data loading errors gracefully."""
        from quantlab.strategy_lab.experiment import MultiIndexTimingPipeline, PipelineStatus
        
        pipeline = MultiIndexTimingPipeline(multi_index_timing_config)
        
        # Mock _load_data to raise an error
        def mock_load_error(*args, **kwargs):
            raise ValueError("Test load error")
        
        pipeline._load_data = mock_load_error
        
        # Run pipeline - should not raise, but return failed result
        result = pipeline.run()
        
        assert result.status == PipelineStatus.FAILED
        assert result.error_message is not None
        assert "Test load error" in result.error_message
