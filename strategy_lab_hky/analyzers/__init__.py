"""
分析模块：绩效分析、归因分析、特征评估
"""

from .performance import *
from .attribution import *
from .feature_evaluator import (
    # 元数据
    load_feature_metadata,
    get_scoring_config,
    get_indicator_info,
    # 目标构建
    TargetBuilder,
    TargetConfig,
    # IC 分析
    ICAnalyzer,
    ICResult,
    # 特征约简
    FeatureReducer,
    # 特征选择
    FeatureSelector,
    FeatureScore,
    # OOS 验证
    OOSValidator,
    OOSResult,
    # 流水线
    run_feature_evaluation_pipeline,
)

