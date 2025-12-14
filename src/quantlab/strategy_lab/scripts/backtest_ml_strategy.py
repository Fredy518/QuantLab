# -*- coding: utf-8 -*-
"""
ML 策略回测脚本

加载训练好的模型，结合 TimingStrategy 进行回测。

功能:
1. 加载训练好的模型和变换器
2. 使用 WeeklyRegimeModel 生成仓位信号
3. 与 TimingStrategy 集成进行回测
4. 输出回测报告和绩效指标

用法:
    # 使用默认配置
    python backtest_ml_strategy.py
    
    # 指定模型目录
    python backtest_ml_strategy.py --model outputs/models/lgbm_20240101
    
    # 指定回测时间范围
    python backtest_ml_strategy.py --start 2020-01-01 --end 2024-01-01
"""

import argparse
import json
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
from quantlab.strategy_lab.model import BaseMLModel, ModelManager
from quantlab.strategy_lab.ml_pipeline import WeeklyRegimeModel
from quantlab.strategy_lab.strategies import TimingStrategy, BacktestResult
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


def load_model_and_transformer(
    model_dir: Path,
) -> Tuple[BaseMLModel, Optional[FeatureTransformer], dict]:
    """加载模型和变换器
    
    Parameters
    ----------
    model_dir : Path
        模型目录
    
    Returns
    -------
    model : BaseMLModel
        加载的模型
    transformer : FeatureTransformer or None
        特征变换器（如果存在）
    metadata : dict
        模型元信息
    """
    logger = logging.getLogger(__name__)
    
    # 加载元信息
    meta_path = model_dir / "experiment_meta.yaml"
    if meta_path.exists():
        with open(meta_path, "r", encoding="utf-8") as f:
            metadata = yaml.safe_load(f)
    else:
        metadata = {}
    
    # 加载模型
    model_manager = ModelManager(base_path=model_dir / "models")
    models = model_manager.list_models()

    if not models:
        raise FileNotFoundError(f"模型目录中没有找到模型: {model_dir}")

    # 选择最新的有效模型
    # list_models() 已经按 created_at 降序排序，所以第一个是最新
    valid_models = [m for m in models if m.get('exists', True)]
    if not valid_models:
        raise FileNotFoundError(f"模型目录中没有找到有效的模型文件: {model_dir}")

    latest_model = valid_models[0]
    model = model_manager.load_model(latest_model["model_id"])

    logger.info(f"加载模型: {latest_model['model_id']} "
               f"(创建时间: {latest_model.get('created_at', 'unknown')})")
    if len(valid_models) > 1:
        logger.info(f"共有 {len(valid_models)} 个有效模型，选择最新的一个")
    
    # 尝试加载变换器
    transformer = None

    # 优先从 metadata 中读取 transformer 路径
    transformer_path_str = metadata.get("transformer_path")
    if transformer_path_str:
        transformer_path = Path(transformer_path_str)
        if transformer_path.exists():
            transformer = FeatureTransformer.load(transformer_path)
            logger.info(f"加载变换器 (from metadata): {transformer_path}")
        else:
            logger.warning(f"Metadata 中的 transformer 路径不存在: {transformer_path}")

    # 如果 metadata 中没有，尝试从 dataset 目录中推断
    if transformer is None:
        dataset_info = metadata.get("dataset", {})
        if isinstance(dataset_info, dict) and dataset_info.get("source_dir"):
            fallback_path = Path(dataset_info["source_dir"]) / "transformer.json"
            if fallback_path.exists():
                transformer = FeatureTransformer.load(fallback_path)
                logger.info(f"加载变换器 (fallback): {fallback_path}")

    # 校验：如果找不到 transformer，必须要有特征列信息
    if transformer is None:
        # 检查模型元数据中是否有特征列信息
        feature_info = metadata.get("features", {})
        if not isinstance(feature_info, dict):
            feature_info = {}

        feature_columns = feature_info.get("columns", [])
        feature_transforms = feature_info.get("transforms", [])

        if not feature_columns and not feature_transforms:
            raise ValueError(
                f"无法加载 transformer，且模型元数据中缺少特征信息。\n"
                f"模型目录: {model_dir}\n"
                f"请确保：\n"
                f"1. transformer.json 文件存在，或\n"
                f"2. experiment_meta.yaml 中包含 features.columns 或 features.transforms 信息\n"
                f"这对于确保回测时特征变换与训练时一致至关重要。"
            )

        logger.warning(
            f"未找到 transformer，使用原始特征进行回测。\n"
            f"警告：这可能导致特征分布与训练时不一致，影响回测准确性。\n"
            f"建议在训练时保存 transformer，并在回测时使用相同的变换。"
        )

    return model, transformer, metadata


