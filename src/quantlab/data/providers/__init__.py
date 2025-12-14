"""
数据源提供者模块

提供研究侧和回测侧的数据源适配器接口。

导入策略说明：
- HikyuuProvider 依赖 hikyuu 库，且其导入较重（会触发 hikyuu 初始化日志）
- 因此本模块对 HikyuuProvider 采用 **惰性导入**：仅在访问/导入 HikyuuProvider 时才真正导入
- 调用者应在使用前在 try-except 中捕获 ImportError
- 这样可以明确区分"模块不可用"和"模块可用但数据不存在"的情况
- 不使用 HAS_HIKYUU 标志，而是直接捕获 ImportError 异常
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .interface import ResearchDataProvider, BacktestDataProvider
from .postgres import PostgresRawProvider

if TYPE_CHECKING:
    from .hikyuu import HikyuuProvider as HikyuuProvider

__all__ = [
    "ResearchDataProvider",
    "BacktestDataProvider",
    "PostgresRawProvider",
    "HikyuuProvider",
]


def __getattr__(name: str) -> Any:
    if name != "HikyuuProvider":
        raise AttributeError(name)

    try:
        from .hikyuu import HikyuuProvider as _HikyuuProvider  # noqa: WPS433
    except ImportError as e:
        raise ImportError(
            "无法导入 HikyuuProvider：请先安装 `hikyuu`（pip install hikyuu）。"
        ) from e

    globals()["HikyuuProvider"] = _HikyuuProvider
    return _HikyuuProvider
