"""
Property-based tests for default output path segregation.

Tests that Runners and Pipelines use correct default output paths,
ensuring experiments go to outputs/experiments/ and not to data/ or legacy directories.

Requirements: 4.1, 4.2, 4.3
"""

import pytest
from hypothesis import given, strategies as st, settings
from pathlib import Path

from quantlab.strategy_lab.runner.base_runner import BaseRunner
from quantlab.strategy_lab.experiment.base_pipeline import BasePipeline


# =============================================================================
# **Feature: quantlab-architecture-refactor, Property 5: Default Output Path Segregation**
# **Validates: Requirements 4.1, 4.2**
# =============================================================================

@settings(max_examples=100)
@given(
    config_dict=st.fixed_dictionaries({
        # No output_dir specified - should use default
    })
)
def test_runner_default_output_path_segregation(config_dict):
    """
    Property 5: Default Output Path Segregation
    
    For any strategy Runner instance created without explicit output configuration,
    the default output path SHALL be under outputs/experiments/, not under data/
    or any legacy directory.
    
    **Feature: quantlab-architecture-refactor, Property 5: Default Output Path Segregation**
    **Validates: Requirements 4.1, 4.2**
    """
    # Create a concrete runner for testing
    class TestRunner(BaseRunner):
        RUNNER_TYPE = "test"
        
        def run(self):
            pass
    
    runner = TestRunner(config_dict)
    output_dir = runner.output_dir
    
    # Convert to Path for easier checking
    output_path = Path(output_dir)
    
    # Check that it's under outputs/experiments/
    assert "outputs" in output_path.parts, \
        f"Output path should contain 'outputs', got: {output_dir}"
    assert "experiments" in output_path.parts, \
        f"Output path should contain 'experiments', got: {output_dir}"
    
    # Ensure it's NOT under data/ (Feature Store)
    assert "data" not in output_path.parts or output_path.parts.index("outputs") < output_path.parts.index("data"), \
        f"Output path should not be under data/, got: {output_dir}"
    
    # Ensure it's NOT under legacy directories
    legacy_dirs = ["results", "test_outputs"]
    for legacy in legacy_dirs:
        assert legacy not in output_path.parts, \
            f"Output path should not be under legacy directory '{legacy}', got: {output_dir}"


@settings(max_examples=100)
@given(
    config_dict=st.fixed_dictionaries({
        # No output_dir specified - should use default
    })
)
def test_pipeline_default_output_path_segregation(config_dict):
    """
    Property 5: Default Output Path Segregation (Pipeline variant)
    
    For any experiment Pipeline instance created without explicit output configuration,
    the default output path SHALL be under outputs/experiments/, not under data/
    or any legacy directory.
    
    **Feature: quantlab-architecture-refactor, Property 5: Default Output Path Segregation**
    **Validates: Requirements 4.1, 4.2**
    """
    # Create a concrete pipeline for testing
    class TestPipeline(BasePipeline):
        PIPELINE_TYPE = "test"
        
        def run(self):
            pass
        
        def _load_data(self):
            pass
        
        def _train_model(self, data):
            pass
        
        def _evaluate(self, data, train_result):
            pass
        
        def _save_results(self, data, train_result, eval_result, output_path):
            pass
    
    pipeline = TestPipeline(config_dict)
    output_dir = pipeline.output_dir
    
    # Convert to Path for easier checking
    output_path = Path(output_dir)
    
    # Check that it's under outputs/experiments/
    assert "outputs" in output_path.parts, \
        f"Output path should contain 'outputs', got: {output_dir}"
    assert "experiments" in output_path.parts, \
        f"Output path should contain 'experiments', got: {output_dir}"
    
    # Ensure it's NOT under data/ (Feature Store)
    assert "data" not in output_path.parts or output_path.parts.index("outputs") < output_path.parts.index("data"), \
        f"Output path should not be under data/, got: {output_dir}"
    
    # Ensure it's NOT under legacy directories
    legacy_dirs = ["results", "test_outputs"]
    for legacy in legacy_dirs:
        assert legacy not in output_path.parts, \
            f"Output path should not be under legacy directory '{legacy}', got: {output_dir}"


# =============================================================================
# Unit Tests for Specific Cases
# =============================================================================

def test_runner_default_path_is_outputs_experiments():
    """Verify Runner default path resolves to outputs/experiments/."""
    class TestRunner(BaseRunner):
        RUNNER_TYPE = "test"
        
        def run(self):
            pass
    
    runner = TestRunner({})
    output_dir = runner.output_dir
    
    assert "outputs" in output_dir
    assert "experiments" in output_dir


