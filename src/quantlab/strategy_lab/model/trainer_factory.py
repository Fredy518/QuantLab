# -*- coding: utf-8 -*-
"""
Trainer Factory - 训练器工厂

为 strategy_lab_hky 提供工厂模式来创建不同类型的训练器。
这确保了所有模块中训练器创建的一致性。

需求: 3.1, 3.4
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple, Type

import numpy as np
import pandas as pd

from .base_trainer import BaseTrainer, TrainResult, TrainerError
from ..core.logging import get_logger

logger = get_logger('model.trainer_factory')


__all__ = [
    "TrainerFactory",
    "LGBMTrainer",
    "RFTrainer",
    "DTTrainer",
    "TrainerCreationError",
]


class TrainerCreationError(TrainerError):
    """训练器创建失败时抛出的异常。
    
    属性
    ----------
    trainer_type : str
        创建失败的训练器类型。
    reason : str
        失败的原因。
    """
    
    def __init__(
        self,
        trainer_type: str,
        reason: str,
        message: Optional[str] = None,
    ):
        if message is None:
            message = f"Failed to create trainer '{trainer_type}': {reason}"
        super().__init__(trainer_type, reason, message)


class LGBMTrainer(BaseTrainer):
    """LightGBM 训练器实现。
    
    支持使用 LightGBM 进行回归和分类任务。
    
    默认超参数
    -----------------------
    - num_leaves: 31
    - learning_rate: 0.05
    - n_estimators: 500
    - min_child_samples: 20
    - subsample: 0.8
    - colsample_bytree: 0.8
    - reg_alpha: 0.1
    - reg_lambda: 0.1
    - verbose: -1
    """
    
    DEFAULT_HYPERPARAMS = {
        'num_leaves': 31,
        'learning_rate': 0.05,
        'n_estimators': 500,
        'min_child_samples': 20,
        'subsample': 0.8,
        'colsample_bytree': 0.8,
        'reg_alpha': 0.1,
        'reg_lambda': 0.1,
        'verbose': -1,
    }
    
    def _create_model(self, task_type: str = 'regression') -> Any:
        """创建 LightGBM 模型。
        
        参数
        ----------
        task_type : str
            任务类型: 'regression' 或 'classification'。
        
        返回值
        -------
        BaseMLModel
            LightGBM 模型实例。
        """
        from .lgbm import LGBMRegressorModel, LGBMClassifierModel
        
        params = {**self.hyperparams, 'random_state': self.random_seed}
        
        if task_type == 'regression':
            return LGBMRegressorModel(**params)
        else:
            return LGBMClassifierModel(**params)
    
    def train(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        task_type: str = 'regression',
        eval_set: Optional[Tuple[pd.DataFrame, pd.Series]] = None,
    ) -> TrainResult:
        """训练 LightGBM 模型。
        
        参数
        ----------
        X : pd.DataFrame
            特征矩阵。
        y : pd.Series
            目标变量。
        task_type : str, optional
            任务类型: 'regression' 或 'classification'。默认为 'regression'。
        eval_set : tuple, optional
            验证集 (X_val, y_val) 用于早期停止。
        
        返回值
        -------
        TrainResult
            标准化的训练结果。
        """
        # Validate inputs
        X, y = self._validate_inputs(X, y)
        
        try:
            # Create model
            model = self._create_model(task_type)
            
            # Train
            if eval_set is not None:
                model.fit(X, y, eval_set=eval_set)
            else:
                model.fit(X, y)
            
            # Compute metrics
            metrics = self._compute_train_metrics(model, X, y, task_type)
            
            # Get feature importance
            feature_importance = self.get_feature_importance(model)
            
            logger.info(f"LightGBM model trained: {task_type}, metrics={metrics}")
            
            return TrainResult(
                model=model,
                metrics=metrics,
                feature_importance=feature_importance,
                cv_scores=[],
                config=self.config,
            )
            
        except Exception as e:
            logger.error(f"LightGBM training failed: {e}")
            raise TrainerError('lightgbm', str(e)) from e
    
    def predict(self, model: Any, X: pd.DataFrame) -> np.ndarray:
        """Make predictions using the trained model.
        
        Parameters
        ----------
        model : Any
            The trained LightGBM model.
        X : pd.DataFrame
            Feature matrix for prediction.
        
        Returns
        -------
        np.ndarray
            Predictions.
        """
        return model.predict(X)


class RFTrainer(BaseTrainer):
    """Random Forest trainer implementation.
    
    Supports both regression and classification tasks using sklearn RandomForest.
    
    Default Hyperparameters
    -----------------------
    - n_estimators: 100
    - max_depth: None
    - min_samples_split: 2
    - min_samples_leaf: 1
    """
    
    DEFAULT_HYPERPARAMS = {
        'n_estimators': 100,
        'max_depth': None,
        'min_samples_split': 2,
        'min_samples_leaf': 1,
    }
    
    def _create_model(self, task_type: str = 'regression') -> Any:
        """Create a Random Forest model.
        
        Parameters
        ----------
        task_type : str
            Task type: 'regression' or 'classification'.
        
        Returns
        -------
        BaseMLModel
            Random Forest model instance.
        """
        from .sklearn_tree import SklearnRFRegressorModel, SklearnRFModel
        
        params = {**self.hyperparams, 'random_state': self.random_seed}
        
        if task_type == 'regression':
            return SklearnRFRegressorModel(**params)
        else:
            return SklearnRFModel(**params)
    
    def train(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        task_type: str = 'regression',
        eval_set: Optional[Tuple[pd.DataFrame, pd.Series]] = None,
    ) -> TrainResult:
        """Train a Random Forest model.
        
        Parameters
        ----------
        X : pd.DataFrame
            Feature matrix.
        y : pd.Series
            Target variable.
        task_type : str, optional
            Task type: 'regression' or 'classification'. Default is 'regression'.
        eval_set : tuple, optional
            Validation set (ignored for sklearn models).
        
        Returns
        -------
        TrainResult
            Standardized training result.
        """
        # Validate inputs
        X, y = self._validate_inputs(X, y)
        
        try:
            # Create model
            model = self._create_model(task_type)
            
            # Train (sklearn doesn't use eval_set)
            model.fit(X, y)
            
            # Compute metrics
            metrics = self._compute_train_metrics(model, X, y, task_type)
            
            # Get feature importance
            feature_importance = self.get_feature_importance(model)
            
            logger.info(f"Random Forest model trained: {task_type}, metrics={metrics}")
            
            return TrainResult(
                model=model,
                metrics=metrics,
                feature_importance=feature_importance,
                cv_scores=[],
                config=self.config,
            )
            
        except Exception as e:
            logger.error(f"Random Forest training failed: {e}")
            raise TrainerError('random_forest', str(e)) from e
    
    def predict(self, model: Any, X: pd.DataFrame) -> np.ndarray:
        """Make predictions using the trained model.
        
        Parameters
        ----------
        model : Any
            The trained Random Forest model.
        X : pd.DataFrame
            Feature matrix for prediction.
        
        Returns
        -------
        np.ndarray
            Predictions.
        """
        return model.predict(X)


class DTTrainer(BaseTrainer):
    """Decision Tree trainer implementation.
    
    Supports both regression and classification tasks using sklearn DecisionTree.
    
    Default Hyperparameters
    -----------------------
    - max_depth: None
    - min_samples_split: 2
    - min_samples_leaf: 1
    """
    
    DEFAULT_HYPERPARAMS = {
        'max_depth': None,
        'min_samples_split': 2,
        'min_samples_leaf': 1,
    }
    
    def _create_model(self, task_type: str = 'regression') -> Any:
        """Create a Decision Tree model.
        
        Parameters
        ----------
        task_type : str
            Task type: 'regression' or 'classification'.
        
        Returns
        -------
        BaseMLModel
            Decision Tree model instance.
        """
        from .sklearn_tree import SklearnDTRegressorModel, SklearnDTModel
        
        params = {**self.hyperparams, 'random_state': self.random_seed}
        
        if task_type == 'regression':
            return SklearnDTRegressorModel(**params)
        else:
            return SklearnDTModel(**params)
    
    def train(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        task_type: str = 'regression',
        eval_set: Optional[Tuple[pd.DataFrame, pd.Series]] = None,
    ) -> TrainResult:
        """Train a Decision Tree model.
        
        Parameters
        ----------
        X : pd.DataFrame
            Feature matrix.
        y : pd.Series
            Target variable.
        task_type : str, optional
            Task type: 'regression' or 'classification'. Default is 'regression'.
        eval_set : tuple, optional
            Validation set (ignored for sklearn models).
        
        Returns
        -------
        TrainResult
            Standardized training result.
        """
        # Validate inputs
        X, y = self._validate_inputs(X, y)
        
        try:
            # Create model
            model = self._create_model(task_type)
            
            # Train (sklearn doesn't use eval_set)
            model.fit(X, y)
            
            # Compute metrics
            metrics = self._compute_train_metrics(model, X, y, task_type)
            
            # Get feature importance
            feature_importance = self.get_feature_importance(model)
            
            logger.info(f"Decision Tree model trained: {task_type}, metrics={metrics}")
            
            return TrainResult(
                model=model,
                metrics=metrics,
                feature_importance=feature_importance,
                cv_scores=[],
                config=self.config,
            )
            
        except Exception as e:
            logger.error(f"Decision Tree training failed: {e}")
            raise TrainerError('decision_tree', str(e)) from e
    
    def predict(self, model: Any, X: pd.DataFrame) -> np.ndarray:
        """Make predictions using the trained model.
        
        Parameters
        ----------
        model : Any
            The trained Decision Tree model.
        X : pd.DataFrame
            Feature matrix for prediction.
        
        Returns
        -------
        np.ndarray
            Predictions.
        """
        return model.predict(X)


class TrainerFactory:
    """Factory for creating trainers.
    
    Provides a unified interface for creating trainers of different types.
    Uses a registration pattern to allow extensibility.
    
    Supported trainer types:
    - 'lightgbm': LightGBM trainer
    - 'random_forest': Random Forest trainer
    - 'decision_tree': Decision Tree trainer
    
    Examples
    --------
    >>> config = {'hyperparams': {'num_leaves': 31}, 'random_seed': 2025}
    >>> trainer = TrainerFactory.create_trainer('lightgbm', config)
    >>> result = trainer.train(X, y)
    
    >>> # Register a custom trainer
    >>> TrainerFactory.register('custom', CustomTrainer)
    >>> trainer = TrainerFactory.create_trainer('custom', config)
    """
    
    # Registry of trainer classes
    _trainers: Dict[str, Type[BaseTrainer]] = {}
    
    @classmethod
    def register(cls, model_type: str, trainer_class: Type[BaseTrainer]) -> None:
        """Register a trainer class.
        
        Parameters
        ----------
        model_type : str
            The model type identifier (e.g., 'lightgbm', 'random_forest').
        trainer_class : Type[BaseTrainer]
            The trainer class to register.
        
        Raises
        ------
        TypeError
            If trainer_class is not a subclass of BaseTrainer.
        """
        if not issubclass(trainer_class, BaseTrainer):
            raise TypeError(
                f"trainer_class must be a subclass of BaseTrainer, "
                f"got {trainer_class}"
            )
        cls._trainers[model_type] = trainer_class
        logger.debug(f"Registered trainer: {model_type} -> {trainer_class.__name__}")
    
    @classmethod
    def create_trainer(cls, model_type: str, config: dict) -> BaseTrainer:
        """Create a trainer of the specified type.
        
        Parameters
        ----------
        model_type : str
            The model type identifier.
        config : dict
            Configuration dictionary for the trainer.
        
        Returns
        -------
        BaseTrainer
            The created trainer instance.
        
        Raises
        ------
        TrainerCreationError
            If the model type is not supported.
        """
        if model_type not in cls._trainers:
            supported = list(cls._trainers.keys())
            raise TrainerCreationError(
                model_type,
                f"Unsupported model type. Supported types: {supported}"
            )
        
        trainer_class = cls._trainers[model_type]
        
        try:
            trainer = trainer_class(config)
            logger.info(f"Created trainer: {model_type}")
            return trainer
        except Exception as e:
            raise TrainerCreationError(model_type, str(e)) from e
    
    @classmethod
    def get_supported_types(cls) -> List[str]:
        """Get list of supported trainer types.
        
        Returns
        -------
        List[str]
            List of supported model type identifiers.
        """
        return list(cls._trainers.keys())
    
    @classmethod
    def is_supported(cls, model_type: str) -> bool:
        """Check if a model type is supported.
        
        Parameters
        ----------
        model_type : str
            The model type identifier.
        
        Returns
        -------
        bool
            True if the model type is supported.
        """
        return model_type in cls._trainers


# Register default trainers
TrainerFactory.register('lightgbm', LGBMTrainer)
TrainerFactory.register('random_forest', RFTrainer)
TrainerFactory.register('decision_tree', DTTrainer)
