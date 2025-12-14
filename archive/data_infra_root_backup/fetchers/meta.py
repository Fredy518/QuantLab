"""特征与 Fetcher 元信息定义

用于描述每个特征、每个 Fetcher 的时间可用性、潜在安全风险（未来信息、存活偏差等），
为后续的自动审计与文档生成提供结构化基础。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence


@dataclass
class FeatureMeta:
    """单个特征列的元信息

    主要用于：
    - 记录时间戳语义与可用滞后
    - 标注是否存在未来信息、存活偏差等安全风险
    - 给出默认缺失值 / 去极值等预处理建议
    """

    # 基本信息
    name: str
    description: str
    group: str

    # 时间与可用性
    raw_timestamp_field: str
    available_lag_in_trading_days: int

    # 安全相关
    uses_future_price_or_label: bool = False
    has_survivorship_bias: bool = False

    # 可选：预处理建议与标签
    default_imputation: Optional[str] = None
    default_winsorize: Optional[str] = None
    tags: Sequence[str] = field(default_factory=tuple)


@dataclass
class FetcherMeta:
    """Fetcher 级元信息

    与 BaseFetcher 的 name / frequency / output_subdir 对齐，
    并附带数据源信息与特征级元信息。
    """

    # 与 BaseFetcher 保持一致
    name: str
    frequency: str
    output_subdir: str

    # 数据源信息
    source_tables: List[str]
    description: str

    # 特征级元信息（按列名索引）
    features: Dict[str, FeatureMeta] = field(default_factory=dict)


def iter_all_features(meta: FetcherMeta):
    """便捷迭代器：返回 (feature_name, FeatureMeta)"""
    return meta.features.items()

