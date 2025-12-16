"""
Alpha 因子库

本模块提供可复用的 alpha 因子实现。每个因子都是纯函数或轻量级类，
返回 Series/DataFrame，无需继承基类。

使用约定：
- 因子函数接收 DataFrame（包含 OHLCV 等数据），返回 Series（因子值）
- 每个因子应包含元数据（AlphaMetadata），说明参数、预期 IC 范围等
- 因子应支持多频率（日度、周度、月度）
- 因子应避免 lookahead bias（不能使用未来信息）

示例：
    from quantlab.alphas import momentum, value, AlphaMetadata
    
    # 获取因子值
    factor_values = momentum.calculate_momentum(prices, periods=20)
    
    # 获取因子元数据
    meta = momentum.METADATA
    print(meta.description)
    
    # 价值因子
    value_factor = value.calculate_value_factor(price, book_value)
"""

from .metadata import AlphaMetadata
from . import momentum
from . import value
from . import qlib_alpha158

__all__ = [
    "AlphaMetadata",
    "momentum",
    "value",
    "qlib_alpha158",
]
