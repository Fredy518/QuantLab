# -*- coding: utf-8 -*-
"""
Factor Combination Pipeline

统一的实验管道接口，继承自 BasePipeline。

Requirements: 5.2, 5.3
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import pandas as pd
import numpy as np

from ..base_pipeline import (
    BasePipeline,
    PipelineError,
    PipelineResult,
    PipelineStatus,
)
from ...core.logging import get_logger

logger = get_logger('experiment.factor_combination.pipeline')


__all__ = ["FactorCombinationPipeline"]


class FactorCombinationPipeline(BasePipeline):
    """Factor Combination 实验管道
    
    实现完整的因子组合实验流程：
    1. 加载配置和数据
    2. 训练多个因子组合模型
    3. 计算 IC/IR 统计
    4. 执行分层回测
    5. 构建集成模型
    6. 保存结果
    
    Parameters
    ----------
    config : Union[str, dict]
        配置路径或配置字典，包含：
        - combinations: 因子组合列表
        - prediction_window: 预测窗口
        - cv_n_splits: 交叉验证折数
        - cv_strategy: 交叉验证策略
        - ic_rolling_window: IC 滚动窗口
        - layered_n_groups: 分层数量
        - output_dir: 输出目录
    
    Examples
    --------
    >>> config = {
    ...     'combinations': [
    ...         {'name': 'momentum', 'factors': ['mom_5d', 'mom_10d']},
    ...         {'name': 'value', 'factors': ['pe', 'pb']},
    ...     ],
    ...     'prediction_window': 5,
    ...     'output_dir': 'outputs/experiments/factor_combination'
    ... }
    >>> pipeline = FactorCombinationPipeline(config)
    >>> result = pipeline.run()
    """
    
    PIPELINE_TYPE = "factor_combination"
    STAGES = ["load_data", "train_combinations", "compute_ic", "layered_backtest", "build_ensemble", "save_results"]
    
    def __init__(self, config: Union[str, dict]):
        """Initialize the pipeline."""
        super().__init__(config)
        self._experiment_config = None
    
    @property
    def experiment_config(self):
        """Get the parsed experiment configuration."""
        if self._experiment_config is None:
            from .config_loader import ConfigLoader, ExperimentConfig
            
            # If config is a path, load it
            if isinstance(self._raw_config, str):
                loader = ConfigLoader(self._raw_config)
                self._experiment_config = loader.load()
            else:
                # Build ExperimentConfig from dict
                from .config_loader import CombinationConfig
                
                combinations = []
                for combo_dict in self.config.get('combinations', []):
                    combo = CombinationConfig(
                        name=combo_dict['name'],
                        factors=combo_dict['factors'],
                        model_type=combo_dict.get('model_type', 'lightgbm'),
                        hyperparams=combo_dict.get('hyperparams', {}),
                    )
                    combinations.append(combo)
                
                self._experiment_config = ExperimentConfig(
                    combinations=combinations,
                    prediction_window=self.config.get('prediction_window', 5),
                    cv_n_splits=self.config.get('cv_n_splits', 5),
                    cv_strategy=self.config.get('cv_strategy', 'expanding'),
                    ic_rolling_window=self.config.get('ic_rolling_window', 20),
                    layered_n_groups=self.config.get('layered_n_groups', 5),
                    random_seed=self.config.get('random_seed', 2025),
                )
        
        return self._experiment_config
    
    def run(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> PipelineResult:
        """Execute the factor combination pipeline.
        
        Parameters
        ----------
        start_date : str, optional
            Start date for data loading (format: 'YYYY-MM-DD').
        end_date : str, optional
            End date for data loading (format: 'YYYY-MM-DD').
        
        Returns
        -------
        PipelineResult
            Pipeline execution result.
        """
        start_time = self._log_pipeline_start()
        
        try:
            # Stage 1: Load data
            self._log_stage_start("load_data")
            data = self._load_data(start_date=start_date, end_date=end_date)
            self._log_stage_end("load_data")
            
            # Stage 2: Train combinations
            self._log_stage_start("train_combinations")
            train_result = self._train_model(data)
            self._log_stage_end("train_combinations")
            
            # Stage 3: Compute IC
            self._log_stage_start("compute_ic")
            ic_result = self._compute_ic(data, train_result)
            self._log_stage_end("compute_ic")
            
            # Stage 4: Layered backtest
            self._log_stage_start("layered_backtest")
            backtest_result = self._layered_backtest(data, train_result)
            self._log_stage_end("layered_backtest")
            
            # Stage 5: Build ensemble
            self._log_stage_start("build_ensemble")
            ensemble_result = self._build_ensemble(train_result)
            self._log_stage_end("build_ensemble")
            
            # Stage 6: Evaluate and save
            self._log_stage_start("save_results")
            output_path = self._create_output_dir()
            
            # Combine all results for evaluation
            eval_result = {
                'metrics': {
                    'ic': ic_result,
                    'backtest': backtest_result,
                    'ensemble': ensemble_result.get('metrics', {}),
                },
                'predictions': ensemble_result.get('predictions'),
            }
            
            artifacts = self._save_results(data, train_result, eval_result, output_path)
            self._log_stage_end("save_results")
            
            # Create success result
            end_time = self._log_pipeline_end(start_time, PipelineStatus.SUCCESS)
            
            return self._create_pipeline_result(
                status=PipelineStatus.SUCCESS,
                metrics=eval_result['metrics'],
                predictions=eval_result.get('predictions'),
                models=train_result.get('models', {}),
                feature_importance=train_result.get('feature_importance'),
                output_path=str(output_path),
                start_time=start_time,
                end_time=end_time,
                artifacts=artifacts,
            )
            
        except Exception as e:
            end_time = self._log_pipeline_end(start_time, PipelineStatus.FAILED, str(e))
            
            return self._create_pipeline_result(
                status=PipelineStatus.FAILED,
                error_message=str(e),
                start_time=start_time,
                end_time=end_time,
            )
    
    def _load_data(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Load feature data.
        
        Parameters
        ----------
        start_date : str, optional
            Start date for data loading.
        end_date : str, optional
            End date for data loading.
        
        Returns
        -------
        Dict[str, Any]
            Dictionary containing:
            - 'X': Feature matrix
            - 'y': Target variable (forward returns)
            - 'combinations': Validated combination configs
        """
        from ..multi_index_timing.features import FeatureLoader, PanelBuilder
        from ..multi_index_timing.labels import LabelGenerator
        
        # Get feature config
        feature_config = self.config.get('features', {})
        
        # Load features
        loader = FeatureLoader(feature_config)
        
        try:
            features = loader.load_all_features(
                start_date=start_date,
                end_date=end_date,
            )
        except Exception as e:
            raise PipelineError(
                self.PIPELINE_TYPE,
                "load_data",
                f"Failed to load features: {e}"
            ) from e
        
        # Build panel
        builder = PanelBuilder()
        try:
            panel = builder.build_panel(features)
        except Exception as e:
            raise PipelineError(
                self.PIPELINE_TYPE,
                "load_data",
                f"Failed to build panel: {e}"
            ) from e
        
        # Load index returns for labels
        try:
            from data_infra.registry import DataRegistry
            registry = DataRegistry.get_instance()
            index_returns = registry.get('index_factor_pro', start_date=start_date, end_date=end_date)
            
            if not isinstance(index_returns.index, pd.MultiIndex):
                if 'trade_date' in index_returns.columns and 'index_id' in index_returns.columns:
                    index_returns = index_returns.set_index(['trade_date', 'index_id'])
        except Exception as e:
            logger.warning(f"Failed to load index_factor_pro: {e}")
            index_returns = pd.DataFrame()
        
        # Generate labels
        label_config = {'windows': [self.experiment_config.prediction_window]}
        generator = LabelGenerator(label_config)
        
        try:
            if not index_returns.empty:
                labels, valid_mask = generator.generate_regression_labels(
                    index_returns,
                    window=self.experiment_config.prediction_window,
                )
            else:
                logger.warning("No index returns, creating dummy labels")
                labels = pd.Series(0.0, index=panel.index)
                valid_mask = pd.Series(True, index=panel.index)
        except Exception as e:
            raise PipelineError(
                self.PIPELINE_TYPE,
                "load_data",
                f"Failed to generate labels: {e}"
            ) from e
        
        # Align data
        common_index = panel.index.intersection(labels.index)
        X = panel.loc[common_index]
        y = labels.loc[common_index]
        mask = valid_mask.loc[common_index] if hasattr(valid_mask, 'loc') else valid_mask
        
        # Validate combinations against available columns
        from .config_loader import ConfigLoader
        validated_config = ConfigLoader.__new__(ConfigLoader)
        validated_config.config_path = None
        validated_config = validated_config.validate_columns(
            self.experiment_config,
            list(X.columns)
        )
        
        logger.info(f"Loaded data: X={X.shape}, y={len(y)}, valid={mask.sum()}")
        
        return {
            'X': X,
            'y': y,
            'valid_mask': mask,
            'combinations': validated_config.combinations,
            'index_returns': index_returns,
        }
    
    def _train_model(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Train models for each factor combination.
        
        Parameters
        ----------
        data : Dict[str, Any]
            Data from _load_data().
        
        Returns
        -------
        Dict[str, Any]
            Dictionary containing:
            - 'models': Dict of trained models {combo_name: model}
            - 'metrics': Dict of training metrics {combo_name: metrics}
            - 'oos_r2': Dict of OOS R² {combo_name: r2}
            - 'predictions': Dict of predictions {combo_name: predictions}
            - 'feature_importance': Combined feature importance DataFrame
        """
        from .extended_trainer import ExtendedModelTrainer
        
        X = data['X']
        y = data['y']
        valid_mask = data['valid_mask']
        combinations = data['combinations']
        
        # Filter to valid samples
        X_valid = X[valid_mask]
        y_valid = y[valid_mask]
        
        models = {}
        metrics = {}
        oos_r2 = {}
        predictions = {}
        feature_importances = []
        
        for combo in combinations:
            logger.info(f"Training combination: {combo.name}")
            
            # Select factors for this combination
            available_factors = [f for f in combo.factors if f in X_valid.columns]
            if not available_factors:
                logger.warning(f"No valid factors for {combo.name}, skipping")
                continue
            
            X_combo = X_valid[available_factors]
            
            # Create trainer
            trainer_config = {
                'hyperparams': combo.hyperparams,
                'cv_strategy': self.experiment_config.cv_strategy,
                'n_splits': self.experiment_config.cv_n_splits,
                'min_train_size': self.config.get('min_train_size', 504),
                'random_seed': self.experiment_config.random_seed,
            }
            
            trainer = ExtendedModelTrainer(trainer_config, model_type=combo.model_type)
            
            try:
                model, train_metrics, combo_oos_r2 = trainer.train_combination(
                    X_combo, y_valid, task_type='regression'
                )
                
                models[combo.name] = model
                metrics[combo.name] = train_metrics
                oos_r2[combo.name] = combo_oos_r2
                
                # Get predictions on full valid set
                preds = model.predict(X_combo)
                predictions[combo.name] = pd.Series(preds, index=X_combo.index)
                
                # Get feature importance
                fi = trainer.get_feature_importance(model)
                if not fi.empty:
                    fi['combination'] = combo.name
                    feature_importances.append(fi)
                    
            except Exception as e:
                logger.error(f"Failed to train {combo.name}: {e}")
                continue
        
        # Combine feature importances
        combined_fi = pd.concat(feature_importances) if feature_importances else pd.DataFrame()
        
        logger.info(f"Trained {len(models)} combinations")
        
        return {
            'models': models,
            'metrics': metrics,
            'oos_r2': oos_r2,
            'predictions': predictions,
            'feature_importance': combined_fi,
        }
    
    def _compute_ic(
        self,
        data: Dict[str, Any],
        train_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Compute IC/IR statistics for each combination.
        
        Parameters
        ----------
        data : Dict[str, Any]
            Data from _load_data().
        train_result : Dict[str, Any]
            Training result from _train_model().
        
        Returns
        -------
        Dict[str, Any]
            IC statistics for each combination.
        """
        from .ic_evaluator import ICEvaluator
        
        y = data['y']
        predictions = train_result['predictions']
        
        evaluator = ICEvaluator(
            rolling_window=self.experiment_config.ic_rolling_window,
        )
        
        ic_stats = {}
        
        for combo_name, preds in predictions.items():
            try:
                # Compute IC series
                ic_series = evaluator.compute_cross_sectional_ic(preds, y)
                
                # Compute IC statistics
                stats = evaluator.compute_ic_stats(ic_series)
                
                ic_stats[combo_name] = {
                    'ic_mean': stats.ic_mean,
                    'ic_std': stats.ic_std,
                    'global_ir': stats.global_ir,
                    't_stat': stats.t_stat,
                    'p_value': stats.p_value,
                    'sign_ratio': stats.sign_ratio,
                    'n_periods': stats.n_periods,
                }
            except Exception as e:
                logger.warning(f"Failed to compute IC for {combo_name}: {e}")
                continue
        
        logger.info(f"Computed IC for {len(ic_stats)} combinations")
        
        return ic_stats
    
    def _layered_backtest(
        self,
        data: Dict[str, Any],
        train_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Run layered backtest for each combination.
        
        Parameters
        ----------
        data : Dict[str, Any]
            Data from _load_data().
        train_result : Dict[str, Any]
            Training result from _train_model().
        
        Returns
        -------
        Dict[str, Any]
            Backtest results for each combination.
        """
        from .layered_backtest import LayeredBacktester
        
        y = data['y']
        predictions = train_result['predictions']
        
        backtester = LayeredBacktester(
            n_groups=self.experiment_config.layered_n_groups,
        )
        
        backtest_results = {}
        
        for combo_name, preds in predictions.items():
            try:
                result = backtester.run(preds, y)
                
                backtest_results[combo_name] = {
                    'monotonicity_corr': result.monotonicity_corr,
                    'layer_mean_returns': result.layer_mean_returns.to_dict(),
                    'long_short_total_return': float((1 + result.long_short_return).prod() - 1),
                }
            except Exception as e:
                logger.warning(f"Failed layered backtest for {combo_name}: {e}")
                continue
        
        logger.info(f"Completed layered backtest for {len(backtest_results)} combinations")
        
        return backtest_results
    
    def _build_ensemble(self, train_result: Dict[str, Any]) -> Dict[str, Any]:
        """Build ensemble from trained combinations.
        
        Parameters
        ----------
        train_result : Dict[str, Any]
            Training result from _train_model().
        
        Returns
        -------
        Dict[str, Any]
            Ensemble result.
        """
        from .ensemble_builder import EnsembleBuilder
        
        predictions = train_result['predictions']
        oos_r2 = train_result['oos_r2']
        
        if not predictions:
            logger.warning("No predictions available for ensemble")
            return {'metrics': {}, 'predictions': None}
        
        builder = EnsembleBuilder()
        
        for combo_name, preds in predictions.items():
            r2 = oos_r2.get(combo_name, 0.0)
            builder.add_combination(combo_name, preds, r2)
        
        try:
            result = builder.build_ensemble()
            
            return {
                'metrics': {
                    'weights': result.weights,
                    'individual_r2': result.individual_r2,
                },
                'predictions': result.ensemble_predictions.to_frame('prediction'),
            }
        except Exception as e:
            logger.error(f"Failed to build ensemble: {e}")
            return {'metrics': {}, 'predictions': None}
    
    def _evaluate(
        self,
        data: Dict[str, Any],
        train_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Evaluate the trained models (placeholder for interface compliance).
        
        Note: Actual evaluation is done in _compute_ic and _layered_backtest.
        """
        return {
            'metrics': train_result.get('metrics', {}),
            'predictions': None,
        }
    
    def _save_results(
        self,
        data: Dict[str, Any],
        train_result: Dict[str, Any],
        eval_result: Dict[str, Any],
        output_path: Path,
    ) -> Dict[str, str]:
        """Save pipeline results.
        
        Parameters
        ----------
        data : Dict[str, Any]
            Data from _load_data().
        train_result : Dict[str, Any]
            Training result.
        eval_result : Dict[str, Any]
            Evaluation result.
        output_path : Path
            Output directory path.
        
        Returns
        -------
        Dict[str, str]
            Dictionary of artifact names to file paths.
        """
        import json
        
        artifacts = {}
        
        try:
            # Save metrics
            metrics_path = output_path / 'metrics.json'
            with open(metrics_path, 'w', encoding='utf-8') as f:
                json.dump(eval_result['metrics'], f, indent=2, default=str)
            artifacts['metrics'] = str(metrics_path)
            
            # Save ensemble predictions
            if eval_result.get('predictions') is not None:
                pred_path = output_path / 'ensemble_predictions.parquet'
                eval_result['predictions'].to_parquet(pred_path)
                artifacts['predictions'] = str(pred_path)
            
            # Save feature importance
            if train_result.get('feature_importance') is not None and not train_result['feature_importance'].empty:
                fi_path = output_path / 'feature_importance.csv'
                train_result['feature_importance'].to_csv(fi_path, index=False)
                artifacts['feature_importance'] = str(fi_path)
            
            # Save individual combination predictions
            for combo_name, preds in train_result.get('predictions', {}).items():
                pred_path = output_path / f'predictions_{combo_name}.parquet'
                preds.to_frame('prediction').to_parquet(pred_path)
                artifacts[f'predictions_{combo_name}'] = str(pred_path)
            
            # Save OOS R² summary
            oos_r2_path = output_path / 'oos_r2.json'
            with open(oos_r2_path, 'w', encoding='utf-8') as f:
                json.dump(train_result.get('oos_r2', {}), f, indent=2)
            artifacts['oos_r2'] = str(oos_r2_path)
            
        except Exception as e:
            raise PipelineError(
                self.PIPELINE_TYPE,
                "save_results",
                f"Failed to save results: {e}"
            ) from e
        
        logger.info(f"Results saved to {output_path}")
        
        return artifacts
