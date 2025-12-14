# -*- coding: utf-8 -*-
"""
Runner Utilities

Common utility functions used by runners.
"""

from pathlib import Path
from typing import Optional

import pandas as pd

from ..core.logging import get_logger

logger = get_logger('runner.utils')


__all__ = [
    'load_price_data',
]


def load_price_data(
    ts_code: str = '000300.SH',
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None,
    data_dir: str = 'data'
) -> pd.DataFrame:
    """
    Load price data for backtesting.
    
    Tries to load from database first, falls back to CSV file.
    
    Parameters
    ----------
    ts_code : str
        Index code (default: '000300.SH')
    start_date : str
        Start date (default: '2007-01-01')
    end_date : str, optional
        End date
    data_dir : str
        Data directory path
    
    Returns
    -------
    pd.DataFrame
        Price data with OHLCV columns
    
    Raises
    ------
    FileNotFoundError
        If no price data is found
    """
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
    
    raise FileNotFoundError(f"No price data found for {ts_code}")


def run_cost_sensitivity(
    strategy,
    price_data: pd.DataFrame,
    cost_levels: list = None,
    start_date: str = '2007-01-01',
    end_date: str = None
) -> dict:
    """
    Run cost sensitivity analysis.
    
    Parameters
    ----------
    strategy : TimingStrategy
        Strategy instance
    price_data : pd.DataFrame
        Price data
    cost_levels : list, optional
        Cost levels to test
    start_date : str
        Start date
    end_date : str, optional
        End date
    
    Returns
    -------
    dict
        {cost_level: return}
    """
    if cost_levels is None:
        cost_levels = [0.0, 0.001, 0.002, 0.003, 0.005]
    
    results = {}
    for cost in cost_levels:
        result = strategy.run_backtest(
            price_data=price_data,
            start_date=start_date,
            end_date=end_date,
            commission=cost
        )
        results[cost] = result.total_return
    
    return results


def run_parameter_perturbation(
    strategy_factory,
    base_params: dict,
    perturbation_pct: float = 0.1,
    n_samples: int = 20,
    price_data: pd.DataFrame = None,
    start_date: str = '2007-01-01',
    end_date: str = None
) -> list:
    """
    Run parameter perturbation test.
    
    Parameters
    ----------
    strategy_factory : callable
        Strategy factory function
    base_params : dict
        Base parameters
    perturbation_pct : float
        Perturbation percentage
    n_samples : int
        Number of samples
    price_data : pd.DataFrame
        Price data
    start_date : str
        Start date
    end_date : str, optional
        End date
    
    Returns
    -------
    list
        List of returns for each perturbation
    """
    import numpy as np
    
    returns = []
    
    for _ in range(n_samples):
        # Generate perturbed parameters
        perturbed_params = {}
        for k, v in base_params.items():
            low = v * (1 - perturbation_pct)
            high = v * (1 + perturbation_pct)
            perturbed_params[k] = np.random.uniform(low, high)
        
        try:
            strategy = strategy_factory(perturbed_params)
            result = strategy.run_backtest(
                price_data=price_data,
                start_date=start_date,
                end_date=end_date
            )
            returns.append(result.total_return)
        except Exception as e:
            logger.warning(f"Perturbation failed: {e}")
    
    return returns
