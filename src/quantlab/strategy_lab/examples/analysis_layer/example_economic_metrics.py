# -*- coding: utf-8 -*-
"""
Example: Using EconomicMetricsCalculator

This example demonstrates how to use EconomicMetricsCalculator to compute
economic performance metrics for trading strategies.
"""

import numpy as np
import pandas as pd

from quantlab.strategy_lab.analysis import (
    EconomicMetrics,
    EconomicMetricsCalculator,
    calculate_annualized_return,
    calculate_sharpe_ratio,
    calculate_max_drawdown,
    calculate_sortino_ratio,
    calculate_calmar_ratio,
    calculate_information_ratio,
)


def create_sample_returns(n_days: int = 252, annual_return: float = 0.10):
    """Create sample daily returns."""
    np.random.seed(2025)
    
    # Daily return to achieve target annual return
    daily_return = (1 + annual_return) ** (1/252) - 1
    
    # Add volatility
    returns = np.random.randn(n_days) * 0.015 + daily_return
    
    dates = pd.date_range('2020-01-01', periods=n_days, freq='B')
    return pd.Series(returns, index=dates, name='returns')


def example_individual_metrics():
    """Calculate individual economic metrics."""
    print("=" * 60)
    print("Example 1: Individual Economic Metrics")
    print("=" * 60)
    
    # Create sample returns
    returns = create_sample_returns(n_days=504)  # 2 years
    equity_curve = (1 + returns).cumprod()
    
    print(f"Data: {len(returns)} trading days\n")
    
    # Calculate individual metrics
    ann_return = calculate_annualized_return(returns)
    sharpe = calculate_sharpe_ratio(returns, risk_free_rate=0.02)
    max_dd, max_dd_duration = calculate_max_drawdown(equity_curve)
    sortino = calculate_sortino_ratio(returns, risk_free_rate=0.02)
    calmar = calculate_calmar_ratio(returns, equity_curve)
    
    print(f"Economic Metrics:")
    print(f"  Annualized Return: {ann_return:.2%}")
    print(f"  Sharpe Ratio: {sharpe:.2f}")
    print(f"  Max Drawdown: {max_dd:.2%}")
    print(f"  Max DD Duration: {max_dd_duration} days")
    print(f"  Sortino Ratio: {sortino:.2f}")
    print(f"  Calmar Ratio: {calmar:.2f}")


def example_calculator_class():
    """Use EconomicMetricsCalculator class."""
    print("\n" + "=" * 60)
    print("Example 2: EconomicMetricsCalculator Class")
    print("=" * 60)
    
    # Create sample returns
    returns = create_sample_returns(n_days=504)
    
    # Create calculator from returns
    calculator = EconomicMetricsCalculator.from_returns(
        returns=returns,
        risk_free_rate=0.02,
        periods_per_year=252
    )
    
    # Compute all metrics at once
    metrics = calculator.compute_all()
    
    print(f"All Economic Metrics:")
    print(f"  Annualized Return: {metrics.annualized_return:.2%}")
    print(f"  Annualized Volatility: {metrics.annualized_volatility:.2%}")
    print(f"  Sharpe Ratio: {metrics.sharpe_ratio:.2f}")
    print(f"  Sortino Ratio: {metrics.sortino_ratio:.2f}")
    print(f"  Max Drawdown: {metrics.max_drawdown:.2%}")
    print(f"  Max DD Duration: {metrics.max_drawdown_duration} days")
    print(f"  Calmar Ratio: {metrics.calmar_ratio:.2f}")
    print(f"  Total Return: {metrics.total_return:.2%}")
    
    # Convert to dictionary
    print(f"\nAs dictionary:")
    for key, value in metrics.to_dict().items():
        if value is not None:
            print(f"  {key}: {value:.2f}" if isinstance(value, float) else f"  {key}: {value}")


