# -*- coding: utf-8 -*-
"""
Factor Combination Runner - Inherits from BaseRunner.

Provides a unified interface for running factor combination experiments.
Wraps the experiment layer pipeline with BaseRunner interface.

Requirements: 6.1, 6.2
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Union

from .base_runner import BaseRunner, RunResult, RunStatus, RunnerError
from ..core.logging import get_logger

logger = get_logger('runner.run_factor_combination')


__all__ = [
    'FactorCombinationRunner',
]


class FactorCombinationRunner(BaseRunner):
    """Factor combination runner.
    
    Runs factor combination experiments using the unified BaseRunner interface.
    Delegates to the experiment layer's FactorCombinationPipeline.
    
    Configuration Options
    ---------------------
    config_path : str
        Path to factor combination YAML config file (required)
    start_date : str, optional
        Start date for data
    end_date : str, optional
        End date for data
    run_id : str, optional
        Custom run ID (default: auto-generated)
    
    Examples
    --------
    >>> config = {
    ...     'config_path': 'configs/factor_combination/config.yaml',
    ...     'output_dir': 'outputs/'
    ... }
    >>> runner = FactorCombinationRunner(config)
    >>> result = runner.run()
    """
    
    RUNNER_TYPE = "factor_combination"
    
    def __init__(self, config: Union[str, dict]):
        """Initialize the factor combination runner."""
        super().__init__(config)
        self._pipeline = None
        self._pipeline_result = None
    
    def run(self) -> RunResult:
        """Execute factor combination experiment.
        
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
            config_path = self.config.get('config_path')
            if not config_path:
                raise RunnerError(
                    self.RUNNER_TYPE,
                    "config_path is required for factor combination runner"
                )
            
            exp_start_date = self.config.get('start_date')
            exp_end_date = self.config.get('end_date')
            run_id = self.config.get('run_id')
            
            # Create and run pipeline
            logger.info(f"Running factor combination: config={config_path}")
            
            from ..experiment.factor_combination.pipeline import FactorCombinationPipeline
            
            self._pipeline = FactorCombinationPipeline(config_path=config_path)
            
            self._pipeline_result = self._pipeline.run(
                start_date=exp_start_date,
                end_date=exp_end_date,
                run_id=run_id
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
            logger.error(f"Factor combination runner failed: {e}")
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
            'output_dir': self._pipeline_result.get('output_dir'),
        }
        
        # Extract combination results
        combination_results = self._pipeline_result.get('combination_results', {})
        metrics['n_combinations'] = len(combination_results)
        
        # Extract OOS R² for each combination
        combination_metrics = {}
        for combo_name, combo_result in combination_results.items():
            combo_metrics = {
                'oos_r2': combo_result.get('oos_r2'),
            }
            
            # Extract IC stats if available
            if 'ic_stats' in combo_result:
                ic_stats = combo_result['ic_stats']
                combo_metrics['ic_mean'] = getattr(ic_stats, 'ic_mean', None)
                combo_metrics['global_ir'] = getattr(ic_stats, 'global_ir', None)
            
            combination_metrics[combo_name] = combo_metrics
        
        metrics['combinations'] = combination_metrics
        
        # Extract ensemble result
        ensemble_result = self._pipeline_result.get('ensemble_result')
        if ensemble_result:
            metrics['ensemble_r2'] = getattr(ensemble_result, 'ensemble_r2', None)
            metrics['ensemble_weights'] = getattr(ensemble_result, 'weights', {})
        
        return metrics
    
    def _save_runner_results(self, output_dir: Path) -> Dict[str, str]:
        """Save runner-level results."""
        artifacts = {}
        
        # Save metrics summary
        metrics = self._extract_metrics()
        
        # Convert any non-serializable objects
        serializable_metrics = self._make_serializable(metrics)
        
        metrics_path = self._save_results(
            serializable_metrics,
            output_dir / 'runner_metrics.json',
            format='json'
        )
        artifacts['metrics'] = metrics_path
        
        # Link to pipeline output
        if self._pipeline_result:
            artifacts['pipeline_run_id'] = self._pipeline_result.get('run_id', '')
            artifacts['pipeline_output_dir'] = self._pipeline_result.get('output_dir', '')
        
        return artifacts
    
    def _make_serializable(self, obj: Any) -> Any:
        """Convert object to JSON-serializable format."""
        if isinstance(obj, dict):
            return {k: self._make_serializable(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._make_serializable(v) for v in obj]
        elif hasattr(obj, 'tolist'):
            return obj.tolist()
        elif hasattr(obj, '__dict__'):
            return self._make_serializable(obj.__dict__)
        else:
            return obj
