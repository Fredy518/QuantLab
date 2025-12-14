# -*- coding: utf-8 -*-
"""
Factor Combination Lab

灵活的因子组合实验框架，支持多模型训练、IC/IR 分析、分层回测和集成。

主要组件：
- ConfigLoader: 配置加载和验证
- ExtendedModelTrainer: 扩展模型训练器（支持多种模型类型）
- ICEvaluator: IC/IR 评估器
- LayeredBacktester: 分层回测器
- EnsembleBuilder: R²加权集成构建器
- FactorCombinationPipeline: 统一的实验管道接口

Note: This module is located under experiment/ as part of the restructuring.
The original factor_combination/ module is kept as a backward-compatible facade.
"""

from .config_loader import ConfigLoader, CombinationConfig, ExperimentConfig
from .extended_trainer import ExtendedModelTrainer
from .ic_evaluator import ICEvaluator, ICStats
from .layered_backtest import LayeredBacktester, LayeredResult
from .ensemble_builder import EnsembleBuilder, EnsembleResult
from .pipeline import FactorCombinationPipeline

__all__ = [
    "ConfigLoader",
    "CombinationConfig",
    "ExperimentConfig",
    "ExtendedModelTrainer",
    "ICEvaluator",
    "ICStats",
    "LayeredBacktester",
    "LayeredResult",
    "EnsembleBuilder",
    "EnsembleResult",
    "FactorCombinationPipeline",
]
