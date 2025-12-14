# -*- coding: utf-8 -*-
"""
Shared pytest fixtures and configuration for strategy_lab_hky tests.

This conftest.py provides:
- Common fixtures for test data generation
- Shared configuration for all test modules
- Utility functions for testing

Requirements: 7.1
"""

import tempfile
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
import pytest


# =============================================================================
# Common Fixtures - Data Generation
# =============================================================================

@pytest.fixture
def random_seed():
    """Provide a consistent random seed for reproducible tests."""
    return 2025


@pytest.fixture
def sample_dates():
    """Generate sample date range for testing."""
    return pd.date_range(start='2020-01-01', periods=252, freq='D')


@pytest.fixture
def sample_weekly_dates():
    """Generate sample weekly date range for testing."""
    return pd.date_range(start='2020-01-01', periods=100, freq='W-FRI')


@pytest.fixture
def sample_returns(random_seed):
    """Generate sample daily returns for testing."""
    np.random.seed(random_seed)
    return pd.Series(np.random.normal(0.0005, 0.02, 252))


@pytest.fixture
def sample_equity_curve(sample_returns):
    """Generate sample equity curve from returns."""
    return (1 + sample_returns).cumprod() * 100


@pytest.fixture
def sample_regression_data(random_seed):
    """Generate sample regression data (X, y)."""
    np.random.seed(random_seed)
    n_samples = 100
    n_features = 5
    
    X = pd.DataFrame(
        np.random.randn(n_samples, n_features),
        columns=[f'feature_{i}' for i in range(n_features)]
    )
    y = pd.Series(np.random.randn(n_samples), name='target')
    
    return X, y


@pytest.fixture
def sample_classification_data(random_seed):
    """Generate sample classification data (X, y)."""
    np.random.seed(random_seed)
    n_samples = 100
    n_features = 5
    
    X = pd.DataFrame(
        np.random.randn(n_samples, n_features),
        columns=[f'feature_{i}' for i in range(n_features)]
    )
    y = pd.Series(np.random.randint(0, 2, n_samples), name='target')
    
    return X, y


@pytest.fixture
def sample_panel_data(random_seed):
    """Generate sample panel data with MultiIndex (trade_date, index_id)."""
    np.random.seed(random_seed)
    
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
    
    return X


# =============================================================================
# Common Fixtures - Configuration
# =============================================================================

@pytest.fixture
def trainer_config(random_seed):
    """Default trainer configuration."""
    return {
        'hyperparams': {'max_depth': 3},
        'random_seed': random_seed,
        'n_splits': 2,
        'min_train_size': 20,
    }


@pytest.fixture
def runner_config(tmp_path):
    """Default runner configuration."""
    return {
        'output_dir': str(tmp_path / 'outputs'),
        'strategy_type': 'erp',
        'ts_code': '000300.SH',
        'start_date': '2020-01-01',
    }


@pytest.fixture
def multi_index_timing_config(tmp_path, random_seed):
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
        'random_seed': random_seed,
    }


@pytest.fixture
def factor_combination_config(tmp_path, random_seed):
    """Configuration for FactorCombinationPipeline."""
    return {
        'combinations': [
            {
                'name': 'combo_1',
                'factors': ['feature_0', 'feature_1', 'feature_2'],
                'model_type': 'lightgbm',
                'hyperparams': {'num_leaves': 10, 'n_estimators': 10, 'verbose': -1},
            },
        ],
        'prediction_window': 5,
        'cv_n_splits': 2,
        'cv_strategy': 'expanding',
        'min_train_size': 50,
        'output_dir': str(tmp_path / 'outputs'),
        'random_seed': random_seed,
    }


# =============================================================================
# Common Fixtures - Temporary Files
# =============================================================================

@pytest.fixture
def temp_dir(tmp_path):
    """Provide a temporary directory for test outputs."""
    return tmp_path


@pytest.fixture
def temp_config_file(tmp_path):
    """Create a temporary config file."""
    import yaml
    
    config_data = {
        'model': {'type': 'lightgbm', 'params': {'num_leaves': 31}},
        'data': {'path': 'data/'},
        'random_seed': 2025,
    }
    
    config_path = tmp_path / 'config.yaml'
    with open(config_path, 'w') as f:
        yaml.dump(config_data, f)
    
    return config_path


# =============================================================================
# Mock Classes for Testing
# =============================================================================

class MockDataRegistry:
    """Mock DataRegistry for testing without real data files."""
    
    def __init__(self, datasets: Dict[str, pd.DataFrame]):
        self._datasets = datasets
    
    def list_datasets(self) -> List[str]:
        return list(self._datasets.keys())
    
    def get(
        self,
        name: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        columns: Optional[List[str]] = None,
        force_reload: bool = False,
    ) -> pd.DataFrame:
        if name not in self._datasets:
            raise KeyError(f"Unknown dataset: '{name}'")
        
        df = self._datasets[name].copy()
        
        if start_date:
            df = df[df.index >= start_date]
        if end_date:
            df = df[df.index <= end_date]
        if columns:
            existing = [c for c in columns if c in df.columns]
            df = df[existing]
        
        return df


@pytest.fixture
def mock_data_registry():
    """Provide MockDataRegistry class for testing."""
    return MockDataRegistry


# =============================================================================
# Pytest Configuration
# =============================================================================

def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line(
        "markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')"
    )
    config.addinivalue_line(
        "markers", "integration: marks tests as integration tests"
    )
    config.addinivalue_line(
        "markers", "property: marks tests as property-based tests"
    )
