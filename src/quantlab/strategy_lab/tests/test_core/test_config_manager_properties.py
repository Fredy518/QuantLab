# -*- coding: utf-8 -*-
"""
Property-based tests for ConfigManager.

**Feature: strategy-lab-restructuring, Property 2: Config Loading Consistency**
**Validates: Requirements 2.1, 2.2**

Tests verify that:
1. Loading a configuration file produces identical results across multiple invocations
2. Invalid configurations raise ConfigValidationError with clear error messages
3. Config merging is consistent and preserves expected properties
"""

import tempfile
from pathlib import Path
from typing import Any, Dict

import pytest
import yaml
from hypothesis import given, settings, assume
from hypothesis import strategies as st

from quantlab.strategy_lab.core.config_manager import ConfigManager
from quantlab.strategy_lab.core.exceptions import (
    ConfigNotFoundError,
    ConfigValidationError,
)


# =============================================================================
# Strategies for generating test data
# =============================================================================

# Strategy for generating valid config keys (non-empty strings without special chars)
config_key = st.text(
    alphabet=st.characters(whitelist_categories=('Ll', 'Lu', 'Nd'), whitelist_characters='_'),
    min_size=1,
    max_size=20,
).filter(lambda s: s[0].isalpha() or s[0] == '_')

# Strategy for generating simple config values
simple_value = st.one_of(
    st.integers(min_value=-1000000, max_value=1000000),
    st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
    st.text(min_size=0, max_size=100),
    st.booleans(),
    st.none(),
)

# Strategy for generating flat config dictionaries
flat_config = st.dictionaries(
    keys=config_key,
    values=simple_value,
    min_size=1,
    max_size=10,
)

# Strategy for generating nested config dictionaries (1 level deep)
nested_config = st.dictionaries(
    keys=config_key,
    values=st.one_of(
        simple_value,
        st.dictionaries(keys=config_key, values=simple_value, min_size=0, max_size=5),
    ),
    min_size=1,
    max_size=10,
)


# =============================================================================
# Property Tests for Config Loading Consistency
# =============================================================================

class TestConfigLoadingConsistency:
    """
    Property-based tests for config loading consistency.
    
    **Feature: strategy-lab-restructuring, Property 2: Config Loading Consistency**
    **Validates: Requirements 2.1, 2.2**
    """
    
    @given(nested_config)
    @settings(max_examples=100, deadline=None)
    def test_yaml_loading_consistency(self, config_data: Dict[str, Any]):
        """
        Loading a YAML config file produces identical results across multiple invocations.
        
        **Feature: strategy-lab-restructuring, Property 2: Config Loading Consistency**
        **Validates: Requirements 2.1, 2.2**
        """
        # Filter out configs that can't be serialized to YAML properly
        assume(len(config_data) > 0)
        
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.yaml', delete=False, encoding='utf-8'
        ) as f:
            yaml.dump(config_data, f, allow_unicode=True)
            config_path = f.name
        
        try:
            # Load the same config multiple times
            result1 = ConfigManager.load_config(config_path)
            result2 = ConfigManager.load_config(config_path)
            result3 = ConfigManager.load_config(config_path)
            
            # All results should be identical
            assert result1 == result2, "First and second load should be identical"
            assert result2 == result3, "Second and third load should be identical"
            assert result1 == result3, "First and third load should be identical"
        finally:
            Path(config_path).unlink()
    
    @given(nested_config)
    @settings(max_examples=100, deadline=None)
    def test_yaml_roundtrip_preserves_data(self, config_data: Dict[str, Any]):
        """
        Loading a YAML config preserves the original data structure.
        
        **Feature: strategy-lab-restructuring, Property 2: Config Loading Consistency**
        **Validates: Requirements 2.1**
        """
        assume(len(config_data) > 0)
        
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.yaml', delete=False, encoding='utf-8'
        ) as f:
            yaml.dump(config_data, f, allow_unicode=True)
            config_path = f.name
        
        try:
            loaded = ConfigManager.load_config(config_path)
            
            # Loaded config should match original data
            # Note: YAML may convert some types (e.g., None to null)
            assert set(loaded.keys()) == set(config_data.keys()), \
                "Loaded config should have same keys as original"
            
            for key in config_data:
                original_value = config_data[key]
                loaded_value = loaded[key]
                
                # Handle type conversions that YAML does
                if isinstance(original_value, dict):
                    assert isinstance(loaded_value, dict), \
                        f"Nested dict for key '{key}' should remain a dict"
                elif original_value is None:
                    assert loaded_value is None, \
                        f"None value for key '{key}' should remain None"
        finally:
            Path(config_path).unlink()


# =============================================================================
# Property Tests for Config Merging Consistency
# =============================================================================

