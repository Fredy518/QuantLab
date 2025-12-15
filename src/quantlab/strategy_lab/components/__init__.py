"""
hikyuu 系统组件：EV、CN、SG、ST、MM、Layer、Risk 等
"""

# 显式导入环境判定组件 (EV)
from .environments import (
    IndicatorEnvironment,
    EV_Indicator,
    EV_ERP,
    EV_Margin,
)

# 显式导入系统有效条件组件 (CN)
from .conditions import (
    IndicatorCondition,
    CN_Indicator,
    CN_MA50,
    CN_PCR,
    CN_Basis,
    CN_Range,
    CN_And,
    CN_Or,
)

# 显式导入信号指示器组件 (SG)
from .signals import (
    IndicatorSignal,
    SG_Indicator,
    SG_ERP,
    SG_MA50,
    SG_Basis,
    SG_Extreme,
    CompositeSignal,
    SG_And,
    SG_Or,
    SG_Weighted,
    MultiIndexModelSignal,
    SG_MultiIndexModel,
)

# 显式导入止损/止盈组件 (ST/TP)
from .stoploss import (
    IndicatorStoploss,
    ST_Indicator,
    ST_MA50,
    ST_Basis,
    ST_Volatility,
    IndicatorTakeProfit,
    TP_Indicator,
    TP_ERP,
)

# 显式导入资金管理组件 (MM)
from .money_managers import (
    FixedPositionMM,
    IndicatorPositionMM,
    MultiThresholdMM,
    MM_Fixed,
    MM_Indicator,
    MM_MultiThreshold,
    MM_ERP,
)

# 显式导入分层策略组件
from .layers import (
    Layer,
    LayeredStrategyConfig,
    LayeredStrategyBuilder,
    create_layered_strategy,
)

# 显式导入风险管理组件
from .risk import (
    RiskConfig,
    RiskManager,
    DrawdownController,
    VolatilityScaler,
    PositionLimiter,
    LossStreakProtector,
    DynamicStopLoss,
    RiskBudget,
    RiskSignal,
    CompositeRiskManager,
    create_risk_manager,
)

__all__ = [
    # EV 组件
    'IndicatorEnvironment',
    'EV_Indicator',
    'EV_ERP',
    'EV_Margin',
    # CN 组件
    'IndicatorCondition',
    'CN_Indicator',
    'CN_MA50',
    'CN_PCR',
    'CN_Basis',
    'CN_Range',
    'CN_And',
    'CN_Or',
    # SG 组件
    'IndicatorSignal',
    'SG_Indicator',
    'SG_ERP',
    'SG_MA50',
    'SG_Basis',
    'SG_Extreme',
    'CompositeSignal',
    'SG_And',
    'SG_Or',
    'SG_Weighted',
    'MultiIndexModelSignal',
    'SG_MultiIndexModel',
    # ST/TP 组件
    'IndicatorStoploss',
    'ST_Indicator',
    'ST_MA50',
    'ST_Basis',
    'ST_Volatility',
    'IndicatorTakeProfit',
    'TP_Indicator',
    'TP_ERP',
    # MM 组件
    'FixedPositionMM',
    'IndicatorPositionMM',
    'MultiThresholdMM',
    'MM_Fixed',
    'MM_Indicator',
    'MM_MultiThreshold',
    'MM_ERP',
    # 分层策略
    'Layer',
    'LayeredStrategyConfig',
    'LayeredStrategyBuilder',
    'create_layered_strategy',
    # 风险管理
    'RiskConfig',
    'RiskManager',
    'DrawdownController',
    'VolatilityScaler',
    'PositionLimiter',
    'LossStreakProtector',
    'DynamicStopLoss',
    'RiskBudget',
    'RiskSignal',
    'CompositeRiskManager',
    'create_risk_manager',
]
