#!/usr/bin/env python3
"""
构建 qlib_store 的脚本

此脚本从 alphadb 构建 qlib_store，支持二进制和 CSV 两种格式，以及并行加速。

运行方式：

# 基础用法
python scripts/qlib_store/build_qlib_store.py --full-alpha158              # 全量 A 股（默认二进制）
python scripts/qlib_store/build_qlib_store.py --format csv                 # CSV 格式
python scripts/qlib_store/build_qlib_store.py                              # 样本数据

# 并行加速（推荐用于全量数据）
python scripts/qlib_store/build_qlib_store.py --full-alpha158 --parallel                # 4 进程（默认）
python scripts/qlib_store/build_qlib_store.py --full-alpha158 --parallel --workers 8    # 8 进程

# 时间估计（不执行构建）
python scripts/qlib_store/build_qlib_store.py --full-alpha158 --estimate-time           # 单进程估计
python scripts/qlib_store/build_qlib_store.py --full-alpha158 --parallel --workers 8 --estimate-time

# 自定义日期和证券
python scripts/qlib_store/build_qlib_store.py \\
    --start-date 2024-01-01 \\
    --end-date 2024-12-31 \\
    --sample-instruments 000001.SZ 600000.SH \\
    --parallel \\
    --workers 4

# 干运行模式
python scripts/qlib_store/build_qlib_store.py --full-alpha158 --dry-run    # 仅显示参数
"""

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path

# 添加项目路径（脚本位于 scripts/qlib_store/，项目根目录为其上两级）
repo_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repo_root / "src"))

from quantlab.engines.backtest.qlib_adapter.store_builder import QlibStoreBuilder
from quantlab.core.paths import PathManager
from quantlab.core.qlib_store import (
    DEFAULT_QLIB_STORE_FIELDS,
    list_all_a_share_instruments,
)
from quantlab.core.qlib_bin_writer import convert_csv_store_to_bin
from quantlab.core.qlib_store_parallel import ParallelQlibStoreBuilder

SAMPLE_INSTRUMENTS = [
    '000001.SZ',  # 平安银行
    '600000.SH',  # 浦发银行
    '000002.SZ',  # 万科A
    '600036.SH',  # 招商银行
    '000858.SZ',  # 五粮液
]

FULL_ALPHA158_START = datetime(2000, 1, 1)
SAMPLE_WINDOW = timedelta(days=365)


def _date_type(value: str) -> datetime:
    try:
        return datetime.strptime(value, "%Y-%m-%d")
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"日期格式必须为 YYYY-MM-DD（收到: {value}）"
        ) from exc


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="构建 qlib_store（支持示例模式与 Alpha158 全量模式）"
    )
    parser.add_argument(
        "--full-alpha158",
        action="store_true",
        help="全量构建 2000 年以来的所有 A 股，供 Alpha158 因子使用",
    )
    parser.add_argument(
        "--start-date",
        type=_date_type,
        help="自定义起始日期（YYYY-MM-DD），默认示例模式使用最近一年，全量模式使用 2000-01-01",
    )
    parser.add_argument(
        "--end-date",
        type=_date_type,
        help="自定义结束日期（YYYY-MM-DD），默认使用当前时间",
    )
    parser.add_argument(
        "--sample-instruments",
        nargs="+",
        help="示例模式下使用的证券列表（默认预置五只）",
    )
    parser.add_argument(
        "--format",
        choices=["bin", "csv"],
        default="bin",
        help="输出格式（默认 bin - 高性能、低存储；csv - 易于调试）",
    )
    parser.add_argument(
        "--parallel",
        action="store_true",
        help="启用并行构建（适合全量数据集）",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="并行工作进程数（默认 4，推荐 CPU 核心数）",
    )
    parser.add_argument(
        "--estimate-time",
        action="store_true",
        help="仅估计构建时间，不执行构建",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="仅打印参数与计划，不执行构建",
    )
    return parser.parse_args()


def _display_store_status(qlib_store_path: Path) -> None:
    print("=" * 60)
    print("构建 qlib_store 示例")
    print("=" * 60)

    print(f"qlib_store 路径: {qlib_store_path}")

    if qlib_store_path.exists():
        print("[OK] qlib_store 目录已存在")
        contents = list(qlib_store_path.glob("*"))
        if contents:
            print("目录内容:")
            for item in contents:
                print(f"  - {item.name}")
        else:
            print("目录为空")
    else:
        print("[NOT FOUND] qlib_store 目录不存在")


