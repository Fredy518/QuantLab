# -*- coding: utf-8 -*-
"""
时机策略模型训练脚本

使用 WalkForwardTrainer 进行滚动训练和验证。

功能:
1. 加载特征数据集
2. 配置模型（LGBM、sklearn RF、AutoGluon）
3. 执行 Walk-Forward 训练
4. 保存模型和训练结果
5. 记录实验元数据

用法:
    # 使用默认配置
    python train_timing_model.py
    
    # 指定数据集目录
    python train_timing_model.py --dataset outputs/features/20240101_120000
    
    # 指定模型类型
    python train_timing_model.py --model lgbm
    
    # 调整 walk-forward 参数
    python train_timing_model.py --train-span 156 --test-span 26 --step 4
"""

import argparse
import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

import numpy as np
import pandas as pd
import yaml
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score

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

from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
from quantlab.strategy_lab.model import (
    BaseMLModel,
    LGBMClassifierModel,
    SklearnRFModel,
    ModelManager,
    ModelMetadata,
)
from quantlab.strategy_lab.ml_pipeline import WalkForwardTrainer, WalkForwardResult
from quantlab.strategy_lab.core.experiment_tracker import ExperimentTracker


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


def load_dataset(dataset_dir: Path) -> Tuple[pd.DataFrame, pd.Series, dict]:
    """加载数据集
    
    Returns
    -------
    X : pd.DataFrame
        特征矩阵
    y : pd.Series
        标签
    metadata : dict
        数据集元信息
    """
    logger = logging.getLogger(__name__)
    
    X = pd.read_csv(dataset_dir / "X.csv", index_col=0, parse_dates=True)
    y = pd.read_csv(dataset_dir / "y.csv", index_col=0, parse_dates=True)["label"]
    
    # 加载元信息
    metadata_path = dataset_dir / "metadata.yaml"
    if metadata_path.exists():
        with open(metadata_path, "r", encoding="utf-8") as f:
            metadata = yaml.safe_load(f)
    else:
        metadata = {}
    
    logger.info(f"加载数据集: X={X.shape}, y={y.shape}")
    logger.info(f"时间范围: {X.index.min()} ~ {X.index.max()}")
    
    return X, y, metadata


def create_model_factory(
    model_type: str,
    model_params: Optional[Dict[str, Any]] = None,
) -> Callable[[], BaseMLModel]:
    """创建模型工厂函数
    
    Parameters
    ----------
    model_type : str
        模型类型: lgbm, rf, dt, autogluon
    model_params : dict, optional
        模型参数
    
    Returns
    -------
    callable
        返回新模型实例的工厂函数
    """
    model_params = model_params or {}
    
    if model_type == "lgbm":
        default_params = {
            "num_leaves": 64,
            "max_depth": -1,
            "learning_rate": 0.05,
            "n_estimators": 500,
            "subsample": 0.8,
            "colsample_bytree": 0.8,
            "random_state": 2025,
        }
        params = {**default_params, **model_params}
        return lambda: LGBMClassifierModel(**params)
    
    elif model_type == "rf":
        default_params = {
            "n_estimators": 200,
            "max_depth": 10,
            "min_samples_split": 5,
            "random_state": 2025,
        }
        params = {**default_params, **model_params}
        return lambda: SklearnRFModel(**params)
    
    elif model_type == "autogluon":
        # AutoGluon 需要特殊处理，延迟导入
        def autogluon_factory():
            from quantlab.strategy_lab.model import AutoGluonTabularModel
            default_params = {
                "presets": model_params.get("presets", "medium_quality"),
                "time_limit": model_params.get("time_limit", 600),
                "eval_metric": model_params.get("eval_metric", "accuracy"),
            }
            return AutoGluonTabularModel(**default_params)
        return autogluon_factory
    
    else:
        raise ValueError(f"未知的模型类型: {model_type}")


