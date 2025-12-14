# -*- coding: utf-8 -*-
"""
Property-Based Tests for QuantLab CLI

Requirements: 6.7
"""

import pytest
from hypothesis import given, strategies as st, settings
from unittest.mock import patch, MagicMock
from pathlib import Path

from quantlab_cli import _run_function_task, _run_class_task


class TestCLIOutputDirectoryProperties:
    """Property-based tests for CLI output directory override.
    
    **Feature: quantlab-architecture-refactor, Property 7: CLI Output Directory Override**
    **Validates: Requirements 6.7**
    """
    
    @given(
        output_dir=st.one_of(
            st.none(),
            st.text(min_size=1, max_size=50, alphabet=st.characters(
                whitelist_categories=('L', 'N', 'P'),
                blacklist_characters='<>:"|?*\x00'  # Invalid path characters on Windows
            )).filter(lambda x: x.strip() and not x.endswith('.'))
        )
    )
    def test_function_task_output_dir_override(self, output_dir):
        """For any valid output_dir value, _run_function_task should pass it to functions that support it.
        
        Property: When a function accepts output_dir parameter and output_dir is provided,
        the function should be called with that output_dir value.
        """
        # Create a mock function that accepts output_dir
        mock_function = MagicMock(return_value=[])
        mock_function.__name__ = 'test_function'
        
        # Mock inspect.signature to show output_dir parameter
        with patch('quantlab_cli.inspect.signature') as mock_sig:
            if output_dir:
                # Function supports output_dir
                mock_sig.return_value.parameters = {'output_dir': MagicMock()}
                
                exit_code = _run_function_task(mock_function, output_dir)
                
                # Verify function was called with output_dir
                mock_function.assert_called_once()
                call_kwargs = mock_function.call_args[1]
                assert 'output_dir' in call_kwargs
                assert call_kwargs['output_dir'] == output_dir
            else:
                # No output_dir provided
                mock_sig.return_value.parameters = {'output_dir': MagicMock()}
                
                exit_code = _run_function_task(mock_function, output_dir)
                
                # Function should be called without output_dir
                mock_function.assert_called_once()
                call_kwargs = mock_function.call_args[1]
                assert 'output_dir' not in call_kwargs
            
            assert exit_code == 0
    
    @settings(deadline=None)  # Disable deadline due to hikyuu initialization
    @given(
        output_dir=st.text(min_size=1, max_size=50, alphabet=st.characters(
            whitelist_categories=('L', 'N', 'P'),
            blacklist_characters='<>:"|?*\x00'
        )).filter(lambda x: x.strip() and not x.endswith('.'))
    )
    def test_class_task_output_dir_in_config(self, output_dir):
        """For any valid output_dir value, _run_class_task should include it in the config dict.
        
        Property: When output_dir is provided to _run_class_task, the class constructor
        should receive a config dict containing that output_dir value.
        """
        # Create a test class that captures config
        captured_config = {}
        
        class TestRunner:
            def __init__(self, config):
                captured_config.update(config)
            
            def run(self):
                result = MagicMock()
                result.status.value = 'success'
                return result
        
        # Call _run_class_task
        exit_code = _run_class_task(TestRunner, output_dir)
        
        # Verify config contains output_dir
        assert 'output_dir' in captured_config
        assert captured_config['output_dir'] == output_dir
        assert exit_code == 0
    
    @given(
        output_dir=st.text(min_size=1, max_size=50, alphabet=st.characters(
            whitelist_categories=('L', 'N'),
            blacklist_characters='<>:"|?*\x00'
        )).filter(lambda x: x.strip())
    )
    def test_output_dir_path_validity(self, output_dir):
        """For any output_dir string, it should be usable as a Path object.
        
        Property: Any output_dir value passed through the CLI should be convertible
        to a valid Path object without raising exceptions.
        """
        # This tests that the output_dir values we generate are valid for Path
        try:
            path = Path(output_dir)
            # Should be able to create a Path object
            assert isinstance(path, Path)
            # Should be able to get string representation
            assert str(path) is not None
        except Exception as e:
            # If Path creation fails, it's a problem with our test data generation
            pytest.fail(f"Failed to create Path from output_dir '{output_dir}': {e}")
    
    def test_empty_output_dir_not_passed(self):
        """Test that empty or None output_dir is not passed to functions.
        
        Property: When output_dir is None or empty, functions should not receive
        an output_dir parameter.
        """
        mock_function = MagicMock(return_value=[])
        mock_function.__name__ = 'test_function'
        
        with patch('quantlab_cli.inspect.signature') as mock_sig:
            mock_sig.return_value.parameters = {'output_dir': MagicMock()}
            
            # Test with None
            exit_code = _run_function_task(mock_function, None)
            mock_function.assert_called_once()
            call_kwargs = mock_function.call_args[1]
            assert 'output_dir' not in call_kwargs
            assert exit_code == 0
            
            # Reset mock
            mock_function.reset_mock()
            
            # Test with empty string
            exit_code = _run_function_task(mock_function, "")
            mock_function.assert_called_once()
            call_kwargs = mock_function.call_args[1]
            assert 'output_dir' not in call_kwargs
            assert exit_code == 0
    
    @given(
        output_dir=st.text(min_size=1, max_size=50, alphabet=st.characters(
            whitelist_categories=('L', 'N', 'P'),
            blacklist_characters='<>:"|?*\x00'
        )).filter(lambda x: x.strip() and not x.endswith('.'))
    )
    def test_function_without_output_dir_param_still_succeeds(self, output_dir):
        """For any output_dir, functions without output_dir parameter should still succeed.
        
        Property: When a function doesn't accept output_dir parameter, the CLI should
        still execute successfully (with a warning) regardless of the output_dir value.
        """
        mock_function = MagicMock(return_value=[])
        mock_function.__name__ = 'test_function'
        
        # Mock inspect.signature to show NO output_dir parameter
        with patch('quantlab_cli.inspect.signature') as mock_sig:
            mock_sig.return_value.parameters = {}  # No output_dir parameter
            
            exit_code = _run_function_task(mock_function, output_dir)
            
            # Function should still be called (without output_dir)
            mock_function.assert_called_once()
            call_kwargs = mock_function.call_args[1]
            assert 'output_dir' not in call_kwargs
            
            # Should still succeed
            assert exit_code == 0
