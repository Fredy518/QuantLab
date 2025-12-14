# -*- coding: utf-8 -*-
"""
Base Trainer for strategy_lab_hky.

Provides a unified interface for model training across all modules.
All concrete trainers (LGBMTrainer, RFTrainer, etc.) should inherit from BaseTrainer.

Requirements: 3.1, 3.2, 3.3
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

from ..core.logging import get_logger

logger = get_logger('model.base_trainer')


__all__ = [
    "TrainResult",
    "BaseTrainer",
    "TrainerError",
]


class TrainerError(Exception):
    """Base exception for trainer-related errors.
    
    Attributes
    ----------
    trainer_type : str
        The type of trainer that raised the error.
    reason : str
        The reason for the error.
    """
    
    def __init__(
        self,
        trainer_type: str,
        reason: str,
        message: Optional[str] = None,
    ):
        self.trainer_type = trainer_type
        self.reason = reason
        if message is None:
            message = f"Trainer '{trainer_type}' error: {reason}"
        super().__init__(message)


@dataclass
class TrainResult:
    """Standardized training result container.
    
    This dataclass provides a unified structure for training results
    across all trainer implementations.
    
    Attributes
    ----------
    model : Any
        The trained model object.
    metrics : Dict[str, float]
        Training metrics (e.g., r2, mse, accuracy).
    feature_importance : pd.DataFrame
        Feature importance ranking with columns ['feature', 'importance'].
    cv_scores : List[float]
        Cross-validation scores for each fold.
    config : Dict[str, Any]
        The configuration used for training.
    """
    model: Any
    metrics: Dict[str, float]
    feature_importance: pd.DataFrame
    cv_scores: List[float] = field(default_factory=list)
    config: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary (excluding model for serialization)."""
        return {
            "metrics": self.metrics,
            "feature_importance": self.feature_importance.to_dict() if not self.feature_importance.empty else {},
            "cv_scores": self.cv_scores,
            "config": self.config,
        }
    
    def __str__(self) -> str:
        lines = [
            "TrainResult:",
            f"  Model: {type(self.model).__name__}",
            f"  Metrics: {self.metrics}",
            f"  CV Scores: {self.cv_scores}" if self.cv_scores else "  CV Scores: N/A",
            f"  Feature Importance: {len(self.feature_importance)} features",
        ]
        return "\n".join(lines)


