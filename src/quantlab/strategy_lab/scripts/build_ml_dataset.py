# -*- coding: utf-8 -*-
"""
ML 数据集构建脚本

从原始数据构建 ML 训练所需的特征数据集。

功能:
1. 读取多源数据并合并
2. 应用特征变换（标准化、滚动指标等）
3. 生成标签
4. 保存特征数据集和变换器

用法:
    # 使用默认配置
    python build_ml_dataset.py
    
    # 指定配置文件
    python build_ml_dataset.py --config configs/ml_timing.yaml
    
    # 指定输出目录
    python build_ml_dataset.py --output outputs/features/exp_001
"""

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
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

from quantlab.strategy_lab.data import FeatureBuilder, FeatureTransformer, LabelConfig


def setup_logging(level: str = "INFO") -> None:
    """配置日志"""
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )


def load_config(config_path: Path) -> dict:
    """加载配置文件"""
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_raw_data(
    data_sources: List[Dict[str, Any]],
    data_root: Path,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    """加载并合并原始数据
    
    Parameters
    ----------
    data_sources : list of dict
        数据源配置，每项包含 file, columns (可选)
    data_root : Path
        数据根目录
    start_date, end_date : str, optional
        过滤时间范围
    
    Returns
    -------
    pd.DataFrame
        合并后的 DataFrame，索引为日期
    """
    logger = logging.getLogger(__name__)
    
    dfs = []
    for source in data_sources:
        file_path = data_root / source["file"]
        
        if not file_path.exists():
            logger.warning(f"数据文件不存在: {file_path}")
            continue
        
        # 加载文件
        if file_path.suffix == ".parquet":
            df = pd.read_parquet(file_path)
        else:
            df = pd.read_csv(file_path, index_col=0, parse_dates=True)
        
        # 确保索引是 DatetimeIndex
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)
        
        # 选择指定列
        columns = source.get("columns")
        if columns:
            missing = set(columns) - set(df.columns)
            if missing:
                logger.warning(f"文件 {file_path.name} 缺少列: {missing}")
            existing = [c for c in columns if c in df.columns]
            df = df[existing]
        
        # 重命名列（如果指定）
        rename_map = source.get("rename", {})
        if rename_map:
            df = df.rename(columns=rename_map)
        
        dfs.append(df)
        logger.info(f"加载 {file_path.name}: {len(df)} 行, {len(df.columns)} 列")
    
    if not dfs:
        raise ValueError("没有成功加载任何数据")
    
    # 合并所有数据
    merged = dfs[0]
    for df in dfs[1:]:
        merged = merged.join(df, how="outer")
    
    # 时间过滤
    if start_date:
        merged = merged[merged.index >= start_date]
    if end_date:
        merged = merged[merged.index <= end_date]
    
    # 排序
    merged = merged.sort_index()
    
    logger.info(f"合并后数据: {len(merged)} 行, {len(merged.columns)} 列")
    
    return merged