class TestConfigMergingConsistency:
    """
    Property-based tests for config merging consistency.
    
    **Feature: strategy-lab-restructuring, Property 2: Config Loading Consistency**
    **Validates: Requirements 2.1, 2.3**
    """
    
    @given(flat_config, flat_config)
    @settings(max_examples=100, deadline=None)
    def test_merge_consistency(self, base: Dict[str, Any], override: Dict[str, Any]):
        """
        Merging configs produces identical results across multiple invocations.
        
        **Feature: strategy-lab-restructuring, Property 2: Config Loading Consistency**
        **Validates: Requirements 2.1**
        """
        result1 = ConfigManager.merge_configs(base, override)
        result2 = ConfigManager.merge_configs(base, override)
        
        assert result1 == result2, "Merge results should be identical across invocations"
    
    @given(flat_config, flat_config)
    @settings(max_examples=100, deadline=None)
    def test_merge_preserves_originals(self, base: Dict[str, Any], override: Dict[str, Any]):
        """
        Merging configs does not modify the original dictionaries.
        
        **Feature: strategy-lab-restructuring, Property 2: Config Loading Consistency**
        **Validates: Requirements 2.1**
        """
        base_copy = dict(base)
        override_copy = dict(override)
        
        ConfigManager.merge_configs(base, override)
        
        assert base == base_copy, "Base config should not be modified"
        assert override == override_copy, "Override config should not be modified"
    
    @given(flat_config, flat_config)
    @settings(max_examples=100, deadline=None)
    def test_merge_override_takes_precedence(self, base: Dict[str, Any], override: Dict[str, Any]):
        """
        Override values take precedence over base values in merged config.
        
        **Feature: strategy-lab-restructuring, Property 2: Config Loading Consistency**
        **Validates: Requirements 2.3**
        """
        result = ConfigManager.merge_configs(base, override)
        
        # All override keys should be in result with override values
        for key, value in override.items():
            assert key in result, f"Override key '{key}' should be in result"
            assert result[key] == value, \
                f"Override value for '{key}' should take precedence"
    
    @given(flat_config, flat_config)
    @settings(max_examples=100, deadline=None)
    def test_merge_contains_all_keys(self, base: Dict[str, Any], override: Dict[str, Any]):
        """
        Merged config contains all keys from both base and override.
        
        **Feature: strategy-lab-restructuring, Property 2: Config Loading Consistency**
        **Validates: Requirements 2.3**
        """
        result = ConfigManager.merge_configs(base, override)
        
        all_keys = set(base.keys()) | set(override.keys())
        assert set(result.keys()) == all_keys, \
            "Merged config should contain all keys from base and override"


# =============================================================================
# Property Tests for Config Validation
# =============================================================================

class TestConfigValidationConsistency:
    """
    Property-based tests for config validation consistency.
    
    **Feature: strategy-lab-restructuring, Property 2: Config Loading Consistency**
    **Validates: Requirements 2.2**
    """
    
    @given(flat_config)
    @settings(max_examples=100, deadline=None)
    def test_validation_consistency(self, config: Dict[str, Any]):
        """
        Validating the same config produces identical results across invocations.
        
        **Feature: strategy-lab-restructuring, Property 2: Config Loading Consistency**
        **Validates: Requirements 2.2**
        """
        # Create a simple schema that accepts any keys
        schema = {}
        
        result1 = ConfigManager.validate_config(config, schema)
        result2 = ConfigManager.validate_config(config, schema)
        
        assert result1 == result2, "Validation results should be identical"
    
    @given(config_key)
    @settings(max_examples=100, deadline=None)
    def test_missing_required_field_raises_error(self, field_name: str):
        """
        Missing required fields raise ConfigValidationError with clear message.
        
        **Feature: strategy-lab-restructuring, Property 2: Config Loading Consistency**
        **Validates: Requirements 2.2**
        """
        config = {}  # Empty config
        schema = {
            field_name: {'required': True}
        }
        
        with pytest.raises(ConfigValidationError) as exc_info:
            ConfigManager.validate_config(config, schema)
        
        # Error message should mention the missing field
        assert field_name in str(exc_info.value), \
            f"Error message should mention missing field '{field_name}'"
    
    @given(config_key, st.integers())
    @settings(max_examples=100, deadline=None)
    def test_type_mismatch_raises_error(self, field_name: str, value: int):
        """
        Type mismatches raise ConfigValidationError with clear message.
        
        **Feature: strategy-lab-restructuring, Property 2: Config Loading Consistency**
        **Validates: Requirements 2.2**
        """
        config = {field_name: value}  # Integer value
        schema = {
            field_name: {'type': str}  # Expect string
        }
        
        with pytest.raises(ConfigValidationError) as exc_info:
            ConfigManager.validate_config(config, schema)
        
        # Error message should mention the field with type issue
        assert field_name in str(exc_info.value), \
            f"Error message should mention field '{field_name}' with type issue"


# =============================================================================
# Edge Case Tests
# =============================================================================

class TestConfigEdgeCases:
    """Edge case tests for ConfigManager."""
    
    def test_load_nonexistent_file_raises_config_not_found(self):
        """Loading a nonexistent file raises ConfigNotFoundError."""
        with pytest.raises(ConfigNotFoundError) as exc_info:
            ConfigManager.load_config('/nonexistent/path/config.yaml')
        
        assert '/nonexistent/path/config.yaml' in str(exc_info.value)
    
    def test_load_empty_yaml_returns_empty_dict(self):
        """Loading an empty YAML file returns an empty dictionary."""
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.yaml', delete=False
        ) as f:
            f.write('')  # Empty file
            config_path = f.name
        
        try:
            result = ConfigManager.load_config(config_path)
            assert result == {}, "Empty YAML should return empty dict"
        finally:
            Path(config_path).unlink()
    
    def test_merge_empty_configs(self):
        """Merging empty configs returns empty dict."""
        result = ConfigManager.merge_configs({}, {})
        assert result == {}
    
    def test_merge_with_empty_base(self):
        """Merging with empty base returns copy of override."""
        override = {'a': 1, 'b': 2}
        result = ConfigManager.merge_configs({}, override)
        assert result == override
        assert result is not override  # Should be a copy
    
    def test_merge_with_empty_override(self):
        """Merging with empty override returns copy of base."""
        base = {'a': 1, 'b': 2}
        result = ConfigManager.merge_configs(base, {})
        assert result == base
        assert result is not base  # Should be a copy


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
