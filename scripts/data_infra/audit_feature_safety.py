"""特征安全自动审计脚本骨架

目标：
- 遍历所有已注册的 Fetcher
- 检查其是否定义了 `meta` 属性（FetcherMeta）
- 对每个 FeatureMeta 做基础的安全检查：
  - uses_future_price_or_label 是否为 False
  - raw_timestamp_field / available_lag_in_trading_days 是否填写
  - 是否标注了潜在存活偏差

当前仅为骨架示例，可根据需要扩展：
- 输出到 Markdown 报告 (docs/audits/)
- 增加更多业务特定检查规则
"""

from __future__ import annotations

from typing import List, Tuple

from src.data_infra.fetchers import FetcherRegistry
from src.data_infra.fetchers.meta import FetcherMeta, FeatureMeta
from src.data_infra.fetchers.metadata_registry import FETCHER_META


def _check_feature_meta(fetcher_name: str, feature_name: str, meta: FeatureMeta) -> List[str]:
    """对单个 FeatureMeta 进行安全检查，返回问题列表（可能为空）。"""
    issues: List[str] = []

    # 必填字段基本校验
    if not meta.raw_timestamp_field:
        issues.append("raw_timestamp_field 为空")
    if meta.available_lag_in_trading_days is None:
        issues.append("available_lag_in_trading_days 未设置")

    # 未来信息检查
    if meta.uses_future_price_or_label:
        issues.append("uses_future_price_or_label=True (疑似使用未来价格/标签)")

    # 可选：对某些 tags 做额外提示
    if meta.has_survivorship_bias:
        issues.append("has_survivorship_bias=True (存在存活偏差风险)")

    return issues


def _check_fetcher_meta(name: str, meta: FetcherMeta) -> List[Tuple[str, str, List[str]]]:
    """检查单个 FetcherMeta，下钻到每个 FeatureMeta。

    返回三元组列表 (fetcher_name, feature_name, issues)。
    """
    results: List[Tuple[str, str, List[str]]] = []

    for feat_name, feat_meta in meta.features.items():
        issues = _check_feature_meta(name, feat_name, feat_meta)
        if issues:
            results.append((name, feat_name, issues))

    return results


def run_audit() -> None:
    """执行特征安全审计并打印简要结果。

    后续可扩展：
    - 将 results 写入 docs/audits/feature_safety_report.md
    - 统计不同类型问题的分布
    """
    fetcher_names = FetcherRegistry.list_all()

    all_issues: List[Tuple[str, str, List[str]]] = []
    missing_meta_fetchers: List[str] = []
    using_registry_meta: List[str] = []

    for name in sorted(fetcher_names):
        fetcher = FetcherRegistry.get(name)

        # 优先使用类上定义的 meta；如无，则回退到全局 FETCHER_META 映射
        meta = getattr(fetcher.__class__, "meta", None)
        if meta is None:
            meta = FETCHER_META.get(name)
            if meta is not None:
                using_registry_meta.append(name)

        if meta is None:
            missing_meta_fetchers.append(name)
            continue

        if not isinstance(meta, FetcherMeta):
            print(f"[WARN] {name}: meta 存在但类型不是 FetcherMeta ({type(meta)})")
            continue

        all_issues.extend(_check_fetcher_meta(name, meta))

    # 输出结果概要
    print("=== 特征安全审计结果 ===\n")

    print(f"已注册 Fetcher 数量: {len(fetcher_names)}")
    print(f"使用类上 meta 的 Fetcher: {len(fetcher_names) - len(missing_meta_fetchers) - len(using_registry_meta)}")
    print(f"使用全局 FETCHER_META 的 Fetcher: {len(using_registry_meta)}")
    print(f"未找到任何 meta 的 Fetcher: {len(missing_meta_fetchers)}")
    if missing_meta_fetchers:
        print("  (提示：可以逐步为这些 Fetcher 补充 FetcherMeta 信息)")
        for n in missing_meta_fetchers:
            print(f"  - {n}")

    print(f"\n存在特征安全问题的 (Fetcher, Feature) 组合: {len(all_issues)}\n")

    for fetcher_name, feature_name, issues in all_issues[:50]:
        # 仅打印前若干条，避免过长
        issue_str = " | ".join(issues)
        print(f"[ISSUE] {fetcher_name}.{feature_name}: {issue_str}")

    if len(all_issues) > 50:
        print(f"\n...(共 {len(all_issues)} 条问题，仅展示前 50 条)")


if __name__ == "__main__":
    run_audit()