def load_backtest_data(
    data_root: Path,
    data_config: Dict[str, Any],
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """加载回测数据
    
    Returns
    -------
    feature_data : pd.DataFrame
        特征数据
    price_data : pd.DataFrame
        价格数据（用于回测）
    """
    logger = logging.getLogger(__name__)
    
    # 加载特征数据（与训练时相同的数据源）
    feature_dfs = []
    for source in data_config.get("feature_sources", []):
        file_path = data_root / source["file"]
        if not file_path.exists():
            logger.warning(f"数据文件不存在: {file_path}")
            continue
        
        if file_path.suffix == ".parquet":
            df = pd.read_parquet(file_path)
        else:
            df = pd.read_csv(file_path, index_col=0, parse_dates=True)
        
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)
        
        columns = source.get("columns")
        if columns:
            existing = [c for c in columns if c in df.columns]
            df = df[existing]
        
        feature_dfs.append(df)
    
    if feature_dfs:
        feature_data = feature_dfs[0]
        for df in feature_dfs[1:]:
            feature_data = feature_data.join(df, how="outer")
    else:
        feature_data = pd.DataFrame()
    
    # 加载价格数据
    price_file = data_root / data_config.get("price_file", "weekly/index_weekly_prices.csv")
    if price_file.exists():
        price_data = pd.read_csv(price_file, index_col=0, parse_dates=True)
        if not isinstance(price_data.index, pd.DatetimeIndex):
            price_data.index = pd.to_datetime(price_data.index)
    else:
        # 尝试从特征数据中提取价格列
        price_col = data_config.get("price_column", "close")
        if price_col in feature_data.columns:
            price_data = feature_data[[price_col]].rename(columns={price_col: "close"})
        else:
            raise FileNotFoundError(f"价格数据文件不存在: {price_file}")
    
    # 时间过滤
    if start_date:
        feature_data = feature_data[feature_data.index >= start_date]
        price_data = price_data[price_data.index >= start_date]
    if end_date:
        feature_data = feature_data[feature_data.index <= end_date]
        price_data = price_data[price_data.index <= end_date]
    
    logger.info(f"特征数据: {feature_data.shape}")
    logger.info(f"价格数据: {price_data.shape}")
    logger.info(f"时间范围: {feature_data.index.min()} ~ {feature_data.index.max()}")
    
    return feature_data, price_data


