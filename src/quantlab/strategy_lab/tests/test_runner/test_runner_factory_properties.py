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
from hypothesis import given, settings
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


# =============================================================================
# Strategies for generating test data
# =============================================================================

runner_types = st.sampled_from([
    'single', 'batch', 'robustness', 'multi_index_timing', 'factor_combination'
])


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
    """Property-based tests for runner result uniformity."""
    
    @given(runner_types, runner_config())
    @settings(max_examples=100, deadline=None)
    def test_runner_creation_returns_base_runner(self, runner_type, config):
        """All runners should inherit from BaseRunner."""
        runner = RunnerFactory.create_runner(runner_type, config)
        
        assert isinstance(runner, BaseRunner)
        assert hasattr(runner, 'run')
        assert hasattr(runner, 'config')

    @given(runner_types, runner_config())
    @settings(max_examples=50, deadline=None)
    def test_run_returns_run_result_with_consistent_fields(self, runner_type, config):
        """Run should return RunResult with consistent fields."""
        runner = RunnerFactory.create_runner(runner_type, config)
        result = runner.run()
        
        assert isinstance(result, RunResult)
        assert isinstance(result.status, RunStatus)
        assert isinstance(result.metrics, dict)
        assert isinstance(result.output_path, str)


class TestRunnerFactoryRegistration:
    """Tests for RunnerFactory registration."""
    
    @given(runner_types)
    @settings(max_examples=100, deadline=None)
    def test_supported_types_are_registered(self, runner_type):
        """All supported types should be registered."""
        assert RunnerFactory.is_supported(runner_type)
        assert runner_type in RunnerFactory.get_supported_types()


class TestRunResultProperties:
    """Tests for RunResult properties."""
    
    @given(st.sampled_from(list(RunStatus)))
    @settings(max_examples=100, deadline=None)
    def test_run_result_is_success_property(self, status):
        """is_success returns True only for SUCCESS status."""
        result = RunResult(status=status)
        
        if status == RunStatus.SUCCESS:
            assert result.is_success is True
            assert result.is_failed is False
        elif status == RunStatus.FAILED:
            assert result.is_success is False
            assert result.is_failed is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
