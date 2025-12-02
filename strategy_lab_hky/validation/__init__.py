# -*- coding: utf-8 -*-
"""
策略验证框架

提供：
- 可插拔的验证器接口
- Walk-Forward 验证
- K折交叉验证
- 验证报告生成
- 统计显著性检验
"""

from .walk_forward import WalkForwardValidator, WalkForwardResult
from .report import ValidationReport
from .validators import (
    ValidatorBase,
    ValidationResult,
    ValidationFold,
    HoldoutValidator,
    WalkForwardValidatorV2,
    KFoldValidator,
    create_validator,
)
from .significance import (
    SignificanceResult,
    SignificanceTest,
    bootstrap_test,
    sharpe_test,
    permutation_test,
    t_test_returns,
    multiple_testing_correction,
)

__all__ = [
    # 原有
    'WalkForwardValidator',
    'WalkForwardResult',
    'ValidationReport',
    # 验证器接口
    'ValidatorBase',
    'ValidationResult',
    'ValidationFold',
    'HoldoutValidator',
    'WalkForwardValidatorV2',
    'KFoldValidator',
    'create_validator',
    # 统计显著性检验
    'SignificanceResult',
    'SignificanceTest',
    'bootstrap_test',
    'sharpe_test',
    'permutation_test',
    't_test_returns',
    'multiple_testing_correction',
]

