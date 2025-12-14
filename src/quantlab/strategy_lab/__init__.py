# -*- coding: utf-8 -*-
"""
Hikyuu 策略测试平台 (Strategy Lab HKY)

基于 hikyuu 框架的策略测试平台，采用 7 层分层架构：

Layer 1: Core Layer (核心层)
    配置管理、日志、实验追踪等基础设施

Layer 2: Data Layer (数据层)
    特征加载、特征构建、数据对齐

Layer 3: Model Layer (模型层)
    ML 模型、模型训练、模型管理

Layer 4: Validation Layer (验证层)
    指标计算、统计检验、交叉验证

Layer 5: Analysis Layer (分析层)
    性能分析、归因分析、特征评估

Layer 6: Experiment Layer (实验层)
    专项实验（多指数择时、因子组合）

Layer 7: Runner Layer (运行器层)
    编排各层组件，提供命令行和编程接口

Usage
-----
推荐使用分层导入方式：

    # Core layer
    from quantlab.strategy_lab.core import ConfigManager, get_logger

    # Data layer
    from quantlab.strategy_lab.data import FeatureBuilder, DataAligner

    # Model layer
    from quantlab.strategy_lab.model import TrainerFactory, BaseTrainer

    # Validation layer
    from quantlab.strategy_lab.validation import MetricsCalculator, TimeSeriesCV

    # Analysis layer
    from quantlab.strategy_lab.analysis import EconomicMetricsCalculator, ICAnalyzer

    # Experiment layer
    from quantlab.strategy_lab.experiment import MultiIndexTimingPipeline

    # Runner layer
    from quantlab.strategy_lab.runner import RunnerFactory, BaseRunner

也可以从主模块导入常用接口（惰性加载）：

    from quantlab.strategy_lab import (
        ConfigManager,
        TrainerFactory,
        MetricsCalculator,
        RunnerFactory,
    )

Requirements: 1.3 (explicit exports, no wildcard imports)
"""

from __future__ import annotations

from typing import Any

import importlib


__version__ = "2.0.0"


_EXPORTS: dict[str, tuple[str, str]] = {
    # Layer 1: Core
    "ConfigManager": ("quantlab.strategy_lab.core", "ConfigManager"),
    "ConfigError": ("quantlab.strategy_lab.core", "ConfigError"),
    "ConfigNotFoundError": ("quantlab.strategy_lab.core", "ConfigNotFoundError"),
    "ConfigValidationError": ("quantlab.strategy_lab.core", "ConfigValidationError"),
    "get_logger": ("quantlab.strategy_lab.core", "get_logger"),
    "setup_logging": ("quantlab.strategy_lab.core", "setup_logging"),
    "ExperimentTracker": ("quantlab.strategy_lab.core", "ExperimentTracker"),
    "get_tracker": ("quantlab.strategy_lab.core", "get_tracker"),
    "StrategyFactory": ("quantlab.strategy_lab.core", "StrategyFactory"),
    "StrategyConfig": ("quantlab.strategy_lab.core", "StrategyConfig"),
    # Layer 2: Data
    "FeatureBuilder": ("quantlab.strategy_lab.data", "FeatureBuilder"),
    "LabelConfig": ("quantlab.strategy_lab.data", "LabelConfig"),
    "FeatureTransformer": ("quantlab.strategy_lab.data", "FeatureTransformer"),
    "DataAligner": ("quantlab.strategy_lab.data", "DataAligner"),
    "IndicatorLoader": ("quantlab.strategy_lab.data", "IndicatorLoader"),
    "DbKDataLoader": ("quantlab.strategy_lab.data", "DbKDataLoader"),
    # Layer 3: Model
    "BaseMLModel": ("quantlab.strategy_lab.model", "BaseMLModel"),
    "BaseTrainer": ("quantlab.strategy_lab.model", "BaseTrainer"),
    "TrainResult": ("quantlab.strategy_lab.model", "TrainResult"),
    "TrainerFactory": ("quantlab.strategy_lab.model", "TrainerFactory"),
    "ModelManager": ("quantlab.strategy_lab.model", "ModelManager"),
    # Layer 4: Validation
    "MetricsCalculator": ("quantlab.strategy_lab.validation", "MetricsCalculator"),
    "RegressionMetrics": ("quantlab.strategy_lab.validation", "RegressionMetrics"),
    "ClassificationMetrics": ("quantlab.strategy_lab.validation", "ClassificationMetrics"),
    "TimeSeriesCV": ("quantlab.strategy_lab.validation", "TimeSeriesCV"),
    "create_cv": ("quantlab.strategy_lab.validation", "create_cv"),
    "create_validator": ("quantlab.strategy_lab.validation", "create_validator"),
    "SignificanceTest": ("quantlab.strategy_lab.validation", "SignificanceTest"),
    # Layer 5: Analysis
    "PerformanceMetrics": ("quantlab.strategy_lab.analysis", "PerformanceMetrics"),
    "calculate_metrics": ("quantlab.strategy_lab.analysis", "calculate_metrics"),
    "EconomicMetrics": ("quantlab.strategy_lab.analysis", "EconomicMetrics"),
    "EconomicMetricsCalculator": ("quantlab.strategy_lab.analysis", "EconomicMetricsCalculator"),
    "ICStats": ("quantlab.strategy_lab.analysis", "ICStats"),
    "CrossSectionalICAnalyzer": ("quantlab.strategy_lab.analysis", "CrossSectionalICAnalyzer"),
    "FeatureSelector": ("quantlab.strategy_lab.analysis", "FeatureSelector"),
    "FeatureReducer": ("quantlab.strategy_lab.analysis", "FeatureReducer"),
    # Layer 6: Experiment
    "BasePipeline": ("quantlab.strategy_lab.experiment", "BasePipeline"),
    "PipelineResult": ("quantlab.strategy_lab.experiment", "PipelineResult"),
    "MultiIndexTimingPipeline": ("quantlab.strategy_lab.experiment", "MultiIndexTimingPipeline"),
    "FactorCombinationPipeline": ("quantlab.strategy_lab.experiment", "FactorCombinationPipeline"),
    # Layer 7: Runner
    "BaseRunner": ("quantlab.strategy_lab.runner", "BaseRunner"),
    "RunResult": ("quantlab.strategy_lab.runner", "RunResult"),
    "RunStatus": ("quantlab.strategy_lab.runner", "RunStatus"),
    "RunnerFactory": ("quantlab.strategy_lab.runner", "RunnerFactory"),
    "SingleRunner": ("quantlab.strategy_lab.runner", "SingleRunner"),
    "BatchRunner": ("quantlab.strategy_lab.runner", "BatchRunner"),
    "RobustnessRunner": ("quantlab.strategy_lab.runner", "RobustnessRunner"),
    "MultiIndexTimingRunner": ("quantlab.strategy_lab.runner", "MultiIndexTimingRunner"),
    "FactorCombinationRunner": ("quantlab.strategy_lab.runner", "FactorCombinationRunner"),
    "ComparisonRunner": ("quantlab.strategy_lab.runner", "ComparisonRunner"),
}