def create_ml_position_manager(
    model: BaseMLModel,
    feature_cols: List[str],
    bullish_threshold: float = 0.55,
    bearish_threshold: float = 0.45,
    position_caps: Optional[Dict[str, float]] = None,
):
    """创建基于 ML 模型的仓位管理器
    
    Parameters
    ----------
    model : BaseMLModel
        训练好的模型
    feature_cols : list of str
        特征列名
    bullish_threshold : float
        看涨概率阈值
    bearish_threshold : float
        看跌概率阈值
    position_caps : dict, optional
        各 regime 下的仓位上限
    
    Returns
    -------
    MLPositionManager
        仓位管理器（与 TimingStrategy 兼容）
    """
    if position_caps is None:
        position_caps = {"bull": 1.0, "neutral": 0.5, "bear": 0.0}
    
    # 创建简化的 FeatureBuilder
    label_config = LabelConfig(
        label_col="_dummy",
        horizon=0,
        label_fn=lambda x: x,
    )
    feature_builder = FeatureBuilder(
        feature_cols=feature_cols,
        label_config=label_config,
        dropna=False,
    )
    
    # 创建 WeeklyRegimeModel
    regime_model = WeeklyRegimeModel(
        model=model,
        feature_builder=feature_builder,
        bullish_threshold=bullish_threshold,
        bearish_threshold=bearish_threshold,
        position_caps=position_caps,
    )
    
    return regime_model


class MLPositionAdapter:
    """ML 仓位管理适配器
    
    将 WeeklyRegimeModel 适配为 TimingStrategy 的 MoneyManager 接口
    """
    
    def __init__(
        self,
        regime_model: WeeklyRegimeModel,
        feature_data: pd.DataFrame,
        transformer: Optional[FeatureTransformer] = None,
    ):
        """
        Parameters
        ----------
        regime_model : WeeklyRegimeModel
            ML 仓位模型
        feature_data : pd.DataFrame
            特征数据
        transformer : FeatureTransformer, optional
            特征变换器
        """
        self.regime_model = regime_model
        self.feature_data = feature_data
        self.transformer = transformer
        
        # 预计算所有日期的仓位
        self._position_cache: Dict[str, float] = {}
        self._regime_cache: Dict[str, str] = {}
        self._precompute_positions()
    
    def _precompute_positions(self):
        """预计算所有日期的仓位
        
        优化: 使用批量预测代替逐行预测，O(n) 复杂度
        """
        logger = logging.getLogger(__name__)
        
        # 应用变换（如果有）
        if self.transformer is not None:
            data = self.transformer.transform(self.feature_data)
        else:
            data = self.feature_data
        
        # 获取特征列
        feature_cols = self.regime_model.feature_builder.feature_cols
        
        # 检查特征列是否存在
        missing_cols = set(feature_cols) - set(data.columns)
        if missing_cols:
            logger.warning(f"缺少特征列: {missing_cols}")
            # 用 0.5 填充所有日期
            for date in data.index:
                date_str = str(date.date())
                self._position_cache[date_str] = 0.5
                self._regime_cache[date_str] = "neutral"
            return
        
        # 提取特征矩阵
        X = data[feature_cols]
        
        # 批量预测
        try:
            # 尝试使用 predict_proba
            if hasattr(self.regime_model.model, 'predict_proba'):
                proba_all = self.regime_model.model.predict_proba(X)
                # 取正类概率（假设二分类）
                if proba_all.ndim == 2:
                    proba_values = proba_all[:, 1] if proba_all.shape[1] > 1 else proba_all[:, 0]
                else:
                    proba_values = proba_all
                
                # 根据概率确定 regime 和仓位
                bullish_th = self.regime_model.bullish_threshold
                bearish_th = self.regime_model.bearish_threshold
                caps = self.regime_model.position_caps
                
                for i, date in enumerate(data.index):
                    date_str = str(date.date())
                    proba = proba_values[i] if not np.isnan(proba_values[i]) else 0.5
                    
                    if proba >= bullish_th:
                        regime = "bull"
                    elif proba <= bearish_th:
                        regime = "bear"
                    else:
                        regime = "neutral"
                    
                    self._position_cache[date_str] = caps.get(regime, 0.5)
                    self._regime_cache[date_str] = regime
            else:
                # 回退到类别预测
                preds = self.regime_model.model.predict(X)
                caps = self.regime_model.position_caps
                
                for i, date in enumerate(data.index):
                    date_str = str(date.date())
                    regime = str(preds[i])
                    self._position_cache[date_str] = caps.get(regime, 0.5)
                    self._regime_cache[date_str] = regime
                    
        except Exception as e:
            logger.warning(f"批量预测失败，回退到逐行预测: {e}")
            # 回退到逐行预测（保留原有逻辑作为后备）
            for i in range(len(data)):
                date = data.index[i]
                date_str = str(date.date())
                
                try:
                    # 只需要当前行的数据
                    row_df = data.iloc[[i]]
                    result = self.regime_model.predict(row_df)
                    self._position_cache[date_str] = result["position_cap"]
                    self._regime_cache[date_str] = result["regime"]
                except Exception as e2:
                    logger.debug(f"预测失败 ({date_str}): {e2}")
                    self._position_cache[date_str] = 0.5
                    self._regime_cache[date_str] = "neutral"
        
        logger.info(f"预计算完成: {len(self._position_cache)} 个日期")
    
    def get_position_ratio(self, date) -> float:
        """获取指定日期的仓位比例"""
        if isinstance(date, str):
            date_str = date
        else:
            date_str = str(pd.Timestamp(date).date())
        
        return self._position_cache.get(date_str, 0.5)
    
    def get_regime(self, date) -> str:
        """获取指定日期的 regime"""
        if isinstance(date, str):
            date_str = date
        else:
            date_str = str(pd.Timestamp(date).date())
        
        return self._regime_cache.get(date_str, "neutral")