class BaseTrainer(ABC):
    """Abstract base class for all trainers.
    
    Provides a unified interface for model training, prediction, and
    cross-validation. All concrete trainers should inherit from this class
    and implement the abstract methods.
    
    The trainer follows the template method pattern, where the base class
    defines the overall training flow and subclasses implement specific
    model creation and training logic.
    
    Parameters
    ----------
    config : dict
        Configuration dictionary containing:
        - hyperparams: Model hyperparameters
        - cv_strategy: Cross-validation strategy ('expanding' or 'rolling')
        - n_splits: Number of CV splits
        - min_train_size: Minimum training set size
        - random_seed: Random seed for reproducibility
    
    Attributes
    ----------
    config : dict
        The configuration dictionary.
    hyperparams : dict
        Model hyperparameters.
    cv_strategy : str
        Cross-validation strategy.
    n_splits : int
        Number of CV splits.
    min_train_size : int
        Minimum training set size.
    random_seed : int
        Random seed.
    
    Examples
    --------
    >>> class LGBMTrainer(BaseTrainer):
    ...     def _create_model(self, task_type):
    ...         # Implementation
    ...         pass
    ...     def train(self, X, y, task_type='regression'):
    ...         # Implementation
    ...         pass
    >>> 
    >>> trainer = LGBMTrainer({'hyperparams': {'num_leaves': 31}})
    >>> result = trainer.train(X, y)
    """
    
    # Default hyperparameters (can be overridden by subclasses)
    DEFAULT_HYPERPARAMS: Dict[str, Any] = {}
    
    def __init__(self, config: dict):
        """Initialize the trainer with configuration.
        
        Parameters
        ----------
        config : dict
            Configuration dictionary.
        """
        self.config = config
        self.hyperparams = {
            **self.DEFAULT_HYPERPARAMS,
            **config.get('hyperparams', {})
        }
        self.cv_strategy = config.get('cv_strategy', 'expanding')
        self.n_splits = config.get('n_splits', 5)
        self.min_train_size = config.get('min_train_size', 504)
        self.random_seed = config.get('random_seed', 2025)
    
    @abstractmethod
    def train(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        task_type: str = 'regression',
        eval_set: Optional[Tuple[pd.DataFrame, pd.Series]] = None,
    ) -> TrainResult:
        """Train the model.
        
        Parameters
        ----------
        X : pd.DataFrame
            Feature matrix.
        y : pd.Series
            Target variable.
        task_type : str, optional
            Task type: 'regression' or 'classification'. Default is 'regression'.
        eval_set : tuple, optional
            Validation set (X_val, y_val) for early stopping.
        
        Returns
        -------
        TrainResult
            Standardized training result containing model, metrics,
            feature importance, and CV scores.
        
        Raises
        ------
        TrainerError
            If training fails.
        """
        raise NotImplementedError
    
    @abstractmethod
    def predict(self, model: Any, X: pd.DataFrame) -> np.ndarray:
        """Make predictions using the trained model.
        
        Parameters
        ----------
        model : Any
            The trained model.
        X : pd.DataFrame
            Feature matrix for prediction.
        
        Returns
        -------
        np.ndarray
            Predictions.
        
        Raises
        ------
        TrainerError
            If prediction fails.
        """
        raise NotImplementedError
    
    def time_series_cv(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        n_splits: Optional[int] = None,
    ) -> List[Tuple[np.ndarray, np.ndarray]]:
        """Generate time series cross-validation splits.
        
        Ensures that samples from the same date are in the same fold
        when using MultiIndex (trade_date, index_id).
        
        Parameters
        ----------
        X : pd.DataFrame
            Feature matrix with DatetimeIndex or MultiIndex.
        y : pd.Series
            Target variable.
        n_splits : int, optional
            Number of splits. Defaults to self.n_splits.
        
        Returns
        -------
        List[Tuple[np.ndarray, np.ndarray]]
            List of (train_indices, val_indices) tuples.
        
        Raises
        ------
        ValueError
            If there are not enough dates for the requested splits.
        """
        if n_splits is None:
            n_splits = self.n_splits
        
        # Get unique dates
        if isinstance(X.index, pd.MultiIndex):
            # Assume first level is trade_date
            dates = X.index.get_level_values(0).unique().sort_values()
        else:
            dates = X.index.unique().sort_values()
        
        n_dates = len(dates)
        
        # Calculate validation set size
        val_size = (n_dates - self.min_train_size) // n_splits
        
        if val_size <= 0:
            raise ValueError(
                f"Not enough dates for CV: n_dates={n_dates}, "
                f"min_train_size={self.min_train_size}, n_splits={n_splits}. "
                f"Validation size would be {val_size}. "
                f"Please reduce n_splits or min_train_size."
            )
        
        if n_dates < self.min_train_size + n_splits:
            raise ValueError(
                f"Not enough dates ({n_dates}) for {n_splits} splits "
                f"with min_train_size={self.min_train_size}"
            )
        
        splits = []
        
        if self.cv_strategy == 'expanding':
            # Expanding window: training set grows
            for i in range(n_splits):
                train_end_idx = self.min_train_size + i * val_size
                val_end_idx = min(train_end_idx + val_size, n_dates)
                
                train_dates = dates[:train_end_idx]
                val_dates = dates[train_end_idx:val_end_idx]
                
                # Convert to row indices
                if isinstance(X.index, pd.MultiIndex):
                    train_mask = X.index.get_level_values(0).isin(train_dates)
                    val_mask = X.index.get_level_values(0).isin(val_dates)
                else:
                    train_mask = X.index.isin(train_dates)
                    val_mask = X.index.isin(val_dates)
                
                train_indices = np.where(train_mask)[0]
                val_indices = np.where(val_mask)[0]
                
                if len(val_indices) > 0:
                    splits.append((train_indices, val_indices))
        
        else:  # rolling
            # Rolling window: fixed training set size
            for i in range(n_splits):
                train_start_idx = i * val_size
                train_end_idx = train_start_idx + self.min_train_size
                val_end_idx = min(train_end_idx + val_size, n_dates)
                
                train_dates = dates[train_start_idx:train_end_idx]
                val_dates = dates[train_end_idx:val_end_idx]
                
                # Convert to row indices
                if isinstance(X.index, pd.MultiIndex):
                    train_mask = X.index.get_level_values(0).isin(train_dates)
                    val_mask = X.index.get_level_values(0).isin(val_dates)
                else:
                    train_mask = X.index.isin(train_dates)
                    val_mask = X.index.isin(val_dates)
                
                train_indices = np.where(train_mask)[0]
                val_indices = np.where(val_mask)[0]
                
                if len(val_indices) > 0:
                    splits.append((train_indices, val_indices))
        
        logger.info(f"Generated {len(splits)} CV splits using {self.cv_strategy} strategy")
        
        return splits
    
    def get_feature_importance(self, model: Any) -> pd.DataFrame:
        """Get feature importance from the trained model.
        
        Parameters
        ----------
        model : Any
            The trained model.
        
        Returns
        -------
        pd.DataFrame
            Feature importance with columns ['feature', 'importance'],
            sorted by importance descending.
        """
        # Try to get feature importance from model
        importance = None
        
        if hasattr(model, 'feature_importance'):
            importance = model.feature_importance()
        elif hasattr(model, 'feature_importances_'):
            importance = model.feature_importances_
        
        if importance is None:
            return pd.DataFrame(columns=['feature', 'importance'])
        
        # Get feature names
        feature_names = None
        if hasattr(model, 'feature_names_'):
            feature_names = model.feature_names_
        elif hasattr(model, 'model') and hasattr(model.model, 'feature_name_'):
            feature_names = model.model.feature_name_
        
        if feature_names is None:
            feature_names = [f'feature_{i}' for i in range(len(importance))]
        
        # Create DataFrame and sort
        result = pd.DataFrame({
            'feature': feature_names,
            'importance': importance
        })
        result = result.sort_values('importance', ascending=False)
        result = result.reset_index(drop=True)
        
        return result
    
    def _compute_train_metrics(
        self,
        model: Any,
        X: pd.DataFrame,
        y: pd.Series,
        task_type: str,
    ) -> Dict[str, float]:
        """Compute training metrics.
        
        Parameters
        ----------
        model : Any
            The trained model.
        X : pd.DataFrame
            Feature matrix.
        y : pd.Series
            Target variable.
        task_type : str
            Task type: 'regression' or 'classification'.
        
        Returns
        -------
        Dict[str, float]
            Dictionary of metric names to values.
        """
        preds = self.predict(model, X)
        
        # Filter NaN values
        mask = ~(np.isnan(y) | np.isnan(preds))
        y_clean = y[mask]
        preds_clean = preds[mask]
        
        if len(y_clean) == 0:
            logger.warning("All predictions or targets are NaN")
            return {}
        
        if task_type == 'regression':
            from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
            
            return {
                'r2': float(r2_score(y_clean, preds_clean)),
                'mse': float(mean_squared_error(y_clean, preds_clean)),
                'mae': float(mean_absolute_error(y_clean, preds_clean)),
                'direction_accuracy': float(np.mean(np.sign(y_clean) == np.sign(preds_clean))),
            }
        else:
            from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
            
            return {
                'accuracy': float(accuracy_score(y_clean, preds_clean)),
                'precision': float(precision_score(y_clean, preds_clean, zero_division=0)),
                'recall': float(recall_score(y_clean, preds_clean, zero_division=0)),
                'f1': float(f1_score(y_clean, preds_clean, zero_division=0)),
            }
    
    def _validate_inputs(
        self,
        X: pd.DataFrame,
        y: pd.Series,
    ) -> Tuple[pd.DataFrame, pd.Series]:
        """Validate training inputs.
        
        Parameters
        ----------
        X : pd.DataFrame
            Feature matrix.
        y : pd.Series
            Target variable.
        
        Returns
        -------
        Tuple[pd.DataFrame, pd.Series]
            Validated X and y.
        
        Raises
        ------
        ValueError
            If inputs are invalid.
        """
        if X is None or (isinstance(X, pd.DataFrame) and X.empty):
            raise ValueError("X cannot be None or empty")
        
        if y is None or (isinstance(y, pd.Series) and y.empty):
            raise ValueError("y cannot be None or empty")
        
        if len(X) != len(y):
            raise ValueError(
                f"X and y must have the same length. "
                f"Got X: {len(X)}, y: {len(y)}"
            )
        
        return X, y
