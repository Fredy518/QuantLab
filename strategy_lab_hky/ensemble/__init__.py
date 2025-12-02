# -*- coding: utf-8 -*-
"""
组合策略框架

提供：
- StrategyPortfolio: 多策略独立回测 + 权重合成
- RegimeDetector: 基于规则的市场状态识别
- HMMRegimeDetector: 基于隐马尔可夫模型的市场状态识别
"""

from .portfolio import StrategyPortfolio
from .regime import (
    RegimeDetector,
    HMMRegimeDetector,
    RegimeState,
    create_regime_detector,
)

__all__ = [
    'StrategyPortfolio',
    'RegimeDetector',
    'HMMRegimeDetector',
    'RegimeState',
    'create_regime_detector',
]

