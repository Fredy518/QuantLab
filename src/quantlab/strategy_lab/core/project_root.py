"""
Project root detection (facade).

`quantlab.strategy_lab` 是可选工具箱，不应维护一套独立的项目根定位逻辑。
本模块保留为兼容入口，统一委托给稳定内核 `quantlab.core.project_root`。
"""

from quantlab.core.project_root import PROJECT_ROOT, get_project_root

__all__ = [
    "get_project_root",
    "PROJECT_ROOT",
]

