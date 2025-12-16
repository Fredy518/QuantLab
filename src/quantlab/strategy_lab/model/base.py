# -*- coding: utf-8 -*-
"""
策略实验室共享的机器学习模型抽象

为 strategy_lab_hky 提供标准化的拟合/预测/预测概率接口，
以及基于 joblib 的简单保存/加载辅助函数。
具体模型（LightGBM、sklearn）应继承 BaseMLModel 并实现抽象方法。

注意：本文件从 ml_models/base.py 迁移而来，是模型层重构的一部分（任务 8.1）。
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
    """具有最小 sklearn 风格接口的抽象基模型。"""

    def __init__(self):
        self._is_fitted = False

    def _validate_X_y(
        self,
        X: Union[pd.DataFrame, np.ndarray],
        y: Iterable,
        require_finite: bool = True
    ):
        """验证输入数据 X 和 y。"""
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
        """验证输入数据 X。"""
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
        """检查模型是否已拟合。"""
        if not self._is_fitted:
            raise RuntimeError(f"{self.__class__.__name__} 未拟合。请先调用 fit()。")

    @abstractmethod
    def fit(
        self,
        X: Union[pd.DataFrame, np.ndarray],
        y: Iterable,
        eval_set: Optional[Tuple[Any, Any]] = None,
        sample_weight: Optional[np.ndarray] = None,
    ):
        """训练模型。"""
        raise NotImplementedError

    @abstractmethod
    def predict(self, X: Union[pd.DataFrame, np.ndarray]) -> np.ndarray:
        """返回点预测。"""
        raise NotImplementedError

    def predict_proba(self, X: Union[pd.DataFrame, np.ndarray]) -> np.ndarray:
        """如果模型支持，返回类别概率。"""
        raise NotImplementedError("predict_proba 对此模型未实现。")

    def feature_importance(self) -> Optional[np.ndarray]:
        """如果模型支持，返回特征重要性。"""
        return None

    def save(self, path: Union[str, Path]):
        """保存已拟合的模型。"""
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
        """加载先前保存的模型。"""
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
