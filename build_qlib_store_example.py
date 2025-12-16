#!/usr/bin/env python3
"""
构建 qlib_store 的示例脚本

此脚本演示如何使用 QlibStoreBuilder 从 alphadb 构建 qlib_store。
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root / "src"))

from quantlab.engines.backtest.qlib_adapter.store_builder import QlibStoreBuilder
from quantlab.core.paths import PathManager


def main():
    """主函数：构建 qlib_store"""

    print("=" * 60)
    print("构建 qlib_store 示例")
    print("=" * 60)

    # 检查当前 qlib_store 状态
    qlib_store_path = PathManager.QLIB_STORE
    print(f"qlib_store 路径: {qlib_store_path}")

    if qlib_store_path.exists():
        print("[OK] qlib_store 目录已存在")
        # 列出内容
        contents = list(qlib_store_path.glob("*"))
        if contents:
            print("目录内容:")
            for item in contents:
                print(f"  - {item.name}")
        else:
            print("目录为空")
    else:
        print("[NOT FOUND] qlib_store 目录不存在")

    print("\n" + "-" * 60)

    # 示例配置
    print("准备构建 qlib_store...")

    # 配置参数
    instruments = [
        '000001.SZ',  # 平安银行
        '600000.SH',  # 浦发银行
        '000002.SZ',  # 万科A
        '600036.SH',  # 招商银行
        '000858.SZ',  # 五粮液
    ]

    # 时间范围：最近一年
    end_date = datetime.now()
    start_date = end_date - timedelta(days=365)

    print(f"证券列表: {instruments}")
    print(f"时间范围: {start_date.date()} 到 {end_date.date()}")

    # 创建构建器
    try:
        builder = QlibStoreBuilder()

        # 构建 qlib_store
        print("\n开始构建 qlib_store...")
        meta_path = builder.build(
            instruments=instruments,
            start_date=start_date,
            end_date=end_date,
            fields=['open', 'high', 'low', 'close', 'volume', 'amount']
        )

        print(f"\n[SUCCESS] qlib_store 构建成功!")
        print(f"元数据文件: {meta_path}")

        # 显示生成的文件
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