def run_backtest(
    model: BaseMLModel,
    transformer: Optional[FeatureTransformer],
    feature_data: pd.DataFrame,
    price_data: pd.DataFrame,
    backtest_config: Dict[str, Any],
    model_metadata: Optional[Dict[str, Any]] = None,
) -> BacktestResult:
    """运行回测
    
    Parameters
    ----------
    model : BaseMLModel
        训练好的模型
    transformer : FeatureTransformer, optional
        特征变换器
    feature_data : pd.DataFrame
        特征数据
    price_data : pd.DataFrame
        价格数据
    backtest_config : dict
        回测配置
    
    Returns
    -------
    BacktestResult
        回测结果
    """
    logger = logging.getLogger(__name__)

    # 检查 transformer 一致性：如果模型元数据表明训练时使用了 transformer，但实际未加载，则报错
    if model_metadata is not None:
        # 检查模型元数据中是否有 transformer 相关信息
        transformer_used_in_training = (
            model_metadata.get("transformer_path") or  # 显式指定了 transformer 路径
            model_metadata.get("dataset", {}).get("transformer_applied", False) or  # 数据集中标记使用了 transformer
            model_metadata.get("features", {}).get("transforms")  # 特征配置中有变换信息
        )

        if transformer_used_in_training and transformer is None:
            transformer_skip_allowed = backtest_config.get("allow_transformer_skip", False)
            if not transformer_skip_allowed:
                raise ValueError(
                    f"模型训练时使用了特征变换器，但在回测时未找到有效的 transformer。\n"
                    f"这会导致训练和推理的特征分布不一致，可能影响回测准确性。\n"
                    f"解决方案：\n"
                    f"1. 确保 transformer.json 文件存在于正确位置\n"
                    f"2. 或者在 backtest_config 中设置 'allow_transformer_skip': true 来跳过此检查\n"
                    f"3. 或者通过 --transformer 参数显式指定 transformer 路径\n"
                    f"训练时的 transformer 信息: {transformer_used_in_training}"
                )
            else:
                logger.warning(
                    f"模型训练时使用了 transformer，但在回测时未加载。"
                    f"已允许跳过检查，但可能影响回测准确性。"
                )

    # 获取特征列
    feature_cols = backtest_config.get("feature_columns", list(feature_data.columns))
    
    # 创建 ML 仓位模型
    regime_model = create_ml_position_manager(
        model=model,
        feature_cols=feature_cols,
        bullish_threshold=backtest_config.get("bullish_threshold", 0.55),
        bearish_threshold=backtest_config.get("bearish_threshold", 0.45),
        position_caps=backtest_config.get("position_caps"),
    )
    
    # 创建仓位适配器
    position_adapter = MLPositionAdapter(
        regime_model=regime_model,
        feature_data=feature_data,
        transformer=transformer,
    )
    
    # 创建 TimingStrategy
    strategy = TimingStrategy(
        name="ML_Timing_Strategy",
        money_manager=position_adapter,
    )
    
    # 确保价格数据有 close 列
    if "close" not in price_data.columns:
        close_col = backtest_config.get("close_column", price_data.columns[0])
        price_data = price_data.rename(columns={close_col: "close"})
    
    # 运行回测
    result = strategy.run_backtest(
        price_data=price_data,
        start_date=backtest_config.get("start_date", "2015-01-01"),
        end_date=backtest_config.get("end_date"),
        initial_capital=backtest_config.get("initial_capital", 1000000.0),
        commission=backtest_config.get("commission", 0.001),
        rebalance_freq=backtest_config.get("rebalance_freq", "weekly"),
    )
    
    logger.info(f"回测完成: {result.total_trades} 笔交易")
    
    return result


