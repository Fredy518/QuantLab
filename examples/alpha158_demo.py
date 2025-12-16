"""
Alpha158 因子使用示例

演示如何在 QuantLab 中使用 qlib 的 Alpha158 因子集。

包含：
1. 基于已有 qlib_store 获取 Alpha158 因子
2. 自动构建 qlib_store 并获取因子
3. 将 Alpha158 用于机器学习模型训练
4. 与 QuantLab 评估工具集成

需求：
- 已安装 qlib: pip install pyqlib
- 已配置 alphadb 连接（.env 文件）
"""

import sys
from pathlib import Path

# 添加 src 目录到 Python 路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from datetime import datetime
import pandas as pd


def example_1_basic_usage():
    """示例 1：基本使用 - 从已有 qlib_store 获取因子"""
    print("=" * 80)
    print("示例 1：基本使用 - 从已有 qlib_store 获取 Alpha158 因子")
    print("=" * 80)
    
    from quantlab.alphas.qlib_alpha158 import Alpha158Provider
    from quantlab.core.paths import PathManager
    
    # 检查 qlib_store 是否存在
    if not PathManager.QLIB_STORE.exists():
        print(f"\n❌ qlib_store 不存在: {PathManager.QLIB_STORE}")
        print("请先运行示例 2 构建 qlib_store，或手动运行 QlibStoreBuilder")
        return
    
    # 创建 Alpha158 提供者
    provider = Alpha158Provider()
    print(f"✓ Alpha158Provider 初始化成功")
    
    # 获取因子（示例：获取少量股票的一个月数据）
    print(f"\n获取 Alpha158 因子...")
    factors = provider.get_factors(
        instruments=["000001.SZ", "600000.SH", "000858.SZ"],
        start_time="2023-11-01",
        end_time="2023-11-30",
    )
    
    print(f"✓ 因子加载完成")
    print(f"  数据形状: {factors.shape}")
    print(f"  因子数量: {len(factors.columns)}")
    print(f"  索引层级: {factors.index.names}")
    
    # 查看因子列名
    print(f"\n因子列名（前 20 个）:")
    print(list(factors.columns[:20]))
    
    # 查看数据样本
    print(f"\n因子数据（前 5 行，前 10 列）:")
    print(factors.iloc[:5, :10])
    
    # 查看某只股票的因子
    print(f"\n股票 000001.SZ 的因子数据:")
    stock_factors = factors.xs("SZ000001", level="instrument")
    print(stock_factors.head())
    
    return factors


def example_2_auto_build_store():
    """示例 2：自动构建 qlib_store"""
    print("\n" + "=" * 80)
    print("示例 2：自动构建 qlib_store 并获取 Alpha158 因子")
    print("=" * 80)
    
    from quantlab.engines.backtest.qlib_adapter import QlibStoreBuilder
    from quantlab.alphas.qlib_alpha158 import Alpha158Provider
    from quantlab.core.paths import PathManager
    
    # 第一步：使用 QlibStoreBuilder 构建 qlib_store
    print("\n步骤 1：构建 qlib_store（从 alphadb 物化数据）")
    print("-" * 80)
    
    try:
        builder = QlibStoreBuilder()
        
        # 定义股票池和时间范围
        instruments = [
            "000001.SZ",  # 平安银行
            "600000.SH",  # 浦发银行
            "000858.SZ",  # 五粮液
            "600519.SH",  # 贵州茅台
        ]
        
        start_date = datetime(2023, 1, 1)
        end_date = datetime(2023, 12, 31)
        
        print(f"  股票池: {instruments}")
        print(f"  时间范围: {start_date.date()} ~ {end_date.date()}")
        
        # 构建 qlib_store
        meta_path = builder.build(
            instruments=instruments,
            start_date=start_date,
            end_date=end_date,
            # Alpha158 推荐：包含 vwap 与 factor（复权因子）；vwap 若无可由 amount/volume 计算
            fields=["open", "high", "low", "close", "volume", "amount", "vwap", "factor"],
            freq="day"
        )
        
        print(f"✓ qlib_store 构建完成: {meta_path.parent}")
        
    except Exception as e:
        print(f"❌ 构建 qlib_store 失败: {e}")
        print("   请检查 alphadb 数据库连接配置（.env 文件）")
        return
    
    # 第二步：使用 Alpha158Provider 获取因子
    print("\n步骤 2：使用 Alpha158Provider 获取因子")
    print("-" * 80)
    
    provider = Alpha158Provider()
    
    factors = provider.get_factors(
        instruments=instruments,
        start_time="2023-01-01",
        end_time="2023-12-31",
    )
    
    print(f"✓ Alpha158 因子加载完成")
    print(f"  数据形状: {factors.shape}")
    print(f"  因子数量: {len(factors.columns)}")
    
    return factors


