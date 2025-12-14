# -*- coding: utf-8 -*-
"""
Single Strategy Runner - Inherits from BaseRunner.

Provides a unified interface for running single strategy backtests.
Wraps the existing run_single functionality with BaseRunner interface.

Requirements: 6.1, 6.2
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Union

import pandas as pd

from .base_runner import BaseRunner, RunResult, RunStatus, RunnerError
from ..core.logging import get_logger

logger = get_logger('runner.run_single')


__all__ = [
    'SingleRunner',
]


class SingleRunner(BaseRunner):
    """Single strategy runner.
    
    Runs a single strategy backtest using the unified BaseRunner interface.
    
    Configuration Options
    ---------------------
    strategy_type : str
        Strategy type: 'erp', 'ma50', 'combined', or 'custom'
    ts_code : str
        Index code (default: '000300.SH')
    start_date : str
        Start date (default: '2007-01-01')
    end_date : str, optional
        End date
    data_dir : str
        Data directory path
    initial_capital : float
        Initial capital (default: 1000000.0)
    commission : float
        Commission rate (default: 0.001)
    rebalance_freq : str
        Rebalance frequency: 'daily', 'weekly', 'monthly'
    
    Strategy-specific options (for 'erp'):
    buy_threshold : float
        Buy threshold for ERP strategy
    sell_threshold : float
        Sell threshold for ERP strategy
    
    Examples
    --------
    >>> config = {
    ...     'strategy_type': 'erp',
    ...     'ts_code': '000300.SH',
    ...     'start_date': '2020-01-01',
    ...     'output_dir': 'outputs/'
    ... }
    >>> runner = SingleRunner(config)
    >>> result = runner.run()
    >>> print(result.metrics)
    """
    
    RUNNER_TYPE = "single"
    
    def __init__(self, config: Union[str, dict]):
        """Initialize the single runner.
        
        Parameters
        ----------
        config : Union[str, dict]
            Configuration path or dictionary.
        """
        super().__init__(config)
        self._strategy = None
        self._price_data = None
    
    def run(self) -> RunResult:
        """Execute a single strategy backtest.
        
        Returns
        -------
        RunResult
            The run result containing metrics, output path, and status.
        """
        start_time = self._log_run_start()
        
        try:
            # Create output directory
            output_dir = self._create_output_dir()
            
            # Load price data
            price_data = self._load_price_data()
            
            # Create strategy
            strategy = self._create_strategy()
            
            # Run backtest
            backtest_result = self._run_backtest(strategy, price_data)
            
            # Extract metrics
            metrics = self._extract_metrics(backtest_result)
            
            # Save results
            artifacts = self._save_backtest_results(
                backtest_result, output_dir, metrics
            )
            
            end_time = self._log_run_end(start_time, RunStatus.SUCCESS)
            
            return self._create_run_result(
                status=RunStatus.SUCCESS,
                metrics=metrics,
                output_path=str(output_dir),
                start_time=start_time,
                end_time=end_time,
                artifacts=artifacts,
            )
            
        except Exception as e:
            logger.error(f"Single runner failed: {e}")
            end_time = self._log_run_end(start_time, RunStatus.FAILED, str(e))
            return self._create_run_result(
                status=RunStatus.FAILED,
                error_message=str(e),
                start_time=start_time,
                end_time=end_time,
            )
    
    def _load_price_data(self) -> pd.DataFrame:
        """Load price data for the backtest.
        
        Returns
        -------
        pd.DataFrame
            Price data with OHLCV columns.
        """
        from ..core.bootstrap import bootstrap_runtime
        
        GLOBAL_CONFIG = bootstrap_runtime()
        default_data_dir = GLOBAL_CONFIG.get('data_root', 'data')
        
        ts_code = self.config.get('ts_code', '000300.SH')
        start_date = self.config.get('start_date', '2007-01-01')
        end_date = self.config.get('end_date')
        data_dir = self.config.get('data_dir', default_data_dir)
        
        # Try database first
        try:
            from ..data.db_kdata_loader import DbKDataLoader
            with DbKDataLoader() as loader:
                return loader.load_index_daily(ts_code, start_date, end_date)
        except (ImportError, Exception) as e:
            logger.warning(f"Database load failed: {e}, trying CSV")
        
        # Fall back to CSV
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
        """Create the strategy based on configuration.
        
        Returns
        -------
        TimingStrategy
            The configured strategy instance.
        """
        from ..strategies.timing_strategy import TimingStrategy
        from ..core.bootstrap import bootstrap_runtime
        
        GLOBAL_CONFIG = bootstrap_runtime()
        default_data_dir = GLOBAL_CONFIG.get('data_root', 'data')
        data_dir = self.config.get('data_dir', default_data_dir)
        
        strategy_type = self.config.get('strategy_type', 'erp')
        ts_code = self.config.get('ts_code', '000300.SH')
        
        # Map index code to name
        index_map = {
            '000300.SH': 'HS300',
            '000905.SH': 'ZZ500',
            '399006.SZ': 'CYB',
        }
        index_name = index_map.get(ts_code, 'HS300')
        
        if strategy_type == 'erp':
            return self._create_erp_strategy(data_dir, index_name)
        elif strategy_type == 'ma50':
            return self._create_ma50_strategy(data_dir)
        elif strategy_type == 'combined':
            return self._create_combined_strategy(data_dir, index_name)
        elif strategy_type == 'custom':
            return self._create_custom_strategy()
        else:
            raise RunnerError(
                self.RUNNER_TYPE,
                f"Unknown strategy type: {strategy_type}"
            )
    
    def _create_erp_strategy(self, data_dir: str, index_name: str):
        """Create ERP strategy."""
        from ..strategies.timing_strategy import TimingStrategy
        from ..components.signals.sg_indicator import SG_ERP
        
        buy_threshold = self.config.get('buy_threshold', 0.03)
        sell_threshold = self.config.get('sell_threshold', 0.01)
        
        signal = SG_ERP(
            indicator_file=f'{data_dir}/monthly/valuation.csv',
            column=f'{index_name}_ERP',
            buy_threshold=buy_threshold,
            sell_threshold=sell_threshold
        )
        
        return TimingStrategy(
            name=f'ERP_Strategy_{index_name}',
            signal=signal
        )
    
    def _create_ma50_strategy(self, data_dir: str):
        """Create MA50 strategy."""
        from ..strategies.timing_strategy import TimingStrategy
        from ..components.signals.sg_indicator import SG_MA50
        
        buy_threshold = self.config.get('buy_threshold', 0.15)
        sell_threshold = self.config.get('sell_threshold', 0.85)
        
        signal = SG_MA50(
            indicator_file=f'{data_dir}/weekly/market_breadth.csv',
            column='Above_MA50_Ratio',
            buy_threshold=buy_threshold,
            sell_threshold=sell_threshold
        )
        
        return TimingStrategy(
            name='MA50_Strategy',
            signal=signal
        )
    
    def _create_combined_strategy(self, data_dir: str, index_name: str):
        """Create combined ERP + MA50 strategy."""
        from ..strategies.timing_strategy import TimingStrategy
        from ..components.environments.ev_indicator import EV_ERP
        from ..components.conditions.cn_indicator import CN_MA50
        from ..components.signals.sg_indicator import SG_ERP, SG_MA50
        from ..components.signals.sg_composite import SG_And
        from ..components.stoploss.st_indicator import ST_MA50
        
        environment = EV_ERP(
            indicator_file=f'{data_dir}/monthly/valuation.csv',
            column=f'{index_name}_ERP',
            threshold=0.02
        )
        
        condition = CN_MA50(
            indicator_file=f'{data_dir}/weekly/market_breadth.csv',
            column='Above_MA50_Ratio',
            low_threshold=0.15,
            high_threshold=0.85
        )
        
        sg_erp = SG_ERP(
            indicator_file=f'{data_dir}/monthly/valuation.csv',
            column=f'{index_name}_ERP',
            buy_threshold=0.03,
            sell_threshold=0.01
        )
        sg_ma50 = SG_MA50(
            indicator_file=f'{data_dir}/weekly/market_breadth.csv',
            column='Above_MA50_Ratio',
            buy_threshold=0.20,
            sell_threshold=0.80
        )
        signal = SG_And(sg_erp, sg_ma50)
        
        stoploss = ST_MA50(
            indicator_file=f'{data_dir}/weekly/market_breadth.csv',
            column='Above_MA50_Ratio',
            threshold=0.90
        )
        
        return TimingStrategy(
            name='ERP_MA50_Combined',
            environment=environment,
            condition=condition,
            signal=signal,
            stoploss=stoploss
        )
    
    def _create_custom_strategy(self):
        """Create custom strategy from config."""
        # Custom strategy creation from config
        # This would parse strategy components from config
        raise RunnerError(
            self.RUNNER_TYPE,
            "Custom strategy creation not yet implemented"
        )
    
    def _run_backtest(self, strategy, price_data: pd.DataFrame):
        """Run the backtest.
        
        Parameters
        ----------
        strategy : TimingStrategy
            The strategy to backtest.
        price_data : pd.DataFrame
            Price data.
        
        Returns
        -------
        BacktestResult
            The backtest result.
        """
        start_date = self.config.get('start_date', '2007-01-01')
        end_date = self.config.get('end_date')
        initial_capital = self.config.get('initial_capital', 1000000.0)
        commission = self.config.get('commission', 0.001)
        rebalance_freq = self.config.get('rebalance_freq', 'daily')
        
        return strategy.run_backtest(
            price_data=price_data,
            start_date=start_date,
            end_date=end_date,
            initial_capital=initial_capital,
            commission=commission,
            rebalance_freq=rebalance_freq
        )
    
    def _extract_metrics(self, backtest_result) -> Dict[str, Any]:
        """Extract metrics from backtest result.
        
        Parameters
        ----------
        backtest_result : BacktestResult
            The backtest result.
        
        Returns
        -------
        Dict[str, Any]
            Extracted metrics.
        """
        return {
            'total_return': backtest_result.total_return,
            'annual_return': backtest_result.annual_return,
            'volatility': backtest_result.volatility,
            'sharpe_ratio': backtest_result.sharpe_ratio,
            'max_drawdown': backtest_result.max_drawdown,
            'win_rate': backtest_result.win_rate,
            'total_trades': backtest_result.total_trades,
            'trigger_counts': backtest_result.trigger_counts,
        }
    
    def _save_backtest_results(
        self,
        backtest_result,
        output_dir: Path,
        metrics: Dict[str, Any]
    ) -> Dict[str, str]:
        """Save backtest results to files.
        
        Parameters
        ----------
        backtest_result : BacktestResult
            The backtest result.
        output_dir : Path
            Output directory.
        metrics : Dict[str, Any]
            Extracted metrics.
        
        Returns
        -------
        Dict[str, str]
            Paths to saved artifacts.
        """
        artifacts = {}
        
        # Save metrics
        metrics_path = self._save_results(
            metrics,
            output_dir / 'metrics.json',
            format='json'
        )
        artifacts['metrics'] = metrics_path
        
        # Save equity curve if available
        if hasattr(backtest_result, 'equity_curve') and backtest_result.equity_curve is not None:
            equity_path = output_dir / 'equity_curve.csv'
            backtest_result.equity_curve.to_csv(equity_path)
            artifacts['equity_curve'] = str(equity_path)
        
        # Save trades if available
        if hasattr(backtest_result, 'trades') and backtest_result.trades:
            trades_data = [
                {
                    'date': str(t.date),
                    'action': t.action,
                    'price': t.price,
                    'trigger': t.trigger,
                }
                for t in backtest_result.trades
            ]
            trades_path = self._save_results(
                trades_data,
                output_dir / 'trades.json',
                format='json'
            )
            artifacts['trades'] = trades_path
        
        return artifacts
