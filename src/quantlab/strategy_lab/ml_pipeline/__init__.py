# -*- coding: utf-8 -*-
"""
Pipelines to train ML models and plug them into strategies.
"""

from .trainer import FoldResult, WalkForwardResult, WalkForwardTrainer
from .strategy_wrappers import WeeklyRegimeModel, DailySignalModel

__all__ = [
    "FoldResult",
    "WalkForwardResult",
    "WalkForwardTrainer",
    "WeeklyRegimeModel",
    "DailySignalModel",
]
