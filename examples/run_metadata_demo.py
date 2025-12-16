"""
运行元数据管理演示

演示如何使用 RunMetadata 类来记录实验的完整元数据信息，
包括数据版本、git 信息、配置快照等，确保实验可复现。

运行方式：
python examples/run_metadata_demo.py
"""

import sys
from pathlib import Path

# 添加 src 目录到 Python 路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from quantlab.core.run_metadata import RunMetadata
from quantlab.core.paths import PathManager
import json


def demo_basic_metadata():
    """演示基本的元数据创建"""
    print("=" * 60)
    print("演示 1: 基本元数据创建")
    print("=" * 60)
    
    config = {
        "strategy": "momentum",
        "lookback_period": 20,
        "rebalance_freq": "monthly",
        "initial_capital": 1000000
    }
    
    meta = RunMetadata.create(
        project_name="momentum_factor",
        config=config,
        price_source="alphadb",
        random_seed=42
    )
    
    print(f"运行 ID: {meta.run_id}")
    print(f"项目名称: {meta.project_name}")
    print(f"价格来源: {meta.price_source}")
    print(f"随机种子: {meta.random_seed}")
    print(f"Git Hash: {meta.git_hash}")
    print(f"Git Branch: {meta.git_branch}")
    print(f"Git Dirty: {meta.git_dirty}")
    print()


def demo_mixed_price_source():
    """演示混合价格来源模式"""
    print("=" * 60)
    print("演示 2: 混合价格来源模式")
    print("=" * 60)
    
    config = {
        "strategy": "ml_timing",
        "model": "lgbm",
        "features": ["momentum", "volatility", "breadth"]
    }
    
    meta = RunMetadata.create(
        project_name="ml_timing_strategy",
        config=config,
        price_source="mixed",
        price_source_note="研究特征来自 alphadb，回测行情来自 hikyuu store"
    )
    
    print(f"价格来源: {meta.price_source}")
    print(f"价格来源说明: {meta.price_source_note}")
    print(f"AlphaDB 快照: {meta.alphadb_snapshot}")
    print(f"Hikyuu Store 版本: {meta.hikyuu_store_version}")
    print()


def demo_save_metadata():
    """演示元数据保存"""
    print("=" * 60)
    print("演示 3: 元数据保存到文件")
    print("=" * 60)
    
    config = {
        "strategy": "factor_combination",
        "factors": ["momentum", "value", "quality"],
        "weights": [0.3, 0.4, 0.3]
    }
    
    meta = RunMetadata.create(
        project_name="factor_combination",
        config=config,
        price_source="alphadb",
        random_seed=123
    )
    
    # 保存元数据
    output_dir = Path(meta.output_dir)
    meta_path = meta.save(output_dir)
    
    print(f"元数据已保存到: {meta_path}")
    print(f"输出目录: {output_dir}")
    
    # 读取并显示保存的内容
    with open(meta_path, "r", encoding="utf-8") as f:
        saved_data = json.load(f)
    
    print("\n保存的元数据内容:")
    print(json.dumps(saved_data, indent=2, ensure_ascii=False))
    print()


def demo_data_version_info():
    """演示数据版本信息获取"""
    print("=" * 60)
    print("演示 4: 数据版本信息获取")
    print("=" * 60)
    
    # 获取不同价格来源的数据版本信息
    for price_source in ["alphadb", "hikyuu", "mixed"]:
        print(f"\n价格来源: {price_source}")
        data_version = RunMetadata._get_data_version(price_source)
        
        print(f"  数据快照 ID: {data_version.get('data_snapshot_id')}")
        print(f"  Manifest 路径: {data_version.get('data_manifest_path')}")
        print(f"  AlphaDB 快照: {data_version.get('alphadb')}")
        print(f"  Hikyuu 版本: {data_version.get('hikyuu')}")
        print(f"  Qlib Store: {data_version.get('qlib_store')}")


def demo_paths():
    """演示路径管理"""
    print("=" * 60)
    print("演示 5: 路径管理")
    print("=" * 60)
    
    print(f"项目根目录: {PathManager.PROJECT_ROOT}")
    print(f"数据目录: {PathManager.DATA_DIR}")
    print(f"输出目录: {PathManager.OUTPUTS_DIR}")
    print(f"研究目录: {PathManager.RESEARCH_DIR}")
    print(f"元数据目录: {PathManager.META_DIR}")
    print(f"Feature Store 目录: {PathManager.FEATURE_STORE_DIR}")
    print(f"Qlib Store 目录: {PathManager.QLIB_STORE}")
    print()


if __name__ == "__main__":
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║" + " " * 58 + "║")
    print("║" + "  QuantLab 运行元数据管理演示".center(58) + "║")
    print("║" + " " * 58 + "║")
    print("╚" + "=" * 58 + "╝")
    print()
    
    try:
        demo_basic_metadata()
        demo_mixed_price_source()
        demo_save_metadata()
        demo_data_version_info()
        demo_paths()
        
        print("=" * 60)
        print("所有演示完成！")
        print("=" * 60)
        
    except Exception as e:
        print(f"演示过程中出错: {e}")
        import traceback
        traceback.print_exc()
