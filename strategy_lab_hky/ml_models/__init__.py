# -*- coding: utf-8 -*-
"""
Tree-based ML model wrappers (LightGBM, sklearn) for strategy_lab_hky.
"""

from .base import BaseMLModel
from .lgbm import LGBMClassifierModel, LGBMRegressorModel
from .sklearn_tree import (
    SklearnRFModel,
    SklearnDTModel,
    SklearnRFRegressorModel,
    SklearnDTRegressorModel,
)
from .autogluon_tabular import AutoGluonTabularModel
from .model_manager import ModelManager, ModelMetadata

__all__ = [
    "BaseMLModel",
    # LightGBM
    "LGBMClassifierModel",
    "LGBMRegressorModel",
    # sklearn classifiers
    "SklearnRFModel",
    "SklearnDTModel",
    # sklearn regressors
    "SklearnRFRegressorModel",
    "SklearnDTRegressorModel",
    # AutoML
    "AutoGluonTabularModel",
    # Model management
    "ModelManager",
    "ModelMetadata",
]
