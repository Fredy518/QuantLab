"""
经济指标计算模块（facade）

`quantlab.strategy_lab` 是可选工具箱，经济指标计算属于稳定内核能力。
本模块保留为兼容入口，统一委托给 `quantlab.eval.economic_metrics`。
"""

from quantlab.eval.economic_metrics import (
    EconomicMetrics,
    EconomicMetricsCalculator,
    calculate_annualized_return,
    calculate_sharpe_ratio,
    calculate_max_drawdown,
    calculate_sortino_ratio,
    calculate_calmar_ratio,
    calculate_information_ratio,
)

__all__ = [
    "EconomicMetrics",
    "EconomicMetricsCalculator",
    "calculate_annualized_return",
    "calculate_sharpe_ratio",
    "calculate_max_drawdown",
    "calculate_sortino_ratio",
    "calculate_calmar_ratio",
    "calculate_information_ratio",
]

