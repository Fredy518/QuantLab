# -*- coding: utf-8 -*-
"""
风险控制组件

提供全面的风险管理功能：
- 回撤控制
- 波动率缩放
- 最大持仓限制
- 连续亏损保护
- 动态止损
- 风险预算
"""

from .risk_manager import (
    RiskConfig,
    RiskSignal,
    DrawdownController,
    VolatilityScaler,
    PositionLimiter,
    LossStreakProtector,
    DynamicStopLoss,
    RiskBudget,
    CompositeRiskManager,
    create_risk_manager,
)

# 设置别名：RiskManager 指向 CompositeRiskManager
RiskManager = CompositeRiskManager

__all__ = [
    'RiskConfig',
    'RiskSignal',
    'RiskManager',
    'DrawdownController',
    'VolatilityScaler',
    'PositionLimiter',
    'LossStreakProtector',
    'DynamicStopLoss',
    'RiskBudget',
    'CompositeRiskManager',
    'create_risk_manager',
]
