# -*- coding: utf-8 -*-
"""
Runner Layer for strategy_lab_hky.

This module provides unified interfaces for running experiments, including:
- BaseRunner: Abstract base class for all runners
- RunnerFactory: Factory for creating runners
- RunResult: Standardized run result container
- RunStatus: Enumeration of run statuses

Concrete Runners:
- SingleRunner: Single strategy backtest runner
- BatchRunner: Batch strategy backtest runner
- RobustnessRunner: Robustness testing runner
- MultiIndexTimingRunner: Multi-index timing experiment runner
- FactorCombinationRunner: Factor combination experiment runner
- ComparisonRunner: Experiment comparison runner

The runner layer sits at Layer 7 in the architecture, depending on:
- Core Layer (config, logging)
- Data Layer (feature loading)
- Model Layer (trainers)
- Validation Layer (metrics)
- Analysis Layer (performance)
- Experiment Layer (pipelines)

Requirements: 1.3 (explicit exports, no wildcard imports)
"""

# Base runner and result types
from .base_runner import (
    BaseRunner,
    RunResult,
    RunStatus,
    RunnerError,
)

# Concrete runner implementations
from .run_single import SingleRunner
from .run_batch import BatchRunner
from .run_robustness import RobustnessRunner, RobustnessTestResult
from .run_multi_index_timing import MultiIndexTimingRunner
from .run_factor_combination import FactorCombinationRunner
from .run_comparison import ComparisonRunner

# Runner factory
from .runner_factory import (
    RunnerFactory,
    RunnerCreationError,
)

# Utilities
from .utils import (
    load_price_data,
    run_cost_sensitivity,
    run_parameter_perturbation,
)


__all__ = [
    # Base classes and types
    "BaseRunner",
    "RunResult",
    "RunStatus",
    "RunnerError",
    # Factory
    "RunnerFactory",
    "RunnerCreationError",
    # Concrete runners
    "SingleRunner",
    "BatchRunner",
    "RobustnessRunner",
    "RobustnessTestResult",
    "MultiIndexTimingRunner",
    "FactorCombinationRunner",
    "ComparisonRunner",
    # Utilities
    "load_price_data",
    "run_cost_sensitivity",
    "run_parameter_perturbation",
]
