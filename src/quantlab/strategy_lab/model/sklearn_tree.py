# -*- coding: utf-8 -*-
"""
用于快速基线的 sklearn 树模型封装。

支持分类和回归模型。

注意：此文件从 ml_models/sklearn_tree.py 迁移而来，是
模型层重构的一部分（任务 8.1）。
"""

from typing import Iterable, Optional, Union

import numpy as np
import pandas as pd

from .base import BaseMLModel
from ..core.logging import get_logger

logger = get_logger('model.sklearn')

try:
    from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
    from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
    HAS_SKLEARN = True
except Exception:  # pragma: no cover - optional dependency
    RandomForestClassifier = None
    RandomForestRegressor = None
    DecisionTreeClassifier = None
    DecisionTreeRegressor = None
    HAS_SKLEARN = False

__all__ = [
    "SklearnRFModel",
    "SklearnDTModel",
    "SklearnRFRegressorModel",
    "SklearnDTRegressorModel",
]


class _SklearnTree(BaseMLModel):
    """树模型的共享 sklearn 接口。"""

    def __init__(self, model_cls, **params):
        super().__init__()  # Initialize _is_fitted
        if not HAS_SKLEARN or model_cls is None:
            raise ImportError("scikit-learn is required for sklearn tree models; please install scikit-learn.")
        self.model = model_cls(**params)

    def fit(
        self,
        X: Union[pd.DataFrame, np.ndarray],
        y: Iterable,
        eval_set=None,
        sample_weight: Optional[np.ndarray] = None,
    ):
        # Validate inputs
        X, y = self._validate_X_y(X, y)

        try:
            # Note: sklearn trees don't use eval_set, parameter kept for interface compatibility
            result = self.model.fit(X, y, sample_weight=sample_weight)
            self._is_fitted = True
            return result
        except Exception as e:
            logger.error(f"Failed to fit sklearn tree model: {e}")
            raise RuntimeError(f"Sklearn tree training failed: {e}") from e

    def predict(self, X: Union[pd.DataFrame, np.ndarray]) -> np.ndarray:
        self._require_fitted()

        # Validate input
        X = self._validate_X(X)

        try:
            return self.model.predict(X)
        except Exception as e:
            logger.error(f"Sklearn tree prediction failed: {e}")
            raise RuntimeError(f"Sklearn tree prediction failed: {e}") from e

    def predict_proba(self, X: Union[pd.DataFrame, np.ndarray]) -> np.ndarray:
        self._require_fitted()

        if not hasattr(self.model, "predict_proba"):
            raise NotImplementedError("predict_proba not supported for this model (regression models don't have this method).")

        # Validate input
        X = self._validate_X(X)

        try:
            return self.model.predict_proba(X)
        except Exception as e:
            logger.error(f"Sklearn tree probability prediction failed: {e}")
            raise RuntimeError(f"Sklearn tree probability prediction failed: {e}") from e

    def feature_importance(self) -> Optional[np.ndarray]:
        if hasattr(self.model, "feature_importances_"):
            return self.model.feature_importances_
        return None


# =============================================================================
# Classification Models
# =============================================================================

class SklearnRFModel(_SklearnTree):
    """RandomForestClassifier wrapper."""

    def __init__(self, **params):
        super().__init__(RandomForestClassifier, **params)


class SklearnDTModel(_SklearnTree):
    """DecisionTreeClassifier wrapper."""

    def __init__(self, **params):
        super().__init__(DecisionTreeClassifier, **params)


# =============================================================================
# Regression Models
# =============================================================================

class SklearnRFRegressorModel(_SklearnTree):
    """RandomForestRegressor wrapper."""

    def __init__(self, **params):
        super().__init__(RandomForestRegressor, **params)

    def predict_proba(self, X: pd.DataFrame | np.ndarray) -> np.ndarray:
        raise NotImplementedError("predict_proba is not available for regression models.")


class SklearnDTRegressorModel(_SklearnTree):
    """DecisionTreeRegressor wrapper."""

    def __init__(self, **params):
        super().__init__(DecisionTreeRegressor, **params)

    def predict_proba(self, X: pd.DataFrame | np.ndarray) -> np.ndarray:
        raise NotImplementedError("predict_proba is not available for regression models.")
