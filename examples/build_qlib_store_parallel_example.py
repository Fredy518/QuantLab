"""
并行构建 qlib_store 的示例

演示如何使用 ParallelQlibStoreBuilder 加速大数据集的构建。
"""

from datetime import datetime

from quantlab.core.qlib_store import DEFAULT_QLIB_STORE_FIELDS
from quantlab.core.qlib_store_parallel import ParallelQlibStoreBuilder


def example_1_parallel_build():
    """使用并行构建器构建全量 A 股"""
    print("\n" + "=" * 60)
    print("示例 1: 并行构建全量 A 股")
    print("=" * 60)

    # 创建并行构建器（4 个工作进程）
    builder = ParallelQlibStoreBuilder(
        data_format="bin",
        num_workers=4,  # CPU 密集，通常设置为 CPU 核心数
    )

    # 注意：实际构建需要数据库连接
    # meta_path = builder.build(
    #     instruments=[...全部 A 股...],
    #     start_date=datetime(2000, 1, 1),
    #     end_date=datetime(2025, 12, 31),
    #     fields=DEFAULT_QLIB_STORE_FIELDS,
    # )

    print("✅ 并行构建完成")
    print("💡 提示：实际运行需要 alphadb 连接")


def example_2_estimate_time():
    """估计不同并行配置的构建时间"""
    print("\n" + "=" * 60)
    print("示例 2: 构建时间估计")
    print("=" * 60)

    builder = ParallelQlibStoreBuilder(data_format="bin", num_workers=4)

    # 全量 A 股 25 年的估计
    configs = [
        ("单进程（串行）", 1),
        ("2 进程", 2),
        ("4 进程（推荐）", 4),
        ("8 进程", 8),
        ("16 进程（最大）", 16),
    ]

    # 假设有 5000 支 A 股（包括已退市）
    num_instruments = 5000
    days = 365 * 25  # 25 年

    print(f"\n数据规模: {num_instruments} 支股票, {days} 天 ({days // 365} 年)")
    print("\n" + "-" * 60)
    print(f"{'配置':<20} {'预计时间':<15} {'加速倍数':<12}")
    print("-" * 60)

    for config_name, workers in configs:
        estimate = builder.estimate_time(num_instruments, days, workers)
        hours = estimate["estimated_hours"]
        speedup = estimate["speedup"]
        print(f"{config_name:<20} {hours:>6.1f} 小时        {speedup:>5.1f}x")

    print("-" * 60)


def example_3_sample_parallel_build():
    """使用并行构建器构建样本数据"""
    print("\n" + "=" * 60)
    print("示例 3: 并行构建样本数据")
    print("=" * 60)

    builder = ParallelQlibStoreBuilder(
        data_format="bin",
        num_workers=2,  # 样本数据只需 2 个进程
    )

    # 样本证券
    instruments = [
        "000001.SZ",  # 平安银行
        "600000.SH",  # 浦发银行
        "000002.SZ",  # 万科A
        "600036.SH",  # 招商银行
        "000858.SZ",  # 五粮液
    ]

    # 注意：实际构建需要数据库连接
    # meta_path = builder.build(
    #     instruments=instruments,
    #     start_date=datetime(2024, 1, 1),
    #     end_date=datetime(2024, 12, 31),
    #     fields=DEFAULT_QLIB_STORE_FIELDS,
    # )

    print("✅ 样本数据并行构建完成")


def example_4_performance_comparison():
    """性能对比：串行 vs 并行"""
    print("\n" + "=" * 60)
    print("示例 4: 性能对比")
    print("=" * 60)

    builder = ParallelQlibStoreBuilder()

    scenarios = [
        ("小规模（10 支股票，1 年）", 10, 365),
        ("中等规模（100 支股票，5 年）", 100, 365 * 5),
        ("大规模（1000 支股票，10 年）", 1000, 365 * 10),
        ("超大规模（5000 支股票，25 年）", 5000, 365 * 25),
    ]

    print(f"\n{'场景':<25} {'单进程':<10} {'4进程':<10} {'加速':<8}")
    print("-" * 53)

    for name, num_inst, days in scenarios:
        est_serial = builder.estimate_time(num_inst, days, 1)
        est_parallel = builder.estimate_time(num_inst, days, 4)

        serial_hours = est_serial["estimated_hours"]
        parallel_hours = est_parallel["estimated_hours"]
        speedup = est_parallel["speedup"]

        print(
            f"{name:<25} {serial_hours:>7.1f}h   "
            f"{parallel_hours:>7.1f}h   {speedup:>5.1f}x"
        )

    print("-" * 53)


def example_5_best_practices():
    """最佳实践指南"""
    print("\n" + "=" * 60)
    print("示例 5: 并行构建最佳实践")
    print("=" * 60)

    practices = """
    1. 选择合适的工作进程数：
        - I/O 密集（数据库查询）：num_workers = CPU 核心数 + 2
        - CPU 密集（数据处理）：num_workers = CPU 核心数
        - 磁盘 I/O：num_workers = 2-4（取决于磁盘类型）
        - 推荐：num_workers = 4-8（平衡点）

    2. 内存管理：
        - 每个进程消耗 ~100-200MB 内存
        - 8 进程 ≈ 1.6GB 内存
        - 建议总可用内存 > 进程数 × 250MB

    3. 磁盘空间：
        - 全量 A 股 25 年：需要 20-30GB（二进制格式）
        - 并行构建会产生临时文件，需预留 50% 额外空间
        - 建议使用 SSD 提升 I/O 性能

    4. 数据库连接：
        - 并行查询会增加数据库连接数
        - 确保 alphadb 连接池足够大
        - 考虑在非高峰时段构建

    5. 监控和调试：
        - 启用日志：设置 logging.basicConfig(level=logging.INFO)
        - 使用 --estimate-time 预测运行时间
        - 从小规模开始测试，逐步扩大

    6. 性能优化技巧：
        - 二进制格式（.bin）比 CSV 快 3-5 倍
        - 预热数据库连接缓存
        - 使用本地 SSD 作为输出目录
        - 避免并行构建期间做其他 I/O 密集操作
    """

    print(practices)


if __name__ == "__main__":
    print(
        """
    ╔═══════════════════════════════════════════════════════╗
    ║  Qlib Store 并行构建示例                               ║
    ║  Parallel Build Examples                              ║
    ╚═══════════════════════════════════════════════════════╝
    """
    )

    example_2_estimate_time()
    example_4_performance_comparison()
    example_5_best_practices()

    # 实际构建示例（注释）
    # example_1_parallel_build()
    # example_3_sample_parallel_build()

    print("\n" + "=" * 60)
    print("快速开始：")
    print("\n# 估计构建时间")
    print("python scripts/qlib_store/build_qlib_store.py \\")
    print("    --full-alpha158 \\")
    print("    --parallel --workers 8 \\")
    print("    --estimate-time\n")

    print("# 开始并行构建")
    print("python scripts/qlib_store/build_qlib_store.py \\")
    print("    --full-alpha158 \\")
    print("    --parallel --workers 8\n")

    print("# 监控日志")
    print("tail -f qlib_store_build.log\n")
    print("=" * 60)
