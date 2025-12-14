"""
评估工具集 (Evaluation Toolkit)
================================

提供因子评估、策略评估、稳健性检验等研究工具。

核心模块:
- factor: 因子评估（IC/IR、分层回测、显著性检验）
- strategy: 策略评估（收益、夏普、最大回撤、归因分析）
- robustness: 稳健性检验（参数敏感性、稳定性分析）

使用示例:
    from quantlab.eval import evaluate_factor, evaluate_strategy
    
    # 因子评估
    report = evaluate_factor(factor_series, returns_series)
    print(report.ic_mean, report.icir)
    
    # 策略评估
    strategy_report = evaluate_strategy(backtest_result)
    print(strategy_report.total_return, strategy_report.sharpe)
"""

from .factor import (
    FactorReport,
    evaluate_factor,
)

from .strategy import (
    StrategyReport,
    evaluate_strategy,
)

from .robustness import (
    RobustnessReport,
    ParameterSensitivityResult,
    StabilityAnalysisResult,
    check_robustness,
)

__all__ = [
    'FactorReport',
    'evaluate_factor',
    'StrategyReport',
    'evaluate_strategy',
    'RobustnessReport',
    'ParameterSensitivityResult',
    'StabilityAnalysisResult',
    'check_robustness',
]
