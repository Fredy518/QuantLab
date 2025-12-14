# -*- coding: utf-8 -*-
"""
Shared machine learning model abstractions for strategy_lab_hky.

Provides a thin base class that standardizes fit/predict/predict_proba and
simple save/load helpers built on joblib. Concrete models (LightGBM, sklearn)
should subclass BaseMLModel and implement the abstract methods.

Note: This file was migrated from ml_models/base.py as part of the
model layer restructuring (Task 8.1).
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Iterable, Optional, Tuple, Union

import joblib
import numpy as np
import pandas as pd

from ..core.logging import get_logger

logger = get_logger('model')

__all__ = ["BaseMLModel"]


class BaseMLModel(ABC):
    """Abstract base model with a minimal sklearn-like interface."""

    def __init__(self):
        self._is_fitted = False

    def _validate_X_y(
        self,
        X: Union[pd.DataFrame, np.ndarray],
        y: Iterable,
        require_finite: bool = True
    ):
        """Validate input data X and y."""
        if X is None:
            raise ValueError("X cannot be None")

        if y is None:
            raise ValueError("y cannot be None")

        # Convert to numpy arrays for validation
        if isinstance(X, pd.DataFrame):
            if X.empty:
                raise ValueError("X cannot be empty")
            X_array = X.values
        elif isinstance(X, np.ndarray):
            if X.size == 0:
                raise ValueError("X cannot be empty")
            X_array = X
        else:
            raise TypeError(f"X must be pandas DataFrame or numpy array, got {type(X)}")

        y_array = np.asarray(y)
        if y_array.size == 0:
            raise ValueError("y cannot be empty")

        # Check dimensions
        if X_array.shape[0] != y_array.shape[0]:
            raise ValueError(
                f"X and y must have the same number of samples. "
                f"Got X: {X_array.shape[0]}, y: {y_array.shape[0]}"
            )

        # Check for NaN/inf if required
        if require_finite:
            if not np.isfinite(X_array).all():
                raise ValueError("X contains NaN or infinite values")

            if not np.isfinite(y_array).all():
                raise ValueError("y contains NaN or infinite values")

        return X, y

    def _validate_X(
        self,
        X: Union[pd.DataFrame, np.ndarray],
        require_finite: bool = True
    ):
        """Validate input data X."""
        if X is None:
            raise ValueError("X cannot be None")

        if isinstance(X, pd.DataFrame):
            if X.empty:
                raise ValueError("X cannot be empty")
            X_array = X.values
        elif isinstance(X, np.ndarray):
            if X.size == 0:
                raise ValueError("X cannot be empty")
            X_array = X
        else:
            raise TypeError(f"X must be pandas DataFrame or numpy array, got {type(X)}")

        if require_finite and not np.isfinite(X_array).all():
            raise ValueError("X contains NaN or infinite values")

        return X

    def _require_fitted(self):
        """Check if model is fitted."""
        if not self._is_fitted:
            raise RuntimeError(f"{self.__class__.__name__} is not fitted yet. Call fit() first.")

    @abstractmethod
    def fit(
        self,
        X: Union[pd.DataFrame, np.ndarray],
        y: Iterable,
        eval_set: Optional[Tuple[Any, Any]] = None,
        sample_weight: Optional[np.ndarray] = None,
    ):
        """Train the model."""
        raise NotImplementedError

    @abstractmethod
    def predict(self, X: Union[pd.DataFrame, np.ndarray]) -> np.ndarray:
        """Return point predictions."""
        raise NotImplementedError

    def predict_proba(self, X: Union[pd.DataFrame, np.ndarray]) -> np.ndarray:
        """Return class probabilities if supported by the model."""
        raise NotImplementedError("predict_proba not implemented for this model.")

    def feature_importance(self) -> Optional[np.ndarray]:
        """Return feature importances if supported by the model."""
        return None

    def save(self, path: Union[str, Path]):
        """Persist the fitted model."""
        try:
            path = Path(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            joblib.dump(self, path)
            logger.info(f"Model saved to {path}")
        except Exception as e:
            logger.error(f"Failed to save model to {path}: {e}")
            raise

    @classmethod
    def load(cls, path: Union[str, Path]) -> "BaseMLModel":
        """Load a previously saved model."""
        try:
            path = Path(path)
            if not path.exists():
                raise FileNotFoundError(f"Model file not found: {path}")

            model = joblib.load(path)
            logger.info(f"Model loaded from {path}")
            return model
        except Exception as e:
            logger.error(f"Failed to load model from {path}: {e}")
            raise
