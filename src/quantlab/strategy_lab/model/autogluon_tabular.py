# -*- coding: utf-8 -*-
"""
AutoGluon Tabular wrapper as a research-time AutoML plugin.

Notes:
- Optional dependency: will raise ImportError with a clear hint if missing.
- Keeps the same interface as BaseMLModel so it can plug into existing
  validators/backtests. Fit/predict operate on pandas DataFrames.

Note: This file was migrated from ml_models/autogluon_tabular.py as part of the
model layer restructuring (Task 8.1).
"""

from pathlib import Path
from typing import Any, Iterable, Optional, Tuple, Union

import numpy as np
import pandas as pd

from .base import BaseMLModel
from ..core.logging import get_logger

logger = get_logger('model.autogluon')

try:
    from autogluon.tabular import TabularPredictor
except Exception:  # pragma: no cover - optional dependency
    TabularPredictor = None

__all__ = ["AutoGluonTabularModel"]


class AutoGluonTabularModel(BaseMLModel):
    """Thin wrapper around TabularPredictor."""

    def __init__(
        self,
        problem_type: Optional[str] = None,
        eval_metric: Optional[str] = None,
        presets: Optional[str] = "medium_quality",
        time_limit: Optional[int] = None,
        hyperparameters: Optional[dict] = None,
        verbosity: int = 2,
    ):
        if TabularPredictor is None:
            raise ImportError("autogluon.tabular is required for AutoGluonTabularModel; please install autogluon.")
        self.problem_type = problem_type
        self.eval_metric = eval_metric
        self.presets = presets
        self.time_limit = time_limit
        self.hyperparameters = hyperparameters
        self.verbosity = verbosity
        self.predictor: Optional[TabularPredictor] = None
        self._train_data: Optional[pd.DataFrame] = None  # Cache for feature importance

    def fit(
        self,
        X: pd.DataFrame | np.ndarray,
        y: Iterable,
        eval_set: Optional[Tuple[Any, Any]] = None,
        sample_weight: Optional[np.ndarray] = None,
    ):
        # Validate inputs
        X, y = self._validate_X_y(X, y)

        # Convert to DataFrame if needed
        if isinstance(X, np.ndarray):
            X = pd.DataFrame(X, columns=[f'feature_{i}' for i in range(X.shape[1])])

        df = X.copy()
        label_col = "__label__"
        df[label_col] = list(y)

        try:
            self.predictor = TabularPredictor(
                label=label_col,
                problem_type=self.problem_type,
                eval_metric=self.eval_metric,
                verbosity=self.verbosity,
            )

            fit_kwargs = {}
            if sample_weight is not None:
                if len(sample_weight) != len(df):
                    raise ValueError("sample_weight must have the same length as X")
                df["__sample_weight__"] = sample_weight
                fit_kwargs["sample_weight"] = "__sample_weight__"

            if eval_set is not None:
                X_val, y_val = eval_set
                X_val, y_val = self._validate_X_y(X_val, y_val, require_finite=False)

                if isinstance(X_val, np.ndarray):
                    X_val = pd.DataFrame(X_val, columns=X.columns)

                val_df = X_val.copy()
                val_df[label_col] = list(y_val)
                fit_kwargs["tuning_data"] = val_df

            self.predictor.fit(
                train_data=df,
                presets=self.presets,
                time_limit=self.time_limit,
                hyperparameters=self.hyperparameters,
                **fit_kwargs,
            )

            # Cache training data for feature importance (without label and sample_weight)
            feature_cols = [c for c in df.columns if c not in [label_col, "__sample_weight__"]]
            self._train_data = df[feature_cols].copy()

            self._is_fitted = True
            return self

        except Exception as e:
            logger.error(f"Failed to fit AutoGluon model: {e}")
            raise RuntimeError(f"AutoGluon training failed: {e}") from e

    def predict(self, X: Union[pd.DataFrame, np.ndarray]) -> np.ndarray:
        self._require_fitted()

        # Validate input
        X = self._validate_X(X)

        # Convert to DataFrame if needed
        if isinstance(X, np.ndarray):
            X = pd.DataFrame(X, columns=self._train_data.columns)

        try:
            predictions = self.predictor.predict(X)
            return predictions.values
        except Exception as e:
            logger.error(f"Prediction failed: {e}")
            raise RuntimeError(f"AutoGluon prediction failed: {e}") from e

    def predict_proba(self, X: Union[pd.DataFrame, np.ndarray]) -> np.ndarray:
        self._require_fitted()

        # Validate input
        X = self._validate_X(X)

        # Convert to DataFrame if needed
        if isinstance(X, np.ndarray):
            X = pd.DataFrame(X, columns=self._train_data.columns)

        try:
            # For classification, TabularPredictor returns a DataFrame of class probs
            proba_df = self.predictor.predict_proba(X)
            return proba_df.values
        except Exception as e:
            logger.error(f"Probability prediction failed: {e}")
            raise RuntimeError(f"AutoGluon probability prediction failed: {e}") from e

    def feature_importance(self, data: Optional[pd.DataFrame] = None) -> Optional[np.ndarray]:
        """
        Return feature importances if available.
        
        Parameters
        ----------
        data : pd.DataFrame, optional
            Data to compute feature importance on. If None, uses cached training data.
            
        Returns
        -------
        np.ndarray or None
            Feature importance values, or None if not available.
        """
        self._require_fitted()
        
        # Use provided data, cached data, or try to load from predictor
        eval_data = data
        if eval_data is None:
            eval_data = self._train_data
        
        if eval_data is None:
            # Try to load from predictor's internal storage
            try:
                eval_data = self.predictor.load_data_internal("train")
            except Exception as e:
                logger.debug(f"Failed to load training data from predictor: {e}")
        
        if eval_data is None:
            return None
        
        try:
            imp_df = self.predictor.feature_importance(eval_data, silent=True)
            if imp_df is not None and "importance" in imp_df.columns:
                return imp_df["importance"].to_numpy()
        except Exception as e:
            logger.debug(f"Failed to compute feature importance: {e}")
        
        return None

    def save(self, path: str | Path):
        self._require_fitted()
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        # TabularPredictor handles its own directory; ensure directory exists
        self.predictor.save(str(path))

    @classmethod
    def load(cls, path: str | Path) -> "AutoGluonTabularModel":
        if TabularPredictor is None:
            raise ImportError("autogluon.tabular is required to load AutoGluonTabularModel; please install autogluon.")
        predictor = TabularPredictor.load(str(path))
        obj = cls(
            problem_type=predictor.problem_type,
            eval_metric=predictor.eval_metric,
            presets=None,
            time_limit=None,
            hyperparameters=None,
            verbosity=predictor.verbosity,
        )
        obj.predictor = predictor
        return obj

    def _require_fitted(self):
        if self.predictor is None:
            raise RuntimeError("AutoGluonTabularModel is not fitted yet.")
