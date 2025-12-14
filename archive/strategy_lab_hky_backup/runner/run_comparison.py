# -*- coding: utf-8 -*-
"""
Comparison Runner - Inherits from BaseRunner.

Provides a unified interface for comparing multiple experiment results.
Supports comparing results from different runners and generating comparison reports.

Requirements: 6.1, 6.2
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import pandas as pd

from .base_runner import BaseRunner, RunResult, RunStatus, RunnerError
from ..core.logging import get_logger

logger = get_logger('runner.run_comparison')


__all__ = [
    'ComparisonRunner',
]


class ComparisonRunner(BaseRunner):
    """Comparison runner for comparing multiple experiment results.
    
    Compares results from different experiments and generates comparison reports.
    
    Configuration Options
    ---------------------
    experiments : List[Dict]
        List of experiment configurations to compare, each containing:
        - name: Experiment name
        - type: Runner type ('single', 'batch', 'multi_index_timing', etc.)
        - config: Runner-specific configuration
    
    OR
    
    result_paths : List[str]
        List of paths to existing result files to compare
    
    comparison_metrics : List[str]
        Metrics to compare (default: ['sharpe_ratio', 'total_return', 'max_drawdown'])
    report_format : str
        Report format: 'csv', 'json', 'html' (default: 'csv')
    
    Examples
    --------
    >>> # Compare by running experiments
    >>> config = {
    ...     'experiments': [
    ...         {'name': 'ERP', 'type': 'single', 'config': {'strategy_type': 'erp'}},
    ...         {'name': 'MA50', 'type': 'single', 'config': {'strategy_type': 'ma50'}},
    ...     ],
    ...     'output_dir': 'outputs/'
    ... }
    >>> runner = ComparisonRunner(config)
    >>> result = runner.run()
    
    >>> # Compare existing results
    >>> config = {
    ...     'result_paths': [
    ...         'outputs/exp1/metrics.json',
    ...         'outputs/exp2/metrics.json',
    ...     ],
    ...     'output_dir': 'outputs/'
    ... }
    >>> runner = ComparisonRunner(config)
    >>> result = runner.run()
    """
    
    RUNNER_TYPE = "comparison"
    
    def __init__(self, config: Union[str, dict]):
        """Initialize the comparison runner."""
        super().__init__(config)
        self._experiment_results: List[Dict[str, Any]] = []
        self._comparison_df: Optional[pd.DataFrame] = None
    
    def run(self) -> RunResult:
        """Execute comparison.
        
        Returns
        -------
        RunResult
            The run result containing comparison metrics.
        """
        start_time = self._log_run_start()
        
        try:
            # Create output directory
            output_dir = self._create_output_dir()
            
            # Determine comparison mode
            if 'experiments' in self.config:
                # Run experiments and compare
                self._run_experiments()
            elif 'result_paths' in self.config:
                # Load existing results and compare
                self._load_existing_results()
            else:
                raise RunnerError(
                    self.RUNNER_TYPE,
                    "Either 'experiments' or 'result_paths' must be provided"
                )
            
            # Generate comparison
            self._generate_comparison()
            
            # Extract metrics
            metrics = self._extract_comparison_metrics()
            
            # Save results
            artifacts = self._save_comparison_results(output_dir)
            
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
            logger.error(f"Comparison runner failed: {e}")
            end_time = self._log_run_end(start_time, RunStatus.FAILED, str(e))
            return self._create_run_result(
                status=RunStatus.FAILED,
                error_message=str(e),
                start_time=start_time,
                end_time=end_time,
            )
    
    def _run_experiments(self) -> None:
        """Run experiments and collect results."""
        from .runner_factory import RunnerFactory
        
        experiments = self.config.get('experiments', [])
        
        for i, exp_config in enumerate(experiments):
            exp_name = exp_config.get('name', f'Experiment_{i}')
            exp_type = exp_config.get('type', 'single')
            runner_config = exp_config.get('config', {})
            
            # Merge with base config
            runner_config['output_dir'] = self.config.get('output_dir', 'outputs/')
            
            logger.info(f"[{i+1}/{len(experiments)}] Running {exp_name} ({exp_type})...")
            
            try:
                runner = RunnerFactory.create_runner(exp_type, runner_config)
                result = runner.run()
                
                self._experiment_results.append({
                    'name': exp_name,
                    'type': exp_type,
                    'status': result.status.value,
                    'metrics': result.metrics,
                    'output_path': result.output_path,
                    'duration_seconds': result.duration_seconds,
                })
                
                logger.info(f"  -> Status: {result.status.value}")
                
            except Exception as e:
                logger.error(f"  -> Error: {e}")
                self._experiment_results.append({
                    'name': exp_name,
                    'type': exp_type,
                    'status': 'error',
                    'error': str(e),
                })
    
    def _load_existing_results(self) -> None:
        """Load existing result files."""
        result_paths = self.config.get('result_paths', [])
        
        for i, path in enumerate(result_paths):
            path = Path(path)
            exp_name = path.stem
            
            logger.info(f"[{i+1}/{len(result_paths)}] Loading {path}...")
            
            try:
                if path.suffix == '.json':
                    with open(path, 'r', encoding='utf-8') as f:
                        metrics = json.load(f)
                elif path.suffix == '.csv':
                    df = pd.read_csv(path)
                    metrics = df.to_dict('records')[0] if len(df) > 0 else {}
                else:
                    raise RunnerError(
                        self.RUNNER_TYPE,
                        f"Unsupported file format: {path.suffix}"
                    )
                
                self._experiment_results.append({
                    'name': exp_name,
                    'type': 'loaded',
                    'status': 'success',
                    'metrics': metrics,
                    'source_path': str(path),
                })
                
            except Exception as e:
                logger.error(f"  -> Error loading {path}: {e}")
                self._experiment_results.append({
                    'name': exp_name,
                    'type': 'loaded',
                    'status': 'error',
                    'error': str(e),
                })
    
    def _generate_comparison(self) -> None:
        """Generate comparison DataFrame."""
        comparison_metrics = self.config.get('comparison_metrics', [
            'sharpe_ratio', 'total_return', 'annual_return',
            'max_drawdown', 'volatility', 'win_rate'
        ])
        
        rows = []
        for exp_result in self._experiment_results:
            if exp_result.get('status') != 'success':
                continue
            
            row = {
                'name': exp_result['name'],
                'type': exp_result['type'],
            }
            
            metrics = exp_result.get('metrics', {})
            for metric in comparison_metrics:
                row[metric] = metrics.get(metric)
            
            rows.append(row)
        
        self._comparison_df = pd.DataFrame(rows)
        
        # Sort by primary metric (sharpe_ratio by default)
        primary_metric = comparison_metrics[0] if comparison_metrics else 'sharpe_ratio'
        if primary_metric in self._comparison_df.columns:
            self._comparison_df = self._comparison_df.sort_values(
                primary_metric, ascending=False
            )
    
    def _extract_comparison_metrics(self) -> Dict[str, Any]:
        """Extract comparison metrics."""
        metrics = {
            'n_experiments': len(self._experiment_results),
            'n_successful': sum(
                1 for r in self._experiment_results if r.get('status') == 'success'
            ),
            'n_failed': sum(
                1 for r in self._experiment_results if r.get('status') != 'success'
            ),
        }
        
        if self._comparison_df is not None and len(self._comparison_df) > 0:
            # Find best experiment
            comparison_metrics = self.config.get('comparison_metrics', ['sharpe_ratio'])
            primary_metric = comparison_metrics[0] if comparison_metrics else 'sharpe_ratio'
            
            if primary_metric in self._comparison_df.columns:
                best_idx = self._comparison_df[primary_metric].idxmax()
                best_row = self._comparison_df.loc[best_idx]
                
                metrics['best_experiment'] = best_row['name']
                metrics[f'best_{primary_metric}'] = best_row[primary_metric]
            
            # Summary statistics
            for col in self._comparison_df.select_dtypes(include=['number']).columns:
                metrics[f'avg_{col}'] = self._comparison_df[col].mean()
                metrics[f'std_{col}'] = self._comparison_df[col].std()
        
        return metrics
    
    def _save_comparison_results(self, output_dir: Path) -> Dict[str, str]:
        """Save comparison results."""
        artifacts = {}
        report_format = self.config.get('report_format', 'csv')
        
        # Save comparison table
        if self._comparison_df is not None:
            if report_format == 'csv':
                table_path = output_dir / 'comparison_table.csv'
                self._comparison_df.to_csv(table_path, index=False)
            elif report_format == 'json':
                table_path = output_dir / 'comparison_table.json'
                self._comparison_df.to_json(table_path, orient='records', indent=2)
            elif report_format == 'html':
                table_path = output_dir / 'comparison_table.html'
                self._comparison_df.to_html(table_path, index=False)
            else:
                table_path = output_dir / 'comparison_table.csv'
                self._comparison_df.to_csv(table_path, index=False)
            
            artifacts['comparison_table'] = str(table_path)
        
        # Save detailed results
        details_path = self._save_results(
            self._experiment_results,
            output_dir / 'experiment_details.json',
            format='json'
        )
        artifacts['details'] = details_path
        
        # Generate and save report
        report = self._generate_report()
        report_path = output_dir / 'comparison_report.txt'
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report)
        artifacts['report'] = str(report_path)
        
        return artifacts
    
    def _generate_report(self) -> str:
        """Generate comparison report."""
        lines = [
            "=" * 70,
            "Experiment Comparison Report",
            "=" * 70,
            "",
            f"Total Experiments: {len(self._experiment_results)}",
            f"Successful: {sum(1 for r in self._experiment_results if r.get('status') == 'success')}",
            f"Failed: {sum(1 for r in self._experiment_results if r.get('status') != 'success')}",
            "",
        ]
        
        if self._comparison_df is not None and len(self._comparison_df) > 0:
            lines.append("Comparison Table:")
            lines.append("-" * 70)
            lines.append(self._comparison_df.to_string(index=False))
            lines.append("")
            
            # Best experiment
            comparison_metrics = self.config.get('comparison_metrics', ['sharpe_ratio'])
            primary_metric = comparison_metrics[0] if comparison_metrics else 'sharpe_ratio'
            
            if primary_metric in self._comparison_df.columns:
                best_idx = self._comparison_df[primary_metric].idxmax()
                best_row = self._comparison_df.loc[best_idx]
                
                lines.extend([
                    "",
                    f"Best Experiment (by {primary_metric}):",
                    f"  Name: {best_row['name']}",
                    f"  {primary_metric}: {best_row[primary_metric]:.4f}",
                ])
        
        lines.extend([
            "",
            "=" * 70,
        ])
        
        return "\n".join(lines)
