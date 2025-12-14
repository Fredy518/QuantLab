# -*- coding: utf-8 -*-
"""
Model Training

统一模型训练器，内部调用现有 LightGBM 封装。

已迁移到使用统一的 BaseTrainer 和 TrainerFactory 接口。
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Tuple, Any

import pandas as pd
import numpy as np

# Import unified trainer interfaces from model layer
from quantlab.strategy_lab.model.base_trainer import BaseTrainer, TrainResult
from quantlab.strategy_lab.model.trainer_factory import TrainerFactory

logger = logging.getLogger(__name__)


class ModelTrainer:
    """统一模型训练器 - 包装 ml_models 进行训练
    
    负责：
    1. 时间序列交叉验证（确保同日期同折）
    2. 训练 LightGBM 模型
    3. 提取特征重要性
    
    已迁移到使用统一的 TrainerFactory 和 BaseTrainer 接口。
    
    Attributes
    ----------
    DEFAULT_HYPERPARAMS : dict
        默认超参数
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
    
    def __init__(self, config: dict):
        """
        Parameters
        ----------
        config : dict
            配置字典，包含：
            - hyperparams: 模型超参数
            - cv_strategy: 交叉验证策略（'expanding' 或 'rolling'）
            - n_splits: 交叉验证折数
            - min_train_size: 最小训练集大小
            - random_seed: 随机种子
            - model_type: 模型类型（默认 'lightgbm'）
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
        self.model_type = config.get('model_type', 'lightgbm')
        
        # Create internal trainer using TrainerFactory
        self._trainer_config = {
            'hyperparams': self.hyperparams,
            'cv_strategy': self.cv_strategy,
            'n_splits': self.n_splits,
            'min_train_size': self.min_train_size,
            'random_seed': self.random_seed,
        }
        self._trainer: Optional[BaseTrainer] = None
    
    def train(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        task_type: str = 'regression',
        eval_set: Optional[Tuple[pd.DataFrame, pd.Series]] = None,
        class_weight: Optional[str] = None
    ) -> Tuple[Any, Dict[str, float]]:
        """训练模型
        
        使用统一的 TrainerFactory 创建训练器并训练模型。
        
        Parameters
        ----------
        X : pd.DataFrame
            特征矩阵，MultiIndex (trade_date, index_id)
        y : pd.Series
            标签
        task_type : str
            任务类型：'regression' 或 'classification'
        eval_set : tuple, optional
            验证集 (X_val, y_val)
        class_weight : str, optional
            分类任务的类别权重策略：'balanced' 或 None
            仅对 classification 任务有效
        
        Returns
        -------
        model : LGBMModel
            训练好的模型
        metrics : dict
            训练指标
        """
        # Use TrainerFactory to create trainer
        trainer_config = self._trainer_config.copy()
        
        # Handle class_weight for classification
        if task_type == 'classification' and class_weight == 'balanced':
            trainer_config['hyperparams'] = {
                **trainer_config.get('hyperparams', {}),
                'class_weight': 'balanced'
            }
        
        # Create trainer using factory
        trainer = TrainerFactory.create_trainer(self.model_type, trainer_config)
        self._trainer = trainer
        
        # Train using unified interface
        result: TrainResult = trainer.train(X, y, task_type=task_type, eval_set=eval_set)
        
        logger.info(f"Model trained: {task_type}, metrics={result.metrics}")
        
        return result.model, result.metrics
    
    def train_with_result(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        task_type: str = 'regression',
        eval_set: Optional[Tuple[pd.DataFrame, pd.Series]] = None,
        class_weight: Optional[str] = None
    ) -> TrainResult:
        """训练模型并返回统一的 TrainResult 对象
        
        这是新的推荐接口，返回完整的 TrainResult 对象。
        
        Parameters
        ----------
        X : pd.DataFrame
            特征矩阵，MultiIndex (trade_date, index_id)
        y : pd.Series
            标签
        task_type : str
            任务类型：'regression' 或 'classification'
        eval_set : tuple, optional
            验证集 (X_val, y_val)
        class_weight : str, optional
            分类任务的类别权重策略：'balanced' 或 None
        
        Returns
        -------
        TrainResult
            统一的训练结果对象
        """
        # Use TrainerFactory to create trainer
        trainer_config = self._trainer_config.copy()
        
        # Handle class_weight for classification
        if task_type == 'classification' and class_weight == 'balanced':
            trainer_config['hyperparams'] = {
                **trainer_config.get('hyperparams', {}),
                'class_weight': 'balanced'
            }
        
        # Create trainer using factory
        trainer = TrainerFactory.create_trainer(self.model_type, trainer_config)
        self._trainer = trainer
        
        # Train using unified interface
        result: TrainResult = trainer.train(X, y, task_type=task_type, eval_set=eval_set)
        
        logger.info(f"Model trained: {task_type}, metrics={result.metrics}")
        
        return result
    
    def _compute_sample_weights(
        self,
        y: pd.Series,
        class_weight: str
    ) -> Optional[np.ndarray]:
        """计算样本权重用于类别不平衡处理
        
        Parameters
        ----------
        y : pd.Series
            标签
        class_weight : str
            权重策略：'balanced' 或 None
        
        Returns
        -------
        weights : np.ndarray or None
            样本权重
        """
        if class_weight != 'balanced':
            return None
        
        from sklearn.utils.class_weight import compute_sample_weight
        
        # 过滤 NaN
        y_clean = y.dropna()
        weights = compute_sample_weight('balanced', y_clean)
        
        # 创建完整权重数组（NaN 位置权重为 0）
        full_weights = np.zeros(len(y))
        full_weights[~y.isna()] = weights
        
        return full_weights
    
    def time_series_cv(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        n_splits: Optional[int] = None
    ) -> List[Tuple[np.ndarray, np.ndarray]]:
        """生成时间序列交叉验证折
        
        关键：只对日期层切分，同一日期的 5 个指数必须在同一折
        
        Parameters
        ----------
        X : pd.DataFrame
            特征矩阵，MultiIndex (trade_date, index_id)
        y : pd.Series
            标签
        n_splits : int, optional
            折数，默认使用配置值
        
        Returns
        -------
        splits : list of (train_indices, val_indices)
            每折的训练集和验证集行索引
        """
        if n_splits is None:
            n_splits = self.n_splits
        
        # 获取唯一日期并排序
        dates = X.index.get_level_values('trade_date').unique().sort_values()
        n_dates = len(dates)
        
        # 计算验证集大小
        val_size = (n_dates - self.min_train_size) // n_splits
        
        # 检查数据是否足够：需要 val_size >= 1
        # 当 val_size == 0 时，说明 n_dates - min_train_size < n_splits
        if val_size == 0:
            raise ValueError(
                f"Not enough dates for CV: n_dates={n_dates}, min_train_size={self.min_train_size}, "
                f"n_splits={n_splits}. Validation size would be 0. "
                f"Please reduce n_splits or min_train_size."
            )
        
        if n_dates < self.min_train_size + n_splits:
            raise ValueError(
                f"Not enough dates ({n_dates}) for {n_splits} splits "
                f"with min_train_size={self.min_train_size}"
            )
        
        splits = []
        
        if self.cv_strategy == 'expanding':
            # 扩展窗口：训练集不断增长
            
            for i in range(n_splits):
                train_end_idx = self.min_train_size + i * val_size
                val_end_idx = train_end_idx + val_size
                
                if val_end_idx > n_dates:
                    val_end_idx = n_dates
                
                train_dates = dates[:train_end_idx]
                val_dates = dates[train_end_idx:val_end_idx]
                
                # 转换为行索引
                train_mask = X.index.get_level_values('trade_date').isin(train_dates)
                val_mask = X.index.get_level_values('trade_date').isin(val_dates)
                
                train_indices = np.where(train_mask)[0]
                val_indices = np.where(val_mask)[0]
                
                if len(val_indices) > 0:
                    splits.append((train_indices, val_indices))
        
        else:  # rolling
            # 滚动窗口：训练集大小固定
            # val_size 已在上面计算并验证
            for i in range(n_splits):
                train_start_idx = i * val_size
                train_end_idx = train_start_idx + self.min_train_size
                val_end_idx = train_end_idx + val_size
                
                if val_end_idx > n_dates:
                    val_end_idx = n_dates
                
                train_dates = dates[train_start_idx:train_end_idx]
                val_dates = dates[train_end_idx:val_end_idx]
                
                # 转换为行索引
                train_mask = X.index.get_level_values('trade_date').isin(train_dates)
                val_mask = X.index.get_level_values('trade_date').isin(val_dates)
                
                train_indices = np.where(train_mask)[0]
                val_indices = np.where(val_mask)[0]
                
                if len(val_indices) > 0:
                    splits.append((train_indices, val_indices))
        
        logger.info(f"Generated {len(splits)} CV splits using {self.cv_strategy} strategy")
        
        return splits
    
    def get_feature_importance(self, model: Any) -> pd.DataFrame:
        """获取特征重要性排名
        
        当前依赖 LGBM 封装默认返回 gain 重要性（feature_importances_）。
        若底层封装调整默认行为，需同步更新此方法。
        
        Parameters
        ----------
        model : LGBMModel
            训练好的模型
        
        Returns
        -------
        pd.DataFrame
            特征重要性，按 gain 降序排列
            Columns: ['feature', 'importance']
        """
        importance = model.feature_importance()
        
        if importance is None:
            return pd.DataFrame(columns=['feature', 'importance'])
        
        # 获取特征名
        if hasattr(model, 'feature_names_'):
            feature_names = model.feature_names_
        elif hasattr(model, '_model') and hasattr(model._model, 'feature_name_'):
            feature_names = model._model.feature_name_
        else:
            feature_names = [f'feature_{i}' for i in range(len(importance))]
        
        # 创建 DataFrame 并排序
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
        task_type: str
    ) -> Dict[str, float]:
        """计算训练指标"""
        preds = model.predict(X)
        
        if task_type == 'regression':
            from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
            
            # 过滤 NaN
            mask = ~(np.isnan(y) | np.isnan(preds))
            y_clean = y[mask]
            preds_clean = preds[mask]
            
            return {
                'r2': r2_score(y_clean, preds_clean),
                'mse': mean_squared_error(y_clean, preds_clean),
                'mae': mean_absolute_error(y_clean, preds_clean),
                'direction_accuracy': np.mean(np.sign(y_clean) == np.sign(preds_clean))
            }
        else:
            from sklearn.metrics import accuracy_score
            
            # 过滤 NaN（与回归分支风格统一）
            mask = ~(np.isnan(y) | np.isnan(preds))
            y_clean = y[mask]
            preds_clean = preds[mask]
            
            return {
                'accuracy': accuracy_score(y_clean, preds_clean)
            }
