#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
QuantLab CLI Entry Point

Unified command-line interface for running common tasks.

Usage:
    python -m quantlab.cli --task <task_name> [--output-dir <path>]
    
After installation:
    quantlab --task <task_name> [--output-dir <path>]

Requirements: R3-AC1, R3-AC2, R3-AC3
"""

import argparse
import importlib
import inspect
import sys
from typing import Optional


# Task registry with module paths and entry functions
TASKS = {
    "data-pipeline": {
        "description": "Run data_infra pipeline to generate features",
        "module": "data_infra.pipeline",
        "function": "run_pipeline",
    },
    "multi-index": {
        "description": "Run MultiIndexTimingPipeline experiment",
        "module": "quantlab.strategy_lab.experiment.multi_index_timing.pipeline",
        "function": "MultiIndexTimingPipeline",
    },
    "factor-combo": {
        "description": "Run FactorCombinationPipeline experiment",
        "module": "quantlab.strategy_lab.experiment.factor_combination.pipeline",
        "function": "FactorCombinationPipeline",
    },
    "single": {
        "description": "Run SingleStrategyRunner",
        "module": "quantlab.strategy_lab.runner.run_single",
        "function": "SingleRunner",
    },
}


def main(args: Optional[list] = None) -> int:
    """Main CLI entry point.
    
    Parameters
    ----------
    args : list, optional
        Command-line arguments. If None, uses sys.argv.
    
    Returns
    -------
    int
        Exit code (0 for success, non-zero for failure).
    """
    parser = argparse.ArgumentParser(
        prog="quantlab",
        description="QuantLab unified CLI entry point",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_build_task_help(),
    )
    
    parser.add_argument(
        "--task", "-t",
        choices=list(TASKS.keys()),
        required=True,
        help="Task to execute",
    )
    
    parser.add_argument(
        "--output-dir", "-o",
        type=str,
        default=None,
        help="Override default output directory",
    )
    
    parsed = parser.parse_args(args)
    task_config = TASKS[parsed.task]
    
    try:
        # Dynamic import
        module = importlib.import_module(task_config["module"])
        target = getattr(module, task_config["function"])
        
        # Determine if target is a class or function
        if inspect.isclass(target):
            # For pipeline/runner classes, instantiate and call run()
            return _run_class_task(target, parsed.output_dir)
        else:
            # For functions, call directly
            return _run_function_task(target, parsed.output_dir)
            
    except ImportError as e:
        print(f"Error: Failed to import task '{parsed.task}': {e}", file=sys.stderr)
        return 1
    except AttributeError as e:
        print(f"Error: Task '{parsed.task}' not found in module: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Error: Task '{parsed.task}' failed: {e}", file=sys.stderr)
        return 1


def _run_class_task(task_class, output_dir: Optional[str]) -> int:
    """Run a task that is a class (Pipeline or Runner).
    
    Parameters
    ----------
    task_class : type
        The class to instantiate and run.
    output_dir : str, optional
        Output directory override.
    
    Returns
    -------
    int
        Exit code.
    """
    # Build config with output_dir if provided
    config = {}
    if output_dir:
        config['output_dir'] = output_dir
    
    # Instantiate the class
    try:
        instance = task_class(config)
    except TypeError:
        # If config is not accepted, try without it
        instance = task_class()
    
    # Check if run() method accepts output_dir
    sig = inspect.signature(instance.run)
    kwargs = {}
    
    if output_dir and 'output_dir' in sig.parameters:
        kwargs['output_dir'] = output_dir
    elif output_dir:
        print(f"Warning: Task does not support --output-dir parameter, ignoring.", file=sys.stderr)
    
    # Run the task
    result = instance.run(**kwargs)
    
    # Check result status
    if hasattr(result, 'status'):
        # Pipeline/Runner result with status
        from quantlab.strategy_lab.experiment.base_pipeline import PipelineStatus
        from quantlab.strategy_lab.runner.base_runner import RunStatus
        
        if hasattr(result.status, 'value'):
            # Enum status
            success = result.status.value in ['success', 'SUCCESS']
        else:
            # String status
            success = str(result.status).lower() == 'success'
        
        if not success:
            print(f"Task failed: {getattr(result, 'error_message', 'Unknown error')}", file=sys.stderr)
            return 1
    
    return 0


def _run_function_task(task_function, output_dir: Optional[str]) -> int:
    """Run a task that is a function.
    
    Parameters
    ----------
    task_function : callable
        The function to call.
    output_dir : str, optional
        Output directory override.
    
    Returns
    -------
    int
        Exit code.
    """
    # Check if function accepts output_dir parameter
    sig = inspect.signature(task_function)
    kwargs = {}
    
    if output_dir and 'output_dir' in sig.parameters:
        kwargs['output_dir'] = output_dir
    elif output_dir:
        print(f"Warning: Task does not support --output-dir parameter, ignoring.", file=sys.stderr)
    
    # Call the function
    result = task_function(**kwargs)
    
    # For data pipeline, check if all results succeeded
    if isinstance(result, list):
        # List of PipelineResult objects
        failed = [r for r in result if not r.success]
        if failed:
            print(f"Task completed with {len(failed)} failures", file=sys.stderr)
            return 1
    
    return 0


def _build_task_help() -> str:
    """Build help text listing all available tasks.
    
    Returns
    -------
    str
        Formatted help text.
    """
    lines = ["Available tasks:"]
    for task_name, task_info in TASKS.items():
        lines.append(f"  {task_name:20s} {task_info['description']}")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
