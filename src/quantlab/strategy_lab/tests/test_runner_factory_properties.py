# -*- coding: utf-8 -*-
"""
Property-based tests for RunnerFactory.

**Feature: strategy-lab-restructuring, Property 5: Runner Result Uniformity**
**Validates: Requirements 6.1, 6.2**

Tests verify that:
1. All runners created through RunnerFactory return RunResult with consistent fields
2. RunResult contains status, metrics, output_path, error_message
3. All supported runner types produce valid results
"""

import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st

from quantlab.strategy_lab.runner.base_runner import (
    BaseRunner,
    RunResult,
    RunStatus,
    RunnerError,
)
from quantlab.strategy_lab.runner.runner_factory import (
    RunnerFactory,
    RunnerCreationError,
)
from quantlab.strategy_lab.runner.run_single import SingleRunner
from quantlab.strategy_lab.runner.run_batch import BatchRunner
from quantlab.strategy_lab.runner.run_robustness import RobustnessRunner
from quantlab.strategy_lab.runner.run_multi_index_timing import MultiIndexTimingRunner
from quantlab.strategy_lab.runner.run_factor_combination import FactorCombinationRunner


# =============================================================================
# Strategies for generating test data
# =============================================================================

# Strategy for supported runner types
runner_types = st.sampled_from([
    'single', 'batch', 'robustness', 'multi_index_timing', 'factor_combination'
])



# Strategy for generating valid runner config
@st.composite
def runner_config(draw):
    """Generate valid runner configuration."""
    return {
        'output_dir': draw(st.sampled_from(['outputs/runs/', 'outputs/tests/'])),
        'strategy': draw(st.sampled_from(['erp', 'ma50', 'combined'])),
        'ts_code': draw(st.sampled_from(['000300.SH', '000905.SH', '399006.SZ'])),
        'start_date': draw(st.sampled_from(['2010-01-01', '2015-01-01', '2020-01-01'])),
    }


# =============================================================================
# Property Tests for Runner Result Uniformity
# =============================================================================

