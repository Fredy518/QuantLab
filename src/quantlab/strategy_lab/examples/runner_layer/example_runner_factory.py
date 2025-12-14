# -*- coding: utf-8 -*-
"""
Example: Using RunnerFactory and BaseRunner

This example demonstrates how to use RunnerFactory to create runners
and execute experiments using the unified BaseRunner interface.
"""

import numpy as np
import pandas as pd
from typing import Dict, Any

from quantlab.strategy_lab.runner import (
    RunnerFactory,
    BaseRunner,
    RunResult,
    RunStatus,
    RunnerError,
    SingleRunner,
    BatchRunner,
    ComparisonRunner,
)


def example_runner_factory_basics():
    """Basic usage of RunnerFactory."""
    print("=" * 60)
    print("Example 1: RunnerFactory Basics")
    print("=" * 60)
    
    # Check supported runner types
    supported = RunnerFactory.get_supported_types()
    print(f"Supported runner types: {supported}\n")
    
    # Check if a type is supported
    print(f"Is 'single' supported? {RunnerFactory.is_supported('single')}")
    print(f"Is 'custom' supported? {RunnerFactory.is_supported('custom')}")
    
    # Get runner class
    single_class = RunnerFactory.get_runner_class('single')
    print(f"\nSingleRunner class: {single_class}")


def example_run_result_structure():
    """Demonstrate RunResult structure."""
    print("\n" + "=" * 60)
    print("Example 2: RunResult Structure")
    print("=" * 60)
    
    # Create a sample RunResult
    result = RunResult(
        status=RunStatus.SUCCESS,
        metrics={
            'sharpe_ratio': 1.5,
            'max_drawdown': 0.15,
            'total_return': 0.25,
        },
        output_path='outputs/single_20201201/',
        error_message=None,
    )
    
    print(f"RunResult:")
    print(f"  Status: {result.status.value}")
    print(f"  Is Success: {result.is_success}")
    print(f"  Metrics: {result.metrics}")
    print(f"  Output Path: {result.output_path}")
    
    # Show all status values
    print(f"\nRunStatus Values:")
    for status in RunStatus:
        print(f"  - {status.name}: {status.value}")


def example_runner_usage_patterns():
    """Show common runner usage patterns."""
    print("\n" + "=" * 60)
    print("Example 3: Runner Usage Patterns")
    print("=" * 60)
    
    print("""
Common Runner Usage Patterns:

1. Create runner with config file:
   ```python
   runner = RunnerFactory.create_runner('single', 'configs/strategy.yaml')
   result = runner.run()
   ```

2. Create runner with config dict:
   ```python
   config = {
       'output_dir': 'outputs/',
       'strategy_type': 'timing',
       'index_code': '000300',
   }
   runner = RunnerFactory.create_runner('single', config)
   result = runner.run()
   ```

3. Check result and handle errors:
   ```python
   result = runner.run()
   if result.is_success:
       print(f"Success! Metrics: {result.metrics}")
       print(f"Output saved to: {result.output_path}")
   else:
       print(f"Failed: {result.error_message}")
   ```

4. Run batch experiments:
   ```python
   config = {
       'strategies': ['timing', 'momentum', 'value'],
       'output_dir': 'outputs/batch/',
   }
   runner = RunnerFactory.create_runner('batch', config)
   result = runner.run()
   ```

5. Compare experiments:
   ```python
   config = {
       'experiment_paths': [
           'outputs/exp1/',
           'outputs/exp2/',
       ],
       'output_dir': 'outputs/comparison/',
   }
   runner = RunnerFactory.create_runner('comparison', config)
   result = runner.run()
   ```
""")


def example_runner_types():
    """Describe available runner types."""
    print("\n" + "=" * 60)
    print("Example 4: Available Runner Types")
    print("=" * 60)
    
    runner_descriptions = {
        'single': 'Run a single strategy backtest',
        'batch': 'Run multiple strategies in batch',
        'robustness': 'Run robustness tests (parameter sensitivity, etc.)',
        'multi_index_timing': 'Run multi-index timing experiment',
        'factor_combination': 'Run factor combination experiment',
        'comparison': 'Compare multiple experiment results',
    }
    
    print("Available Runner Types:\n")
    for runner_type in RunnerFactory.get_supported_types():
        description = runner_descriptions.get(runner_type, 'No description')
        print(f"  {runner_type}:")
        print(f"    {description}")
        
        # Get the class
        runner_class = RunnerFactory.get_runner_class(runner_type)
        if runner_class:
            print(f"    Class: {runner_class.__name__}")
        print()


def example_custom_runner():
    """Create a custom runner by extending BaseRunner."""
    print("\n" + "=" * 60)
    print("Example 5: Custom Runner Implementation")
    print("=" * 60)
    
    class DemoRunner(BaseRunner):
        """A demonstration runner for examples."""
        
        RUNNER_TYPE = "demo"
        
        def run(self) -> RunResult:
            """Execute the demo runner."""
            try:
                # Load config
                config = self._load_config()
                
                # Simulate some work
                print(f"  Running demo with config: {config}")
                
                # Create mock metrics
                metrics = {
                    'demo_metric': 42,
                    'success': True,
                }
                
                return RunResult(
                    status=RunStatus.SUCCESS,
                    metrics=metrics,
                    output_path=config.get('output_dir', 'outputs/'),
                )
                
            except Exception as e:
                return RunResult(
                    status=RunStatus.FAILED,
                    metrics={},
                    output_path='',
                    error_message=str(e),
                )
    
    # Register the custom runner
    RunnerFactory.register('demo', DemoRunner)
    print(f"Registered 'demo' runner")
    print(f"Supported types now: {RunnerFactory.get_supported_types()}")
    
    # Create and run the custom runner
    config = {'output_dir': 'outputs/demo/', 'param1': 'value1'}
    runner = RunnerFactory.create_runner('demo', config)
    
    print(f"\nRunning demo runner...")
    result = runner.run()
    
    print(f"\nResult:")
    print(f"  Status: {result.status.value}")
    print(f"  Metrics: {result.metrics}")
    
    # Unregister to clean up
    RunnerFactory.unregister('demo')


def example_cli_usage():
    """Show command-line usage patterns."""
    print("\n" + "=" * 60)
    print("Example 6: Command-Line Usage")
    print("=" * 60)
    
    print("""
Runners can be invoked from the command line:

1. Single strategy run:
   ```bash
   python -m strategy_lab_hky.runner.run_single --config configs/strategy.yaml
   ```

2. Batch run:
   ```bash
   python -m strategy_lab_hky.runner.run_batch --config configs/batch.yaml
   ```

3. Multi-index timing:
   ```bash
   python -m strategy_lab_hky.runner.run_multi_index_timing --config configs/multi_index_timing/config.yaml
   ```

4. Factor combination:
   ```bash
   python -m strategy_lab_hky.runner.run_factor_combination --config configs/factor_combination/config.yaml
   ```

5. Robustness testing:
   ```bash
   python -m strategy_lab_hky.runner.run_robustness --config configs/robustness.yaml
   ```

Note: The old import path (strategy_lab_hky.runners.*) is still supported
for backward compatibility, but new code should use strategy_lab_hky.runner.*.
""")


if __name__ == '__main__':
    example_runner_factory_basics()
    example_run_result_structure()
    example_runner_usage_patterns()
    example_runner_types()
    example_custom_runner()
    example_cli_usage()
