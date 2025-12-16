"""
演示如何构建二进制格式的 qlib_store

这个示例展示了新的 .bin 格式功能，相比 CSV 有显著的性能和存储优势。
"""

from datetime import datetime

from quantlab.core.qlib_store import DEFAULT_QLIB_STORE_FIELDS
from quantlab.engines.backtest.qlib_adapter.store_builder import QlibStoreBuilder


def example_1_sample_binary():
    """构建样本数据（二进制格式 - 默认）"""
    print("\n" + "=" * 60)
    print("示例 1: 构建样本数据（二进制格式）")
    print("=" * 60)

    builder = QlibStoreBuilder(data_format="bin")
    meta_path = builder.build(
        instruments=["000001.SZ", "600000.SH", "000002.SZ"],
        start_date=datetime(2024, 11, 1),
        end_date=datetime(2024, 12, 31),
        fields=DEFAULT_QLIB_STORE_FIELDS,
    )
    print(f"✅ 构建完成: {meta_path}")
    print(f"📦 格式: 二进制 (.bin) - 高性能、低存储")


def example_2_sample_csv():
    """构建样本数据（CSV 格式 - 用于调试）"""
    print("\n" + "=" * 60)
    print("示例 2: 构建样本数据（CSV 格式 - 调试用）")
    print("=" * 60)

    builder = QlibStoreBuilder(data_format="csv")
    meta_path = builder.build(
        instruments=["000001.SZ", "600000.SH"],
        start_date=datetime(2024, 12, 1),
        end_date=datetime(2024, 12, 15),
        fields=["open", "high", "low", "close", "volume"],
    )
    print(f"✅ 构建完成: {meta_path}")
    print(f"📄 格式: CSV - 易于调试和查看")


def example_3_format_comparison():
    """格式对比"""
    print("\n" + "=" * 60)
    print("示例 3: 二进制 vs CSV 格式对比")
    print("=" * 60)

    comparison = """
    指标          |   二进制 (.bin)   |    CSV
    --------------|------------------|----------
    存储空间      | 压缩 70-80%      | 基准
    读取速度      | 提升 3-5 倍      | 基准
    调试友好度    | 低（二进制）     | 高（文本）
    Qlib 推荐度   | ⭐⭐⭐⭐⭐       | ⭐⭐⭐⭐
    
    💡 推荐使用场景：
    - 生产环境 & 大规模回测 → 二进制格式 ⚡
    - 开发调试 & 数据验证   → CSV 格式 🔧
    """
    print(comparison)


if __name__ == "__main__":
    print(
        """
    ╔════════════════════════════════════════════════════════════╗
    ║  Qlib Store 二进制格式演示                                 ║
    ║  Binary Format Demo                                        ║
    ╚════════════════════════════════════════════════════════════╝
    """
    )

    example_3_format_comparison()

    # 可选：取消注释下面的行来实际构建
    # example_1_sample_binary()
    # example_2_sample_csv()

    print(
        """
    📖 快速开始：
    
    # 使用脚本构建（推荐）
    python scripts/qlib_store/build_qlib_store.py --full-alpha158
    python scripts/qlib_store/build_qlib_store.py --format csv  # CSV 格式
    
    # 或在代码中指定格式
    builder = QlibStoreBuilder(data_format="bin")  # 默认
    meta_path = builder.build(...)
    
    📚 更多信息：
    - 查看 qlib_store_guide.md 获取详细指南
    - 查看 scripts/qlib_store/build_qlib_store.py 获取脚本用法
    """
    )
