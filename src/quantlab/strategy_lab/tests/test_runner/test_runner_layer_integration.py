# -*- coding: utf-8 -*-
"""
Integration tests for the Runner Layer.

Tests the runner layer components including:
- BaseRunner abstract class
- RunnerFactory registration and creation
- Concrete runner implementations
- RunResult and RunStatus

Requirements: 6.1, 6.2, 7.1, 7.3
"""

import pytest
from datetime import datetime


class TestBaseRunner:
    """Tests for BaseRunner abstract class."""
    
    def test_base_runner_is_abstract(self):
        """Test that BaseRunner cannot be instantiated directly."""
        from quantlab.strategy_lab.runner import BaseRunner
        
        with pytest.raises(TypeError):
            BaseRunner({})
    
    def test_run_status_enum(self):
        """Test RunStatus enum values."""
        from quantlab.strategy_lab.runner import RunStatus
        
        assert RunStatus.SUCCESS.value == "success"
        assert RunStatus.FAILED.value == "failed"
        assert RunStatus.PARTIAL.value == "partial"
    
    def test_run_result_dataclass(self):
        """Test RunResult dataclass creation."""
        from quantlab.strategy_lab.runner import RunResult, RunStatus
        
        result = RunResult(
            status=RunStatus.SUCCESS,
            metrics={'sharpe_ratio': 1.5},
            output_path='/tmp/output',
        )
        
        assert result.status == RunStatus.SUCCESS
        assert result.metrics['sharpe_ratio'] == 1.5
        assert result.is_success
        assert not result.is_failed
    
    def test_run_result_duration(self):
        """Test RunResult duration calculation."""
        from quantlab.strategy_lab.runner import RunResult, RunStatus
        
        start = datetime(2024, 1, 1, 10, 0, 0)
        end = datetime(2024, 1, 1, 10, 0, 30)
        
        result = RunResult(
            status=RunStatus.SUCCESS,
            start_time=start,
            end_time=end,
        )
        
        assert result.duration_seconds == 30.0


class TestRunnerFactory:
    """Tests for RunnerFactory."""
    
    def test_factory_has_default_runners(self):
        """Test that factory has default runners registered."""
        from quantlab.strategy_lab.runner import RunnerFactory
        
        supported = RunnerFactory.get_supported_types()
        
        assert 'single' in supported
        assert 'batch' in supported
        assert 'robustness' in supported
        assert 'multi_index_timing' in supported
        assert 'factor_combination' in supported
    
    def test_factory_create_single_runner(self):
        """Test creating a SingleRunner."""
        from quantlab.strategy_lab.runner import RunnerFactory, SingleRunner
        
        config = {'output_dir': 'outputs/', 'strategy_type': 'erp'}
        runner = RunnerFactory.create_runner('single', config)
        
        assert isinstance(runner, SingleRunner)
        assert runner.RUNNER_TYPE == 'single'
    
    def test_factory_unsupported_type_raises(self):
        """Test that unsupported runner type raises error."""
        from quantlab.strategy_lab.runner import RunnerFactory, RunnerCreationError
        
        with pytest.raises(RunnerCreationError):
            RunnerFactory.create_runner('nonexistent', {})


class TestRunnerLayerImports:
    """Tests for runner layer imports."""
    
    def test_import_from_runner(self):
        """Test importing from quantlab.strategy_lab.runner."""
        from quantlab.strategy_lab.runner import (
            BaseRunner,
            RunResult,
            RunStatus,
            RunnerError,
            RunnerFactory,
            RunnerCreationError,
            SingleRunner,
            BatchRunner,
            RobustnessRunner,
            MultiIndexTimingRunner,
            FactorCombinationRunner,
            ComparisonRunner,
        )
        
        assert BaseRunner is not None
        assert RunResult is not None
        assert RunnerFactory is not None
    
    def test_all_runners_inherit_from_base(self):
        """Test that all runners inherit from BaseRunner."""
        from quantlab.strategy_lab.runner import (
            BaseRunner,
            SingleRunner,
            BatchRunner,
            RobustnessRunner,
            MultiIndexTimingRunner,
            FactorCombinationRunner,
            ComparisonRunner,
        )
        
        assert issubclass(SingleRunner, BaseRunner)
        assert issubclass(BatchRunner, BaseRunner)
        assert issubclass(RobustnessRunner, BaseRunner)
        assert issubclass(MultiIndexTimingRunner, BaseRunner)
        assert issubclass(FactorCombinationRunner, BaseRunner)
        assert issubclass(ComparisonRunner, BaseRunner)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