def _prepare_build_parameters(args: argparse.Namespace):
    if args.full_alpha158:
        start_date = args.start_date or FULL_ALPHA158_START
        end_date = args.end_date or datetime.now()
        if start_date >= end_date:
            raise ValueError("起始日期必须早于结束日期")

        try:
            instruments = list_all_a_share_instruments()
        except Exception as exc:
            raise RuntimeError(
                f"无法获取全部 A 股列表，请检查 alphadb 连接：{exc}"
            ) from exc
    else:
        start_date = args.start_date or (datetime.now() - SAMPLE_WINDOW)
        end_date = args.end_date or datetime.now()
        if start_date >= end_date:
            raise ValueError("起始日期必须早于结束日期")
        instruments = args.sample_instruments or SAMPLE_INSTRUMENTS

    if not instruments:
        raise ValueError("证券列表不能为空")

    return instruments, start_date, end_date


def main():
    args = _parse_args()
    qlib_store_path = PathManager.QLIB_STORE
    _display_store_status(qlib_store_path)

    try:
        instruments, start_date, end_date = _prepare_build_parameters(args)
    except Exception as exc:
        print(f"\n❌ 参数校验失败: {exc}")
        return

    print("\n" + "-" * 60)
    print("准备构建 qlib_store...")
    if args.full_alpha158:
        print("  ⚠️ 全量 Alpha158 模式：构建 2000 年以来的所有 A 股")
        print(f"  覆盖股票数量: {len(instruments)}（仅展示前 20 个）")
        print(f"    示例: {instruments[:20]}")
    else:
        print(f"  证券列表: {instruments}")
    print(f"  时间范围: {start_date.date()} ~ {end_date.date()}")
    
    format_info = "二进制格式（.bin - 性能优先 ⚡）" if args.format == "bin" else "CSV 格式（易于调试 🔧）"
    print(f"  输出格式: {format_info}")
    
    if args.parallel:
        print(f"  🚀 并行模式已启用: {args.workers} 个工作进程")
    
    # 处理时间估计
    if args.estimate_time or args.dry_run:
        days = (end_date - start_date).days
        if args.parallel:
            builder = ParallelQlibStoreBuilder(data_format=args.format, num_workers=args.workers)
            estimate = builder.estimate_time(len(instruments), days, args.workers)
        else:
            builder = ParallelQlibStoreBuilder(data_format=args.format)
            estimate = builder.estimate_time(len(instruments), days, 1)
        
        print("\n" + "=" * 60)
        print("⏱️  构建时间估计：")
        print(f"  股票数量: {estimate['num_instruments']}")
        print(f"  时间范围: {estimate['days']} 天")
        print(f"  单进程耗时: {estimate['base_time_hours']} 小时")
        if args.parallel:
            print(f"  并行加速: {estimate['parallel_factor']:.2f}x")
            print(f"  预计耗时: {estimate['estimated_hours']} 小时 ({estimate['speedup']:.1f}x 加速)")
        print("=" * 60)
        
        if args.estimate_time:
            return

    if args.dry_run:
        print("\n[DRY RUN] 跳过构建。若需要正式构建，请去掉 --dry-run。")
        return

    try:
        # 选择构建器（并行或串行）
        if args.parallel:
            builder = ParallelQlibStoreBuilder(
                data_format=args.format,
                num_workers=args.workers
            )
            print(f"\n🚀 开始并行构建 qlib_store ({args.workers} 进程)...")
        else:
            builder = QlibStoreBuilder(data_format=args.format)
            print("\n开始构建 qlib_store...")
        
        meta_path = builder.build(
            instruments=instruments,
            start_date=start_date,
            end_date=end_date,
            # Alpha158 所需：open/high/low/close/volume/vwap/factor；vwap 可由 amount/volume 计算
            # 为兼容性与可追溯性，默认也保留 amount
            fields=DEFAULT_QLIB_STORE_FIELDS,
        )

        print("\n[SUCCESS] qlib_store 构建成功!")
        print(f"元数据文件: {meta_path}")

        store_dir = meta_path.parent
        print(f"数据目录: {store_dir}")

        print("\n生成的文件:")
        for item in store_dir.rglob("*"):
            if item.is_file():
                size = item.stat().st_size
                print(f"  - {item.relative_to(store_dir)} ({size} bytes)")

        print("\n" + "=" * 60)
        print("qlib_store 已准备就绪，可以用于 Qlib 回测!")
        print("=" * 60)
    except Exception as e:
        print(f"\n[ERROR] 构建失败: {e}")
        print("\n可能的原因:")
        print("1. 数据库连接问题 - 检查 alphadb 配置")
        print("2. 证券代码不存在 - 确认代码格式和有效性")
        print("3. 权限问题 - 检查数据库访问权限")
        print("4. 网络问题 - 检查数据库连接")

        import traceback
        print("\n详细错误信息:")
        traceback.print_exc()


if __name__ == "__main__":
    main()