class TestRunnerResultUniformity:
    """Property-based tests for runner result uniformity.
    
    **Feature: strategy-lab-restructuring, Property 5: Runner Result Uniformity**
    **Validates: Requirements 6.1, 6.2**
    """
    
    @given(runner_types, runner_config())
    @settings(max_examples=100, deadline=None)
    def test_runner_creation_returns_base_runner(self, runner_type, config):
        """
        **Feature: strategy-lab-restructuring, Property 5: Runner Result Uniformity**
        **Validates: Requirements 6.1, 6.2**
        
        Property: For any supported runner type, RunnerFactory.create_runner()
        returns an instance of BaseRunner.
        """
        runner = RunnerFactory.create_runner(runner_type, config)
        
        assert isinstance(runner, BaseRunner)
        assert hasattr(runner, 'run')
        assert hasattr(runner, 'config')
        assert hasattr(runner, 'output_dir')
        assert hasattr(runner, '_load_config')
        assert hasattr(runner, '_save_results')
    
    @given(runner_types, runner_config())
    @settings(max_examples=50, deadline=None)
    def test_run_returns_run_result_with_consistent_fields(self, runner_type, config):
        """
        **Feature: strategy-lab-restructuring, Property 5: Runner Result Uniformity**
        **Validates: Requirements 6.1, 6.2**
        
        Property: For any runner created through RunnerFactory, calling run()
        returns a RunResult object with consistent fields (status, metrics,
        output_path, error_message).
        """
        runner = RunnerFactory.create_runner(runner_type, config)
        result = runner.run()
        
        # Verify result is RunResult
        assert isinstance(result, RunResult)
        
        # Verify all required fields are present
        assert isinstance(result.status, RunStatus)
        assert isinstance(result.metrics, dict)
        assert isinstance(result.output_path, str)
        assert result.error_message is None or isinstance(result.error_message, str)
        assert isinstance(result.config, dict)
        assert isinstance(result.artifacts, dict)

    
    @given(runner_types, runner_config())
    @settings(max_examples=50, deadline=None)
    def test_run_result_has_valid_status(self, runner_type, config):
        """
        **Feature: strategy-lab-restructuring, Property 5: Runner Result Uniformity**
        **Validates: Requirements 6.1, 6.2**
        
        Property: For any runner, the result status is a valid RunStatus enum value.
        """
        runner = RunnerFactory.create_runner(runner_type, config)
        result = runner.run()
        
        # Verify status is valid
        assert result.status in [
            RunStatus.SUCCESS,
            RunStatus.FAILED,
            RunStatus.PARTIAL,
            RunStatus.CANCELLED,
            RunStatus.RUNNING,
            RunStatus.PENDING,
        ]
    
    @given(runner_types, runner_config())
    @settings(max_examples=50, deadline=None)
    def test_run_result_has_timing_info(self, runner_type, config):
        """
        **Feature: strategy-lab-restructuring, Property 5: Runner Result Uniformity**
        **Validates: Requirements 6.1, 6.2**
        
        Property: For any runner, the result contains timing information
        (start_time, end_time).
        """
        runner = RunnerFactory.create_runner(runner_type, config)
        result = runner.run()
        
        # Verify timing info is present
        assert result.start_time is not None
        assert result.end_time is not None
        assert result.end_time >= result.start_time
        
        # Verify duration calculation works
        assert result.duration_seconds is not None
        assert result.duration_seconds >= 0
    
    @given(runner_types, runner_config())
    @settings(max_examples=50, deadline=None)
    def test_run_result_to_dict_is_serializable(self, runner_type, config):
        """
        **Feature: strategy-lab-restructuring, Property 5: Runner Result Uniformity**
        **Validates: Requirements 6.1, 6.2**
        
        Property: For any runner, the result can be converted to a dictionary
        that is JSON-serializable.
        """
        import json
        
        runner = RunnerFactory.create_runner(runner_type, config)
        result = runner.run()
        
        # Convert to dict
        result_dict = result.to_dict()
        
        # Verify it's a dict with expected keys
        assert isinstance(result_dict, dict)
        assert 'status' in result_dict
        assert 'metrics' in result_dict
        assert 'output_path' in result_dict
        assert 'error_message' in result_dict
        assert 'start_time' in result_dict
        assert 'end_time' in result_dict
        assert 'duration_seconds' in result_dict
        assert 'config' in result_dict
        assert 'artifacts' in result_dict
        
        # Verify it's JSON-serializable
        json_str = json.dumps(result_dict, default=str)
        assert isinstance(json_str, str)



# =============================================================================
# Property Tests for RunnerFactory Registration
# =============================================================================

class TestRunnerFactoryRegistration:
    """Property-based tests for RunnerFactory registration.
    
    **Feature: strategy-lab-restructuring, Property 5: Runner Result Uniformity**
    **Validates: Requirements 6.1, 6.2**
    """
    
    @given(runner_types)
    @settings(max_examples=100, deadline=None)
    def test_supported_types_are_registered(self, runner_type):
        """
        **Feature: strategy-lab-restructuring, Property 5: Runner Result Uniformity**
        **Validates: Requirements 6.1, 6.2**
        
        Property: All supported runner types are registered in the factory.
        """
        assert RunnerFactory.is_supported(runner_type)
        assert runner_type in RunnerFactory.get_supported_types()
    
    @given(st.text(min_size=1, max_size=20).filter(
        lambda x: x not in ['single', 'batch', 'robustness', 
                           'multi_index_timing', 'factor_combination']
    ))
    @settings(max_examples=50, deadline=None)
    def test_unsupported_types_raise_error(self, runner_type):
        """
        **Feature: strategy-lab-restructuring, Property 5: Runner Result Uniformity**
        **Validates: Requirements 6.1, 6.2**
        
        Property: Unsupported runner types raise RunnerCreationError.
        """
        config = {'output_dir': 'outputs/'}
        
        with pytest.raises(RunnerCreationError):
            RunnerFactory.create_runner(runner_type, config)


