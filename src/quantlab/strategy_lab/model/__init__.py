# -*- coding: utf-8 -*-
"""
Model Layer for strategy_lab_hky.

This module provides unified interfaces for model training and ML models, including:
- BaseMLModel: Abstract base class for all ML models
- LGBMClassifierModel, LGBMRegressorModel: LightGBM wrappers
- SklearnRFModel, SklearnDTModel: Sklearn tree-based classifiers
- SklearnRFRegressorModel, SklearnDTRegressorModel: Sklearn tree-based regressors
- AutoGluonTabularModel: AutoGluon AutoML wrapper
- ModelManager, ModelMetadata: Model persistence and versioning
- BaseTrainer: Abstract base class for all trainers
- TrainerFactory: Factory for creating trainers
- TrainResult: Standardized training result container

The model layer sits at Layer 3 in the architecture, depending on:
- Core Layer (config, logging)
- Data Layer (feature loading)

And is used by:
- Validation Layer
- Analysis Layer
- Experiment Layer
- Runner Layer

Requirements: 1.3 (explicit exports, no wildcard imports)

Note: This module was restructured as part of Task 8 (ml_models → model migration).
Use `from quantlab.strategy_lab.model import ...` for all imports.
"""

# Base ML model class
from .base import BaseMLModel

# LightGBM models
from .lgbm import (
    LGBMClassifierModel,
    LGBMRegressorModel,
)

# Sklearn tree-based models
from .sklearn_tree import (
    SklearnRFModel,
    SklearnDTModel,
    SklearnRFRegressorModel,
    SklearnDTRegressorModel,
)

# AutoGluon model
from .autogluon_tabular import AutoGluonTabularModel

# Model management
from .model_manager import (
    ModelManager,
    ModelMetadata,
)

# Base trainer and result types
from .base_trainer import (
    BaseTrainer,
    TrainResult,
    TrainerError,
)

# Trainer factory and concrete trainers
from .trainer_factory import (
    TrainerFactory,
    LGBMTrainer,
    RFTrainer,
    DTTrainer,
    TrainerCreationError,
)


__all__ = [
    # Base ML model
    "BaseMLModel",
    # LightGBM models
    "LGBMClassifierModel",
    "LGBMRegressorModel",
    # Sklearn classifiers
    "SklearnRFModel",
    "SklearnDTModel",
    # Sklearn regressors
    "SklearnRFRegressorModel",
    "SklearnDTRegressorModel",
    # AutoML
    "AutoGluonTabularModel",
    # Model management
    "ModelManager",
    "ModelMetadata",
    # Base trainer and types
    "BaseTrainer",
    "TrainResult",
    "TrainerError",
    # Factory
    "TrainerFactory",
    # Concrete trainers
    "LGBMTrainer",
    "RFTrainer",
    "DTTrainer",
    # Exceptions
    "TrainerCreationError",
]
