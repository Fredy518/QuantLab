# -*- coding: utf-8 -*-
"""
Extended Model Trainer for Factor Combination Lab

扩展 ModelTrainer 支持多种模型类型（LightGBM、RandomForest、DecisionTree）。

已迁移到使用统一的 BaseTrainer 和 TrainerFactory 接口。
"""

from __future__ import annotations

import inspect
import logging
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from quantlab.strategy_lab.experiment.multi_index_timing.model_trainer import ModelTrainer

# Import unified trainer interfaces from model layer
from quantlab.strategy_lab.model.base_trainer import BaseTrainer, TrainResult
from quantlab.strategy_lab.model.trainer_factory import TrainerFactory

logger = logging.getLogger(__name__)


class ExtendedModelTrainer(ModelTrainer):
    """扩展模型训练器 - 支持多种模型类型
    
    当前版本仅支持回归任务（task_type='regression'）。
    分类任务支持将在未来需求稳定后扩展。
    
    已迁移到使用统一的 TrainerFactory 接口。
    
    支持的模型类型：
    - lightgbm: LightGBM 梯度提升
    - random_forest: scikit-learn RandomForest
    - decision_tree: scikit-learn DecisionTree
    """
    
    SUPPORTED_MODELS = {'lightgbm', 'random_forest', 'decision_tree'}
    
    def __init__(self, config: dict, model_type: str = 'lightgbm'):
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
        model_type : str
            模型类型：'lightgbm', 'random_forest', 'decision_tree'
        """
        # Set model_type in config for parent class
        config_with_model_type = {**config, 'model_type': model_type}
        super().__init__(config_with_model_type)
        self.model_type = model_type
        self._validate_model_type()
        
        # Create internal trainer using TrainerFactory
        self._trainer: Optional[BaseTrainer] = None
    
    def _validate_model_type(self):
        """验证模型类型是否支持"""
        if self.model_type not in self.SUPPORTED_MODELS:
            raise ValueError(
                f"Unsupported model type: {self.model_type}. "
                f"Supported: {self.SUPPORTED_MODELS}"
            )
    
    def _create_model(self, task_type: str = 'regression') -> Any:
        """模型工厂方法
        
        Parameters
        ----------
        task_type : str
            任务类型：'regression' 或 'classification'
        
        Returns
        -------
        BaseMLModel
            模型实例
        
        Raises
        ------
        ValueError
            不支持的模型类型或任务类型
        """
        # 过滤不适用于当前模型的超参数
        filtered_params = self._filter_hyperparams()
        
        if self.model_type == 'lightgbm':
            from quantlab.strategy_lab.model import LGBMRegressorModel, LGBMClassifierModel
            
            if task_type == 'regression':
                return LGBMRegressorModel(**filtered_params)
            else:
                return LGBMClassifierModel(**filtered_params)
        
        elif self.model_type == 'random_forest':
            from quantlab.strategy_lab.model import SklearnRFRegressorModel
            
            if task_type == 'regression':
                return SklearnRFRegressorModel(**filtered_params)
            else:
                raise ValueError("RandomForest classifier not yet supported")
        
        elif self.model_type == 'decision_tree':
            from quantlab.strategy_lab.model import SklearnDTRegressorModel
            
            if task_type == 'regression':
                return SklearnDTRegressorModel(**filtered_params)
            else:
                raise ValueError("DecisionTree classifier not yet supported")
        
        else:
            raise ValueError(f"Unknown model type: {self.model_type}")
    
    def _filter_hyperparams(self) -> Dict:
        """过滤不适用于当前模型的超参数
        
        实现策略：通过 inspect.signature() 获取目标模型类的 __init__ 参数列表，
        过滤掉不在列表中的 key 并记录 warning。
        
        同时，如果目标模型支持 random_state 参数且未在 hyperparams 中显式配置，
        则自动注入 self.random_seed，确保可复现性。
        
        对于使用 **params 的 wrapper（如 _SklearnTree），直接检查底层模型类。
        
        Returns
        -------
        Dict
            过滤后的超参数（包含自动注入的 random_state）
        """
        # 获取目标模型类
        if self.model_type == 'lightgbm':
            from quantlab.strategy_lab.model import LGBMRegressorModel
            model_cls = LGBMRegressorModel
            underlying_cls = None
            # LightGBM 特定的参数（sklearn 不支持）
            lgbm_only_params = {'num_leaves', 'min_child_samples', 'subsample', 'colsample_bytree', 
                               'reg_alpha', 'reg_lambda'}
        elif self.model_type == 'random_forest':
            from quantlab.strategy_lab.model import SklearnRFRegressorModel
            model_cls = SklearnRFRegressorModel
            # 对于 sklearn wrapper，检查底层 sklearn 模型
            from sklearn.ensemble import RandomForestRegressor
            underlying_cls = RandomForestRegressor
            # LightGBM 特定的参数（sklearn 不支持或值范围不同）
            lgbm_only_params = {'num_leaves', 'min_child_samples', 'subsample', 'colsample_bytree', 
                               'reg_alpha', 'reg_lambda', 'verbose'}
        elif self.model_type == 'decision_tree':
            from quantlab.strategy_lab.model import SklearnDTRegressorModel
            model_cls = SklearnDTRegressorModel
            # 对于 sklearn wrapper，检查底层 sklearn 模型
            from sklearn.tree import DecisionTreeRegressor
            underlying_cls = DecisionTreeRegressor
            # LightGBM 特定的参数（sklearn 不支持或值范围不同）
            lgbm_only_params = {'num_leaves', 'min_child_samples', 'subsample', 'colsample_bytree', 
                               'reg_alpha', 'reg_lambda', 'verbose'}
        else:
            return self.hyperparams
        
        # 获取模型类的 __init__ 参数
        supported_params = set()
        try:
            sig = inspect.signature(model_cls.__init__)
            params = set(sig.parameters.keys()) - {'self'}
            
            # 检查是否存在 **kwargs（使用 inspect.Parameter.kind）
            has_var_keyword = any(
                p.kind == inspect.Parameter.VAR_KEYWORD 
                for p in sig.parameters.values()
            )
            
            # 如果 wrapper 使用 **kwargs，检查底层模型
            if has_var_keyword and underlying_cls is not None:
                try:
                    underlying_sig = inspect.signature(underlying_cls.__init__)
                    supported_params = set(underlying_sig.parameters.keys()) - {'self'}
                    logger.debug(f"Using underlying {underlying_cls.__name__} signature for {self.model_type}")
                except Exception:
                    supported_params = params
            else:
                supported_params = params
        except Exception as e:
            logger.warning(f"Failed to inspect {model_cls.__name__}: {e}, using all hyperparams")
            return self.hyperparams
        
        # 过滤超参数
        filtered = {}
        for key, value in self.hyperparams.items():
            # 跳过 LightGBM 特定的参数
            if key in lgbm_only_params:
                logger.debug(f"Skipping LightGBM-specific parameter '{key}' for {self.model_type}")
                continue
            
            if key in supported_params:
                filtered[key] = value
            else:
                logger.warning(
                    f"Hyperparameter '{key}' not supported by {self.model_type}, ignoring"
                )
        
        # 自动注入 random_state（如果模型支持且未显式配置）
        if 'random_state' in supported_params and 'random_state' not in filtered:
            filtered['random_state'] = self.random_seed
            logger.debug(f"Auto-injected random_state={self.random_seed} for {self.model_type}")
        
        return filtered
    
    def train(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        task_type: str = 'regression',
        eval_set: Optional[Tuple[pd.DataFrame, pd.Series]] = None,
        class_weight: Optional[str] = None
    ) -> Tuple[Any, Dict[str, float]]:
        """训练模型（覆盖父类方法以支持多模型）
        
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
            分类任务的类别权重策略
        
        Returns
        -------
        model : BaseMLModel
            训练好的模型
        metrics : dict
            训练指标
        """
        # Use TrainerFactory to create trainer
        trainer_config = {
            'hyperparams': self._filter_hyperparams(),
            'cv_strategy': self.cv_strategy,
            'n_splits': self.n_splits,
            'min_train_size': self.min_train_size,
            'random_seed': self.random_seed,
        }
        
        # Create trainer using factory
        trainer = TrainerFactory.create_trainer(self.model_type, trainer_config)
        self._trainer = trainer
        
        # Train using unified interface
        result: TrainResult = trainer.train(X, y, task_type=task_type, eval_set=eval_set)
        
        logger.info(f"Model trained: {self.model_type} {task_type}, metrics={result.metrics}")
        
        return result.model, result.metrics
    
    def train_with_result(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        task_type: str = 'regression',
        eval_set: Optional[Tuple[pd.DataFrame, pd.Series]] = None,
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
        
        Returns
        -------
        TrainResult
            统一的训练结果对象
        """
        # Use TrainerFactory to create trainer
        trainer_config = {
            'hyperparams': self._filter_hyperparams(),
            'cv_strategy': self.cv_strategy,
            'n_splits': self.n_splits,
            'min_train_size': self.min_train_size,
            'random_seed': self.random_seed,
        }
        
        # Create trainer using factory
        trainer = TrainerFactory.create_trainer(self.model_type, trainer_config)
        self._trainer = trainer
        
        # Train using unified interface
        result: TrainResult = trainer.train(X, y, task_type=task_type, eval_set=eval_set)
        
        logger.info(f"Model trained: {self.model_type} {task_type}, metrics={result.metrics}")
        
        return result
    
    def train_combination(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        task_type: str = 'regression'
    ) -> Tuple[Any, Dict[str, float], float]:
        """训练因子组合并计算 OOS R²
        
        流程：
        1. 使用 time_series_cv() 划分训练/验证折
        2. 对每个 fold：训练模型，在验证集上计算 R²
        3. 聚合所有 fold 的 val R² 得到 OOS R²（简单平均）
        4. 在全量数据上训练最终模型
        
        Parameters
        ----------
        X : pd.DataFrame
            特征矩阵，MultiIndex (trade_date, index_id)
        y : pd.Series
            标签
        task_type : str
            任务类型：'regression' 或 'classification'
        
        Returns
        -------
        final_model : BaseMLModel
            全量数据训练的模型
        train_metrics : dict
            全量数据上的训练指标
        oos_r2 : float
            基于 time_series_cv 验证集的 OOS R²（用于 Ensemble 权重）
        """
        # 生成 CV 折
        splits = self.time_series_cv(X, y)
        
        # 在每个 fold 上计算验证 R²
        val_r2_scores = []
        
        for train_idx, val_idx in splits:
            X_train, X_val = X.iloc[train_idx], X.iloc[val_idx]
            y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]
            
            # 训练模型
            fold_model, _ = self.train(X_train, y_train, task_type=task_type)
            
            # 计算验证 R²
            val_preds = fold_model.predict(X_val)
            
            # 过滤 NaN
            mask = ~(np.isnan(y_val) | np.isnan(val_preds))
            y_val_clean = y_val[mask]
            val_preds_clean = val_preds[mask]
            
            if len(y_val_clean) > 0:
                from sklearn.metrics import r2_score
                val_r2 = r2_score(y_val_clean, val_preds_clean)
                val_r2_scores.append(val_r2)
                logger.debug(f"Fold validation R²: {val_r2:.4f}")
        
        # 计算 OOS R²（简单平均）
        oos_r2 = np.mean(val_r2_scores) if val_r2_scores else 0.0
        logger.info(f"OOS R²: {oos_r2:.4f}")
        
        # 在全量数据上训练最终模型
        final_model, train_metrics = self.train(X, y, task_type=task_type)
        
        return final_model, train_metrics, oos_r2
    
    def get_feature_importance(self, model: Any) -> pd.DataFrame:
        """获取特征重要性（统一接口）
        
        所有支持的模型都实现了 feature_importance() 方法
        
        Parameters
        ----------
        model : BaseMLModel
            训练好的模型
        
        Returns
        -------
        pd.DataFrame
            特征重要性，按 importance 降序排列
            Columns: ['feature', 'importance']
        """
        try:
            importance = model.feature_importance()
        except Exception as e:
            logger.warning(f"Failed to get feature importance: {e}")
            return pd.DataFrame(columns=['feature', 'importance'])
        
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
