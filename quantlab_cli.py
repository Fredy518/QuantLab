#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
QuantLab CLI Entry Point（根目录兼容入口）

说明：
- 本仓库主要定位为自用研究工作区。
- `src/quantlab/cli.py` 是“包内入口”（`python -m quantlab.cli` / console_scripts）。
- 本文件保留为历史兼容入口，且与单元测试（`tests/test_cli/*`）保持一致：

    python quantlab_cli.py --task <task_name> [--output-dir <path>]
"""

import argparse
import importlib
import inspect
import sys
from typing import Optional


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
    parser = argparse.ArgumentParser(
        prog="quantlab",
        description="QuantLab unified CLI entry point",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_build_task_help(),
    )

    parser.add_argument(
        "--task",
        "-t",
        choices=list(TASKS.keys()),
        required=True,
        help="Task to execute",
    )

    parser.add_argument(
        "--output-dir",
        "-o",
        type=str,
        default=None,
        help="Override default output directory",
    )

    parsed = parser.parse_args(args)
    task_config = TASKS[parsed.task]

    try:
        module = importlib.import_module(task_config["module"])
        target = getattr(module, task_config["function"])

        if inspect.isclass(target):
            return _run_class_task(target, parsed.output_dir)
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
    config = {}
    if output_dir:
        config["output_dir"] = output_dir

    try:
        instance = task_class(config)
    except TypeError:
        instance = task_class()

    sig = inspect.signature(instance.run)
    kwargs = {}

    if output_dir and "output_dir" in sig.parameters:
        kwargs["output_dir"] = output_dir
    elif output_dir:
        print("Warning: Task does not support --output-dir parameter, ignoring.", file=sys.stderr)

    result = instance.run(**kwargs)

    if hasattr(result, "status"):
        if hasattr(result.status, "value"):
            success = result.status.value in ["success", "SUCCESS"]
        else:
            success = str(result.status).lower() == "success"

        if not success:
            print(f"Task failed: {getattr(result, 'error_message', 'Unknown error')}", file=sys.stderr)
            return 1

    return 0


def _run_function_task(task_function, output_dir: Optional[str]) -> int:
    sig = inspect.signature(task_function)
    kwargs = {}

    if output_dir and "output_dir" in sig.parameters:
        kwargs["output_dir"] = output_dir
    elif output_dir:
        print("Warning: Task does not support --output-dir parameter, ignoring.", file=sys.stderr)

    result = task_function(**kwargs)

    if isinstance(result, list):
        failed = [r for r in result if not r.success]
        if failed:
            print(f"Task completed with {len(failed)} failures", file=sys.stderr)
            return 1

    return 0


def _build_task_help() -> str:
    lines = ["Available tasks:"]
    for task_name, task_info in TASKS.items():
        lines.append(f"  {task_name:20s} {task_info['description']}")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
