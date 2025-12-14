# -*- coding: utf-8 -*-
"""
Integration tests for the Runner Layer.

Tests the runner layer components including:
- BaseRunner abstract class
- RunnerFactory registration and creation
- Concrete runner implementations
- RunResult and RunStatus

Requirements: 6.1, 6.2
"""

import pytest
from datetime import datetime
from pathlib import Path
from typing import Dict, Any
from unittest.mock import Mock, patch, MagicMock

import pandas as pd
import numpy as np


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
        assert RunStatus.CANCELLED.value == "cancelled"
        assert RunStatus.RUNNING.value == "running"
        assert RunStatus.PENDING.value == "pending"
    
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
        assert result.output_path == '/tmp/output'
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
    
    def test_run_result_to_dict(self):
        """Test RunResult serialization."""
        from quantlab.strategy_lab.runner import RunResult, RunStatus
        
        result = RunResult(
            status=RunStatus.SUCCESS,
            metrics={'r2': 0.85},
            output_path='/tmp/output',
        )
        
        d = result.to_dict()
        
        assert d['status'] == 'success'
        assert d['metrics']['r2'] == 0.85
        assert d['output_path'] == '/tmp/output'
    
    def test_runner_error_creation(self):
        """Test RunnerError exception."""
        from quantlab.strategy_lab.runner import RunnerError
        
        error = RunnerError('single', 'Config not found')
        
        assert error.runner_type == 'single'
        assert error.reason == 'Config not found'
        assert 'single' in str(error)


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
        assert 'comparison' in supported
    
    def test_factory_is_supported(self):
        """Test is_supported method."""
        from quantlab.strategy_lab.runner import RunnerFactory
        
        assert RunnerFactory.is_supported('single')
        assert RunnerFactory.is_supported('batch')
        assert not RunnerFactory.is_supported('nonexistent')
    
    def test_factory_create_single_runner(self):
        """Test creating a SingleRunner."""
        from quantlab.strategy_lab.runner import RunnerFactory, SingleRunner
        
        config = {'output_dir': 'outputs/', 'strategy_type': 'erp'}
        runner = RunnerFactory.create_runner('single', config)
        
        assert isinstance(runner, SingleRunner)
        assert runner.RUNNER_TYPE == 'single'
    
    def test_factory_create_batch_runner(self):
        """Test creating a BatchRunner."""
        from quantlab.strategy_lab.runner import RunnerFactory, BatchRunner
        
        config = {'output_dir': 'outputs/', 'strategies': []}
        runner = RunnerFactory.create_runner('batch', config)
        
        assert isinstance(runner, BatchRunner)
        assert runner.RUNNER_TYPE == 'batch'
    
    def test_factory_create_robustness_runner(self):
        """Test creating a RobustnessRunner."""
        from quantlab.strategy_lab.runner import RunnerFactory, RobustnessRunner
        
        config = {'output_dir': 'outputs/', 'strategy_type': 'erp'}
        runner = RunnerFactory.create_runner('robustness', config)
        
        assert isinstance(runner, RobustnessRunner)
        assert runner.RUNNER_TYPE == 'robustness'
    
    def test_factory_create_comparison_runner(self):
        """Test creating a ComparisonRunner."""
        from quantlab.strategy_lab.runner import RunnerFactory, ComparisonRunner
        
        config = {'output_dir': 'outputs/', 'experiments': []}
        runner = RunnerFactory.create_runner('comparison', config)
        
        assert isinstance(runner, ComparisonRunner)
        assert runner.RUNNER_TYPE == 'comparison'
    
    def test_factory_unsupported_type_raises(self):
        """Test that unsupported runner type raises error."""
        from quantlab.strategy_lab.runner import RunnerFactory, RunnerCreationError
        
        with pytest.raises(RunnerCreationError) as exc_info:
            RunnerFactory.create_runner('nonexistent', {})
        
        assert 'nonexistent' in str(exc_info.value)
        assert 'Unsupported' in str(exc_info.value)
    
    def test_factory_register_custom_runner(self):
        """Test registering a custom runner."""
        from quantlab.strategy_lab.runner import RunnerFactory, BaseRunner, RunResult, RunStatus
        
        class CustomRunner(BaseRunner):
            RUNNER_TYPE = 'custom'
            
            def run(self) -> RunResult:
                return RunResult(status=RunStatus.SUCCESS)
        
        # Register
        RunnerFactory.register('custom', CustomRunner)
        
        assert RunnerFactory.is_supported('custom')
        
        # Create
        runner = RunnerFactory.create_runner('custom', {})
        assert isinstance(runner, CustomRunner)
        
        # Cleanup
        RunnerFactory.unregister('custom')
        assert not RunnerFactory.is_supported('custom')
    
    def test_factory_register_invalid_class_raises(self):
        """Test that registering non-BaseRunner class raises error."""
        from quantlab.strategy_lab.runner import RunnerFactory
        
        class NotARunner:
            pass
        
        with pytest.raises(TypeError):
            RunnerFactory.register('invalid', NotARunner)


