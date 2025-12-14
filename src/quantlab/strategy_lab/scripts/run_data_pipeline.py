# -*- coding: utf-8 -*-
"""
数据流水线运行脚本

根据配置文件执行 data_infra 中的 Fetchers，获取并保存数据。

用法:
    # 使用默认配置组
    python run_data_pipeline.py
    
    # 指定 fetcher 组
    python run_data_pipeline.py --group monthly
    
    # 运行所有 fetchers
    python run_data_pipeline.py --group all
    
    # 指定特定 fetchers
    python run_data_pipeline.py --fetchers valuation market_breadth
    
    # 覆盖时间范围
    python run_data_pipeline.py --start 2020-01-01 --end 2024-01-01
    
    # 并行执行
    python run_data_pipeline.py --parallel
"""

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import yaml

# 添加项目路径
def _find_project_root() -> Path:
    """查找项目根目录（包含 data_infra 和 strategy_lab_hky 的目录）"""
    script_dir = Path(__file__).resolve()
    # 从脚本位置向上查找，寻找同时包含 data_infra 和 strategy_lab_hky 的目录
    for parent in script_dir.parents:
        if (parent / "data_infra").is_dir() and (parent / "strategy_lab_hky").is_dir():
            return parent

    # 回退到原方法（向后兼容）
    return script_dir.parent.parent.parent

PROJECT_ROOT = _find_project_root()
sys.path.insert(0, str(PROJECT_ROOT))

from data_infra.pipeline import DataPipeline, PipelineConfig, PipelineResult
from data_infra.fetchers import FetcherRegistry


def setup_logging(level: str = "INFO", log_format: Optional[str] = None) -> None:
    """配置日志"""
    log_format = log_format or "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format=log_format,
        handlers=[
            logging.StreamHandler(sys.stdout),
        ],
    )


def load_config(config_path: Path) -> dict:
    """加载 YAML 配置文件"""
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def resolve_fetchers(
    config: dict,
    group: Optional[str] = None,
    fetcher_names: Optional[List[str]] = None,
) -> List[str]:
    """解析要运行的 fetcher 列表
    
    优先级: fetcher_names > group > default_group
    """
    if fetcher_names:
        return fetcher_names
    
    if group:
        return config.get("fetcher_groups", {}).get(group, [])
    
    default_group = config.get("default_group", "core_ml")
    return config.get("fetcher_groups", {}).get(default_group, [])


def build_pipeline_config(
    yaml_config: dict,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    parallel: Optional[bool] = None,
    output_dir: Optional[str] = None,
) -> PipelineConfig:
    """根据 YAML 配置和命令行参数构建 PipelineConfig"""
    
    time_range = yaml_config.get("time_range", {})
    output_cfg = yaml_config.get("output", {})
    execution_cfg = yaml_config.get("execution", {})
    validation_cfg = yaml_config.get("validation", {})
    
    return PipelineConfig(
        start_date=start_date or time_range.get("start_date", "2015-01-01"),
        end_date=end_date or time_range.get("end_date") or datetime.now().strftime("%Y-%m-%d"),
        output_dir=Path(output_dir or output_cfg.get("root_dir", "outputs/data")),
        save_format=output_cfg.get("format", "csv"),
        parallel=parallel if parallel is not None else execution_cfg.get("parallel", False),
        max_workers=execution_cfg.get("max_workers", 4),
        continue_on_error=execution_cfg.get("continue_on_error", True),
        validate=validation_cfg.get("enabled", True),
        max_missing_ratio=validation_cfg.get("max_missing_ratio", 0.3),
        allow_nan=validation_cfg.get("allow_nan", True),
        fail_on_validation_error=validation_cfg.get("fail_on_validation_error", False),
        verbose=True,
    )


