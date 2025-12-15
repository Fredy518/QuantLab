"""
IC/IR 分析模块（facade）

`quantlab.strategy_lab` 是可选工具箱，IC/IR 分析属于稳定内核能力。
本模块保留为兼容入口，统一委托给 `quantlab.eval.ic_analyzer`。
"""

from quantlab.eval.ic_analyzer import (
    ICStats,
    ICAnalysisResult,
    CrossSectionalICAnalyzer,
    MultiFactorICAnalyzer,
    calculate_ic,
    calculate_rank_ic,
    calculate_rolling_ic,
    calculate_ic_decay,
)

__all__ = [
    "ICStats",
    "ICAnalysisResult",
    "CrossSectionalICAnalyzer",
    "MultiFactorICAnalyzer",
    "calculate_ic",
    "calculate_rank_ic",
    "calculate_rolling_ic",
    "calculate_ic_decay",
]

