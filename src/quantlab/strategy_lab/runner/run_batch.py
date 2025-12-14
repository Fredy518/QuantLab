# -*- coding: utf-8 -*-
"""
Batch Strategy Runner - Inherits from BaseRunner.

Provides a unified interface for running batch strategy backtests.
Wraps the existing run_batch functionality with BaseRunner interface.

Requirements: 6.1, 6.2
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import pandas as pd

from .base_runner import BaseRunner, RunResult, RunStatus, RunnerError
from ..core.logging import get_logger

logger = get_logger('runner.run_batch')


__all__ = [
    'BatchRunner',
]


class BatchRunner(BaseRunner):
    """Batch strategy runner.
    
    Runs multiple strategy backtests in batch using the unified BaseRunner interface.
    
    Configuration Options
    ---------------------
    strategies : List[Dict]
        List of strategy configurations, each containing:
        - name: Strategy name
        - type: Strategy type ('erp', 'ma50', etc.)
        - params: Strategy-specific parameters
    ts_code : str
        Index code (default: '000300.SH')
    start_date : str
        Start date (default: '2007-01-01')
    end_date : str, optional
        End date
    data_dir : str
        Data directory path
    output_format : str
        Output format: 'csv' or 'json' (default: 'csv')
    
    Examples
    --------
    >>> config = {
    ...     'strategies': [
    ...         {'name': 'ERP_Low', 'type': 'erp', 'params': {'buy_threshold': 0.02}},
    ...         {'name': 'ERP_High', 'type': 'erp', 'params': {'buy_threshold': 0.04}},
    ...     ],
    ...     'ts_code': '000300.SH',
    ...     'output_dir': 'outputs/'
    ... }
    >>> runner = BatchRunner(config)
    >>> result = runner.run()
    """
    
    RUNNER_TYPE = "batch"
    
    def __init__(self, config: Union[str, dict]):
        """Initialize the batch runner.
        
        Parameters
        ----------
        config : Union[str, dict]
            Configuration path or dictionary.
        """
        super().__init__(config)
        self._price_data = None
        self._results: List[Dict[str, Any]] = []
    
    def run(self) -> RunResult:
        """Execute batch strategy backtests.
        
        Returns
        -------
        RunResult
            The run result containing aggregated metrics and status.
        """
        start_time = self._log_run_start()
        
        try:
            # Create output directory
            output_dir = self._create_output_dir()
            
            # Load price data once
            self._price_data = self._load_price_data()
            
            # Get strategy configurations
            strategies_config = self.config.get('strategies', [])
            
            if not strategies_config:
                raise RunnerError(
                    self.RUNNER_TYPE,
                    "No strategies configured for batch run"
                )
            
            # Run each strategy
            successful = 0
            failed = 0
            
            for i, strategy_config in enumerate(strategies_config):
                strategy_name = strategy_config.get('name', f'Strategy_{i}')
                logger.info(f"[{i+1}/{len(strategies_config)}] Running {strategy_name}...")
                
                try:
                    result = self._run_single_strategy(strategy_config)
                    self._results.append({
                        'strategy_name': strategy_name,
                        'status': 'success',
                        **result
                    })
                    successful += 1
                    logger.info(
                        f"  -> Return: {result['total_return']:.2f}%, "
                        f"Sharpe: {result['sharpe_ratio']:.2f}"
                    )
                except Exception as e:
                    logger.error(f"  -> Error: {e}")
                    self._results.append({
                        'strategy_name': strategy_name,
                        'status': 'failed',
                        'error': str(e)
                    })
                    failed += 1
            
            # Aggregate metrics
            metrics = self._aggregate_metrics(successful, failed)
            
            # Save results
            artifacts = self._save_batch_results(output_dir)
            
            # Determine final status
            if failed == 0:
                status = RunStatus.SUCCESS
            elif successful == 0:
                status = RunStatus.FAILED
            else:
                status = RunStatus.PARTIAL
            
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
            logger.error(f"Batch runner failed: {e}")
            end_time = self._log_run_end(start_time, RunStatus.FAILED, str(e))
            return self._create_run_result(
                status=RunStatus.FAILED,
                error_message=str(e),
                start_time=start_time,
                end_time=end_time,
            )
    
    def _load_price_data(self) -> pd.DataFrame:
        """Load price data for the backtest."""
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
    
    def _run_single_strategy(self, strategy_config: Dict[str, Any]) -> Dict[str, Any]:
        """Run a single strategy from the batch.
        
        Parameters
        ----------
        strategy_config : Dict[str, Any]
            Strategy configuration.
        
        Returns
        -------
        Dict[str, Any]
            Strategy results.
        """
        from ..strategies.timing_strategy import TimingStrategy
        from ..core.bootstrap import bootstrap_runtime
        
        GLOBAL_CONFIG = bootstrap_runtime()
        default_data_dir = GLOBAL_CONFIG.get('data_root', 'data')
        data_dir = self.config.get('data_dir', default_data_dir)
        
        strategy_type = strategy_config.get('type', 'erp')
        params = strategy_config.get('params', {})
        
        # Create strategy based on type
        strategy = self._create_strategy(strategy_type, params, data_dir)
        
        # Run backtest
        start_date = self.config.get('start_date', '2007-01-01')
        end_date = self.config.get('end_date')
        
        result = strategy.run_backtest(
            price_data=self._price_data,
            start_date=start_date,
            end_date=end_date
        )
        
        return {
            'total_return': result.total_return,
            'annual_return': result.annual_return,
            'volatility': result.volatility,
            'sharpe_ratio': result.sharpe_ratio,
            'max_drawdown': result.max_drawdown,
            'win_rate': result.win_rate,
            'total_trades': result.total_trades,
            'params': params,
        }
    
    def _create_strategy(
        self,
        strategy_type: str,
        params: Dict[str, Any],
        data_dir: str
    ):
        """Create a strategy instance."""
        from ..strategies.timing_strategy import TimingStrategy
        from ..components.signals.sg_indicator import SG_ERP, SG_MA50, SG_Indicator
        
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
            return TimingStrategy(name=f'ERP_{index_name}', signal=signal)
        
        elif strategy_type == 'ma50':
            signal = SG_MA50(
                indicator_file=f'{data_dir}/weekly/market_breadth.csv',
                column='Above_MA50_Ratio',
                buy_threshold=params.get('buy_threshold', 0.15),
                sell_threshold=params.get('sell_threshold', 0.85)
            )
            return TimingStrategy(name='MA50', signal=signal)
        
        elif strategy_type == 'indicator':
            signal = SG_Indicator(
                indicator_file=f"{data_dir}/{params['file_path']}",
                column=params['column'],
                buy_threshold=params['buy_threshold'],
                sell_threshold=params['sell_threshold'],
                signal_type=params.get('signal_type', 'contrarian'),
                name=f"SG_{params.get('name', 'Indicator')}"
            )
            return TimingStrategy(name=params.get('name', 'Indicator'), signal=signal)
        
        else:
            raise RunnerError(
                self.RUNNER_TYPE,
                f"Unknown strategy type: {strategy_type}"
            )
    
    def _aggregate_metrics(self, successful: int, failed: int) -> Dict[str, Any]:
        """Aggregate metrics from all strategy runs."""
        successful_results = [r for r in self._results if r.get('status') == 'success']
        
        if not successful_results:
            return {
                'total_strategies': len(self._results),
                'successful': successful,
                'failed': failed,
            }
        
        returns = [r['total_return'] for r in successful_results]
        sharpes = [r['sharpe_ratio'] for r in successful_results]
        
        # Find best strategy
        best_idx = max(range(len(successful_results)), key=lambda i: sharpes[i])
        best = successful_results[best_idx]
        
        return {
            'total_strategies': len(self._results),
            'successful': successful,
            'failed': failed,
            'avg_return': sum(returns) / len(returns),
            'avg_sharpe': sum(sharpes) / len(sharpes),
            'best_strategy': best['strategy_name'],
            'best_sharpe': best['sharpe_ratio'],
            'best_return': best['total_return'],
        }
    
    def _save_batch_results(self, output_dir: Path) -> Dict[str, str]:
        """Save batch results to files."""
        artifacts = {}
        
        # Save summary CSV
        output_format = self.config.get('output_format', 'csv')
        
        if output_format == 'csv':
            df = pd.DataFrame(self._results)
            csv_path = output_dir / 'batch_results.csv'
            df.to_csv(csv_path, index=False)
            artifacts['results'] = str(csv_path)
        else:
            json_path = output_dir / 'batch_results.json'
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(self._results, f, indent=2, ensure_ascii=False)
            artifacts['results'] = str(json_path)
        
        return artifacts
