# -*- coding: utf-8 -*-
"""
Integration tests for the Experiment Layer.

Tests the integration between:
- BasePipeline and concrete pipeline implementations
- MultiIndexTimingPipeline complete workflow
- FactorCombinationPipeline complete workflow

Requirements: 5.2, 5.3, 7.1, 7.3
"""

import numpy as np
import pandas as pd
import pytest
from datetime import datetime


# =============================================================================
# Test Fixtures
# =============================================================================

@pytest.fixture
def sample_panel_data():
    """Generate sample panel data with MultiIndex (trade_date, index_id)."""
    np.random.seed(42)
    
    dates = pd.date_range('2020-01-01', periods=100, freq='D')
    index_ids = ['HS300', 'ZZ500', 'ZZ1000', 'CYB', 'ZZQZ']
    
    multi_index = pd.MultiIndex.from_product(
        [dates, index_ids],
        names=['trade_date', 'index_id']
    )
    
    n_samples = len(multi_index)
    n_features = 10
    
    X = pd.DataFrame(
        np.random.randn(n_samples, n_features),
        index=multi_index,
        columns=[f'feature_{i}' for i in range(n_features)]
    )
    
    for idx in index_ids:
        X[f'is_{idx}'] = (X.index.get_level_values('index_id') == idx).astype(int)
    
    return X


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
            'hyperparams': {'num_leaves': 10, 'n_estimators': 10, 'verbose': -1},
        },
        'cv': {'strategy': 'expanding', 'n_splits': 2, 'min_train_size': 50},
        'features': {'missing_col_threshold': 0.3, 'missing_row_threshold': 0.5},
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
        
        assert BasePipeline is not None
        assert PipelineError is not None
        assert PipelineResult is not None
        assert MultiIndexTimingPipeline is not None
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


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