def print_available_fetchers() -> None:
    """打印所有可用的 fetchers"""
    fetchers = FetcherRegistry.list_all()
    print("\n可用的 Fetchers:")
    print("-" * 40)
    for name in sorted(fetchers):
        fetcher_cls = FetcherRegistry.get(name)
        freq = getattr(fetcher_cls, "frequency", "unknown")
        print(f"  {name:<30} ({freq})")
    print(f"\n共 {len(fetchers)} 个 Fetchers")


def print_summary(results: List[PipelineResult]) -> None:
    """打印执行摘要"""
    success = [r for r in results if r.success]
    failed = [r for r in results if not r.success]
    
    print("\n" + "=" * 60)
    print("执行摘要")
    print("=" * 60)
    print(f"成功: {len(success)} / {len(results)}")
    
    if success:
        total_rows = sum(r.rows for r in success)
        total_time = sum(r.duration_seconds for r in success)
        print(f"总行数: {total_rows:,}")
        print(f"总耗时: {total_time:.2f}s")
    
    if failed:
        print(f"\n失败列表 ({len(failed)}):")
        for r in failed:
            print(f"  - {r.name}: {r.error}")
    
    # 验证警告
    validation_issues = [r for r in results if not r.validation_passed]
    if validation_issues:
        print(f"\n验证问题 ({len(validation_issues)}):")
        for r in validation_issues:
            print(f"  - {r.name}: {', '.join(r.validation_errors)}")


def main():
    parser = argparse.ArgumentParser(
        description="数据流水线运行脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).parent.parent / "configs" / "data_pipeline.yaml",
        help="配置文件路径",
    )
    parser.add_argument(
        "--group",
        type=str,
        help="Fetcher 组名 (monthly/weekly/core_ml/all)",
    )
    parser.add_argument(
        "--fetchers",
        nargs="+",
        help="指定 fetcher 名称列表",
    )
    parser.add_argument(
        "--start",
        type=str,
        help="开始日期 (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--end",
        type=str,
        help="结束日期 (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--output",
        type=str,
        help="输出目录",
    )
    parser.add_argument(
        "--parallel",
        action="store_true",
        help="并行执行",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="列出所有可用 fetchers",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只打印将要运行的 fetchers，不执行",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="日志级别",
    )
    
    args = parser.parse_args()
    
    # 加载配置
    if args.config.exists():
        yaml_config = load_config(args.config)
    else:
        print(f"警告: 配置文件 {args.config} 不存在，使用默认配置")
        yaml_config = {}
    
    # 设置日志
    log_cfg = yaml_config.get("logging", {})
    setup_logging(
        level=args.log_level or log_cfg.get("level", "INFO"),
        log_format=log_cfg.get("format"),
    )
    
    logger = logging.getLogger(__name__)
    
    # 列出可用 fetchers
    if args.list:
        print_available_fetchers()
        return 0
    
    # 解析要运行的 fetchers
    fetchers = resolve_fetchers(yaml_config, args.group, args.fetchers)
    
    if not fetchers:
        logger.error("没有指定要运行的 fetchers")
        print_available_fetchers()
        return 1
    
    # Dry run 模式
    if args.dry_run:
        print("\n将要运行的 Fetchers:")
        print("-" * 40)
        for name in fetchers:
            print(f"  - {name}")
        print(f"\n共 {len(fetchers)} 个")
        return 0
    
    # 构建配置
    pipeline_config = build_pipeline_config(
        yaml_config,
        start_date=args.start,
        end_date=args.end,
        parallel=args.parallel if args.parallel else None,
        output_dir=args.output,
    )
    
    logger.info(f"输出目录: {pipeline_config.output_dir}")
    logger.info(f"时间范围: {pipeline_config.start_date} ~ {pipeline_config.end_date}")
    logger.info(f"Fetchers: {fetchers}")
    
    # 运行流水线
    pipeline = DataPipeline(pipeline_config)
    results = pipeline.run(fetchers)
    
    # 打印摘要
    print_summary(results)
    
    # 返回码
    failed = sum(1 for r in results if not r.success)
    return 1 if failed > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
