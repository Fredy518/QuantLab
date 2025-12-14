"""
QuantLab 数据访问层

提供统一的数据源抽象接口，支持研究侧和回测侧数据访问。
包括数据提供者接口、特征加载器、特征构建器和特征转换器。
"""

from .providers.interface import ResearchDataProvider, BacktestDataProvider
from .loader import FeatureLoader
from .builder import FeatureBuilder
from .transformer import FeatureTransformer, FeatureSpec, TransformError
from .transforms import (
    rolling_zscore,
    rolling_percentile,
    rolling_sum,
    zscore,
    minmax_scale,
    quantile_bins,
)

__all__ = [
    # 数据提供者接口
    "ResearchDataProvider",
    "BacktestDataProvider",
    # 特征加载和构建
    "FeatureLoader",
    "FeatureBuilder",
    # 特征转换
    "FeatureTransformer",
    "FeatureSpec",
    "TransformError",
    # 转换函数
    "rolling_zscore",
    "rolling_percentile",
    "rolling_sum",
    "zscore",
    "minmax_scale",
    "quantile_bins",
]
