"""Fetcher 元数据注册表

为所有已注册的 Fetcher 提供一个统一的 FetcherMeta 映射，
便于执行特征安全审计等离线分析任务。

设计要点：
- 不修改各个 fetcher 文件，避免循环依赖和大规模侵入式变更；
- 通过 FetcherRegistry 动态读取 name / frequency / output_subdir；
- 初始阶段仅填充数据集级别元信息，features 字典可按需逐步补充。
"""

from __future__ import annotations

from typing import Dict

from data_infra.fetchers import FetcherRegistry
from data_infra.fetchers.meta import FetcherMeta


def _build_default_meta() -> Dict[str, FetcherMeta]:
    """为当前所有已注册的 Fetcher 构建默认 FetcherMeta 映射。

    默认策略：
    - name / frequency / output_subdir 直接读取 fetcher 类属性；
    - source_tables 先留空，后续可按需补充具体表名；
    - description 使用类的 __doc__ 字符串首行；
    - features 初始为空字典，可在关键数据集上逐步补充 FeatureMeta。
    """
    mapping: Dict[str, FetcherMeta] = {}

    for name in FetcherRegistry.list_all():
        fetcher = FetcherRegistry.get(name)
        cls = fetcher.__class__

        doc = (cls.__doc__ or "").strip()
        # 仅取首行作为简短描述
        description = doc.splitlines()[0].strip() if doc else f"{name} dataset"

        mapping[name] = FetcherMeta(
            name=name,
            frequency=cls.frequency,
            output_subdir=cls.output_subdir,
            source_tables=[],
            description=description,
            features={},
        )

    return mapping


# 默认的全量 Fetcher 元数据映射
FETCHER_META: Dict[str, FetcherMeta] = _build_default_meta()