class TestSingleRunner:
    """Tests for SingleRunner."""
    
    def test_single_runner_initialization(self):
        """Test SingleRunner initialization."""
        from quantlab.strategy_lab.runner import SingleRunner
        
        config = {
            'strategy_type': 'erp',
            'ts_code': '000300.SH',
            'output_dir': 'outputs/'
        }
        
        runner = SingleRunner(config)
        
        assert runner.RUNNER_TYPE == 'single'
        assert runner.config['strategy_type'] == 'erp'
    
    def test_single_runner_config_lazy_loading(self):
        """Test that config is lazily loaded."""
        from quantlab.strategy_lab.runner import SingleRunner
        
        runner = SingleRunner({'output_dir': 'outputs/'})
        
        # Config should be loaded on first access
        assert runner._config is None
        _ = runner.config
        assert runner._config is not None
    
    @patch('quantlab.strategy_lab.runner.run_single.SingleRunner._load_price_data')
    @patch('quantlab.strategy_lab.runner.run_single.SingleRunner._create_strategy')
    def test_single_runner_run_with_mock(self, mock_create_strategy, mock_load_data):
        """Test SingleRunner.run() with mocked dependencies."""
        from quantlab.strategy_lab.runner import SingleRunner, RunStatus
        
        # Setup mocks
        mock_price_data = pd.DataFrame({
            'close': [100, 101, 102, 103, 104],
            'open': [99, 100, 101, 102, 103],
            'high': [101, 102, 103, 104, 105],
            'low': [98, 99, 100, 101, 102],
        }, index=pd.date_range('2020-01-01', periods=5))
        mock_load_data.return_value = mock_price_data
        
        # Mock strategy and backtest result
        mock_strategy = MagicMock()
        mock_backtest_result = MagicMock()
        mock_backtest_result.total_return = 10.5
        mock_backtest_result.annual_return = 8.2
        mock_backtest_result.volatility = 15.0
        mock_backtest_result.sharpe_ratio = 0.55
        mock_backtest_result.max_drawdown = -12.0
        mock_backtest_result.win_rate = 55.0
        mock_backtest_result.total_trades = 10
        mock_backtest_result.trigger_counts = {'signal': 5}
        mock_backtest_result.equity_curve = None
        mock_backtest_result.trades = []
        
        mock_strategy.run_backtest.return_value = mock_backtest_result
        mock_create_strategy.return_value = mock_strategy
        
        # Run
        config = {
            'strategy_type': 'erp',
            'output_dir': 'outputs/tests/',
            'start_date': '2020-01-01',
        }
        runner = SingleRunner(config)
        result = runner.run()
        
        # Verify
        assert result.status == RunStatus.SUCCESS
        assert result.metrics['total_return'] == 10.5
        assert result.metrics['sharpe_ratio'] == 0.55


class TestBatchRunner:
    """Tests for BatchRunner."""
    
    def test_batch_runner_initialization(self):
        """Test BatchRunner initialization."""
        from quantlab.strategy_lab.runner import BatchRunner
        
        config = {
            'strategies': [
                {'name': 'ERP', 'type': 'erp'},
                {'name': 'MA50', 'type': 'ma50'},
            ],
            'output_dir': 'outputs/'
        }
        
        runner = BatchRunner(config)
        
        assert runner.RUNNER_TYPE == 'batch'
        assert len(runner.config['strategies']) == 2


