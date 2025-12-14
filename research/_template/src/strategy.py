"""
示例策略实现

本模块展示如何使用 QuantLab 稳定内核进行策略开发。
"""

import argparse
import json
from pathlib import Path
from datetime import datetime
from typing import Optional

import pandas as pd
import numpy as np

# 导入稳定内核
from quantlab.core.project_root import get_project_root
from quantlab.core.paths import PathManager
from quantlab.core.run_metadata import RunMetadata
from quantlab.data.loader import FeatureLoader
from quantlab.data.builder import FeatureBuilder
from quantlab.engines.backtest.hikyuu_adapter import HikyuuBacktestEngine


def load_config(config_path: Path) -> dict:
    """加载配置文件"""
    with open(config_path, "r") as f:
        import yaml
        return yaml.safe_load(f)


def prepare_data(config: dict) -> tuple[pd.DataFrame, pd.Series]:
    """
    准备训练数据
    
    Args:
        config: 配置字典
        
    Returns:
        (X, y) 特征和标签
    """
    # 初始化特征加载器
    loader = FeatureLoader(frequency=config.get("frequency", "daily"))
    
    # 初始化特征构建器
    builder = FeatureBuilder(loader)
    
    # 获取配置中的特征列表
    feature_names = config.get("features", [])
    
    # 构建标签函数
    label_fn = builder.build_label_forward_return(
        price_col=config.get("price_col", "close"),
        periods=config.get("label_periods", 5)
    )
    
    # 组装 X 和 y
    X, y = builder.build_xy(
        feature_names=feature_names,
        label_fn=label_fn,
        start_date=config.get("start_date"),
        end_date=config.get("end_date")
    )
    
    return X, y


def run_strategy(
    config_path: Path,
    project_name: str = "template_project",
    output_dir: Optional[Path] = None,
    price_source: str = "alphadb"
) -> dict:
    """
    运行策略
    
    Args:
        config_path: 配置文件路径
        project_name: 项目名称
        output_dir: 输出目录（可选，默认为 outputs/research/<project_name>/<run_id>/）
        price_source: 价格来源（alphadb / hikyuu / mixed）
        
    Returns:
        运行结果字典
    """
    # 加载配置
    config = load_config(config_path)
    
    # 创建运行元数据
    run_meta = RunMetadata.create(
        project_name=project_name,
        config=config,
        price_source=price_source,
        random_seed=config.get("random_seed"),
        output_dir=output_dir
    )
    
    # 设置随机种子
    if run_meta.random_seed is not None:
        np.random.seed(run_meta.random_seed)
    
    print(f"[{run_meta.run_id}] 开始运行策略...")
    print(f"  项目: {project_name}")
    print(f"  价格来源: {price_source}")
    print(f"  输出目录: {run_meta.output_dir}")
    
    # 准备数据
    print("\n[数据准备] 加载特征数据...")
    try:
        X, y = prepare_data(config)
        print(f"  特征形状: {X.shape}")
        print(f"  标签形状: {y.shape}")
    except Exception as e:
        print(f"  错误: {e}")
        print("  提示: 确保特征文件存在于 data/feature_store/ 目录")
        return {"status": "failed", "error": str(e)}
    
    # 运行回测（示例：使用 hikyuu 引擎）
    print("\n[回测] 初始化回测引擎...")
    try:
        engine = HikyuuBacktestEngine()
        print("  引擎: hikyuu")
        
        # 这里应该构建策略对象并运行回测
        # 具体实现取决于策略类型和引擎 API
        # 示例伪代码：
        # strategy = build_strategy(X, y, config)
        # result = engine.run(strategy, ...)
        
        print("  提示: 具体回测逻辑需根据策略类型实现")
        
    except Exception as e:
        print(f"  错误: {e}")
        return {"status": "failed", "error": str(e)}
    
    # 保存元数据
    print("\n[保存] 保存运行元数据...")
    output_path = Path(run_meta.output_dir)
    run_meta.save(output_path)
    print(f"  元数据已保存: {output_path / 'run_meta.json'}")
    
    return {
        "status": "success",
        "run_id": run_meta.run_id,
        "output_dir": run_meta.output_dir
    }


def main():
    """命令行入口"""
    parser = argparse.ArgumentParser(description="运行示例策略")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).parent.parent / "configs" / "default.yaml",
        help="配置文件路径"
    )
    parser.add_argument(
        "--project",
        type=str,
        default="template_project",
        help="项目名称"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="输出目录（可选）"
    )
    parser.add_argument(
        "--price-source",
        type=str,
        default="alphadb",
        choices=["alphadb", "hikyuu", "mixed"],
        help="价格来源"
    )
    
    args = parser.parse_args()
    
    # 运行策略
    result = run_strategy(
        config_path=args.config,
        project_name=args.project,
        output_dir=args.output,
        price_source=args.price_source
    )
    
    # 打印结果
    print("\n" + "="*50)
    print("运行结果:")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print("="*50)


if __name__ == "__main__":
    main()
