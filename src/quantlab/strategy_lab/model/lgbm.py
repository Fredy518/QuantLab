# -*- coding: utf-8 -*-
"""
符合 BaseMLModel 的 LightGBM 封装。

这些封装保持依赖可选：如果未安装 LightGBM，构造函数
将抛出带有清晰消息的 ImportError。

注意：此文件从 ml_models/lgbm.py 迁移而来，是
模型层重构的一部分（任务 8.1）。
"""

from typing import Any, Iterable, Optional, Tuple, Union

import numpy as np
import pandas as pd

from .base import BaseMLModel
from ..core.logging import get_logger

logger = get_logger('model.lgbm')

try:
    import lightgbm as lgb
except Exception:  # pragma: no cover - optional dependency
    lgb = None

__all__ = ["LGBMClassifierModel", "LGBMRegressorModel"]


class _BaseLGBM(BaseMLModel):
    """共享的 LightGBM 接口。"""

    def __init__(self, model_cls, **params):
        super().__init__()  # Initialize _is_fitted
        if lgb is None:
            raise ImportError("lightgbm is required for LGBM*Model; please install lightgbm.")
        self.model = model_cls(**params)

    def fit(
        self,
        X: Union[pd.DataFrame, np.ndarray],
        y: Iterable,
        eval_set: Optional[Tuple[Any, Any]] = None,
        sample_weight: Optional[np.ndarray] = None,
    ):
        # Validate inputs
        X, y = self._validate_X_y(X, y)

        try:
            evals = None
            if eval_set is not None:
                X_val, y_val = eval_set
                X_val, y_val = self._validate_X_y(X_val, y_val, require_finite=False)
                evals = [(X_val, y_val)]

            result = self.model.fit(
                X,
                y,
                eval_set=evals,
                sample_weight=sample_weight,
            )

            self._is_fitted = True
            return result

        except Exception as e:
            logger.error(f"Failed to fit LightGBM model: {e}")
            raise RuntimeError(f"LightGBM training failed: {e}") from e

    def predict(self, X: Union[pd.DataFrame, np.ndarray]) -> np.ndarray:
        self._require_fitted()

        # Validate input
        X = self._validate_X(X)

        try:
            return self.model.predict(X)
        except Exception as e:
            logger.error(f"LightGBM prediction failed: {e}")
            raise RuntimeError(f"LightGBM prediction failed: {e}") from e

    def predict_proba(self, X: Union[pd.DataFrame, np.ndarray]) -> np.ndarray:
        self._require_fitted()

        if not hasattr(self.model, "predict_proba"):
            raise NotImplementedError("predict_proba not supported for this LightGBM model.")

        # Validate input
        X = self._validate_X(X)

        try:
            return self.model.predict_proba(X)
        except Exception as e:
            logger.error(f"LightGBM probability prediction failed: {e}")
            raise RuntimeError(f"LightGBM probability prediction failed: {e}") from e

    def feature_importance(self) -> Optional[np.ndarray]:
        if hasattr(self.model, "feature_importances_"):
            return self.model.feature_importances_
        return None


class LGBMClassifierModel(_BaseLGBM):
    """LightGBM classifier wrapper."""

    def __init__(self, **params):
        super().__init__(lgb.LGBMClassifier, **params)


class LGBMRegressorModel(_BaseLGBM):
    """LightGBM regressor wrapper."""

    def __init__(self, **params):
        super().__init__(lgb.LGBMRegressor, **params)
