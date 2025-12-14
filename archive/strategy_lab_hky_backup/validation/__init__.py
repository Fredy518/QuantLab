# -*- coding: utf-8 -*-
"""
策略验证框架 (Validation Layer)

提供：
- 可插拔的验证器接口
- Walk-Forward 验证
- K折交叉验证
- 时间序列交叉验证 (TimeSeriesCV)
- 验证报告生成
- 统计显著性检验
- 统一指标计算（MetricsCalculator）

Requirements: 1.3, 4.1, 4.2
"""

# Walk-Forward validation
from .walk_forward import WalkForwardValidator, WalkForwardResult

# Validation report
from .report import ValidationReport

# Validators interface
from .validators import (
    ValidatorBase,
    ValidationResult,
    ValidationFold,
    HoldoutValidator,
    WalkForwardValidatorV2,
    KFoldValidator,
    create_validator,
)

# Statistical significance tests
from .significance import (
    SignificanceResult,
    SignificanceTest,
    bootstrap_test,
    sharpe_test,
    permutation_test,
    t_test_returns,
    multiple_testing_correction,
)

# Unified metrics calculator
from .metrics_calculator import (
    MetricsCalculator,
    RegressionMetrics,
    ClassificationMetrics,
    MetricsComputationError,
)

# Time series cross-validation
from .time_series_cv import (
    CVStrategy,
    CVSplit,
    TimeSeriesCV,
    ExpandingWindowCV,
    SlidingWindowCV,
    CVError,
    create_cv,
)

__all__ = [
    # Walk-Forward validation
    'WalkForwardValidator',
    'WalkForwardResult',
    
    # Validation report
    'ValidationReport',
    
    # Validators interface
    'ValidatorBase',
    'ValidationResult',
    'ValidationFold',
    'HoldoutValidator',
    'WalkForwardValidatorV2',
    'KFoldValidator',
    'create_validator',
    
    # Statistical significance tests
    'SignificanceResult',
    'SignificanceTest',
    'bootstrap_test',
    'sharpe_test',
    'permutation_test',
    't_test_returns',
    'multiple_testing_correction',
    
    # Unified metrics calculator
    'MetricsCalculator',
    'RegressionMetrics',
    'ClassificationMetrics',
    'MetricsComputationError',
    
    # Time series cross-validation
    'CVStrategy',
    'CVSplit',
    'TimeSeriesCV',
    'ExpandingWindowCV',
    'SlidingWindowCV',
    'CVError',
    'create_cv',
]