__all__ = [
    # Version
    "__version__",

    # Layer 1: Core
    "ConfigManager",
    "ConfigError",
    "ConfigNotFoundError",
    "ConfigValidationError",
    "get_logger",
    "setup_logging",
    "ExperimentTracker",
    "get_tracker",
    "StrategyFactory",
    "StrategyConfig",

    # Layer 2: Data
    "FeatureBuilder",
    "LabelConfig",
    "FeatureTransformer",
    "DataAligner",
    "IndicatorLoader",
    "DbKDataLoader",

    # Layer 3: Model
    "BaseMLModel",
    "BaseTrainer",
    "TrainResult",
    "TrainerFactory",
    "ModelManager",

    # Layer 4: Validation
    "MetricsCalculator",
    "RegressionMetrics",
    "ClassificationMetrics",
    "TimeSeriesCV",
    "create_cv",
    "create_validator",
    "SignificanceTest",

    # Layer 5: Analysis
    "PerformanceMetrics",
    "calculate_metrics",
    "EconomicMetrics",
    "EconomicMetricsCalculator",
    "ICStats",
    "CrossSectionalICAnalyzer",
    "FeatureSelector",
    "FeatureReducer",

    # Layer 6: Experiment
    "BasePipeline",
    "PipelineResult",
    "MultiIndexTimingPipeline",
    "FactorCombinationPipeline",

    # Layer 7: Runner
    "BaseRunner",
    "RunResult",
    "RunStatus",
    "RunnerFactory",
    "SingleRunner",
    "BatchRunner",
    "RobustnessRunner",
    "MultiIndexTimingRunner",
    "FactorCombinationRunner",
    "ComparisonRunner",

    # Optional
    "run_dashboard",
]


def __getattr__(name: str) -> Any:
    """惰性导入常用接口，避免 import strategy_lab 时触发重依赖/副作用。"""
    if name == "run_dashboard":
        try:
            module = importlib.import_module("quantlab.strategy_lab.dashboard")
            value = getattr(module, "run_dashboard")
        except ImportError:
            value = None
        globals()[name] = value
        return value

    if name not in _EXPORTS:
        raise AttributeError(name)

    module_name, attr_name = _EXPORTS[name]
    module = importlib.import_module(module_name)
    value = getattr(module, attr_name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals().keys()) | set(__all__))