def test_pipeline_default_path_is_outputs_experiments():
    """Verify Pipeline default path resolves to outputs/experiments/."""
    class TestPipeline(BasePipeline):
        PIPELINE_TYPE = "test"
        
        def run(self):
            pass
        
        def _load_data(self):
            pass
        
        def _train_model(self, data):
            pass
        
        def _evaluate(self, data, train_result):
            pass
        
        def _save_results(self, data, train_result, eval_result, output_path):
            pass
    
    pipeline = TestPipeline({})
    output_dir = pipeline.output_dir
    
    assert "outputs" in output_dir
    assert "experiments" in output_dir


# =============================================================================
# **Feature: quantlab-architecture-refactor, Property 4: Configuration Override Precedence**
# **Validates: Requirements 4.4, 4.5**
# =============================================================================

@settings(max_examples=100)
@given(
    custom_path=st.text(
        min_size=1,
        max_size=50,
        alphabet=st.characters(whitelist_categories=('L', 'N', 'P'))
    ).filter(lambda x: '/' in x or '\\' in x or len(x) > 3)  # Ensure it looks like a path
)
def test_runner_configuration_override_precedence(custom_path):
    """
    Property 4: Configuration Override Precedence
    
    For any Runner instance, when an explicit output_dir is provided in configuration,
    the instance SHALL use that path instead of the default outputs/experiments/ path.
    
    **Feature: quantlab-architecture-refactor, Property 4: Configuration Override Precedence**
    **Validates: Requirements 4.4, 4.5**
    """
    # Create a concrete runner for testing
    class TestRunner(BaseRunner):
        RUNNER_TYPE = "test"
        
        def run(self):
            pass
    
    config_with_override = {'output_dir': custom_path}
    runner = TestRunner(config_with_override)
    output_dir = runner.output_dir
    
    # The output_dir should match the custom path provided
    assert output_dir == custom_path, \
        f"Expected custom path '{custom_path}', but got '{output_dir}'"


@settings(max_examples=100)
@given(
    custom_path=st.text(
        min_size=1,
        max_size=50,
        alphabet=st.characters(whitelist_categories=('L', 'N', 'P'))
    ).filter(lambda x: '/' in x or '\\' in x or len(x) > 3)  # Ensure it looks like a path
)
def test_pipeline_configuration_override_precedence(custom_path):
    """
    Property 4: Configuration Override Precedence (Pipeline variant)
    
    For any Pipeline instance, when an explicit output_dir is provided in configuration,
    the instance SHALL use that path instead of the default outputs/experiments/ path.
    
    **Feature: quantlab-architecture-refactor, Property 4: Configuration Override Precedence**
    **Validates: Requirements 4.4, 4.5**
    """
    # Create a concrete pipeline for testing
    class TestPipeline(BasePipeline):
        PIPELINE_TYPE = "test"
        
        def run(self):
            pass
        
        def _load_data(self):
            pass
        
        def _train_model(self, data):
            pass
        
        def _evaluate(self, data, train_result):
            pass
        
        def _save_results(self, data, train_result, eval_result, output_path):
            pass
    
    config_with_override = {'output_dir': custom_path}
    pipeline = TestPipeline(config_with_override)
    output_dir = pipeline.output_dir
    
    # The output_dir should match the custom path provided
    assert output_dir == custom_path, \
        f"Expected custom path '{custom_path}', but got '{output_dir}'"


def test_runner_explicit_override_takes_precedence():
    """Verify explicit output_dir in config overrides default."""
    class TestRunner(BaseRunner):
        RUNNER_TYPE = "test"
        
        def run(self):
            pass
    
    custom_path = "custom/output/path"
    runner = TestRunner({'output_dir': custom_path})
    
    assert runner.output_dir == custom_path


def test_pipeline_explicit_override_takes_precedence():
    """Verify explicit output_dir in config overrides default."""
    class TestPipeline(BasePipeline):
        PIPELINE_TYPE = "test"
        
        def run(self):
            pass
        
        def _load_data(self):
            pass
        
        def _train_model(self, data):
            pass
        
        def _evaluate(self, data, train_result):
            pass
        
        def _save_results(self, data, train_result, eval_result, output_path):
            pass
    
    custom_path = "custom/output/path"
    pipeline = TestPipeline({'output_dir': custom_path})
    
    assert pipeline.output_dir == custom_path
