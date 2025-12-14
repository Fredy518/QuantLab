"""
分析层模块 (Analysis Layer)

提供性能分析、归因分析、特征评估、经济指标计算和 IC/IR 分析功能。

公共接口:
- PerformanceMetrics: 绩效指标数据类
- calculate_metrics: 计算绩效指标
- compare_strategies: 对比多个策略
- generate_report: 生成绩效报告

- TriggerAttribution: 触发归因分析
- analyze_triggers: 分析交易触发来源
- analyze_trade_timing: 分析交易时机
- generate_attribution_report: 生成归因分析报告

- TargetBuilder: 收益率目标构建器
- ICAnalyzer: IC 分析器（来自 feature_evaluator）
- FeatureReducer: 特征约简器
- FeatureSelector: 特征选择器
- OOSValidator: 样本外验证器

- EconomicMetrics: 经济指标数据类
- EconomicMetricsCalculator: 经济指标计算器

- ICStats: IC 统计结果
- CrossSectionalICAnalyzer: 横截面 IC 分析器
- MultiFactorICAnalyzer: 多因子 IC 分析器
"""

from __future__ import annotations

from typing import Any


_EXPORTS: dict[str, tuple[str, str]] = {
    # Performance
    "PerformanceMetrics": ("quantlab.strategy_lab.analysis.performance", "PerformanceMetrics"),
    "calculate_metrics": ("quantlab.strategy_lab.analysis.performance", "calculate_metrics"),
    "compare_strategies": ("quantlab.strategy_lab.analysis.performance", "compare_strategies"),
    "generate_report": ("quantlab.strategy_lab.analysis.performance", "generate_report"),
    # Attribution
    "TriggerAttribution": ("quantlab.strategy_lab.analysis.attribution", "TriggerAttribution"),
    "analyze_triggers": ("quantlab.strategy_lab.analysis.attribution", "analyze_triggers"),
    "analyze_trade_timing": ("quantlab.strategy_lab.analysis.attribution", "analyze_trade_timing"),
    "generate_attribution_report": ("quantlab.strategy_lab.analysis.attribution", "generate_attribution_report"),
    # Feature evaluation
    "load_feature_metadata": ("quantlab.strategy_lab.analysis.feature_evaluator", "load_feature_metadata"),
    "get_scoring_config": ("quantlab.strategy_lab.analysis.feature_evaluator", "get_scoring_config"),
    "get_indicator_info": ("quantlab.strategy_lab.analysis.feature_evaluator", "get_indicator_info"),
    "TargetBuilder": ("quantlab.strategy_lab.analysis.feature_evaluator", "TargetBuilder"),
    "TargetConfig": ("quantlab.strategy_lab.analysis.feature_evaluator", "TargetConfig"),
    "ICAnalyzer": ("quantlab.strategy_lab.analysis.feature_evaluator", "ICAnalyzer"),
    "ICResult": ("quantlab.strategy_lab.analysis.feature_evaluator", "ICResult"),
    "FeatureReducer": ("quantlab.strategy_lab.analysis.feature_evaluator", "FeatureReducer"),
    "FeatureSelector": ("quantlab.strategy_lab.analysis.feature_evaluator", "FeatureSelector"),
    "FeatureScore": ("quantlab.strategy_lab.analysis.feature_evaluator", "FeatureScore"),
    "OOSValidator": ("quantlab.strategy_lab.analysis.feature_evaluator", "OOSValidator"),
    "OOSResult": ("quantlab.strategy_lab.analysis.feature_evaluator", "OOSResult"),
    "run_feature_evaluation_pipeline": ("quantlab.strategy_lab.analysis.feature_evaluator", "run_feature_evaluation_pipeline"),
    # Economic metrics
    "EconomicMetrics": ("quantlab.strategy_lab.analysis.economic_metrics", "EconomicMetrics"),
    "EconomicMetricsCalculator": ("quantlab.strategy_lab.analysis.economic_metrics", "EconomicMetricsCalculator"),
    "calculate_annualized_return": ("quantlab.strategy_lab.analysis.economic_metrics", "calculate_annualized_return"),
    "calculate_sharpe_ratio": ("quantlab.strategy_lab.analysis.economic_metrics", "calculate_sharpe_ratio"),
    "calculate_max_drawdown": ("quantlab.strategy_lab.analysis.economic_metrics", "calculate_max_drawdown"),
    "calculate_sortino_ratio": ("quantlab.strategy_lab.analysis.economic_metrics", "calculate_sortino_ratio"),
    "calculate_calmar_ratio": ("quantlab.strategy_lab.analysis.economic_metrics", "calculate_calmar_ratio"),
    "calculate_information_ratio": ("quantlab.strategy_lab.analysis.economic_metrics", "calculate_information_ratio"),
    # IC/IR analysis
    "ICStats": ("quantlab.strategy_lab.analysis.ic_analyzer", "ICStats"),
    "ICAnalysisResult": ("quantlab.strategy_lab.analysis.ic_analyzer", "ICAnalysisResult"),
    "CrossSectionalICAnalyzer": ("quantlab.strategy_lab.analysis.ic_analyzer", "CrossSectionalICAnalyzer"),
    "MultiFactorICAnalyzer": ("quantlab.strategy_lab.analysis.ic_analyzer", "MultiFactorICAnalyzer"),
    "calculate_ic": ("quantlab.strategy_lab.analysis.ic_analyzer", "calculate_ic"),
    "calculate_rank_ic": ("quantlab.strategy_lab.analysis.ic_analyzer", "calculate_rank_ic"),
    "calculate_rolling_ic": ("quantlab.strategy_lab.analysis.ic_analyzer", "calculate_rolling_ic"),
    "calculate_ic_decay": ("quantlab.strategy_lab.analysis.ic_analyzer", "calculate_ic_decay"),
}


__all__ = [
    # Performance
    'PerformanceMetrics',
    'calculate_metrics',
    'compare_strategies',
    'generate_report',
    # Attribution
    'TriggerAttribution',
    'analyze_triggers',
    'analyze_trade_timing',
    'generate_attribution_report',
    # Feature evaluation
    'load_feature_metadata',
    'get_scoring_config',
    'get_indicator_info',
    'TargetBuilder',
    'TargetConfig',
    'ICAnalyzer',
    'ICResult',
    'FeatureReducer',
    'FeatureSelector',
    'FeatureScore',
    'OOSValidator',
    'OOSResult',
    'run_feature_evaluation_pipeline',
    # Economic metrics
    'EconomicMetrics',
    'EconomicMetricsCalculator',
    'calculate_annualized_return',
    'calculate_sharpe_ratio',
    'calculate_max_drawdown',
    'calculate_sortino_ratio',
    'calculate_calmar_ratio',
    'calculate_information_ratio',
    # IC/IR analysis
    'ICStats',
    'ICAnalysisResult',
    'CrossSectionalICAnalyzer',
    'MultiFactorICAnalyzer',
    'calculate_ic',
    'calculate_rank_ic',
    'calculate_rolling_ic',
    'calculate_ic_decay',
]


def __getattr__(name: str) -> Any:
    """惰性导入分析层公共符号，避免在 import 时触发重依赖/副作用。"""
    if name not in _EXPORTS:
        raise AttributeError(name)

    module_name, attr_name = _EXPORTS[name]
    import importlib

    module = importlib.import_module(module_name)
    value = getattr(module, attr_name)
    globals()[name] = value
    return value
