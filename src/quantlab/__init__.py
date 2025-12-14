"""
QuantLab - 研究型 monorepo 稳定内核

提供数据访问、回测引擎、评估工具等原语能力。
"""

from . import core
from . import data

__all__ = [
    "core",
    "data",
]
