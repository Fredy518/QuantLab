# -*- coding: utf-8 -*-
"""
Experiment Layer for strategy_lab_hky.

This layer contains specialized experiment modules that combine components
from lower layers (data, model, validation, analysis) to implement
complete experimental workflows.

Current experiments:
- multi_index_timing: Multi-index timing prediction
- factor_combination: Factor combination and ensemble

Requirements: 1.3, 5.4
"""

# Base classes
from .base_pipeline import (
    BasePipeline,
    PipelineError,
    PipelineResult,
    PipelineStatus,
)

# Multi-Index Timing Pipeline
from .multi_index_timing.pipeline import MultiIndexTimingPipeline

# Factor Combination Pipeline
from .factor_combination.pipeline import FactorCombinationPipeline

__all__ = [
    # Base classes
    "BasePipeline",
    "PipelineError",
    "PipelineResult",
    "PipelineStatus",
    # Pipelines
    "MultiIndexTimingPipeline",
    "FactorCombinationPipeline",
]
