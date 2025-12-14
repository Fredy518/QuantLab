# -*- coding: utf-8 -*-
"""
Multi-Index Timing Runner - Inherits from BaseRunner.

Provides a unified interface for running multi-index timing experiments.
Wraps the experiment layer pipeline with BaseRunner interface.

Requirements: 6.1, 6.2
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Union

from .base_runner import BaseRunner, RunResult, RunStatus, RunnerError
from ..core.logging import get_logger

logger = get_logger('runner.run_multi_index_timing')


__all__ = [
    'MultiIndexTimingRunner',
]


class MultiIndexTimingRunner(BaseRunner):
    """Multi-index timing runner.
    
    Runs multi-index timing experiments using the unified BaseRunner interface.
    Delegates to the experiment layer's MultiIndexTimingPipeline.
    
    Configuration Options
    ---------------------
    mode : str
        Run mode: 'backtest' or 'live' (default: 'backtest')
    prediction_window : int
        Prediction window: 1, 5, or 10 days (default: 5)
    config_path : str, optional
        Path to experiment config file
    start_date : str, optional
        Start date for data
    end_date : str, optional
        End date for data
    save_results : bool
        Whether to save results (default: True)
    
    Examples
    --------
    >>> config = {
    ...     'mode': 'backtest',
    ...     'prediction_window': 5,
    ...     'output_dir': 'outputs/'
    ... }
    >>> runner = MultiIndexTimingRunner(config)
    >>> result = runner.run()
    """
    
    RUNNER_TYPE = "multi_index_timing"
    
    def __init__(self, config: Union[str, dict]):
        """Initialize the multi-index timing runner."""
        super().__init__(config)
        self._pipeline = None
        self._pipeline_result = None
    
    def run(self) -> RunResult:
        """Execute multi-index timing experiment.
        
        Returns
        -------
        RunResult
            The run result containing experiment metrics.
        """
        start_time = self._log_run_start()
        
        try:
            # Create output directory
            output_dir = self._create_output_dir()
            
            # Get configuration
            mode = self.config.get('mode', 'backtest')
            prediction_window = self.config.get('prediction_window', 5)
            config_path = self.config.get('config_path')
            exp_start_date = self.config.get('start_date')
            exp_end_date = self.config.get('end_date')
            save_results = self.config.get('save_results', True)
            
            # Create and run pipeline
            logger.info(f"Running multi-index timing: mode={mode}, window={prediction_window}")
            
            from ..experiment.multi_index_timing.pipeline import MultiIndexTimingPipeline
            
            self._pipeline = MultiIndexTimingPipeline(
                config_path=config_path,
                prediction_window=prediction_window,
                mode=mode
            )
            
            self._pipeline_result = self._pipeline.run(
                start_date=exp_start_date,
                end_date=exp_end_date,
                save_results=save_results
            )
            
            # Extract metrics
            metrics = self._extract_metrics()
            
            # Save runner-level results
            artifacts = self._save_runner_results(output_dir)
            
            end_time = self._log_run_end(start_time, RunStatus.SUCCESS)
            
            return self._create_run_result(
                status=RunStatus.SUCCESS,
                metrics=metrics,
                output_path=str(output_dir),
                start_time=start_time,
                end_time=end_time,
                artifacts=artifacts,
            )
            
        except Exception as e:
            logger.error(f"Multi-index timing runner failed: {e}")
            end_time = self._log_run_end(start_time, RunStatus.FAILED, str(e))
            return self._create_run_result(
                status=RunStatus.FAILED,
                error_message=str(e),
                start_time=start_time,
                end_time=end_time,
            )
    
    def _extract_metrics(self) -> Dict[str, Any]:
        """Extract metrics from pipeline result."""
        if self._pipeline_result is None:
            return {}
        
        metrics = {
            'run_id': self._pipeline_result.get('run_id'),
            'mode': self.config.get('mode', 'backtest'),
            'prediction_window': self.config.get('prediction_window', 5),
        }
        
        # Extract CV metrics
        pipeline_metrics = self._pipeline_result.get('metrics', {})
        
        if 'cv' in pipeline_metrics:
            cv = pipeline_metrics['cv']
            metrics['cv_r2'] = cv.get('r2', cv.get('R2'))
            metrics['cv_mse'] = cv.get('mse', cv.get('MSE'))
            metrics['cv_mae'] = cv.get('mae', cv.get('MAE'))
            metrics['n_folds'] = cv.get('n_folds')
        
        # Extract evaluation metrics
        if 'evaluation' in pipeline_metrics:
            eval_metrics = pipeline_metrics['evaluation']
            
            if 'regression' in eval_metrics:
                reg = eval_metrics['regression']
                metrics['eval_r2'] = reg.get('r2', reg.get('R2'))
                metrics['eval_mse'] = reg.get('mse', reg.get('MSE'))
            
            if 'economic' in eval_metrics:
                econ = eval_metrics['economic']
                if 'aggregate' in econ:
                    agg = econ['aggregate']
                    metrics['timing_accuracy'] = agg.get('timing_accuracy')
                    metrics['avg_return'] = agg.get('avg_return')
        
        # Extract feature importance summary
        if 'feature_importance' in self._pipeline_result:
            fi = self._pipeline_result['feature_importance']
            if len(fi) > 0:
                metrics['top_features'] = fi.head(5)['feature'].tolist()
        
        return metrics
    
    def _save_runner_results(self, output_dir: Path) -> Dict[str, str]:
        """Save runner-level results."""
        artifacts = {}
        
        # Save metrics summary
        metrics = self._extract_metrics()
        
        # Convert any non-serializable objects
        serializable_metrics = {}
        for k, v in metrics.items():
            if isinstance(v, list):
                serializable_metrics[k] = v
            elif hasattr(v, 'tolist'):
                serializable_metrics[k] = v.tolist()
            else:
                serializable_metrics[k] = v
        
        metrics_path = self._save_results(
            serializable_metrics,
            output_dir / 'runner_metrics.json',
            format='json'
        )
        artifacts['metrics'] = metrics_path
        
        # Link to pipeline output
        if self._pipeline_result:
            artifacts['pipeline_run_id'] = self._pipeline_result.get('run_id', '')
        
        return artifacts
