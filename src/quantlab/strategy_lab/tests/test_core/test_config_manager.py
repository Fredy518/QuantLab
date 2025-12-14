# -*- coding: utf-8 -*-
"""
Tests for ConfigManager.

Tests cover:
- Config loading from YAML and dict
- Config validation
- Config merging
- Error handling

Requirements: 2.1, 2.2, 2.3
"""

import tempfile
from pathlib import Path

import pytest
import yaml

from quantlab.strategy_lab.core.config_manager import (
    ConfigManager,
    ConfigValidationError,
    ConfigNotFoundError,
)


class TestConfigManagerLoading:
    """Tests for ConfigManager loading functionality."""
    
    def test_load_yaml_config(self):
        """Test loading a YAML config file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            config_data = {
                'model': {'type': 'lightgbm', 'params': {'num_leaves': 31}},
                'data': {'path': 'data/'},
            }
            yaml.dump(config_data, f)
            config_path = f.name
        
        try:
            config = ConfigManager.load_config(config_path)
            
            assert config['model']['type'] == 'lightgbm'
            assert config['model']['params']['num_leaves'] == 31
            assert config['data']['path'] == 'data/'
        finally:
            Path(config_path).unlink()
    
    def test_load_dict_config(self):
        """Test that dict configs can be used directly (no loading needed)."""
        # ConfigManager.load_config is for files only
        # Dict configs are used directly without loading
        config_data = {
            'model': {'type': 'random_forest'},
            'random_seed': 42,
        }
        
        # Dict configs are used directly
        assert config_data['model']['type'] == 'random_forest'
        assert config_data['random_seed'] == 42
        
        # Verify merge_configs works with dict configs
        merged = ConfigManager.merge_configs({}, config_data)
        assert merged['model']['type'] == 'random_forest'
    
    def test_load_nonexistent_file_raises(self):
        """Test that loading a nonexistent file raises ConfigNotFoundError."""
        with pytest.raises(ConfigNotFoundError):
            ConfigManager.load_config('/nonexistent/path/config.yaml')
    
    def test_load_invalid_yaml_raises(self):
        """Test that loading invalid YAML raises ConfigParseError."""
        from quantlab.strategy_lab.core.exceptions import ConfigParseError
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write('invalid: yaml: content: [')
            config_path = f.name
        
        try:
            with pytest.raises(ConfigParseError):
                ConfigManager.load_config(config_path)
        finally:
            Path(config_path).unlink()


class TestConfigManagerMerging:
    """Tests for ConfigManager merging functionality."""
    
    def test_merge_simple_configs(self):
        """Test merging two simple configs."""
        base = {'a': 1, 'b': 2}
        override = {'b': 3, 'c': 4}
        
        result = ConfigManager.merge_configs(base, override)
        
        assert result['a'] == 1
        assert result['b'] == 3
        assert result['c'] == 4
    
    def test_merge_nested_configs(self):
        """Test merging nested configs."""
        base = {'a': 1, 'nested': {'x': 10, 'y': 20}}
        override = {'nested': {'y': 30, 'z': 40}}
        
        result = ConfigManager.merge_configs(base, override)
        
        assert result['a'] == 1
        assert result['nested']['x'] == 10
        assert result['nested']['y'] == 30
        assert result['nested']['z'] == 40
    
    def test_merge_preserves_original(self):
        """Test that merging doesn't modify original configs."""
        base = {'a': 1, 'b': {'c': 2}}
        override = {'b': {'c': 3}}
        
        ConfigManager.merge_configs(base, override)
        
        assert base['b']['c'] == 2
    
    def test_merge_consistency(self):
        """Test that merging produces consistent results."""
        base = {'a': 1, 'b': {'c': 2, 'd': 3}}
        override = {'b': {'c': 10, 'e': 5}}
        
        result1 = ConfigManager.merge_configs(base, override)
        result2 = ConfigManager.merge_configs(base, override)
        
        assert result1 == result2


class TestConfigManagerValidation:
    """Tests for ConfigManager validation functionality."""
    
    def test_validate_with_schema(self):
        """Test validating config against a schema."""
        config = {
            'model': {'type': 'lightgbm'},
            'random_seed': 42,
        }
        
        # Schema format: field_name -> {type, required, default, ...}
        schema = {
            'model': {'type': dict, 'required': True},
            'random_seed': {'type': int, 'required': True},
        }
        
        # Should not raise
        validated = ConfigManager.validate_config(config, schema)
        assert validated['model'] == config['model']
        assert validated['random_seed'] == config['random_seed']
    
    def test_validate_missing_required_raises(self):
        """Test that missing required fields raise ConfigValidationError."""
        config = {'model': {'type': 'lightgbm'}}
        
        # Schema format: field_name -> {type, required, default, ...}
        schema = {
            'model': {'type': dict, 'required': True},
            'random_seed': {'type': int, 'required': True},
        }
        
        with pytest.raises(ConfigValidationError, match="random_seed"):
            ConfigManager.validate_config(config, schema)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