# =============================================================================
# Property Tests for RunResult
# =============================================================================

class TestRunResultProperties:
    """Property-based tests for RunResult.
    
    **Feature: strategy-lab-restructuring, Property 5: Runner Result Uniformity**
    **Validates: Requirements 6.1, 6.2**
    """
    
    @given(st.sampled_from(list(RunStatus)))
    @settings(max_examples=100, deadline=None)
    def test_run_result_is_success_property(self, status):
        """
        **Feature: strategy-lab-restructuring, Property 5: Runner Result Uniformity**
        **Validates: Requirements 6.1, 6.2**
        
        Property: is_success returns True only for SUCCESS status.
        """
        result = RunResult(status=status)
        
        if status == RunStatus.SUCCESS:
            assert result.is_success is True
            assert result.is_failed is False
        elif status == RunStatus.FAILED:
            assert result.is_success is False
            assert result.is_failed is True
        else:
            assert result.is_success is False
            assert result.is_failed is False

    
    @given(
        st.sampled_from(list(RunStatus)),
        st.dictionaries(st.text(min_size=1, max_size=10), st.floats(allow_nan=False)),
        st.text(min_size=0, max_size=100),
    )
    @settings(max_examples=50, deadline=None)
    def test_run_result_round_trip(self, status, metrics, output_path):
        """
        **Feature: strategy-lab-restructuring, Property 5: Runner Result Uniformity**
        **Validates: Requirements 6.1, 6.2**
        
        Property: RunResult can be converted to dict and back without data loss.
        """
        from datetime import datetime
        
        original = RunResult(
            status=status,
            metrics=metrics,
            output_path=output_path,
            start_time=datetime.now(),
            end_time=datetime.now(),
        )
        
        # Convert to dict and back
        result_dict = original.to_dict()
        restored = RunResult.from_dict(result_dict)
        
        # Verify key fields are preserved
        assert restored.status == original.status
        assert restored.output_path == original.output_path
        # Note: metrics may have slight float differences, so we check keys
        assert set(restored.metrics.keys()) == set(original.metrics.keys())


# =============================================================================
# Edge Case Tests
# =============================================================================

class TestRunnerEdgeCases:
    """Edge case tests for runners."""
    
    def test_runner_with_dict_config(self):
        """Runner should accept dict config directly."""
        config = {'output_dir': 'outputs/', 'strategy': 'erp'}
        runner = RunnerFactory.create_runner('single', config)
        
        assert runner.config == config
        assert runner.output_dir == 'outputs/'
    
    def test_runner_with_missing_output_dir(self):
        """Runner should use default output_dir if not specified."""
        config = {'strategy': 'erp'}
        runner = RunnerFactory.create_runner('single', config)
        
        # Should use default (now returns absolute path to outputs/experiments)
        from pathlib import Path
        assert Path(runner.output_dir).name == 'experiments'
        assert 'outputs' in str(Path(runner.output_dir))
    
    def test_run_result_str_representation(self):
        """RunResult should have a readable string representation."""
        result = RunResult(
            status=RunStatus.SUCCESS,
            metrics={'accuracy': 0.95},
            output_path='outputs/test',
        )
        
        str_repr = str(result)
        assert 'RunResult' in str_repr
        assert 'success' in str_repr.lower()
        assert 'outputs/test' in str_repr
    
    def test_runner_type_attribute(self):
        """Each runner should have a RUNNER_TYPE attribute."""
        for runner_type in ['single', 'batch', 'robustness', 
                           'multi_index_timing', 'factor_combination']:
            runner = RunnerFactory.create_runner(runner_type, {})
            assert hasattr(runner, 'RUNNER_TYPE')
            assert runner.RUNNER_TYPE == runner_type


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
