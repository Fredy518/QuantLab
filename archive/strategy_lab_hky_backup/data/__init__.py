# -*- coding: utf-8 -*-
"""
Data Layer: Feature loading, building, transformation, and data alignment.

This module provides the unified data layer for strategy_lab_hky, including:
- Feature building and label construction (FeatureBuilder, LabelConfig)
- Feature transformation and standardization (FeatureTransformer)
- Data loading and alignment (DataAligner, IndicatorLoader)
- K-line data loading from database (DbKDataLoader)

Public API
----------
FeatureBuilder : class
    Minimal feature/label construction helper.
LabelConfig : dataclass
    Label construction configuration.
FeatureTransformer : class
    Fit/transform helper for feature standardization.
DataAligner : class
    Data alignment utility for multi-frequency data.
IndicatorLoader : class
    Indicator file loading with caching.
DbKDataLoader : class
    Database K-line data loader.

Transform Functions
-------------------
rolling_zscore : function
    Rolling z-score transformation.
rolling_percentile : function
    Rolling percentile transformation.
rolling_sum : function
    Rolling sum transformation.
zscore : function
    Z-score normalization.
minmax_scale : function
    Min-max scaling.
quantile_bins : function
    Quantile binning.
"""

# Feature building
from .feature_builder import FeatureBuilder, LabelConfig

# Feature transformation
from .feature_store import FeatureTransformer, FeatureSpec, TransformError

# Data loading and alignment
from .data_adapter import (
    DataAligner,
    IndicatorLoader,
    load_csv_indicator,
    df_to_indicator,
    load_indicator_from_file,
)

# K-line data loading
from .db_kdata_loader import (
    DbKDataLoader,
    load_index_kdata,
    get_trading_calendar,
)

# Transform functions
from .transforms import (
    rolling_zscore,
    rolling_percentile,
    rolling_sum,
    zscore,
    minmax_scale,
    quantile_bins,
)

__all__ = [
    # Feature building
    "FeatureBuilder",
    "LabelConfig",
    # Feature transformation
    "FeatureTransformer",
    "FeatureSpec",
    "TransformError",
    # Data loading and alignment
    "DataAligner",
    "IndicatorLoader",
    "load_csv_indicator",
    "df_to_indicator",
    "load_indicator_from_file",
    # K-line data loading
    "DbKDataLoader",
    "load_index_kdata",
    "get_trading_calendar",
    # Transform functions
    "rolling_zscore",
    "rolling_percentile",
    "rolling_sum",
    "zscore",
    "minmax_scale",
    "quantile_bins",
]
