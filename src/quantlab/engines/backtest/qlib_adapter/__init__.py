"""
qlib 适配器模块

提供 qlib 回测引擎的数据提供者和工具。

包含：
- QlibPostgresProvider：快速模式，直连 alphadb
- QlibStoreBuilder：冻结模式，从 alphadb 物化生成 qlib LocalProvider 数据集
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .postgres_provider import QlibPostgresProvider as QlibPostgresProvider
    from .store_builder import QlibStoreBuilder as QlibStoreBuilder

__all__ = [
    'QlibPostgresProvider',
    'QlibStoreBuilder',
]


def __getattr__(name: str) -> Any:
    if name == "QlibPostgresProvider":
        from .postgres_provider import QlibPostgresProvider as _QlibPostgresProvider
        globals()["QlibPostgresProvider"] = _QlibPostgresProvider
        return _QlibPostgresProvider

    if name == "QlibStoreBuilder":
        from .store_builder import QlibStoreBuilder as _QlibStoreBuilder
        globals()["QlibStoreBuilder"] = _QlibStoreBuilder
        return _QlibStoreBuilder

    raise AttributeError(name)
