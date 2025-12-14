"""
数据清洗子包

提供数据转换、验证和对齐工具。
"""

from data_infra.cleaners.transforms import (
    zscore,
    minmax_scale,
    rolling_zscore,
    rolling_percentile,
    rolling_sum,
    winsorize,
    quantile_bins,
    ffill_align,
    rolling_rank,
    diff_pct,
    log_return,
    ema,
)
from data_infra.cleaners.validators import DataValidator, ValidationResult, validate_dataframe
from data_infra.cleaners.alignment import (
    align_to_trading_days,
    resample_to_frequency,
    merge_multi_frequency,
)

__all__ = [
    # 转换函数
    "zscore",
    "minmax_scale",
    "rolling_zscore",
    "rolling_percentile",
    "rolling_sum",
    "winsorize",
    "quantile_bins",
    "ffill_align",
    "rolling_rank",
    "diff_pct",
    "log_return",
    "ema",
    # 验证
    "DataValidator",
    "ValidationResult",
    "validate_dataframe",
    # 对齐
    "align_to_trading_days",
    "resample_to_frequency",
    "merge_multi_frequency",
]
