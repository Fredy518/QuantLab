"""
回测引擎模块

提供统一的回测接口和多框架适配器（hikyuu、qlib 等）。
"""

from .interface import BacktestEngine, BacktestResult
from .hikyuu_adapter import HikyuuBacktestEngine

# qlib 适配器（可选，需要安装 qlib）
try:
    from .qlib_adapter import QlibPostgresProvider
    __all__ = ["BacktestEngine", "BacktestResult", "HikyuuBacktestEngine", "QlibPostgresProvider"]
except ImportError:
    __all__ = ["BacktestEngine", "BacktestResult", "HikyuuBacktestEngine"]
