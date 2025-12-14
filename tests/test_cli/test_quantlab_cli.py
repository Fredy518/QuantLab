# -*- coding: utf-8 -*-
"""
Tests for QuantLab CLI Entry Point

Requirements: 6.5, 6.6
"""

import pytest
import sys
from io import StringIO
from unittest.mock import patch, MagicMock

from quantlab_cli import main, TASKS, _build_task_help


class TestCLIHelp:
    """Tests for CLI help functionality."""
    
    def test_help_displays_all_tasks(self, capsys):
        """Test that --help displays all available tasks.
        
        Requirements: 6.5
        """
        with pytest.raises(SystemExit) as exc_info:
            main(["--help"])
        
        # Help should exit with code 0
        assert exc_info.value.code == 0
        
        # Capture output
        captured = capsys.readouterr()
        
        # Check that all task names appear in help output
        for task_name in TASKS.keys():
            assert task_name in captured.out, f"Task '{task_name}' not found in help output"
    
    def test_help_displays_task_descriptions(self, capsys):
        """Test that --help displays task descriptions."""
        with pytest.raises(SystemExit) as exc_info:
            main(["--help"])
        
        assert exc_info.value.code == 0
        captured = capsys.readouterr()
        
        # Check that task descriptions appear
        for task_info in TASKS.values():
            # Description might be truncated, so check for key words
            desc_words = task_info['description'].split()[:3]
            for word in desc_words:
                if len(word) > 3:  # Skip short words
                    assert word in captured.out, f"Description word '{word}' not found in help"
    
    def test_build_task_help_format(self):
        """Test that _build_task_help returns properly formatted string."""
        help_text = _build_task_help()
        
        assert "Available tasks:" in help_text
        for task_name in TASKS.keys():
            assert task_name in help_text


class TestCLIInvalidTask:
    """Tests for CLI invalid task error handling.
    
    **Feature: quantlab-architecture-refactor, Property 6: CLI Invalid Task Error Handling**
    **Validates: Requirements 6.6**
    """
    
    def test_invalid_task_shows_error(self, capsys):
        """Test that invalid task name shows error message.
        
        Requirements: 6.6
        """
        with pytest.raises(SystemExit) as exc_info:
            main(["--task", "nonexistent-task"])
        
        # Should exit with error code
        assert exc_info.value.code == 2
        
        # Capture error output
        captured = capsys.readouterr()
        
        # Check that error message mentions invalid choice
        assert "invalid choice" in captured.err.lower() or "invalid choice" in captured.out.lower()
    
    def test_invalid_task_lists_valid_tasks(self, capsys):
        """Test that error message lists valid task names."""
        with pytest.raises(SystemExit) as exc_info:
            main(["--task", "invalid-task-name"])
        
        assert exc_info.value.code == 2
        captured = capsys.readouterr()
        
        # Error output should contain valid task names
        error_output = captured.err + captured.out
        
        # At least some valid task names should appear
        valid_task_count = sum(1 for task in TASKS.keys() if task in error_output)
        assert valid_task_count > 0, "No valid task names found in error message"
    
    def test_missing_task_argument_shows_error(self, capsys):
        """Test that missing --task argument shows error."""
        with pytest.raises(SystemExit) as exc_info:
            main([])
        
        # Should exit with error code
        assert exc_info.value.code == 2
        
        captured = capsys.readouterr()
        error_output = captured.err + captured.out
        
        # Should mention required argument
        assert "required" in error_output.lower() or "--task" in error_output


