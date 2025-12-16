# -*- coding: utf-8 -*-
"""
时间序列交叉验证

为模型训练提供统一的时间序列交叉验证策略。
本模块确保整个 strategy_lab_hky 的 CV 策略一致性。

需求: 3.3, 4.1
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Generator, List, Optional, Tuple, Union

import numpy as np
import pandas as pd


__all__ = [
    "CVStrategy",
    "CVSplit",
    "TimeSeriesCV",
    "ExpandingWindowCV",
    "SlidingWindowCV",
    "CVError",
]


class CVError(Exception):
    """交叉验证失败时抛出的异常。

    属性
    ----------
    reason : str
        失败的原因。
    """
    
    def __init__(self, reason: str, message: Optional[str] = None):
        self.reason = reason
        if message is None:
            message = f"Cross-validation failed: {reason}"
        super().__init__(message)


class CVStrategy(Enum):
    """交叉验证策略类型。"""
    EXPANDING = "expanding"
    SLIDING = "sliding"


@dataclass
class CVSplit:
    """单个交叉验证分割。

    属性
    ----------
    fold_id : int
        折叠标识符（从 1 开始）。
    train_indices : np.ndarray
        训练数据的索引。
    test_indices : np.ndarray
        测试数据的索引。
    train_start : int
        训练集的起始索引。
    train_end : int
        训练集的结束索引（包含）。
    test_start : int
        测试集的起始索引。
    test_end : int
        测试集的结束索引（包含）。
    """
    fold_id: int
    train_indices: np.ndarray
    test_indices: np.ndarray
    train_start: int
    train_end: int
    test_start: int
    test_end: int
    
    def __repr__(self) -> str:
        return (
            f"CVSplit(fold={self.fold_id}, "
            f"train=[{self.train_start}:{self.train_end}], "
            f"test=[{self.test_start}:{self.test_end}])"
        )


class TimeSeriesCV(ABC):
    """时间序列交叉验证的抽象基类。

    为不同的 CV 策略提供统一接口。
    所有具体实现都必须继承此类。

    参数
    ----------
    n_splits : int
        分割/折叠的数量。
    gap : int
        Number of samples to exclude between train and test sets.
        Useful to avoid data leakage in time series with autocorrelation.
    
    Examples
    --------
    >>> cv = ExpandingWindowCV(n_splits=5)
    >>> for split in cv.split(X):
    ...     X_train = X[split.train_indices]
    ...     X_test = X[split.test_indices]
    """
    
    def __init__(self, n_splits: int = 5, gap: int = 0):
        if n_splits < 2:
            raise ValueError(f"n_splits must be at least 2, got {n_splits}")
        if gap < 0:
            raise ValueError(f"gap must be non-negative, got {gap}")
        
        self.n_splits = n_splits
        self.gap = gap
    
    @abstractmethod
    def split(
        self,
        X: Union[np.ndarray, pd.DataFrame],
        y: Optional[Union[np.ndarray, pd.Series]] = None,
    ) -> Generator[CVSplit, None, None]:
        """Generate train/test splits.
        
        Parameters
        ----------
        X : array-like of shape (n_samples, n_features)
            Training data.
        y : array-like of shape (n_samples,), optional
            Target variable (not used, for API compatibility).
        
        Yields
        ------
        CVSplit
            A split containing train and test indices.
        """
        pass
    
    def get_n_splits(self) -> int:
        """Return the number of splits."""
        return self.n_splits
    
    def _validate_data(
        self,
        X: Union[np.ndarray, pd.DataFrame],
    ) -> int:
        """Validate input data and return number of samples.
        
        Parameters
        ----------
        X : array-like
            Input data.
        
        Returns
        -------
        int
            Number of samples.
        
        Raises
        ------
        CVError
            If data is invalid.
        """
        n_samples = len(X)
        
        if n_samples == 0:
            raise CVError("Input data cannot be empty")
        
        min_samples = self.n_splits + 1 + self.gap
        if n_samples < min_samples:
            raise CVError(
                f"Not enough samples ({n_samples}) for {self.n_splits} splits "
                f"with gap={self.gap}. Need at least {min_samples} samples."
            )
        
        return n_samples


class ExpandingWindowCV(TimeSeriesCV):
    """Expanding window (anchored) cross-validation.
    
    The training set always starts from the beginning of the data,
    and expands with each fold. The test set follows the training set.
    
    This is also known as "anchored walk-forward" validation.
    
    Parameters
    ----------
    n_splits : int
        Number of splits/folds.
    gap : int
        Number of samples to exclude between train and test sets.
    min_train_size : int, optional
        Minimum number of samples in the training set.
        If None, calculated automatically.
    test_size : int, optional
        Fixed size for test sets. If None, calculated automatically.
    
    Examples
    --------
    >>> cv = ExpandingWindowCV(n_splits=3)
    >>> X = np.arange(100).reshape(-1, 1)
    >>> for split in cv.split(X):
    ...     print(f"Train: {split.train_start}-{split.train_end}, "
    ...           f"Test: {split.test_start}-{split.test_end}")
    """
    
    def __init__(
        self,
        n_splits: int = 5,
        gap: int = 0,
        min_train_size: Optional[int] = None,
        test_size: Optional[int] = None,
    ):
        super().__init__(n_splits=n_splits, gap=gap)
        self.min_train_size = min_train_size
        self.test_size = test_size
    
    def split(
        self,
        X: Union[np.ndarray, pd.DataFrame],
        y: Optional[Union[np.ndarray, pd.Series]] = None,
    ) -> Generator[CVSplit, None, None]:
        """Generate expanding window splits.
        
        Parameters
        ----------
        X : array-like of shape (n_samples, n_features)
            Training data.
        y : array-like of shape (n_samples,), optional
            Target variable (not used).
        
        Yields
        ------
        CVSplit
            A split containing train and test indices.
        """
        n_samples = self._validate_data(X)
        
        # Calculate test size - account for gap in the calculation
        if self.test_size is not None:
            test_size = self.test_size
        else:
            # Divide remaining samples equally among folds, accounting for gaps
            # Total = min_train + (n_splits-1)*test + n_splits*gap + test
            # Simplified: Total = n_splits*test + n_splits*gap + test (when min_train = test)
            # So: test = (n_samples - n_splits*gap) / (n_splits + 1)
            available = n_samples - self.n_splits * self.gap
            test_size = max(1, available // (self.n_splits + 1))
        
        # Calculate minimum training size
        if self.min_train_size is not None:
            min_train_size = self.min_train_size
        else:
            min_train_size = test_size
        
        # Validate sizes - we need enough samples for the last fold
        # Last fold: train_end = min_train_size + (n_splits-1) * test_size - 1
        # Last fold: test_end = train_end + 1 + gap + test_size - 1
        last_train_end = min_train_size + (self.n_splits - 1) * test_size - 1
        last_test_end = last_train_end + 1 + self.gap + test_size - 1
        total_needed = last_test_end + 1
        
        if total_needed > n_samples:
            raise CVError(
                f"Not enough samples ({n_samples}) for the specified configuration. "
                f"Need at least {total_needed} samples."
            )
        
        for fold_id in range(1, self.n_splits + 1):
            # Training set: from 0 to train_end
            train_end = min_train_size + (fold_id - 1) * test_size - 1
            
            # Test set: after gap
            test_start = train_end + 1 + self.gap
            test_end = min(test_start + test_size - 1, n_samples - 1)
            
            if test_start >= n_samples:
                break
            
            train_indices = np.arange(0, train_end + 1)
            test_indices = np.arange(test_start, test_end + 1)
            
            yield CVSplit(
                fold_id=fold_id,
                train_indices=train_indices,
                test_indices=test_indices,
                train_start=0,
                train_end=train_end,
                test_start=test_start,
                test_end=test_end,
            )


class SlidingWindowCV(TimeSeriesCV):
    """Sliding window cross-validation.
    
    Both training and test sets slide forward with each fold.
    The training set has a fixed size.
    
    Parameters
    ----------
    n_splits : int
        Number of splits/folds.
    gap : int
        Number of samples to exclude between train and test sets.
    train_size : int, optional
        Fixed size for training sets. If None, calculated automatically.
    test_size : int, optional
        Fixed size for test sets. If None, calculated automatically.
    
    Examples
    --------
    >>> cv = SlidingWindowCV(n_splits=3, train_size=50, test_size=20)
    >>> X = np.arange(100).reshape(-1, 1)
    >>> for split in cv.split(X):
    ...     print(f"Train: {split.train_start}-{split.train_end}, "
    ...           f"Test: {split.test_start}-{split.test_end}")
    """
    
    def __init__(
        self,
        n_splits: int = 5,
        gap: int = 0,
        train_size: Optional[int] = None,
        test_size: Optional[int] = None,
    ):
        super().__init__(n_splits=n_splits, gap=gap)
        self.train_size = train_size
        self.test_size = test_size
    
    def split(
        self,
        X: Union[np.ndarray, pd.DataFrame],
        y: Optional[Union[np.ndarray, pd.Series]] = None,
    ) -> Generator[CVSplit, None, None]:
        """Generate sliding window splits.
        
        Parameters
        ----------
        X : array-like of shape (n_samples, n_features)
            Training data.
        y : array-like of shape (n_samples,), optional
            Target variable (not used).
        
        Yields
        ------
        CVSplit
            A split containing train and test indices.
        """
        n_samples = self._validate_data(X)
        
        # Calculate sizes
        if self.train_size is not None:
            train_size = self.train_size
        else:
            train_size = n_samples // (self.n_splits + 1)
        
        if self.test_size is not None:
            test_size = self.test_size
        else:
            test_size = n_samples // (self.n_splits + 1)
        
        # Calculate step size (how much to slide each fold)
        step_size = (n_samples - train_size - test_size - self.gap) // max(self.n_splits - 1, 1)
        if step_size < 1:
            step_size = 1
        
        for fold_id in range(1, self.n_splits + 1):
            # Training set
            train_start = (fold_id - 1) * step_size
            train_end = train_start + train_size - 1
            
            # Test set: after gap
            test_start = train_end + 1 + self.gap
            test_end = min(test_start + test_size - 1, n_samples - 1)
            
            if test_start >= n_samples or train_end >= n_samples:
                break
            
            train_indices = np.arange(train_start, train_end + 1)
            test_indices = np.arange(test_start, test_end + 1)
            
            yield CVSplit(
                fold_id=fold_id,
                train_indices=train_indices,
                test_indices=test_indices,
                train_start=train_start,
                train_end=train_end,
                test_start=test_start,
                test_end=test_end,
            )


def create_cv(
    strategy: Union[str, CVStrategy] = CVStrategy.EXPANDING,
    n_splits: int = 5,
    gap: int = 0,
    **kwargs,
) -> TimeSeriesCV:
    """Factory function to create a cross-validation object.
    
    Parameters
    ----------
    strategy : str or CVStrategy
        The CV strategy: 'expanding' or 'sliding'.
    n_splits : int
        Number of splits/folds.
    gap : int
        Number of samples to exclude between train and test sets.
    **kwargs
        Additional arguments passed to the CV class.
    
    Returns
    -------
    TimeSeriesCV
        A cross-validation object.
    
    Examples
    --------
    >>> cv = create_cv('expanding', n_splits=5)
    >>> cv = create_cv(CVStrategy.SLIDING, n_splits=3, train_size=100)
    """
    if isinstance(strategy, str):
        strategy = CVStrategy(strategy.lower())
    
    if strategy == CVStrategy.EXPANDING:
        return ExpandingWindowCV(n_splits=n_splits, gap=gap, **kwargs)
    elif strategy == CVStrategy.SLIDING:
        return SlidingWindowCV(n_splits=n_splits, gap=gap, **kwargs)
    else:
        raise ValueError(f"Unknown CV strategy: {strategy}")