def example_3_ml_training():
    """示例 3：使用 Alpha158 进行机器学习模型训练"""
    print("\n" + "=" * 80)
    print("示例 3：使用 Alpha158 进行机器学习模型训练")
    print("=" * 80)
    
    from quantlab.alphas.qlib_alpha158 import Alpha158Provider
    from quantlab.core.paths import PathManager
    
    # 检查 qlib_store
    if not PathManager.QLIB_STORE.exists():
        print(f"\n❌ qlib_store 不存在，请先运行示例 2")
        return
    
    # 创建 Alpha158 提供者
    provider = Alpha158Provider()
    
    # 获取数据集（包含 train/valid/test 切分）
    print(f"\n创建 Alpha158 数据集...")
    dataset = provider.get_dataset(
        instruments=["000001.SZ", "600000.SH", "000858.SZ"],
        segments={
            "train": ("2023-01-01", "2023-09-30"),
            "valid": ("2023-10-01", "2023-10-31"),
            "test":  ("2023-11-01", "2023-11-30"),
        }
    )
    
    print(f"✓ 数据集创建完成")
    
    # 训练 LightGBM 模型
    try:
        from qlib.contrib.model.gbdt import LGBModel
        
        print(f"\n训练 LightGBM 模型...")
        model = LGBModel()
        model.fit(dataset)
        
        print(f"✓ 模型训练完成")
        
        # 预测
        print(f"\n在测试集上预测...")
        pred = model.predict(dataset)
        
        print(f"✓ 预测完成")
        print(f"  预测结果形状: {pred.shape}")
        print(f"\n预测结果（前 10 行）:")
        print(pred.head(10))
        
        return model, pred
        
    except ImportError:
        print(f"\n❌ 未安装 LightGBM，跳过模型训练")
        print("   安装: pip install lightgbm")
    except Exception as e:
        print(f"\n❌ 模型训练失败: {e}")
        import traceback
        traceback.print_exc()


def example_4_integration_with_quantlab():
    """示例 4：与 QuantLab 评估工具集成"""
    print("\n" + "=" * 80)
    print("示例 4：将 Alpha158 因子用于 QuantLab 评估工具")
    print("=" * 80)
    
    from quantlab.alphas.qlib_alpha158 import Alpha158Provider
    from quantlab.core.paths import PathManager
    
    # 检查 qlib_store
    if not PathManager.QLIB_STORE.exists():
        print(f"\n❌ qlib_store 不存在，请先运行示例 2")
        return
    
    # 获取 Alpha158 因子
    provider = Alpha158Provider()
    factors = provider.get_factors(
        instruments=["000001.SZ", "600000.SH"],
        start_time="2023-11-01",
        end_time="2023-11-30",
    )
    
    print(f"✓ 获取 Alpha158 因子: {factors.shape}")
    
    # 选择一个因子进行评估（例如：KLEN - K线实体长度）
    print(f"\n选择因子 'KLEN' 进行评估...")
    
    # 提取单个因子
    factor_klen = factors["KLEN"].copy()
    
    print(f"因子 KLEN 数据:")
    print(factor_klen.head(10))
    
    # 注意：这里演示如何提取因子
    # 如果要用 quantlab.eval.evaluate_factor，需要：
    # 1. 准备收益率数据（从 PostgresRawProvider 获取）
    # 2. 将因子数据转换为 QuantLab 期望的格式
    # 3. 调用 evaluate_factor
    
    print(f"\n提示：要使用 QuantLab 评估工具，可以：")
    print(f"1. 使用 PostgresRawProvider 获取价格数据")
    print(f"2. 计算收益率")
    print(f"3. 将 Alpha158 因子与收益率对齐")
    print(f"4. 调用 quantlab.eval.evaluate_factor")
    
    return factor_klen


def example_5_convenient_function():
    """示例 5：使用便捷函数"""
    print("\n" + "=" * 80)
    print("示例 5：使用便捷函数快速获取 Alpha158 因子")
    print("=" * 80)
    
    from quantlab.alphas.qlib_alpha158 import get_alpha158_factors
    from quantlab.core.paths import PathManager
    
    # 检查 qlib_store
    if not PathManager.QLIB_STORE.exists():
        print(f"\n❌ qlib_store 不存在，请先运行示例 2")
        return
    
    # 使用便捷函数
    print(f"\n使用便捷函数 get_alpha158_factors()...")
    factors = get_alpha158_factors(
        instruments=["000001.SZ", "600000.SH"],
        start_time="2023-11-01",
        end_time="2023-11-30",
    )
    
    print(f"✓ 因子加载完成: {factors.shape}")
    print(f"\n因子数据（前 5 行，前 5 列）:")
    print(factors.iloc[:5, :5])
    
    return factors


if __name__ == "__main__":
    print("\n")
    print("╔" + "=" * 78 + "╗")
    print("║" + " " * 78 + "║")
    print("║" + "  Alpha158 因子使用示例".center(78) + "║")
    print("║" + "  QuantLab 集成 qlib Alpha158 因子集".center(78) + "║")
    print("║" + " " * 78 + "║")
    print("╚" + "=" * 78 + "╝")
    
    try:
        # 运行示例
        # 注意：按顺序运行，示例 2 会构建 qlib_store，后续示例依赖它
        
        # 先尝试示例 1（如果 qlib_store 已存在）
        example_1_basic_usage()
        
        # 如果示例 1 失败，运行示例 2 构建 qlib_store
        # example_2_auto_build_store()
        
        # 其他示例
        # example_3_ml_training()
        # example_4_integration_with_quantlab()
        example_5_convenient_function()
        
        print("\n" + "=" * 80)
        print("示例运行完成！")
        print("=" * 80)
        print("\n提示：")
        print("1. 如果 qlib_store 不存在，请先运行示例 2 构建")
        print("2. 要运行机器学习示例，请取消注释 example_3_ml_training()")
        print("3. Alpha158 包含 158 个因子，可用于量化策略和机器学习")
        
    except ImportError as e:
        print(f"\n❌ 导入错误: {e}")
        print("\n请先安装依赖:")
        print("  pip install qlib-ai")
    except Exception as e:
        print(f"\n❌ 运行错误: {e}")
        import traceback
        traceback.print_exc()