def example_from_equity_curve():
    """Create calculator from equity curve."""
    print("\n" + "=" * 60)
    print("Example 3: From Equity Curve")
    print("=" * 60)
    
    # Create sample equity curve directly
    np.random.seed(2025)
    n_days = 252
    dates = pd.date_range('2020-01-01', periods=n_days, freq='B')
    
    # Simulate equity curve with trend and volatility
    daily_returns = np.random.randn(n_days) * 0.015 + 0.0004
    equity_curve = pd.Series(
        100 * (1 + pd.Series(daily_returns)).cumprod(),
        index=dates,
        name='equity'
    )
    
    print(f"Equity curve: Start={equity_curve.iloc[0]:.2f}, End={equity_curve.iloc[-1]:.2f}\n")
    
    # Create calculator from equity curve
    calculator = EconomicMetricsCalculator.from_equity_curve(equity_curve)
    metrics = calculator.compute_all()
    
    print(f"Metrics from equity curve:")
    print(f"  Total Return: {metrics.total_return:.2%}")
    print(f"  Annualized Return: {metrics.annualized_return:.2%}")
    print(f"  Sharpe Ratio: {metrics.sharpe_ratio:.2f}")
    print(f"  Max Drawdown: {metrics.max_drawdown:.2%}")


def example_information_ratio():
    """Calculate information ratio vs benchmark."""
    print("\n" + "=" * 60)
    print("Example 4: Information Ratio vs Benchmark")
    print("=" * 60)
    
    np.random.seed(2025)
    n_days = 504
    dates = pd.date_range('2020-01-01', periods=n_days, freq='B')
    
    # Benchmark returns (market)
    benchmark_returns = pd.Series(
        np.random.randn(n_days) * 0.012 + 0.0003,
        index=dates,
        name='benchmark'
    )
    
    # Strategy returns (outperforming benchmark)
    strategy_returns = pd.Series(
        benchmark_returns + np.random.randn(n_days) * 0.005 + 0.0002,
        index=dates,
        name='strategy'
    )
    
    # Calculate information ratio
    ir = calculate_information_ratio(strategy_returns, benchmark_returns)
    
    # Calculate individual metrics for comparison
    strategy_ann = calculate_annualized_return(strategy_returns)
    benchmark_ann = calculate_annualized_return(benchmark_returns)
    
    print(f"Strategy vs Benchmark:")
    print(f"  Strategy Annualized Return: {strategy_ann:.2%}")
    print(f"  Benchmark Annualized Return: {benchmark_ann:.2%}")
    print(f"  Excess Return: {strategy_ann - benchmark_ann:.2%}")
    print(f"  Information Ratio: {ir:.2f}")


def example_strategy_comparison():
    """Compare multiple strategies."""
    print("\n" + "=" * 60)
    print("Example 5: Strategy Comparison")
    print("=" * 60)
    
    np.random.seed(2025)
    n_days = 504
    
    # Simulate different strategies
    strategies = {
        'Conservative': (0.06, 0.08),   # (annual_return, volatility)
        'Balanced': (0.10, 0.15),
        'Aggressive': (0.15, 0.25),
    }
    
    print("Strategy Comparison:")
    print("-" * 70)
    print(f"{'Strategy':<15} {'Ann.Ret':>10} {'Volatility':>12} {'Sharpe':>8} {'MaxDD':>10}")
    print("-" * 70)
    
    for name, (target_return, target_vol) in strategies.items():
        # Generate returns
        daily_return = (1 + target_return) ** (1/252) - 1
        daily_vol = target_vol / np.sqrt(252)
        returns = pd.Series(np.random.randn(n_days) * daily_vol + daily_return)
        
        # Calculate metrics
        calculator = EconomicMetricsCalculator.from_returns(returns)
        metrics = calculator.compute_all()
        
        print(f"{name:<15} {metrics.annualized_return:>10.2%} {metrics.annualized_volatility:>12.2%} "
              f"{metrics.sharpe_ratio:>8.2f} {metrics.max_drawdown:>10.2%}")


if __name__ == '__main__':
    example_individual_metrics()
    example_calculator_class()
    example_from_equity_curve()
    example_information_ratio()
    example_strategy_comparison()
