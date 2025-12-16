# -*- coding: utf-8 -*-
"""
示例：使用 RunnerFactory 和 BaseRunner

本示例演示如何使用 RunnerFactory 创建运行器并使用统一的 BaseRunner 接口执行实验。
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
    """RunnerFactory 的基本用法。"""
    print("=" * 60)
    print("示例 1：RunnerFactory 基本用法")
    print("=" * 60)
    
    # 检查支持的运行器类型
    supported = RunnerFactory.get_supported_types()
    print(f"支持的运行器类型: {supported}\n")
    
    # 检查某个类型是否支持
    print(f"'single' 是否支持? {RunnerFactory.is_supported('single')}")
    print(f"'custom' 是否支持? {RunnerFactory.is_supported('custom')}")
    
    # 获取运行器类
    single_class = RunnerFactory.get_runner_class('single')
    print(f"\nSingleRunner 类: {single_class}")


def example_run_result_structure():
    """演示 RunResult 结构。"""
    print("\n" + "=" * 60)
    print("示例 2：RunResult 结构")
    print("=" * 60)
    
    # 创建示例 RunResult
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
    print(f"  状态: {result.status.value}")
    print(f"  是否成功: {result.is_success}")
    print(f"  指标: {result.metrics}")
    print(f"  输出路径: {result.output_path}")
    
    # 显示所有状态值
    print(f"\nRunStatus 值:")
    for status in RunStatus:
        print(f"  - {status.name}: {status.value}")


def example_runner_usage_patterns():
    """展示常见的运行器使用模式。"""
    print("\n" + "=" * 60)
    print("示例 3：运行器使用模式")
    print("=" * 60)
    
    print("""
常见的运行器使用模式:

1. 使用配置文件创建运行器:
   ```python
   runner = RunnerFactory.create_runner('single', 'configs/strategy.yaml')
   result = runner.run()
   ```

2. 使用配置字典创建运行器:
   ```python
   config = {
       'output_dir': 'outputs/',
       'strategy_type': 'timing',
       'index_code': '000300',
   }
   runner = RunnerFactory.create_runner('single', config)
   result = runner.run()
   ```

3. 检查结果并处理错误:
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