def build_transform_specs(
    transform_config: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """构建特征变换规格
    
    支持的变换方法:
    - zscore: Z-Score 标准化
    - minmax: Min-Max 归一化
    - rolling_zscore: 滚动 Z-Score
    - rolling_percentile: 滚动百分位
    - rolling_sum: 滚动求和
    """
    specs = []
    for item in transform_config:
        spec = {
            "column": item["column"],
            "method": item.get("method", "zscore"),
            "output": item.get("output", f"{item['column']}_transformed"),
        }
        
        # 滚动类方法需要 window 参数
        if "window" in item:
            spec["window"] = item["window"]
        
        specs.append(spec)
    
    return specs


def create_label_fn(label_config: Dict[str, Any]):
    """根据配置创建标签函数
    
    支持的标签类型:
    - future_return_positive: 未来N期收益是否为正
    - future_return_above_threshold: 未来N期收益是否超过阈值
    - quartile: 未来收益分位数
    """
    label_type = label_config.get("type", "future_return_positive")
    
    if label_type == "future_return_positive":
        return lambda x: (x > 0).astype(int)
    
    elif label_type == "future_return_above_threshold":
        threshold = label_config.get("threshold", 0.0)
        return lambda x: (x > threshold).astype(int)
    
    elif label_type == "quartile":
        return lambda x: pd.qcut(x, q=4, labels=[0, 1, 2, 3], duplicates="drop")
    
    else:
        raise ValueError(f"未知的标签类型: {label_type}")


def build_dataset(
    config: Dict[str, Any],
    data_root: Path,
    output_dir: Path,
) -> Tuple[pd.DataFrame, pd.Series, FeatureTransformer]:
    """构建完整的 ML 数据集
    
    Returns
    -------
    X : pd.DataFrame
        特征矩阵
    y : pd.Series
        标签
    transformer : FeatureTransformer
        拟合后的变换器（可保存用于推理）
    """
    logger = logging.getLogger(__name__)
    
    # 1. 加载原始数据
    logger.info("步骤 1: 加载原始数据")
    raw_data = load_raw_data(
        data_sources=config.get("data_sources", []),
        data_root=data_root,
        start_date=config.get("time_range", {}).get("start_date"),
        end_date=config.get("time_range", {}).get("end_date"),
    )
    
    # 2. 应用特征变换
    logger.info("步骤 2: 应用特征变换")
    transform_config = config.get("transforms", [])
    
    if transform_config:
        specs = build_transform_specs(transform_config)
        transformer = FeatureTransformer(specs)
        transformed_data = transformer.fit_transform(raw_data, auto_hash=True)
        
        # 合并原始列和变换后的列
        # 保留原始列（如果配置允许）
        keep_original = config.get("keep_original_features", True)
        if keep_original:
            # 添加未变换的特征列
            for col in raw_data.columns:
                if col not in transformed_data.columns:
                    transformed_data[col] = raw_data[col]
    else:
        transformer = FeatureTransformer([])
        transformed_data = raw_data.copy()
    
    logger.info(f"变换后数据: {len(transformed_data)} 行, {len(transformed_data.columns)} 列")
    
    # 3. 构建特征和标签
    logger.info("步骤 3: 构建特征和标签")
    
    # 获取特征列配置
    feature_cols = config.get("feature_columns", [])
    if not feature_cols:
        # 默认使用所有变换后的列（排除收益列）
        exclude_patterns = config.get("exclude_column_patterns", ["return", "label", "target"])
        feature_cols = [
            col for col in transformed_data.columns
            if not any(p in col.lower() for p in exclude_patterns)
        ]
    
    logger.info(f"特征列 ({len(feature_cols)}): {feature_cols[:10]}...")
    
    # 标签配置
    label_cfg = config.get("label", {})
    label_col = label_cfg.get("source_column", "close_return")  # 原始收益列
    horizon = label_cfg.get("horizon", 4)  # 预测 horizon
    label_fn = create_label_fn(label_cfg)
    
    # 计算未来收益（如果数据中没有）
    # 重要：如果手动计算了 shift，则 FeatureBuilder 不再 shift（horizon=0）
    label_already_shifted = False
    if label_col not in transformed_data.columns:
        # 尝试从价格列计算
        price_col = config.get("price_column", "close")
        if price_col in transformed_data.columns:
            transformed_data[label_col] = (
                transformed_data[price_col].shift(-horizon) / transformed_data[price_col] - 1
            )
            label_already_shifted = True  # 已经手动 shift 过了
            logger.info(f"从 {price_col} 计算 {horizon} 期收益作为标签来源")
        else:
            raise ValueError(f"标签来源列 {label_col} 不存在，且无法从价格列计算")
    
    # 使用 FeatureBuilder 构建 X, y
    # 如果标签已经手动 shift 过，horizon 设为 0 避免二次 shift
    label_config = LabelConfig(
        label_col=label_col,
        horizon=0 if label_already_shifted else horizon,
        label_fn=label_fn,
    )
    
    feature_builder = FeatureBuilder(
        feature_cols=feature_cols,
        label_config=label_config,
        dropna=True,
    )
    
    X, y = feature_builder.build(transformed_data)
    
    logger.info(f"最终数据集: X={X.shape}, y={y.shape}")
    logger.info(f"标签分布:\n{y.value_counts(normalize=True)}")
    
    # 4. 保存
    logger.info("步骤 4: 保存数据集")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 保存特征矩阵
    X.to_csv(output_dir / "X.csv", encoding="utf-8-sig")
    
    # 保存标签
    y.to_frame("label").to_csv(output_dir / "y.csv", encoding="utf-8-sig")
    
    # 保存合并数据（便于调试）
    full_data = X.copy()
    full_data["label"] = y
    full_data.to_csv(output_dir / "full_dataset.csv", encoding="utf-8-sig")
    
    # 保存变换器
    transformer.save(output_dir / "transformer.json")
    
    # 保存元信息
    meta = {
        "created_at": datetime.now().isoformat(),
        "n_samples": len(X),
        "n_features": len(X.columns),
        "feature_columns": list(X.columns),
        "label_column": label_col,
        "horizon": horizon,
        "label_distribution": y.value_counts().to_dict(),
        "date_range": {
            "start": str(X.index.min()),
            "end": str(X.index.max()),
        },
    }
    
    with open(output_dir / "metadata.yaml", "w", encoding="utf-8") as f:
        yaml.dump(meta, f, allow_unicode=True, default_flow_style=False)
    
    logger.info(f"数据集已保存到: {output_dir}")
    
    return X, y, transformer


def main():
    parser = argparse.ArgumentParser(
        description="ML 数据集构建脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).parent.parent / "configs" / "ml_timing.yaml",
        help="配置文件路径",
    )
    parser.add_argument(
        "--data-root",
        type=Path,
        default=PROJECT_ROOT / "data",
        help="数据根目录",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="输出目录（默认: outputs/features/YYYYMMDD_HHMMSS）",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="日志级别",
    )
    
    args = parser.parse_args()
    
    setup_logging(args.log_level)
    logger = logging.getLogger(__name__)
    
    # 加载配置
    if not args.config.exists():
        logger.error(f"配置文件不存在: {args.config}")
        return 1
    
    config = load_config(args.config)
    dataset_config = config.get("dataset", {})
    
    # 输出目录
    if args.output:
        output_dir = args.output
    else:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_dir = Path(config.get("output_dir", "outputs/features")) / timestamp
    
    logger.info(f"配置文件: {args.config}")
    logger.info(f"数据根目录: {args.data_root}")
    logger.info(f"输出目录: {output_dir}")
    
    try:
        X, y, transformer = build_dataset(
            config=dataset_config,
            data_root=args.data_root,
            output_dir=output_dir,
        )
        
        logger.info("=" * 60)
        logger.info("数据集构建完成!")
        logger.info(f"  样本数: {len(X):,}")
        logger.info(f"  特征数: {len(X.columns)}")
        logger.info(f"  输出目录: {output_dir}")
        logger.info("=" * 60)
        
        return 0
        
    except Exception as e:
        logger.exception(f"数据集构建失败: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