def save_backtest_results(
    result: BacktestResult,
    output_dir: Path,
    model_metadata: Dict[str, Any],
) -> None:
    """保存回测结果"""
    logger = logging.getLogger(__name__)
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 1. 保存权益曲线
    result.equity_curve.to_csv(output_dir / "equity_curve.csv", encoding="utf-8-sig")
    
    # 2. 保存基准曲线
    result.benchmark.to_csv(output_dir / "benchmark.csv", encoding="utf-8-sig")
    
    # 3. 保存交易记录
    if result.trades:
        trades_data = []
        for t in result.trades:
            trades_data.append({
                "date": t.date,
                "action": t.action,
                "price": t.price,
                "position": t.position,
                "trigger": t.trigger,
            })
        trades_df = pd.DataFrame(trades_data)
        trades_df.to_csv(output_dir / "trades.csv", index=False, encoding="utf-8-sig")
    
    # 4. 保存绩效摘要
    performance = {
        "total_return": result.total_return,
        "annual_return": result.annual_return,
        "volatility": result.volatility,
        "sharpe_ratio": result.sharpe_ratio,
        "max_drawdown": result.max_drawdown,
        "win_rate": result.win_rate,
        "total_trades": result.total_trades,
        "trigger_counts": result.trigger_counts,
    }
    
    with open(output_dir / "performance.json", "w", encoding="utf-8") as f:
        json.dump(performance, f, indent=2, ensure_ascii=False)
    
    # 5. 保存完整报告
    report = {
        "created_at": datetime.now().isoformat(),
        "model_info": model_metadata,
        "performance": performance,
        "equity_stats": {
            "start_value": result.equity_curve.iloc[0],
            "end_value": result.equity_curve.iloc[-1],
            "min_value": result.equity_curve.min(),
            "max_value": result.equity_curve.max(),
        },
    }
    
    with open(output_dir / "backtest_report.yaml", "w", encoding="utf-8") as f:
        yaml.dump(report, f, allow_unicode=True, default_flow_style=False)
    
    # 6. 更新 ExperimentTracker 中的回测指标
    try:
        experiment_name = model_metadata.get("experiment_name")
        if experiment_name:
            tracker = ExperimentTracker(f"auto:{output_dir}")
            
            # 查找对应的实验
            experiments = tracker.list_experiments(name_pattern=experiment_name)
            if experiments:
                exp = experiments[0]
                tracker.log_metrics(
                    exp.experiment_id,
                    backtest_metrics={
                        "total_return": result.total_return,
                        "annual_return": result.annual_return,
                        "sharpe_ratio": result.sharpe_ratio,
                        "max_drawdown": result.max_drawdown,
                        "win_rate": result.win_rate,
                    },
                )
                logger.info(f"回测指标已更新到 Tracker: {exp.experiment_id}")
    except Exception as e:
        logger.warning(f"更新回测指标到 Tracker 失败（非致命）: {e}")
    
    logger.info(f"回测结果已保存到: {output_dir}")