class TestRobustnessRunner:
    """Tests for RobustnessRunner."""
    
    def test_robustness_runner_initialization(self):
        """Test RobustnessRunner initialization."""
        from quantlab.strategy_lab.runner import RobustnessRunner
        
        config = {
            'strategy_type': 'erp',
            'strategy_params': {'buy_threshold': 0.03},
            'output_dir': 'outputs/'
        }
        
        runner = RobustnessRunner(config)
        
        assert runner.RUNNER_TYPE == 'robustness'
    
    def test_robustness_test_result_is_robust(self):
        """Test RobustnessTestResult.is_robust() method."""
        from quantlab.strategy_lab.runner import RobustnessTestResult
        
        # Robust case
        result = RobustnessTestResult(
            in_sample_return=20.0,
            out_sample_return=15.0,
            is_oos_ratio=0.75,
            param_perturbation_mean=18.0,
            param_perturbation_std=5.0,
        )
        assert result.is_robust()
        
        # Not robust - negative OOS return
        result2 = RobustnessTestResult(
            in_sample_return=20.0,
            out_sample_return=-5.0,
        )
        assert not result2.is_robust()


class TestMultiIndexTimingRunner:
    """Tests for MultiIndexTimingRunner."""
    
    def test_multi_index_timing_runner_initialization(self):
        """Test MultiIndexTimingRunner initialization."""
        from quantlab.strategy_lab.runner import MultiIndexTimingRunner
        
        config = {
            'mode': 'backtest',
            'prediction_window': 5,
            'output_dir': 'outputs/'
        }
        
        runner = MultiIndexTimingRunner(config)
        
        assert runner.RUNNER_TYPE == 'multi_index_timing'
        assert runner.config['mode'] == 'backtest'
        assert runner.config['prediction_window'] == 5


class TestFactorCombinationRunner:
    """Tests for FactorCombinationRunner."""
    
    def test_factor_combination_runner_initialization(self):
        """Test FactorCombinationRunner initialization."""
        from quantlab.strategy_lab.runner import FactorCombinationRunner
        
        config = {
            'config_path': 'configs/factor_combination/config.yaml',
            'output_dir': 'outputs/'
        }
        
        runner = FactorCombinationRunner(config)
        
        assert runner.RUNNER_TYPE == 'factor_combination'


class TestComparisonRunner:
    """Tests for ComparisonRunner."""
    
    def test_comparison_runner_initialization(self):
        """Test ComparisonRunner initialization."""
        from quantlab.strategy_lab.runner import ComparisonRunner
        
        config = {
            'experiments': [
                {'name': 'Exp1', 'type': 'single', 'config': {}},
                {'name': 'Exp2', 'type': 'single', 'config': {}},
            ],
            'output_dir': 'outputs/'
        }
        
        runner = ComparisonRunner(config)
        
        assert runner.RUNNER_TYPE == 'comparison'
        assert len(runner.config['experiments']) == 2
    
    def test_comparison_runner_with_result_paths(self):
        """Test ComparisonRunner with result_paths config."""
        from quantlab.strategy_lab.runner import ComparisonRunner
        
        config = {
            'result_paths': [
                'outputs/exp1/metrics.json',
                'outputs/exp2/metrics.json',
            ],
            'output_dir': 'outputs/'
        }
        
        runner = ComparisonRunner(config)
        
        assert runner.RUNNER_TYPE == 'comparison'
        assert len(runner.config['result_paths']) == 2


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
        assert RunStatus is not None
        assert RunnerFactory is not None
        assert SingleRunner is not None
        assert BatchRunner is not None
        assert RobustnessRunner is not None
        assert MultiIndexTimingRunner is not None
        assert FactorCombinationRunner is not None
        assert ComparisonRunner is not None
    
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
    
    def test_all_runners_have_runner_type(self):
        """Test that all runners have RUNNER_TYPE attribute."""
        from quantlab.strategy_lab.runner import (
            SingleRunner,
            BatchRunner,
            RobustnessRunner,
            MultiIndexTimingRunner,
            FactorCombinationRunner,
            ComparisonRunner,
        )
        
        assert SingleRunner.RUNNER_TYPE == 'single'
        assert BatchRunner.RUNNER_TYPE == 'batch'
        assert RobustnessRunner.RUNNER_TYPE == 'robustness'
        assert MultiIndexTimingRunner.RUNNER_TYPE == 'multi_index_timing'
        assert FactorCombinationRunner.RUNNER_TYPE == 'factor_combination'
        assert ComparisonRunner.RUNNER_TYPE == 'comparison'