class TestCLITaskExecution:
    """Tests for CLI task execution."""
    
    @patch('quantlab_cli.importlib.import_module')
    def test_task_import_error_handling(self, mock_import, capsys):
        """Test that import errors are handled gracefully."""
        mock_import.side_effect = ImportError("Module not found")
        
        exit_code = main(["--task", "data-pipeline"])
        
        assert exit_code == 1
        captured = capsys.readouterr()
        assert "Failed to import" in captured.err or "Failed to import" in captured.out
    
    @patch('quantlab_cli.importlib.import_module')
    def test_task_attribute_error_handling(self, mock_import, capsys):
        """Test that attribute errors are handled gracefully."""
        mock_module = MagicMock()
        mock_import.return_value = mock_module
        
        # Simulate missing function
        del mock_module.run_pipeline
        
        exit_code = main(["--task", "data-pipeline"])
        
        assert exit_code == 1
        captured = capsys.readouterr()
        assert "not found" in captured.err.lower() or "not found" in captured.out.lower()
    
    @patch('quantlab_cli.importlib.import_module')
    def test_task_execution_error_handling(self, mock_import, capsys):
        """Test that task execution errors are handled gracefully."""
        mock_module = MagicMock()
        mock_import.return_value = mock_module
        
        # Simulate function that raises error
        mock_function = MagicMock(side_effect=RuntimeError("Task failed"))
        mock_module.run_pipeline = mock_function
        
        exit_code = main(["--task", "data-pipeline"])
        
        assert exit_code == 1
        captured = capsys.readouterr()
        assert "failed" in captured.err.lower() or "failed" in captured.out.lower()


class TestCLIOutputDirectory:
    """Tests for CLI output directory override functionality."""
    
    @patch('quantlab_cli.importlib.import_module')
    @patch('quantlab_cli.inspect.signature')
    def test_output_dir_passed_to_function(self, mock_sig, mock_import):
        """Test that --output-dir is passed to task function if supported."""
        mock_module = MagicMock()
        mock_import.return_value = mock_module
        
        # Create a mock function that accepts output_dir
        mock_function = MagicMock(return_value=[])
        mock_function.__name__ = 'run_pipeline'
        mock_module.run_pipeline = mock_function
        
        # Mock inspect.signature to show output_dir parameter
        mock_param = MagicMock()
        mock_sig.return_value.parameters = {'output_dir': mock_param}
        
        exit_code = main(["--task", "data-pipeline", "--output-dir", "/custom/path"])
        
        # Function should be called with output_dir
        mock_function.assert_called_once()
        call_kwargs = mock_function.call_args[1]
        assert 'output_dir' in call_kwargs
        assert call_kwargs['output_dir'] == "/custom/path"
        assert exit_code == 0
    
    @patch('quantlab_cli.importlib.import_module')
    def test_output_dir_warning_when_not_supported(self, mock_import, capsys):
        """Test that warning is shown when task doesn't support --output-dir."""
        mock_module = MagicMock()
        mock_import.return_value = mock_module
        
        # Create a mock function without output_dir parameter
        mock_function = MagicMock(return_value=[])
        mock_function.__name__ = 'run_pipeline'
        mock_module.run_pipeline = mock_function
        
        # Mock inspect.signature to show no output_dir parameter
        with patch('quantlab_cli.inspect.signature') as mock_sig:
            mock_sig.return_value.parameters = {}
            
            exit_code = main(["--task", "data-pipeline", "--output-dir", "/custom/path"])
        
        # Should still succeed but show warning
        assert exit_code == 0
        captured = capsys.readouterr()
        assert "Warning" in captured.err or "does not support" in captured.err
    
    def test_output_dir_passed_to_class_config(self):
        """Test that --output-dir is passed to class constructor via config.
        
        This test verifies that when a class-based task is run with --output-dir,
        the CLI attempts to pass a config dict with output_dir to the constructor.
        """
        # This is a simplified test that verifies the CLI accepts the --output-dir
        # parameter for class-based tasks without error
        # Full integration testing would require actual runner/pipeline classes
        
        # We'll test the _run_class_task function directly
        from quantlab_cli import _run_class_task
        
        # Create a test class that captures config
        captured_config = {}
        
        class TestRunner:
            def __init__(self, config):
                captured_config.update(config)
            
            def run(self):
                result = MagicMock()
                result.status.value = 'success'
                return result
        
        # Call _run_class_task directly
        exit_code = _run_class_task(TestRunner, "/custom/path")
        
        # Verify config was passed with output_dir
        assert 'output_dir' in captured_config
        assert captured_config['output_dir'] == "/custom/path"
        assert exit_code == 0