def print_performance_summary(result: BacktestResult) -> None:
    """打印绩效摘要"""
    print("\n" + "=" * 60)
    print("回测绩效摘要")
    print("=" * 60)
    print(f"总收益率:       {result.total_return:>10.2f}%")
    print(f"年化收益率:     {result.annual_return:>10.2f}%")
    print(f"年化波动率:     {result.volatility:>10.2f}%")
    print(f"夏普比率:       {result.sharpe_ratio:>10.2f}")
    print(f"最大回撤:       {result.max_drawdown:>10.2f}%")
    print(f"胜率:           {result.win_rate:>10.2f}%")
    print(f"总交易次数:     {result.total_trades:>10d}")
    print("-" * 60)
    print("触发类型统计:")
    for trigger, count in result.trigger_counts.items():
        if count > 0:
            print(f"  {trigger}: {count}")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(
        description="ML 策略回测脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).parent.parent / "configs" / "ml_timing.yaml",
        help="配置文件路径",
    )
    parser.add_argument(
        "--model",
        type=Path,
        help="模型目录",
    )
    parser.add_argument(
        "--data-root",
        type=Path,
        default=PROJECT_ROOT / "data",
        help="数据根目录",
    )
    parser.add_argument(
        "--start",
        type=str,
        help="回测开始日期",
    )
    parser.add_argument(
        "--end",
        type=str,
        help="回测结束日期",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="输出目录",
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
    
    backtest_config = config.get("backtest", {})
    
    # 模型目录
    if args.model:
        model_dir = args.model
    else:
        # 尝试使用最新的模型
        models_root = Path(config.get("models_dir", "outputs/models"))
        if models_root.exists():
            subdirs = sorted([d for d in models_root.iterdir() if d.is_dir()], reverse=True)
            if subdirs:
                model_dir = subdirs[0]
            else:
                logger.error(f"没有找到模型目录: {models_root}")
                return 1
        else:
            logger.error("请指定 --model 参数")
            return 1
    
    # 输出目录
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = args.output or Path(config.get("backtest_dir", "outputs/backtest")) / timestamp
    
    logger.info("=" * 60)
    logger.info("ML 策略回测")
    logger.info("=" * 60)
    logger.info(f"模型目录: {model_dir}")
    logger.info(f"数据根目录: {args.data_root}")
    logger.info(f"输出目录: {output_dir}")
    
    try:
        # 加载模型
        model, transformer, model_metadata = load_model_and_transformer(model_dir)
        
        # 覆盖回测时间范围
        if args.start:
            backtest_config["start_date"] = args.start
        if args.end:
            backtest_config["end_date"] = args.end
        
        # 加载回测数据
        feature_data, price_data = load_backtest_data(
            data_root=args.data_root,
            data_config=config.get("dataset", {}),
            start_date=backtest_config.get("start_date"),
            end_date=backtest_config.get("end_date"),
        )
        
        # 获取特征列
        feature_cols = model_metadata.get("dataset", {}).get("feature_columns", [])
        if feature_cols:
            backtest_config["feature_columns"] = feature_cols
        
        # 运行回测
        result = run_backtest(
            model=model,
            transformer=transformer,
            feature_data=feature_data,
            price_data=price_data,
            backtest_config=backtest_config,
            model_metadata=model_metadata,
        )
        
        # 保存结果
        save_backtest_results(
            result=result,
            output_dir=output_dir,
            model_metadata=model_metadata,
        )
        
        # 打印摘要
        print_performance_summary(result)
        
        return 0
        
    except Exception as e:
        logger.exception(f"回测失败: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
