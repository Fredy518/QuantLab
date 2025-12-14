# -*- coding: utf-8 -*-
"""
Multi-Index Timing Pipeline

统一的实验管道接口，继承自 BasePipeline。

Requirements: 5.2, 5.3
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import pandas as pd

from ..base_pipeline import (
    BasePipeline,
    PipelineError,
    PipelineResult,
    PipelineStatus,
)
from ...core.logging import get_logger

logger = get_logger('experiment.multi_index_timing.pipeline')


__all__ = ["MultiIndexTimingPipeline"]


class MultiIndexTimingPipeline(BasePipeline):
    """Multi-Index Timing 实验管道
    
    实现完整的多指数择时预测流程：
    1. 加载特征数据（从 DataRegistry）
    2. 构建面板数据
    3. 生成标签
    4. 训练模型
    5. 评估模型
    6. 保存结果
    
    Parameters
    ----------
    config : Union[str, dict]
        配置路径或配置字典，包含：
        - prediction_window: 预测窗口（1, 5, 10）
        - mode: 运行模式（'backtest' 或 'live'）
        - model: 模型配置
        - cv: 交叉验证配置
        - features: 特征配置
        - evaluation: 评估配置
        - output_dir: 输出目录
    
    Examples
    --------
    >>> config = {
    ...     'prediction_window': 5,
    ...     'mode': 'backtest',
    ...     'output_dir': 'outputs/experiments/multi_index_timing'
    ... }
    >>> pipeline = MultiIndexTimingPipeline(config)
    >>> result = pipeline.run()
    """
    
    PIPELINE_TYPE = "multi_index_timing"
    STAGES = ["load_data", "build_panel", "generate_labels", "train_model", "evaluate", "save_results"]
    
    def __init__(self, config: Union[str, dict]):
        """Initialize the pipeline."""
        super().__init__(config)
        self._prediction_window: Optional[int] = None
        self._mode: Optional[str] = None
    
    @property
    def prediction_window(self) -> int:
        """Get the prediction window."""
        if self._prediction_window is None:
            self._prediction_window = self.config.get('prediction_window', 5)
        return self._prediction_window
    
    @property
    def mode(self) -> str:
        """Get the run mode."""
        if self._mode is None:
            self._mode = self.config.get('mode', 'backtest')
        return self._mode
    
    def run(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> PipelineResult:
        """Execute the multi-index timing pipeline.
        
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
            
            # Stage 2: Build panel
            self._log_stage_start("build_panel")
            panel_data = self._build_panel(data)
            self._log_stage_end("build_panel")
            
            # Stage 3: Generate labels
            self._log_stage_start("generate_labels")
            labeled_data = self._generate_labels(panel_data, data)
            self._log_stage_end("generate_labels")
            
            # Stage 4: Train model
            self._log_stage_start("train_model")
            train_result = self._train_model(labeled_data)
            self._log_stage_end("train_model")
            
            # Stage 5: Evaluate
            self._log_stage_start("evaluate")
            eval_result = self._evaluate(labeled_data, train_result)
            self._log_stage_end("evaluate")
            
            # Stage 6: Save results
            self._log_stage_start("save_results")
            output_path = self._create_output_dir()
            artifacts = self._save_results(labeled_data, train_result, eval_result, output_path)
            self._log_stage_end("save_results")
            
            # Create success result
            end_time = self._log_pipeline_end(start_time, PipelineStatus.SUCCESS)
            
            return self._create_pipeline_result(
                status=PipelineStatus.SUCCESS,
                metrics=eval_result.get('metrics', {}),
                predictions=eval_result.get('predictions'),
                models={'main': train_result.get('model')},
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
        """Load feature data from DataRegistry.
        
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
            - 'features': Market features DataFrame
            - 'index_returns': Index returns DataFrame
            - 'metadata': Feature metadata
        """
        from .features import FeatureLoader
        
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
        
        # Load index returns (needed for labels)
        try:
            from data_infra.registry import DataRegistry
            registry = DataRegistry.get_instance()
            index_returns = registry.get('index_factor_pro', start_date=start_date, end_date=end_date)
        except Exception as e:
            logger.warning(f"Failed to load index_factor_pro: {e}, using empty DataFrame")
            index_returns = pd.DataFrame()
        
        logger.info(f"Loaded features: {features.shape}, index_returns: {index_returns.shape}")
        
        return {
            'features': features,
            'index_returns': index_returns,
            'metadata': loader.get_feature_metadata(),
        }
    
    def _build_panel(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Build panel data structure.
        
        Parameters
        ----------
        data : Dict[str, Any]
            Data from _load_data().
        
        Returns
        -------
        Dict[str, Any]
            Dictionary containing:
            - 'panel': Panel DataFrame with MultiIndex (trade_date, index_id)
            - 'features': Original features
            - 'index_returns': Index returns
            - 'metadata': Feature metadata
        """
        from .features import PanelBuilder
        
        features = data['features']
        index_returns = data['index_returns']
        
        # Build panel
        builder = PanelBuilder()
        
        try:
            # For now, use features as market features
            # In a full implementation, we would separate market and index-specific features
            panel = builder.build_panel(features)
        except Exception as e:
            raise PipelineError(
                self.PIPELINE_TYPE,
                "build_panel",
                f"Failed to build panel: {e}"
            ) from e
        
        logger.info(f"Built panel: {panel.shape}")
        
        return {
            'panel': panel,
            'features': features,
            'index_returns': index_returns,
            'metadata': data['metadata'],
        }
    
    def _generate_labels(
        self,
        panel_data: Dict[str, Any],
        raw_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate labels for training.
        
        Parameters
        ----------
        panel_data : Dict[str, Any]
            Panel data from _build_panel().
        raw_data : Dict[str, Any]
            Raw data from _load_data().
        
        Returns
        -------
        Dict[str, Any]
            Dictionary containing:
            - 'X': Feature matrix
            - 'y': Target variable
            - 'valid_mask': Valid sample mask
            - 'panel': Original panel
            - 'index_returns': Index returns
            - 'metadata': Feature metadata
        """
        from .labels import LabelGenerator
        
        panel = panel_data['panel']
        index_returns = raw_data['index_returns']
        
        # Get label config
        label_config = self.config.get('labels', {})
        label_config['windows'] = [self.prediction_window]
        
        # Generate labels
        generator = LabelGenerator(label_config)
        
        try:
            # Need index returns with MultiIndex for label generation
            if not index_returns.empty:
                # Ensure MultiIndex
                if not isinstance(index_returns.index, pd.MultiIndex):
                    # Try to create MultiIndex from columns
                    if 'trade_date' in index_returns.columns and 'index_id' in index_returns.columns:
                        index_returns = index_returns.set_index(['trade_date', 'index_id'])
                
                labels, valid_mask = generator.generate_regression_labels(
                    index_returns,
                    window=self.prediction_window,
                )
            else:
                # Check if dummy labels are allowed (for testing only)
                allow_dummy = self.config.get('allow_dummy_labels', False)
                if allow_dummy:
                    logger.warning("No index returns available, creating dummy labels (allow_dummy_labels=True)")
                    labels = pd.Series(0.0, index=panel.index, name=f'y_reg_{self.prediction_window}d')
                    valid_mask = pd.Series(False, index=panel.index)  # Mark all as invalid
                else:
                    raise PipelineError(
                        self.PIPELINE_TYPE,
                        "generate_labels",
                        "No index returns available for label generation. "
                        "Set 'allow_dummy_labels: true' in config to allow dummy labels for testing."
                    )
        except Exception as e:
            raise PipelineError(
                self.PIPELINE_TYPE,
                "generate_labels",
                f"Failed to generate labels: {e}"
            ) from e
        
        # Align panel with labels
        common_index = panel.index.intersection(labels.index)
        X = panel.loc[common_index]
        y = labels.loc[common_index]
        mask = valid_mask.loc[common_index] if hasattr(valid_mask, 'loc') else valid_mask
        
        logger.info(f"Generated labels: X={X.shape}, y={len(y)}, valid={mask.sum()}")
        
        return {
            'X': X,
            'y': y,
            'valid_mask': mask,
            'panel': panel,
            'index_returns': index_returns,
            'metadata': panel_data['metadata'],
        }
    
    def _train_model(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Train the model.
        
        Parameters
        ----------
        data : Dict[str, Any]
            Labeled data from _generate_labels().
        
        Returns
        -------
        Dict[str, Any]
            Dictionary containing:
            - 'model': Trained model
            - 'metrics': Training metrics
            - 'feature_importance': Feature importance DataFrame
        """
        from .model_trainer import ModelTrainer
        
        X = data['X']
        y = data['y']
        valid_mask = data['valid_mask']
        
        # Filter to valid samples
        X_train = X[valid_mask]
        y_train = y[valid_mask]
        
        # Get model config
        model_config = self.config.get('model', {})
        cv_config = self.config.get('cv', {})
        
        # Merge configs
        trainer_config = {
            'hyperparams': model_config.get('hyperparams', {}),
            'cv_strategy': cv_config.get('strategy', 'expanding'),
            'n_splits': cv_config.get('n_splits', 5),
            'min_train_size': cv_config.get('min_train_size', 504),
            'random_seed': self.config.get('random_seed', 2025),
        }
        
        # Train model
        trainer = ModelTrainer(trainer_config)
        
        try:
            task_type = model_config.get('task', 'regression')
            model, metrics = trainer.train(X_train, y_train, task_type=task_type)
            feature_importance = trainer.get_feature_importance(model)
        except Exception as e:
            raise PipelineError(
                self.PIPELINE_TYPE,
                "train_model",
                f"Failed to train model: {e}"
            ) from e
        
        logger.info(f"Model trained: metrics={metrics}")
        
        return {
            'model': model,
            'metrics': metrics,
            'feature_importance': feature_importance,
        }
    
    def _evaluate(
        self,
        data: Dict[str, Any],
        train_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Evaluate the trained model.
        
        Parameters
        ----------
        data : Dict[str, Any]
            Labeled data from _generate_labels().
        train_result : Dict[str, Any]
            Training result from _train_model().
        
        Returns
        -------
        Dict[str, Any]
            Dictionary containing:
            - 'metrics': Evaluation metrics
            - 'predictions': Model predictions DataFrame
        """
        from .evaluator import Evaluator
        
        model = train_result['model']
        X = data['X']
        y = data['y']
        valid_mask = data['valid_mask']
        index_returns = data['index_returns']
        
        # Get evaluation config
        eval_config = self.config.get('evaluation', {})
        
        # Make predictions
        try:
            predictions = model.predict(X)
            predictions = pd.Series(predictions, index=X.index, name='prediction')
        except Exception as e:
            raise PipelineError(
                self.PIPELINE_TYPE,
                "evaluate",
                f"Failed to make predictions: {e}"
            ) from e
        
        # Evaluate
        evaluator = Evaluator(eval_config)
        
        try:
            # Regression metrics
            y_valid = y[valid_mask]
            pred_valid = predictions[valid_mask]
            regression_metrics = evaluator.evaluate_regression(y_valid, pred_valid)
            
            # Economic metrics (if index returns available)
            economic_metrics = {}
            if not index_returns.empty:
                try:
                    # Create predictions DataFrame for economic evaluation
                    pred_df = predictions.to_frame('prediction')
                    pred_df['prediction_window'] = self.prediction_window
                    economic_metrics = evaluator.evaluate_economic(pred_df, index_returns)
                except Exception as e:
                    logger.warning(f"Failed to compute economic metrics: {e}")
            
            # Combine metrics
            metrics = {
                'regression': regression_metrics,
                'economic': economic_metrics,
                'train': train_result['metrics'],
            }
        except Exception as e:
            raise PipelineError(
                self.PIPELINE_TYPE,
                "evaluate",
                f"Failed to evaluate model: {e}"
            ) from e
        
        # Create predictions DataFrame
        pred_df = predictions.reset_index()
        pred_df['prediction_window'] = self.prediction_window
        
        logger.info(f"Evaluation complete: {regression_metrics}")
        
        return {
            'metrics': metrics,
            'predictions': pred_df,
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
            Labeled data.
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
        from .serializers import ModelSerializer, PredictionSerializer
        
        artifacts = {}
        run_id = output_path.name
        
        try:
            # Save model
            model_serializer = ModelSerializer(str(output_path.parent))
            model_path = model_serializer.save(
                model=train_result['model'],
                run_id=run_id,
                feature_list=list(data['X'].columns),
                hyperparams=self.config.get('model', {}).get('hyperparams', {}),
                seed=self.config.get('random_seed', 2025),
                metrics=train_result['metrics'],
            )
            artifacts['model'] = str(model_path)
            
            # Save predictions
            pred_serializer = PredictionSerializer(str(output_path.parent))
            pred_path = pred_serializer.save(
                predictions=eval_result['predictions'],
                run_id=run_id,
            )
            artifacts['predictions'] = str(pred_path)
            
            # Save feature importance
            if train_result['feature_importance'] is not None and not train_result['feature_importance'].empty:
                fi_path = output_path / 'feature_importance.csv'
                train_result['feature_importance'].to_csv(fi_path, index=False)
                artifacts['feature_importance'] = str(fi_path)
            
            # Save metrics
            import json
            metrics_path = output_path / 'metrics.json'
            with open(metrics_path, 'w', encoding='utf-8') as f:
                json.dump(eval_result['metrics'], f, indent=2, default=str)
            artifacts['metrics'] = str(metrics_path)
            
        except Exception as e:
            raise PipelineError(
                self.PIPELINE_TYPE,
                "save_results",
                f"Failed to save results: {e}"
            ) from e
        
        logger.info(f"Results saved to {output_path}")
        
        return artifacts
