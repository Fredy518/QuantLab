# -*- coding: utf-8 -*-
"""
Robustness Testing Runner - Inherits from BaseRunner.

Provides a unified interface for running robustness tests.
Wraps the existing run_robustness functionality with BaseRunner interface.

Requirements: 6.1, 6.2
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

from .base_runner import BaseRunner, RunResult, RunStatus, RunnerError
from ..core.logging import get_logger

logger = get_logger('runner.run_robustness')


__all__ = [
    'RobustnessRunner',
    'RobustnessTestResult',
]


@dataclass
class RobustnessTestResult:
    """Robustness test result container."""
    
    # Sample split results
    in_sample_return: float = 0.0
    in_sample_sharpe: float = 0.0
    out_sample_return: float = 0.0
    out_sample_sharpe: float = 0.0
    is_oos_ratio: float = 0.0
    
    # Parameter perturbation results
    param_perturbation_mean: float = 0.0
    param_perturbation_std: float = 0.0
    param_perturbation_min: float = 0.0
    param_perturbation_max: float = 0.0
    
    # Cost sensitivity
    cost_sensitivity: Dict[float, float] = field(default_factory=dict)
    
    # Details
    details: Dict[str, Any] = field(default_factory=dict)
    
    def is_robust(self) -> bool:
        """Check if strategy is robust."""
        if self.out_sample_return <= 0:
            return False
        if self.is_oos_ratio < 0.5:
            return False
        if self.param_perturbation_mean > 0:
            if self.param_perturbation_std / self.param_perturbation_mean > 0.5:
                return False
        return True
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'in_sample_return': self.in_sample_return,
            'in_sample_sharpe': self.in_sample_sharpe,
            'out_sample_return': self.out_sample_return,
            'out_sample_sharpe': self.out_sample_sharpe,
            'is_oos_ratio': self.is_oos_ratio,
            'param_perturbation_mean': self.param_perturbation_mean,
            'param_perturbation_std': self.param_perturbation_std,
            'param_perturbation_min': self.param_perturbation_min,
            'param_perturbation_max': self.param_perturbation_max,
            'cost_sensitivity': self.cost_sensitivity,
            'is_robust': self.is_robust(),
        }


class RobustnessRunner(BaseRunner):
    """Robustness testing runner.
    
    Runs robustness tests for strategies using the unified BaseRunner interface.
    
    Tests include:
    - Sample split (in-sample / out-of-sample)
    - Parameter perturbation
    - Cost sensitivity analysis
    
    Configuration Options
    ---------------------
    strategy_type : str
        Strategy type: 'erp', 'ma50', etc.
    strategy_params : Dict
        Base strategy parameters
    ts_code : str
        Index code (default: '000300.SH')
    start_date : str
        Start date
    end_date : str, optional
        End date
    split_ratio : float
        Sample split ratio (default: 0.7)
    perturbation_pct : float
        Parameter perturbation percentage (default: 0.1)
    n_perturbation_samples : int
        Number of perturbation samples (default: 20)
    cost_levels : List[float]
        Cost levels to test
    
    Examples
    --------
    >>> config = {
    ...     'strategy_type': 'erp',
    ...     'strategy_params': {'buy_threshold': 0.03, 'sell_threshold': 0.01},
    ...     'ts_code': '000300.SH',
    ...     'output_dir': 'outputs/'
    ... }
    >>> runner = RobustnessRunner(config)
    >>> result = runner.run()
    """
    
    RUNNER_TYPE = "robustness"
    
    def __init__(self, config: Union[str, dict]):
        """Initialize the robustness runner."""
        super().__init__(config)
        self._price_data = None
        self._robustness_result = RobustnessTestResult()
    
    def run(self) -> RunResult:
        """Execute robustness tests.
        
        Returns
        -------
        RunResult
            The run result containing robustness metrics.
        """
        start_time = self._log_run_start()
        
        try:
            # Create output directory
            output_dir = self._create_output_dir()
            
            # Load price data
            self._price_data = self._load_price_data()
            
            # Create base strategy
            strategy = self._create_strategy()
            
            # Run sample split test
            logger.info("Running sample split test...")
            self._run_sample_split_test(strategy)
            
            # Run parameter perturbation test
            if self.config.get('run_perturbation', True):
                logger.info("Running parameter perturbation test...")
                self._run_parameter_perturbation()
            
            # Run cost sensitivity test
            logger.info("Running cost sensitivity test...")
            self._run_cost_sensitivity(strategy)
            
            # Aggregate metrics
            metrics = self._robustness_result.to_dict()
            
            # Save results
            artifacts = self._save_robustness_results(output_dir)
            
            # Determine status based on robustness
            status = RunStatus.SUCCESS
            
            end_time = self._log_run_end(start_time, status)
            
            return self._create_run_result(
                status=status,
                metrics=metrics,
                output_path=str(output_dir),
                start_time=start_time,
                end_time=end_time,
                artifacts=artifacts,
            )
            
        except Exception as e:
            logger.error(f"Robustness runner failed: {e}")
            end_time = self._log_run_end(start_time, RunStatus.FAILED, str(e))
            return self._create_run_result(
                status=RunStatus.FAILED,
                error_message=str(e),
                start_time=start_time,
                end_time=end_time,
            )
    
    def _load_price_data(self) -> pd.DataFrame:
        """Load price data."""
        from ..core.bootstrap import bootstrap_runtime
        
        GLOBAL_CONFIG = bootstrap_runtime()
        default_data_dir = GLOBAL_CONFIG.get('data_root', 'data')
        
        ts_code = self.config.get('ts_code', '000300.SH')
        start_date = self.config.get('start_date', '2007-01-01')
        end_date = self.config.get('end_date')
        data_dir = self.config.get('data_dir', default_data_dir)
        
        try:
            from ..data.db_kdata_loader import DbKDataLoader
            with DbKDataLoader() as loader:
                return loader.load_index_daily(ts_code, start_date, end_date)
        except (ImportError, Exception) as e:
            logger.warning(f"Database load failed: {e}, trying CSV")
        
        csv_path = Path(data_dir) / 'index_price.csv'
        if csv_path.exists():
            df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
            df = df[df.index >= start_date]
            if end_date:
                df = df[df.index <= end_date]
            return df
        
        raise RunnerError(
            self.RUNNER_TYPE,
            f"No price data found for {ts_code}"
        )
    
    def _create_strategy(self):
        """Create strategy from config."""
        from ..strategies.timing_strategy import TimingStrategy
        from ..components.signals.sg_indicator import SG_ERP
        from ..core.bootstrap import bootstrap_runtime
        
        GLOBAL_CONFIG = bootstrap_runtime()
        default_data_dir = GLOBAL_CONFIG.get('data_root', 'data')
        data_dir = self.config.get('data_dir', default_data_dir)
        
        strategy_type = self.config.get('strategy_type', 'erp')
        params = self.config.get('strategy_params', {})
        
        ts_code = self.config.get('ts_code', '000300.SH')
        index_map = {
            '000300.SH': 'HS300',
            '000905.SH': 'ZZ500',
            '399006.SZ': 'CYB',
        }
        index_name = index_map.get(ts_code, 'HS300')
        
        if strategy_type == 'erp':
            signal = SG_ERP(
                indicator_file=f'{data_dir}/monthly/valuation.csv',
                column=f'{index_name}_ERP',
                buy_threshold=params.get('buy_threshold', 0.03),
                sell_threshold=params.get('sell_threshold', 0.01)
            )
            return TimingStrategy(name='ERP_Strategy', signal=signal)
        
        raise RunnerError(
            self.RUNNER_TYPE,
            f"Unknown strategy type: {strategy_type}"
        )
    
    def _create_strategy_with_params(self, params: Dict[str, float]):
        """Create strategy with specific parameters."""
        from ..strategies.timing_strategy import TimingStrategy
        from ..components.signals.sg_indicator import SG_ERP
        from ..core.bootstrap import bootstrap_runtime
        
        GLOBAL_CONFIG = bootstrap_runtime()
        default_data_dir = GLOBAL_CONFIG.get('data_root', 'data')
        data_dir = self.config.get('data_dir', default_data_dir)
        
        ts_code = self.config.get('ts_code', '000300.SH')
        index_map = {
            '000300.SH': 'HS300',
            '000905.SH': 'ZZ500',
            '399006.SZ': 'CYB',
        }
        index_name = index_map.get(ts_code, 'HS300')
        
        signal = SG_ERP(
            indicator_file=f'{data_dir}/monthly/valuation.csv',
            column=f'{index_name}_ERP',
            buy_threshold=params.get('buy_threshold', 0.03),
            sell_threshold=params.get('sell_threshold', 0.01)
        )
        return TimingStrategy(name='ERP_Strategy', signal=signal)
    
    def _run_sample_split_test(self, strategy) -> None:
        """Run sample split test."""
        split_ratio = self.config.get('split_ratio', 0.7)
        min_samples = self.config.get('min_samples', 10)
        
        data = self._price_data.copy()
        n = len(data)
        
        if n < min_samples * 2:
            logger.warning(f"Insufficient data for sample split: {n} samples")
            return
        
        split_idx = int(n * split_ratio)
        split_idx = max(split_idx, min_samples)
        split_idx = min(split_idx, n - min_samples)
        
        # In-sample backtest
        in_sample_data = data.iloc[:split_idx]
        in_sample_result = strategy.run_backtest(
            price_data=in_sample_data,
            start_date=str(in_sample_data.index[0].date()),
            end_date=str(in_sample_data.index[-1].date())
        )
        
        # Out-of-sample backtest
        out_sample_data = data.iloc[split_idx:]
        out_sample_result = strategy.run_backtest(
            price_data=out_sample_data,
            start_date=str(out_sample_data.index[0].date()),
            end_date=str(out_sample_data.index[-1].date())
        )
        
        # Store results
        self._robustness_result.in_sample_return = in_sample_result.total_return
        self._robustness_result.in_sample_sharpe = in_sample_result.sharpe_ratio
        self._robustness_result.out_sample_return = out_sample_result.total_return
        self._robustness_result.out_sample_sharpe = out_sample_result.sharpe_ratio
        
        if self._robustness_result.in_sample_return > 0:
            self._robustness_result.is_oos_ratio = (
                self._robustness_result.out_sample_return /
                self._robustness_result.in_sample_return
            )
        
        logger.info(
            f"Sample split: IS={self._robustness_result.in_sample_return:.2f}%, "
            f"OOS={self._robustness_result.out_sample_return:.2f}%"
        )
    
    def _run_parameter_perturbation(self) -> None:
        """Run parameter perturbation test."""
        base_params = self.config.get('strategy_params', {
            'buy_threshold': 0.03,
            'sell_threshold': 0.01
        })
        perturbation_pct = self.config.get('perturbation_pct', 0.1)
        n_samples = self.config.get('n_perturbation_samples', 20)
        
        returns = []
        
        for _ in range(n_samples):
            # Generate perturbed parameters
            perturbed_params = {}
            for k, v in base_params.items():
                low = v * (1 - perturbation_pct)
                high = v * (1 + perturbation_pct)
                perturbed_params[k] = np.random.uniform(low, high)
            
            try:
                strategy = self._create_strategy_with_params(perturbed_params)
                result = strategy.run_backtest(
                    price_data=self._price_data,
                    start_date=self.config.get('start_date', '2007-01-01'),
                    end_date=self.config.get('end_date')
                )
                returns.append(result.total_return)
            except Exception as e:
                logger.warning(f"Perturbation failed: {e}")
        
        if returns:
            self._robustness_result.param_perturbation_mean = np.mean(returns)
            self._robustness_result.param_perturbation_std = np.std(returns)
            self._robustness_result.param_perturbation_min = np.min(returns)
            self._robustness_result.param_perturbation_max = np.max(returns)
            
            logger.info(
                f"Perturbation: mean={self._robustness_result.param_perturbation_mean:.2f}%, "
                f"std={self._robustness_result.param_perturbation_std:.2f}%"
            )
    
    def _run_cost_sensitivity(self, strategy) -> None:
        """Run cost sensitivity analysis."""
        cost_levels = self.config.get('cost_levels', [0.0, 0.001, 0.002, 0.003, 0.005])
        
        for cost in cost_levels:
            result = strategy.run_backtest(
                price_data=self._price_data,
                start_date=self.config.get('start_date', '2007-01-01'),
                end_date=self.config.get('end_date'),
                commission=cost
            )
            self._robustness_result.cost_sensitivity[cost] = result.total_return
            logger.info(f"Cost {cost*100:.2f}%: {result.total_return:.2f}%")
    
    def _save_robustness_results(self, output_dir: Path) -> Dict[str, str]:
        """Save robustness test results."""
        artifacts = {}
        
        # Save summary
        summary_path = self._save_results(
            self._robustness_result.to_dict(),
            output_dir / 'robustness_summary.json',
            format='json'
        )
        artifacts['summary'] = summary_path
        
        # Save detailed report
        report = self._generate_report()
        report_path = output_dir / 'robustness_report.txt'
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report)
        artifacts['report'] = str(report_path)
        
        return artifacts
    
    def _generate_report(self) -> str:
        """Generate robustness report."""
        r = self._robustness_result
        lines = [
            "=" * 60,
            "Robustness Test Report",
            "=" * 60,
            "",
            "1. Sample Split Test",
            f"   In-Sample Return:    {r.in_sample_return:>10.2f}%",
            f"   In-Sample Sharpe:    {r.in_sample_sharpe:>10.2f}",
            f"   Out-Sample Return:   {r.out_sample_return:>10.2f}%",
            f"   Out-Sample Sharpe:   {r.out_sample_sharpe:>10.2f}",
            f"   OOS/IS Ratio:        {r.is_oos_ratio:>10.2f}",
            "",
            "2. Parameter Perturbation Test",
            f"   Mean Return:         {r.param_perturbation_mean:>10.2f}%",
            f"   Std Return:          {r.param_perturbation_std:>10.2f}%",
            f"   Range:               [{r.param_perturbation_min:.2f}%, {r.param_perturbation_max:.2f}%]",
            "",
            "3. Cost Sensitivity",
        ]
        
        for cost, ret in sorted(r.cost_sensitivity.items()):
            lines.append(f"   Cost {cost*100:.2f}%:          {ret:>10.2f}%")
        
        lines.extend([
            "",
            "=" * 60,
            f"Overall Assessment: {'✅ ROBUST' if r.is_robust() else '❌ NOT ROBUST'}",
            "=" * 60,
        ])
        
        return "\n".join(lines)
