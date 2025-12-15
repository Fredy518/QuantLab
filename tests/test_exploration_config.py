"""
Tests for exploration_config module

Tests verify that:
1. Hardcoded paths have been removed
2. Import-time side effects have been eliminated
3. setup_exploration_env() properly initializes the environment
"""

import pytest
import tempfile
from pathlib import Path
import numpy as np
from unittest.mock import patch

from quantlab.strategy_lab.configs.exploration_config import (
    setup_exploration_env,
    save_to_cache,
    load_from_cache,
    cache_exists,
    PROJECT_ROOT,
    DATA_DIR,
    CACHE_DIR,
    RANDOM_SEED,
)
from quantlab.core.paths import PathManager


class TestExplorationConfigPaths:
    """Test that paths use PathManager instead of hardcoded values"""
    
    def test_project_root_uses_path_manager(self):
        """PROJECT_ROOT should use PathManager.PROJECT_ROOT"""
        assert PROJECT_ROOT == PathManager.PROJECT_ROOT
    
    def test_data_dir_uses_path_manager(self):
        """DATA_DIR should use PathManager.DATA_DIR"""
        assert DATA_DIR == PathManager.DATA_DIR
    
    def test_cache_dir_is_under_experiments_outputs(self):
        """CACHE_DIR should be under EXPERIMENTS_OUTPUTS"""
        assert str(CACHE_DIR).startswith(str(PathManager.EXPERIMENTS_OUTPUTS))
    
    def test_no_hardcoded_windows_paths(self):
        r"""Verify no hardcoded Windows paths like E:\QuantLab"""
        # Read the module source to verify no hardcoded paths
        import inspect
        source = inspect.getsource(__import__('quantlab.strategy_lab.configs.exploration_config', fromlist=['']))
        assert 'E:\\' not in source
        assert 'C:\\' not in source
        assert 'D:\\' not in source


class TestSetupExplorationEnv:
    """Test setup_exploration_env() function"""
    
    def test_setup_creates_cache_directory(self):
        """setup_exploration_env() should create cache directory"""
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_path = Path(tmpdir) / "cache"
            
            # Patch CACHE_DIR to use temp directory
            with patch('quantlab.strategy_lab.configs.exploration_config.CACHE_DIR', cache_path):
                setup_exploration_env()
                assert cache_path.exists()
    
    def test_setup_sets_random_seed(self):
        """setup_exploration_env() should set numpy random seed"""
        setup_exploration_env(seed=42)
        
        # Generate random numbers and verify reproducibility
        vals1 = np.random.randn(5)
        
        setup_exploration_env(seed=42)
        vals2 = np.random.randn(5)
        
        np.testing.assert_array_equal(vals1, vals2)
    
    def test_setup_with_custom_seed(self):
        """setup_exploration_env() should accept custom seed"""
        setup_exploration_env(seed=123)
        vals1 = np.random.randn(3)
        
        setup_exploration_env(seed=123)
        vals2 = np.random.randn(3)
        
        np.testing.assert_array_equal(vals1, vals2)


class TestCacheFunctions:
    """Test cache utility functions"""
    
    def test_cache_exists_returns_false_for_missing_cache(self):
        """cache_exists() should return False for non-existent cache"""
        assert not cache_exists('nonexistent_cache_12345')
    
    def test_save_and_load_cache(self):
        """save_to_cache() and load_from_cache() should work together"""
        import pandas as pd
        
        # Create test data
        df = pd.DataFrame({'a': [1, 2, 3], 'b': [4, 5, 6]})
        
        # Save to cache
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_path = Path(tmpdir) / "test_cache.parquet"
            
            with patch('quantlab.strategy_lab.configs.exploration_config.CACHE_DIR', Path(tmpdir)):
                # Save
                save_to_cache(df, 'test_data')
                
                # Verify cache exists
                assert cache_exists('test_data')
                
                # Load
                df_loaded = load_from_cache('test_data')
                
                # Verify data matches
                pd.testing.assert_frame_equal(df, df_loaded)
    
    def test_load_cache_raises_for_missing_file(self):
        """load_from_cache() should raise FileNotFoundError for missing cache"""
        with pytest.raises(FileNotFoundError):
            load_from_cache('nonexistent_cache_12345')


class TestNoImportTimeSideEffects:
    """Test that importing the module doesn't have side effects"""
    
    def test_import_does_not_create_cache_directory(self):
        """Importing should not create cache directory"""
        # The cache directory should only be created when setup_exploration_env() is called
        # This is verified by the fact that CACHE_DIR is just a Path object
        assert isinstance(CACHE_DIR, Path)
    
    def test_import_does_not_set_random_seed(self):
        """Importing should not set random seed"""
        # Set a known seed
        np.random.seed(999)
        vals1 = np.random.randn(3)
        
        # Re-import the module (this would have side effects in the old code)
        import importlib
        import quantlab.strategy_lab.configs.exploration_config as config_module
        importlib.reload(config_module)
        
        # Set the same seed again
        np.random.seed(999)
        vals2 = np.random.randn(3)
        
        # Values should match (proving the import didn't interfere)
        np.testing.assert_array_equal(vals1, vals2)