def create_metric_fn(metric_name: str = "accuracy") -> Callable:
    """创建评估函数

    Parameters
    ----------
    metric_name : str
        指标名称: accuracy, f1, auc

    Returns
    -------
    Callable
        评估函数，接受 (y_true, y_pred) 或 (y_true, y_pred, model) 参数
    """
    if metric_name == "accuracy":
        return accuracy_score
    elif metric_name == "f1":
        return f1_score
    elif metric_name == "auc":
        def auc_fn(y_true, y_pred, model=None):
            """AUC 评估函数，支持概率预测

            Parameters
            ----------
            y_true : array-like
                真实标签
            y_pred : array-like
                预测结果（概率或标签）
            model : BaseMLModel, optional
                模型对象，用于获取概率预测
            """
            # 将 y_true 转换为数组
            y_true_arr = np.asarray(y_true)

            # 检查是否有多个类别
            unique_true = np.unique(y_true_arr)
            if len(unique_true) < 2:
                # 只有一个类别，无法计算 AUC
                return 0.5

            # 优先使用模型的 predict_proba 获取概率预测
            if model is not None and hasattr(model, 'predict_proba'):
                try:
                    # 假设 y_pred 是特征矩阵，重新预测概率
                    if hasattr(y_pred, 'shape') and len(y_pred.shape) == 2:  # 看起来像是特征矩阵
                        X_test = y_pred  # 将 y_pred 作为特征矩阵
                        preds_proba = model.predict_proba(X_test)
                        # 对于二分类，取正类概率
                        if preds_proba.ndim == 2 and preds_proba.shape[1] > 1:
                            y_pred_arr = preds_proba[:, 1]
                        else:
                            y_pred_arr = preds_proba
                    else:
                        # y_pred 是预测结果，使用现有逻辑
                        y_pred_arr = np.asarray(y_pred)
                except Exception as e:
                    # 如果概率预测失败，回退到标签预测
                    y_pred_arr = np.asarray(y_pred)
            else:
                # 没有模型或不支持概率预测，使用传入的预测结果
                y_pred_arr = np.asarray(y_pred)

            # 检查 y_pred 是否为概率值（连续值）还是离散标签
            unique_pred = np.unique(y_pred_arr)
            is_probabilistic = (
                len(unique_pred) > 2 or  # 多于2个唯一值，可能是概率
                (len(unique_pred) == 2 and not np.array_equal(np.sort(unique_pred), [0., 1.]))  # 不是标准的0/1标签
            )

            try:
                if is_probabilistic:
                    # 输入是概率值，直接计算AUC
                    return roc_auc_score(y_true_arr, y_pred_arr)
                else:
                    # 输入是离散标签，计算基于标签的AUC
                    # 注意：这种情况下AUC会退化为基于类别的AUC，不是最优但仍可用
                    return roc_auc_score(y_true_arr, y_pred_arr)
            except ValueError:
                # 如果计算失败，返回 0.5
                return 0.5

        # 设置函数名用于识别
        auc_fn.__name__ = 'auc_fn'
        return auc_fn
    else:
        raise ValueError(f"未知的指标: {metric_name}")


def train_model(
    X: pd.DataFrame,
    y: pd.Series,
    model_type: str,
    model_params: Optional[Dict[str, Any]] = None,
    train_span: int = 156,
    test_span: int = 26,
    step: int = 4,
    metric: str = "accuracy",
) -> WalkForwardResult:
    """执行 Walk-Forward 训练
    
    Parameters
    ----------
    X : pd.DataFrame
        特征矩阵
    y : pd.Series
        标签
    model_type : str
        模型类型
    model_params : dict, optional
        模型参数
    train_span : int
        训练窗口大小
    test_span : int
        测试窗口大小
    step : int
        滚动步长
    metric : str
        评估指标
    
    Returns
    -------
    WalkForwardResult
        训练结果
    """
    logger = logging.getLogger(__name__)
    
    # 合并数据
    data = X.copy()
    data["_label"] = y
    
    # 创建简化的 FeatureBuilder（数据已经准备好）
    feature_cols = [c for c in X.columns]
    label_config = LabelConfig(
        label_col="_label",
        horizon=0,  # 标签已经计算好
        label_fn=lambda x: x,  # 恒等函数
    )
    feature_builder = FeatureBuilder(
        feature_cols=feature_cols,
        label_config=label_config,
        dropna=False,  # 数据已清洗
    )
    
    # 创建模型工厂
    model_factory = create_model_factory(model_type, model_params)
    
    # 创建评估函数
    metric_fn = create_metric_fn(metric)
    
    # 创建 Walk-Forward Trainer
    trainer = WalkForwardTrainer(
        train_span=train_span,
        test_span=test_span,
        step=step,
    )
    
    logger.info(f"开始 Walk-Forward 训练")
    logger.info(f"  模型: {model_type}")
    logger.info(f"  训练窗口: {train_span}, 测试窗口: {test_span}, 步长: {step}")
    logger.info(f"  预估 Fold 数: {(len(data) - train_span) // step}")
    
    # 运行训练
    result = trainer.run(
        data=data,
        feature_builder=feature_builder,
        model_factory=model_factory,
        metric_fn=metric_fn,
    )
    
    logger.info(f"训练完成: {len(result.folds)} 个 Fold")
    logger.info(f"平均 {metric}: {result.avg_metric:.4f}")
    
    return result


