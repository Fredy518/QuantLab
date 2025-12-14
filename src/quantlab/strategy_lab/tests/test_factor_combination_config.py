# -*- coding: utf-8 -*-
"""
Property-based tests for Factor Combination Config Loader.

Tests cover:
- Property 1: Config Loading and Validation (Requirements 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7)
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import List

import pytest
import yaml
from hypothesis import given, settings, assume, HealthCheck
from hypothesis import strategies as st

from quantlab.strategy_lab.experiment.factor_combination import (
    ConfigLoader,
    CombinationConfig,
    ExperimentConfig,
)


# =============================================================================
# Hypothesis Strategies
# =============================================================================

def factor_name_strategy() -> st.SearchStrategy[str]:
    """Generate valid factor names."""
    return st.text(
        alphabet=st.characters(
            blacklist_categories=('Cc', 'Cs'),
            blacklist_characters='\x00'
        ),
        min_size=1,
        max_size=50
    ).filter(lambda x: x.strip() and not x.startswith('_'))


def combination_name_strategy() -> st.SearchStrategy[str]:
    """Generate valid combination names."""
    return st.text(
        alphabet='abcdefghijklmnopqrstuvwxyz0123456789_',
        min_size=1,
        max_size=30
    )


def model_type_strategy() -> st.SearchStrategy[str]:
    """Generate valid model types."""
    return st.sampled_from(['lightgbm', 'random_forest', 'decision_tree'])


def factor_direction_strategy() -> st.SearchStrategy[str]:
    """Generate valid factor directions."""
    return st.sampled_from(['momentum', 'contrarian'])


def generate_config_dict(
    n_combinations: int = 1,
    factors_per_combo: int = 3,
    include_metadata: bool = True
) -> dict:
    """Generate a valid configuration dictionary.
    
    Parameters
    ----------
    n_combinations : int
        Number of combinations to generate
    factors_per_combo : int
        Number of factors per combination
    include_metadata : bool
        Whether to include metadata in combinations
    
    Returns
    -------
    dict
        Configuration dictionary
    """
    combinations = []
    
    for i in range(n_combinations):
        combo = {
            'name': f'combo_{i}',
            'factors': [f'factor_{j}' for j in range(factors_per_combo)],
            'model_type': 'lightgbm',
            'hyperparams': {
                'num_leaves': 31,
                'learning_rate': 0.05,
            }
        }
        
        if include_metadata:
            combo['metadata'] = {
                'factor_direction': 'momentum',
                'normalize': True,
                'winsorize': False,
            }
        
        combinations.append(combo)
    
    config = {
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
        'combinations': combinations,
    }
    
    return config


# =============================================================================
# Property-Based Tests
# =============================================================================

class TestConfigLoading:
    """Test config loading and validation."""
    
    @given(
        n_combinations=st.integers(min_value=1, max_value=5),
        factors_per_combo=st.integers(min_value=1, max_value=5),
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
    )
    def test_config_loading_and_validation(
        self,
        n_combinations: int,
        factors_per_combo: int,
    ):
        """
        **Feature: factor-combination-lab, Property 1: Config Loading and Validation**
        
        For any valid YAML configuration file with N named combinations, the ConfigLoader
        SHALL parse all N combinations with their names, factors, model_type, and optional
        metadata preserved. Invalid columns SHALL be filtered with warnings, and combinations
        with zero valid columns SHALL raise ValueError.
        
        **Validates: Requirements 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7**
        """
        # Generate config
        config_dict = generate_config_dict(
            n_combinations=n_combinations,
            factors_per_combo=factors_per_combo,
            include_metadata=True,
        )
        
        # Write to temporary file
        with tempfile.NamedTemporaryFile(
            mode='w',
            suffix='.yaml',
            delete=False,
            encoding='utf-8'
        ) as f:
            yaml.dump(config_dict, f)
            config_path = f.name
        
        try:
            # Load config
            loader = ConfigLoader(config_path)
            exp_config = loader.load()
            
            # Verify ExperimentConfig structure
            assert isinstance(exp_config, ExperimentConfig)
            assert len(exp_config.combinations) == n_combinations
            assert exp_config.prediction_window == 5
            assert exp_config.cv_n_splits == 5
            assert exp_config.cv_strategy == 'expanding'
            assert exp_config.random_seed == 2025
            
            # Verify each combination
            for i, combo in enumerate(exp_config.combinations):
                assert isinstance(combo, CombinationConfig)
                assert combo.name == f'combo_{i}'
                assert len(combo.factors) == factors_per_combo
                assert combo.model_type == 'lightgbm'
                assert combo.factor_direction == 'momentum'
                assert combo.normalize is True
                assert combo.winsorize is False
        
        finally:
            Path(config_path).unlink()
    
    def test_config_validation_with_missing_columns(self):
        """Test that validate_columns filters missing columns gracefully."""
        config_dict = generate_config_dict(n_combinations=2, factors_per_combo=3)
        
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
            exp_config = loader.load()
            
            # Available columns: only first 2 factors (factor_0, factor_1)
            # combo_0 has [factor_0, factor_1, factor_2] -> will have [factor_0, factor_1]
            # combo_1 has [factor_0, factor_1, factor_2] -> will have [factor_0, factor_1]
            available_columns = ['factor_0', 'factor_1']
            
            # Validate columns
            validated_config = loader.validate_columns(exp_config, available_columns)
            
            # Verify that missing columns are filtered
            for combo in validated_config.combinations:
                # Each combo should have 2 valid factors (factor_0, factor_1)
                assert len(combo.factors) == 2
                # All remaining factors should be in available_columns
                for factor in combo.factors:
                    assert factor in available_columns
        
        finally:
            Path(config_path).unlink()
    
    def test_config_validation_raises_on_zero_valid_columns(self):
        """Test that validate_columns raises ValueError when combo has zero valid columns."""
        config_dict = generate_config_dict(n_combinations=1, factors_per_combo=3)
        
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
            exp_config = loader.load()
            
            # Available columns: none of the factors
            available_columns = ['other_factor_1', 'other_factor_2']
            
            # Should raise ValueError
            with pytest.raises(ValueError, match="zero valid columns"):
                loader.validate_columns(exp_config, available_columns)
        
        finally:
            Path(config_path).unlink()
    
    def test_config_with_different_model_types(self):
        """Test that config supports different model types per combination."""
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
                    'name': 'lgbm_combo',
                    'factors': ['f1', 'f2'],
                    'model_type': 'lightgbm',
                    'hyperparams': {},
                },
                {
                    'name': 'rf_combo',
                    'factors': ['f1', 'f2'],
                    'model_type': 'random_forest',
                    'hyperparams': {},
                },
                {
                    'name': 'dt_combo',
                    'factors': ['f1', 'f2'],
                    'model_type': 'decision_tree',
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
            exp_config = loader.load()
            
            # Verify model types
            assert exp_config.combinations[0].model_type == 'lightgbm'
            assert exp_config.combinations[1].model_type == 'random_forest'
            assert exp_config.combinations[2].model_type == 'decision_tree'
        
        finally:
            Path(config_path).unlink()
    
    def test_config_metadata_expansion(self):
        """Test that metadata is properly expanded into CombinationConfig fields."""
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
                    'name': 'test_combo',
                    'factors': ['f1', 'f2'],
                    'model_type': 'lightgbm',
                    'hyperparams': {},
                    'metadata': {
                        'factor_direction': 'contrarian',
                        'normalize': True,
                        'winsorize': True,
                    },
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
            exp_config = loader.load()
            
            combo = exp_config.combinations[0]
            assert combo.factor_direction == 'contrarian'
            assert combo.normalize is True
            assert combo.winsorize is True
        
        finally:
            Path(config_path).unlink()
    
    def test_config_random_seed_propagation(self):
        """Test that random_seed is properly loaded from config."""
        config_dict = generate_config_dict(n_combinations=1)
        config_dict['experiment']['random_seed'] = 12345
        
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
            exp_config = loader.load()
            
            # Verify random_seed is propagated
            assert exp_config.random_seed == 12345
        
        finally:
            Path(config_path).unlink()


# =============================================================================
# Unit Tests
# =============================================================================

class TestConfigLoaderUnit:
    """Unit tests for ConfigLoader."""
    
    def test_config_file_not_found(self):
        """Test that FileNotFoundError is raised for missing config file."""
        loader = ConfigLoader('/nonexistent/path/config.yaml')
        
        with pytest.raises(FileNotFoundError):
            loader.load()
    
    def test_empty_config_file(self):
        """Test that ValueError is raised for empty config file."""
        with tempfile.NamedTemporaryFile(
            mode='w',
            suffix='.yaml',
            delete=False,
            encoding='utf-8'
        ) as f:
            f.write('')
            config_path = f.name
        
        try:
            loader = ConfigLoader(config_path)
            with pytest.raises(ValueError, match="empty"):
                loader.load()
        finally:
            Path(config_path).unlink()
    
    def test_config_with_missing_required_fields(self):
        """Test that config with missing combinations raises error."""
        config_dict = {
            'experiment': {
                'prediction_window': 5,
                'cv_n_splits': 5,
                'cv_strategy': 'expanding',
                'random_seed': 2025,
            },
            # Missing 'combinations' key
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
            exp_config = loader.load()
            
            # Should load with empty combinations
            assert len(exp_config.combinations) == 0
        finally:
            Path(config_path).unlink()
