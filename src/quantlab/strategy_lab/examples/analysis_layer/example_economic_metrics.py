# -*- coding: utf-8 -*-
"""
示例：使用 EconomicMetricsCalculator

本示例演示如何使用 EconomicMetricsCalculator 计算交易策略的经济性能指标。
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
    """创建示例日收益率序列。"""
    np.random.seed(2025)
    
    # 实现目标年化收益率的日收益率
    daily_return = (1 + annual_return) ** (1/252) - 1
    
    # 添加波动率
    returns = np.random.randn(n_days) * 0.015 + daily_return
    
    dates = pd.date_range('2020-01-01', periods=n_days, freq='B')
    return pd.Series(returns, index=dates, name='returns')


def example_individual_metrics():
    """计算单个经济指标。"""
    print("=" * 60)
    print("示例 1：单个经济指标")
    print("=" * 60)
    
    # 创建示例收益率
    returns = create_sample_returns(n_days=504)  # 2年
    equity_curve = (1 + returns).cumprod()
    
    print(f"数据: {len(returns)} 个交易日\n")
    
    # 计算单个指标
    ann_return = calculate_annualized_return(returns)
    sharpe = calculate_sharpe_ratio(returns, risk_free_rate=0.02)
    max_dd, max_dd_duration = calculate_max_drawdown(equity_curve)
    sortino = calculate_sortino_ratio(returns, risk_free_rate=0.02)
    calmar = calculate_calmar_ratio(returns, equity_curve)
    
    print(f"经济指标:")
    print(f"  年化收益率: {ann_return:.2%}")
    print(f"  夏普比率: {sharpe:.2f}")
    print(f"  最大回撤: {max_dd:.2%}")
    print(f"  最大回撤持续天数: {max_dd_duration} 天")
    print(f"  索提诺比率: {sortino:.2f}")
    print(f"  卡尔玛比率: {calmar:.2f}")


def example_calculator_class():
    """使用 EconomicMetricsCalculator 类。"""
    print("\n" + "=" * 60)
    print("示例 2：EconomicMetricsCalculator 类")
    print("=" * 60)
    
    # 创建示例收益率
    returns = create_sample_returns(n_days=504)
    
    # 从收益率创建计算器
    calculator = EconomicMetricsCalculator.from_returns(
        returns=returns,
        risk_free_rate=0.02,
        periods_per_year=252
    )
    
    # 一次性计算所有指标
    metrics = calculator.compute_all()
    
    print(f"所有经济指标:")
    print(f"  年化收益率: {metrics.annualized_return:.2%}")
    print(f"  年化波动率: {metrics.annualized_volatility:.2%}")
    print(f"  夏普比率: {metrics.sharpe_ratio:.2f}")
    print(f"  索提诺比率: {metrics.sortino_ratio:.2f}")
    print(f"  最大回撤: {metrics.max_drawdown:.2%}")
    print(f"  最大回撤持续天数: {metrics.max_drawdown_duration} 天")
    print(f"  卡尔玛比率: {metrics.calmar_ratio:.2f}")
    print(f"  总收益率: {metrics.total_return:.2%}")
    
    # 转换为字典
    print(f"\n转换为字典:")
    for key, value in metrics.to_dict().items():
        if value is not None:
            print(f"  {key}: {value:.2f}" if isinstance(value, float) else f"  {key}: {value}")


def example_from_equity_curve():
    """从权益曲线创建计算器。"""
    print("\n" + "=" * 60)
    print("示例 3：从权益曲线创建")
    print("=" * 60)
    
    # 直接创建示例权益曲线
    np.random.seed(2025)
    n_days = 252
    dates = pd.date_range('2020-01-01', periods=n_days, freq='B')
    
    # 模拟具有趋势和波动率的权益曲线
    daily_returns = np.random.randn(n_days) * 0.015 + 0.0004
    equity_curve = pd.Series(
        100 * (1 + pd.Series(daily_returns)).cumprod(),
        index=dates,
        name='equity'
    )
    
    print(f"权益曲线: 起始={equity_curve.iloc[0]:.2f}, 结束={equity_curve.iloc[-1]:.2f}\n")
    
    # 从权益曲线创建计算器
    calculator = EconomicMetricsCalculator.from_equity_curve(equity_curve)
    metrics = calculator.compute_all()
    
    print(f"权益曲线的指标:")
    print(f"  总收益率: {metrics.total_return:.2%}")
    print(f"  年化收益率: {metrics.annualized_return:.2%}")
    print(f"  夏普比率: {metrics.sharpe_ratio:.2f}")
    print(f"  最大回撤: {metrics.max_drawdown:.2%}")


def example_information_ratio():
    """计算相对基准的信息比率。"""
    print("\n" + "=" * 60)
    print("示例 4：相对基准的信息比率")
    print("=" * 60)
    
    np.random.seed(2025)
    n_days = 504
    dates = pd.date_range('2020-01-01', periods=n_days, freq='B')
    
    # 基准收益率（市场）
    benchmark_returns = pd.Series(
        np.random.randn(n_days) * 0.012 + 0.0003,
        index=dates,
        name='benchmark'
    )
    
    # 策略收益率（相对基准超额收益）
    strategy_returns = pd.Series(
        benchmark_returns + np.random.randn(n_days) * 0.005 + 0.0002,
        index=dates,
        name='strategy'
    )
    
    # 计算信息比率
    ir = calculate_information_ratio(strategy_returns, benchmark_returns)
    
    # 计算单个指标以供比较
    strategy_ann = calculate_annualized_return(strategy_returns)
    benchmark_ann = calculate_annualized_return(benchmark_returns)
    
    print(f"策略 vs 基准:")
    print(f"  策略年化收益率: {strategy_ann:.2%}")
    print(f"  基准年化收益率: {benchmark_ann:.2%}")
    print(f"  超额收益率: {strategy_ann - benchmark_ann:.2%}")
    print(f"  信息比率: {ir:.2f}")


def example_strategy_comparison():
    """比较多个策略。"""
    print("\n" + "=" * 60)
    print("示例 5：策略比较")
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
