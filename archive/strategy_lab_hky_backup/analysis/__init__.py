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

# Performance analysis
from strategy_lab_hky.analysis.performance import (
    PerformanceMetrics,
    calculate_metrics,
    compare_strategies,
    generate_report,
)

# Attribution analysis
from strategy_lab_hky.analysis.attribution import (
    TriggerAttribution,
    analyze_triggers,
    analyze_trade_timing,
    generate_attribution_report,
)

# Feature evaluation
from strategy_lab_hky.analysis.feature_evaluator import (
    # Metadata
    load_feature_metadata,
    get_scoring_config,
    get_indicator_info,
    # Target building
    TargetBuilder,
    TargetConfig,
    # IC analysis (from feature_evaluator)
    ICAnalyzer,
    ICResult,
    # Feature reduction
    FeatureReducer,
    # Feature selection
    FeatureSelector,
    FeatureScore,
    # OOS validation
    OOSValidator,
    OOSResult,
    # Pipeline
    run_feature_evaluation_pipeline,
)

# Economic metrics
from strategy_lab_hky.analysis.economic_metrics import (
    EconomicMetrics,
    EconomicMetricsCalculator,
    calculate_annualized_return,
    calculate_sharpe_ratio,
    calculate_max_drawdown,
    calculate_sortino_ratio,
    calculate_calmar_ratio,
    calculate_information_ratio,
)

# IC/IR analysis
from strategy_lab_hky.analysis.ic_analyzer import (
    ICStats,
    ICAnalysisResult,
    CrossSectionalICAnalyzer,
    MultiFactorICAnalyzer,
    calculate_ic,
    calculate_rank_ic,
    calculate_rolling_ic,
    calculate_ic_decay,
)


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
