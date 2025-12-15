"""
归因分析模块（facade）

`quantlab.strategy_lab` 是可选工具箱；归因分析属于稳定内核能力。
本模块保留为兼容入口，统一委托给 `quantlab.eval.attribution`。
"""

from quantlab.eval.attribution import (
    TriggerAttribution,
    analyze_triggers,
    analyze_trade_timing,
    generate_attribution_report,
)

__all__ = [
    "TriggerAttribution",
    "analyze_triggers",
    "analyze_trade_timing",
    "generate_attribution_report",
]