def save_training_results(
    result: WalkForwardResult,
    output_dir: Path,
    model_type: str,
    model_params: Dict[str, Any],
    dataset_metadata: Dict[str, Any],
    experiment_name: str,
    dataset_dir: Optional[Path] = None,
) -> None:
    """保存训练结果
    
    Parameters
    ----------
    result : WalkForwardResult
        训练结果
    output_dir : Path
        输出目录
    model_type : str
        模型类型
    model_params : dict
        模型参数
    dataset_metadata : dict
        数据集元信息
    experiment_name : str
        实验名称
    dataset_dir : Path, optional
        数据集目录（用于保存 transformer 路径）
    """
    logger = logging.getLogger(__name__)
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 1. 保存每个 Fold 的结果
    fold_records = []
    for i, fold in enumerate(result.folds):
        fold_records.append({
            "fold": i,
            "train_start": str(fold.train_start),
            "train_end": str(fold.train_end),
            "test_start": str(fold.test_start),
            "test_end": str(fold.test_end),
            "metric": fold.metric,
            "train_size": fold.train_size,
            "test_size": fold.test_size,
        })
    
    fold_df = pd.DataFrame(fold_records)
    fold_df.to_csv(output_dir / "fold_results.csv", index=False, encoding="utf-8-sig")
    
    # 2. 保存最后一个 Fold 的模型
    if result.folds and result.last_model is not None:
        model_manager = ModelManager(base_path=output_dir / "models")
        metadata = ModelMetadata(
            model_name=experiment_name,
            model_type=model_type,
            parameters=model_params,
            metrics={"avg_metric": result.avg_metric},
            feature_columns=list(dataset_metadata.get("feature_columns", [])),
            training_data_info=dataset_metadata,
        )
        model_manager.save_model(result.last_model, experiment_name, metadata)
    
    # 3. 保存实验元信息
    experiment_meta = {
        "experiment_name": experiment_name,
        "created_at": datetime.now().isoformat(),
        "model_type": model_type,
        "model_params": model_params,
        "n_folds": len(result.folds),
        "avg_metric": result.avg_metric,
        "fold_metrics": [f.metric for f in result.folds],
        "dataset": dataset_metadata,
    }
    
    # 保存 transformer 路径（如果存在）
    if dataset_dir is not None:
        transformer_path = dataset_dir / "transformer.json"
        if transformer_path.exists():
            experiment_meta["transformer_path"] = str(transformer_path.resolve())
    
    with open(output_dir / "experiment_meta.yaml", "w", encoding="utf-8") as f:
        yaml.dump(experiment_meta, f, allow_unicode=True, default_flow_style=False)
    
    # 4. 保存结果摘要
    summary = {
        "experiment_name": experiment_name,
        "model_type": model_type,
        "n_folds": len(result.folds),
        "avg_metric": result.avg_metric,
        "std_metric": fold_df["metric"].std() if len(fold_df) > 1 else 0,
        "min_metric": fold_df["metric"].min(),
        "max_metric": fold_df["metric"].max(),
    }
    
    with open(output_dir / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    
    # 5. 记录到 ExperimentTracker
    try:
        tracker = ExperimentTracker(f"auto:{output_dir}")
        exp = tracker.create_experiment(
            name=experiment_name,
            config=experiment_meta.get("model_params", {}),
            model_type=model_type,
            model_params=model_params,
            dataset_path=str(dataset_dir) if dataset_dir else None,
            tags=[model_type, "timing"],
        )
        
        # 更新训练指标
        tracker.log_metrics(
            exp.experiment_id,
            train_metrics={
                "avg_metric": result.avg_metric,
                "n_folds": len(result.folds),
            },
            validation_metrics={
                "std_metric": fold_df["metric"].std() if len(fold_df) > 1 else 0,
                "min_metric": fold_df["metric"].min(),
                "max_metric": fold_df["metric"].max(),
            },
        )
        
        # 更新状态和路径
        tracker.update_experiment(
            exp.experiment_id,
            status="completed",
            model_path=str(output_dir / "models"),
            output_dir=str(output_dir),
            n_samples=dataset_metadata.get("n_samples", 0),
            n_features=dataset_metadata.get("n_features", 0),
        )
        
        logger.info(f"实验已记录到 Tracker: {exp.experiment_id}")
    except Exception as e:
        logger.warning(f"记录实验到 Tracker 失败（非致命）: {e}")
    
    logger.info(f"结果已保存到: {output_dir}")


def main():
    parser = argparse.ArgumentParser(
        description="时机策略模型训练脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).parent.parent / "configs" / "ml_timing.yaml",
        help="配置文件路径",
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        help="数据集目录（包含 X.csv, y.csv）",
    )
    parser.add_argument(
        "--model",
        type=str,
        default="lgbm",
        choices=["lgbm", "rf", "autogluon"],
        help="模型类型",
    )
    parser.add_argument(
        "--train-span",
        type=int,
        help="训练窗口大小",
    )
    parser.add_argument(
        "--test-span",
        type=int,
        help="测试窗口大小",
    )
    parser.add_argument(
        "--step",
        type=int,
        help="滚动步长",
    )
    parser.add_argument(
        "--metric",
        type=str,
        default="accuracy",
        choices=["accuracy", "f1", "auc"],
        help="评估指标",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="输出目录",
    )
    parser.add_argument(
        "--name",
        type=str,
        help="实验名称",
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
    config = {}
    if args.config.exists():
        config = load_config(args.config)
    
    training_config = config.get("training", {})
    
    # 解析参数（命令行优先）
    model_type = args.model
    model_params = training_config.get("model_params", {}).get(model_type, {})
    
    train_span = args.train_span or training_config.get("train_span", 156)
    test_span = args.test_span or training_config.get("test_span", 26)
    step = args.step or training_config.get("step", 4)
    metric = args.metric or training_config.get("metric", "accuracy")
    
    # 数据集目录
    if args.dataset:
        dataset_dir = args.dataset
    else:
        # 尝试使用最新的数据集
        features_root = Path(config.get("output_dir", "outputs/features"))
        if features_root.exists():
            subdirs = sorted([d for d in features_root.iterdir() if d.is_dir()], reverse=True)
            if subdirs:
                dataset_dir = subdirs[0]
            else:
                logger.error(f"没有找到数据集目录: {features_root}")
                return 1
        else:
            logger.error("请指定 --dataset 参数")
            return 1
    
    # 输出目录
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    experiment_name = args.name or f"{model_type}_{timestamp}"
    output_dir = args.output or Path(config.get("models_dir", "outputs/models")) / experiment_name
    
    logger.info("=" * 60)
    logger.info("时机策略模型训练")
    logger.info("=" * 60)
    logger.info(f"数据集: {dataset_dir}")
    logger.info(f"模型: {model_type}")
    logger.info(f"参数: train_span={train_span}, test_span={test_span}, step={step}")
    logger.info(f"输出: {output_dir}")
    
    try:
        # 加载数据
        X, y, dataset_metadata = load_dataset(dataset_dir)
        
        # 训练模型
        result = train_model(
            X=X,
            y=y,
            model_type=model_type,
            model_params=model_params,
            train_span=train_span,
            test_span=test_span,
            step=step,
            metric=metric,
        )
        
        # 保存结果
        save_training_results(
            result=result,
            output_dir=output_dir,
            model_type=model_type,
            model_params=model_params,
            dataset_metadata=dataset_metadata,
            experiment_name=experiment_name,
            dataset_dir=dataset_dir,
        )
        
        logger.info("=" * 60)
        logger.info("训练完成!")
        logger.info(f"  Folds: {len(result.folds)}")
        logger.info(f"  平均 {metric}: {result.avg_metric:.4f}")
        logger.info(f"  输出: {output_dir}")
        logger.info("=" * 60)
        
        return 0
        
    except Exception as e:
        logger.exception(f"训练失败: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
