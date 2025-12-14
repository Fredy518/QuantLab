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

本包采用惰性导入，避免仅仅导入验证层就触发 runner / 数据层等重依赖。

Requirements: 1.3, 4.1, 4.2
"""

from __future__ import annotations

from typing import Any

import importlib


_EXPORTS: dict[str, tuple[str, str]] = {
    # Walk-Forward validation
    "WalkForwardValidator": ("quantlab.strategy_lab.validation.walk_forward", "WalkForwardValidator"),
    "WalkForwardResult": ("quantlab.strategy_lab.validation.walk_forward", "WalkForwardResult"),
    # Validation report
    "ValidationReport": ("quantlab.strategy_lab.validation.report", "ValidationReport"),
    # Validators interface
    "ValidatorBase": ("quantlab.strategy_lab.validation.validators", "ValidatorBase"),
    "ValidationResult": ("quantlab.strategy_lab.validation.validators", "ValidationResult"),
    "ValidationFold": ("quantlab.strategy_lab.validation.validators", "ValidationFold"),
    "HoldoutValidator": ("quantlab.strategy_lab.validation.validators", "HoldoutValidator"),
    "WalkForwardValidatorV2": ("quantlab.strategy_lab.validation.validators", "WalkForwardValidatorV2"),
    "KFoldValidator": ("quantlab.strategy_lab.validation.validators", "KFoldValidator"),
    "create_validator": ("quantlab.strategy_lab.validation.validators", "create_validator"),
    # Statistical significance tests
    "SignificanceResult": ("quantlab.strategy_lab.validation.significance", "SignificanceResult"),
    "SignificanceTest": ("quantlab.strategy_lab.validation.significance", "SignificanceTest"),
    "bootstrap_test": ("quantlab.strategy_lab.validation.significance", "bootstrap_test"),
    "sharpe_test": ("quantlab.strategy_lab.validation.significance", "sharpe_test"),
    "permutation_test": ("quantlab.strategy_lab.validation.significance", "permutation_test"),
    "t_test_returns": ("quantlab.strategy_lab.validation.significance", "t_test_returns"),
    "multiple_testing_correction": ("quantlab.strategy_lab.validation.significance", "multiple_testing_correction"),
    # Unified metrics calculator
    "MetricsCalculator": ("quantlab.strategy_lab.validation.metrics_calculator", "MetricsCalculator"),
    "RegressionMetrics": ("quantlab.strategy_lab.validation.metrics_calculator", "RegressionMetrics"),
    "ClassificationMetrics": ("quantlab.strategy_lab.validation.metrics_calculator", "ClassificationMetrics"),
    "MetricsComputationError": ("quantlab.strategy_lab.validation.metrics_calculator", "MetricsComputationError"),
    # Time series cross-validation
    "CVStrategy": ("quantlab.strategy_lab.validation.time_series_cv", "CVStrategy"),
    "CVSplit": ("quantlab.strategy_lab.validation.time_series_cv", "CVSplit"),
    "TimeSeriesCV": ("quantlab.strategy_lab.validation.time_series_cv", "TimeSeriesCV"),
    "ExpandingWindowCV": ("quantlab.strategy_lab.validation.time_series_cv", "ExpandingWindowCV"),
    "SlidingWindowCV": ("quantlab.strategy_lab.validation.time_series_cv", "SlidingWindowCV"),
    "CVError": ("quantlab.strategy_lab.validation.time_series_cv", "CVError"),
    "create_cv": ("quantlab.strategy_lab.validation.time_series_cv", "create_cv"),
}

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


def __getattr__(name: str) -> Any:
    if name not in _EXPORTS:
        raise AttributeError(name)

    module_name, attr_name = _EXPORTS[name]
    module = importlib.import_module(module_name)
    value = getattr(module, attr_name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals().keys()) | set(__all__))
