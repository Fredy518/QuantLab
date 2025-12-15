"""
QuantLab 数据基础设施

提供统一的数据获取、清洗、验证和访问能力。

模块结构
--------
- connection : 数据库连接管理
- cleaners   : 数据清洗工具（转换、验证、对齐）
- fetchers   : 模块化数据获取器
- registry   : 数据注册表和统一访问层
- pipeline   : 数据流水线编排

快速开始
--------
1. 运行完整数据流水线：

   >>> from data_infra import run_pipeline
	   >>> results = run_pipeline(
	   ...     start_date="2020-01-01",
	   ...     end_date="2024-01-01",
	   ...     output_dir="data/feature_store",
	   ...     parallel=True,
	   ... )

2. 获取单个数据集：

   >>> from data_infra import DataRegistry
	   >>> registry = DataRegistry(data_dir="data/feature_store")
	   >>> df = registry.get("valuation", start_date="2023-01-01")

3. 获取单个指标：

   >>> indicator = registry.get_indicator("HS300_PE_Percentile_10Y")

4. 使用数据转换工具：

   >>> from data_infra.cleaners import zscore, winsorize, rolling_percentile
   >>> df["PE_zscore"] = zscore(df["PE"])
   >>> df["PE_winsorized"] = winsorize(df["PE"], lower=0.01, upper=0.99)

5. 验证数据：

   >>> from data_infra.cleaners import validate_dataframe
   >>> result = validate_dataframe(df, required_cols=["PE", "PB"], max_missing_ratio=0.1)
   >>> if not result.passed:
   ...     print(result.errors)
"""

__version__ = "0.1.0"

# 核心类
from data_infra.connection import ConnectionManager, get_connection_manager
from data_infra.registry import DataRegistry, get_registry
from data_infra.pipeline import DataPipeline, PipelineConfig, PipelineResult, run_pipeline

# 清洗工具
from data_infra.cleaners import (
    # 转换函数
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
    # 验证
    DataValidator,
    ValidationResult,
    validate_dataframe,
    # 对齐
    align_to_trading_days,
    resample_to_frequency,
    merge_multi_frequency,
)

# Fetchers
from data_infra.fetchers import FetcherRegistry, BaseFetcher

__all__ = [
    # 版本
    "__version__",
    # 连接
    "ConnectionManager",
    "get_connection_manager",
    # 注册表
    "DataRegistry",
    "get_registry",
    # 流水线
    "DataPipeline",
    "PipelineConfig",
    "PipelineResult",
    "run_pipeline",
    # 转换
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
    # Fetchers
    "FetcherRegistry",
    "BaseFetcher",
]
