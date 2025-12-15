# -*- coding: utf-8 -*-
"""
稳健性检验模块

提供策略稳健性检验工具，包括：
- 参数敏感性分析：测试参数变化对策略表现的影响
- 稳定性分析：测试策略在不同时间段的表现一致性
- Walk-Forward 验证：滚动窗口验证策略的实际表现

需求: 5.3
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple
from datetime import datetime
import logging
import numpy as np
import pandas as pd
import json
from pathlib import Path
from itertools import product

logger = logging.getLogger(__name__)

@dataclass
class WalkForwardFold:
    """单个 Walk-Forward 折的结果"""

    fold_id: int
    train_start: str
    train_end: str
    test_start: str
    test_end: str
    best_params: Dict[str, Any]
    train_score: float
    test_score: float


@dataclass
class WalkForwardResult:
    """Walk-Forward 验证结果（稳定内核实现）"""

    folds: List[WalkForwardFold]

    avg_train_score: float = 0.0
    avg_test_score: float = 0.0
    std_test_score: float = 0.0
    overfitting_score: float = 0.0
    is_overfitting: bool = False
    is_consistent: bool = True

    total_time: float = 0.0

    def __post_init__(self):
        if not self.folds:
            return

        train_scores = [f.train_score for f in self.folds]
        test_scores = [f.test_score for f in self.folds]

        self.avg_train_score = float(np.mean(train_scores))
        self.avg_test_score = float(np.mean(test_scores))
        self.std_test_score = float(np.std(test_scores))

        if self.avg_train_score != 0:
            self.overfitting_score = float((self.avg_train_score - self.avg_test_score) / abs(self.avg_train_score))
        self.is_overfitting = bool(abs(self.overfitting_score) > 0.3)

        if len(self.folds) >= 2:
            param_names = list(self.folds[0].best_params.keys())
            for name in param_names:
                values = [f.best_params.get(name) for f in self.folds]
                if len(set(values)) > len(values) * 0.5:
                    self.is_consistent = False
                    break

    def summary(self) -> str:
        lines = [
            "=" * 60,
            "Walk-Forward 验证结果",
            "=" * 60,
            f"验证折数: {len(self.folds)}",
            f"训练集平均得分: {self.avg_train_score:.4f}",
            f"测试集平均得分: {self.avg_test_score:.4f} ± {self.std_test_score:.4f}",
            f"过拟合分数: {self.overfitting_score:.2%}",
            f"是否过拟合: {'是' if self.is_overfitting else '否'}",
            f"参数一致性: {'一致' if self.is_consistent else '不一致'}",
            "",
            "各折详情:",
        ]

        for fold in self.folds:
            lines.append(
                f"  折 {fold.fold_id}: 训练 {fold.train_score:.4f}, 测试 {fold.test_score:.4f}"
            )

        lines.extend(["", f"总耗时: {self.total_time:.2f} 秒", "=" * 60])
        return "\n".join(lines)

    def to_dataframe(self) -> pd.DataFrame:
        records = []
        for fold in self.folds:
            record = {
                "fold_id": fold.fold_id,
                "train_start": fold.train_start,
                "train_end": fold.train_end,
                "test_start": fold.test_start,
                "test_end": fold.test_end,
                "train_score": fold.train_score,
                "test_score": fold.test_score,
            }
            record.update({f"param_{k}": v for k, v in fold.best_params.items()})
            records.append(record)
        return pd.DataFrame(records)


class WalkForwardValidator:
    """Walk-Forward 验证器（稳定内核实现）。

    Anchored walk-forward：
    - 训练窗口从起点开始逐步扩展
    - 测试窗口紧随训练窗口滚动
    """

    def __init__(
        self,
        strategy_factory: Callable[[Dict[str, Any]], Any],
        param_grid: Dict[str, List[Any]],
        objective: str = "sharpe_ratio",
        n_splits: int = 5,
        verbose: int = 1,
    ):
        self.strategy_factory = strategy_factory
        self.param_grid = param_grid
        self.objective = objective
        self.n_splits = n_splits
        self.verbose = verbose

    def _generate_param_combinations(self) -> List[Dict[str, Any]]:
        if not self.param_grid:
            return [{}]
        param_names = list(self.param_grid.keys())
        values_product = list(product(*[self.param_grid[name] for name in param_names]))
        return [dict(zip(param_names, values)) for values in values_product]

    def _create_splits(self, data: pd.DataFrame) -> List[Tuple[Tuple[int, int], Tuple[int, int]]]:
        n = len(data)
        min_train_size = n // (self.n_splits + 2)
        test_size = n // (self.n_splits + 1)

        splits = []
        for i in range(self.n_splits):
            train_start = 0
            train_end = min_train_size + i * test_size - 1
            test_start = train_end + 1
            test_end = min(test_start + test_size - 1, n - 1)

            if test_start >= n or train_end < 0:
                break
            splits.append(((train_start, train_end), (test_start, test_end)))
        return splits

    def _get_score(self, result: Any) -> float:
        value = getattr(result, self.objective, None)
        if value is None:
            return 0.0
        try:
            return float(value)
        except Exception:
            return 0.0

    def validate(self, price_data: pd.DataFrame, **backtest_kwargs) -> WalkForwardResult:
        start_time = datetime.now().timestamp()

        data = price_data.copy()
        combinations = self._generate_param_combinations()
        splits = self._create_splits(data)

        folds: List[WalkForwardFold] = []
        for fold_idx, (train_indices, test_indices) in enumerate(splits):
            train_data = data.iloc[train_indices[0] : train_indices[1] + 1]
            test_data = data.iloc[test_indices[0] : test_indices[1] + 1]

            best_params: Dict[str, Any] | None = None
            best_train_score = -np.inf

            for params in combinations:
                try:
                    strategy = self.strategy_factory(params)
                    result = strategy.run_backtest(
                        price_data=train_data,
                        start_date=str(train_data.index[0].date()),
                        end_date=str(train_data.index[-1].date()),
                        **backtest_kwargs,
                    )
                    score = self._get_score(result)
                    if score > best_train_score:
                        best_train_score = score
                        best_params = params.copy()
                except Exception:
                    continue

            if best_params is None:
                best_params = combinations[0] if combinations else {}
                best_train_score = 0.0

            try:
                strategy = self.strategy_factory(best_params)
                test_result = strategy.run_backtest(
                    price_data=test_data,
                    start_date=str(test_data.index[0].date()),
                    end_date=str(test_data.index[-1].date()),
                    **backtest_kwargs,
                )
                test_score = self._get_score(test_result)
            except Exception:
                test_score = 0.0

            folds.append(
                WalkForwardFold(
                    fold_id=fold_idx + 1,
                    train_start=str(train_data.index[0].date()),
                    train_end=str(train_data.index[-1].date()),
                    test_start=str(test_data.index[0].date()),
                    test_end=str(test_data.index[-1].date()),
                    best_params=best_params,
                    train_score=float(best_train_score),
                    test_score=float(test_score),
                )
            )

        total_time = datetime.now().timestamp() - start_time
        return WalkForwardResult(folds=folds, total_time=float(total_time))


@dataclass
class ParameterSensitivityResult:
    """参数敏感性分析结果"""
    
    # 参数网格
    param_grid: Dict[str, List[Any]]
    
    # 结果矩阵：参数组合 -> 指标值
    results: List[Dict[str, Any]] = field(default_factory=list)
    
    # 汇总统计
    best_params: Dict[str, Any] = field(default_factory=dict)
    best_score: float = 0.0
    worst_score: float = 0.0
    avg_score: float = 0.0
    std_score: float = 0.0
    
    # 参数重要性排序
    param_importance: Dict[str, float] = field(default_factory=dict)
    
    def __post_init__(self):
        """计算汇总统计"""
        if self.results:
            scores = [r.get('score', 0.0) for r in self.results]
            self.best_score = float(max(scores))
            self.worst_score = float(min(scores))
            # 使用中位数作为“平均得分”，对异常值更稳健（与测试期望一致）
            self.avg_score = float(np.median(scores))
            self.std_score = float(np.std(scores))
            
            # 找到最优参数
            best_idx = np.argmax(scores)
            self.best_params = {
                k: v for k, v in self.results[best_idx].items()
                if k != 'score'
            }
            
            # 计算参数重要性（每个参数变化对得分的影响）
            self._calculate_param_importance()
    
    def _calculate_param_importance(self):
        """计算参数重要性"""
        if not self.results:
            return
        
        param_names = list(self.param_grid.keys())
        
        for param_name in param_names:
            # 按参数值分组
            groups = {}
            for result in self.results:
                param_value = result.get(param_name)
                if param_value not in groups:
                    groups[param_value] = []
                groups[param_value].append(result.get('score', 0.0))
            
            # 计算每个参数值的平均得分
            group_means = {k: np.mean(v) for k, v in groups.items()}
            
            # 参数重要性 = 最大平均得分 - 最小平均得分
            if group_means:
                importance = max(group_means.values()) - min(group_means.values())
                self.param_importance[param_name] = importance
    
    def to_dataframe(self) -> pd.DataFrame:
        """转换为 DataFrame"""
        return pd.DataFrame(self.results)
    
    def summary(self) -> str:
        """生成摘要"""
        lines = [
            "=" * 70,
            "参数敏感性分析结果",
            "=" * 70,
            f"最优得分: {self.best_score:.4f}",
            f"最差得分: {self.worst_score:.4f}",
            f"平均得分: {self.avg_score:.4f} ± {self.std_score:.4f}",
            "",
            "最优参数:",
        ]
        
        for k, v in self.best_params.items():
            lines.append(f"  {k}: {v}")
        
        if self.param_importance:
            lines.extend(["", "参数重要性排序:"])
            sorted_params = sorted(
                self.param_importance.items(),
                key=lambda x: x[1],
                reverse=True
            )
            for param_name, importance in sorted_params:
                lines.append(f"  {param_name}: {importance:.4f}")
        
        lines.append("=" * 70)
        return "\n".join(lines)


@dataclass
class StabilityAnalysisResult:
    """稳定性分析结果"""
    
    # 各时间段的表现
    period_results: List[Dict[str, Any]] = field(default_factory=list)
    
    # 汇总统计
    avg_score: float = 0.0
    std_score: float = 0.0
    min_score: float = 0.0
    max_score: float = 0.0
    
    # 稳定性指标
    stability_score: float = 0.0  # 1 - (std / mean)，越接近1越稳定
    is_stable: bool = False
    stability_threshold: float = 0.7
    
    def __post_init__(self):
        """计算汇总统计"""
        if self.period_results:
            scores = [r.get('score', 0.0) for r in self.period_results]
            self.avg_score = float(np.mean(scores))
            self.std_score = float(np.std(scores))
            self.min_score = float(min(scores))
            self.max_score = float(max(scores))
            
            # 计算稳定性分数
            if self.avg_score != 0:
                self.stability_score = float(1 - (self.std_score / abs(self.avg_score)))
                self.stability_score = float(max(0, min(1, self.stability_score)))
            
            self.is_stable = bool(self.stability_score >= self.stability_threshold)
    
    def to_dataframe(self) -> pd.DataFrame:
        """转换为 DataFrame"""
        return pd.DataFrame(self.period_results)
    
    def summary(self) -> str:
        """生成摘要"""
        lines = [
            "=" * 70,
            "稳定性分析结果",
            "=" * 70,
            f"平均得分: {self.avg_score:.4f}",
            f"标准差: {self.std_score:.4f}",
            f"最小得分: {self.min_score:.4f}",
            f"最大得分: {self.max_score:.4f}",
            f"稳定性分数: {self.stability_score:.4f}",
            f"是否稳定: {'是' if self.is_stable else '否'}",
            "=" * 70,
        ]
        return "\n".join(lines)


@dataclass
class RobustnessReport:
    """稳健性检验报告"""
    
    # 参数敏感性
    param_sensitivity: Optional[ParameterSensitivityResult] = None
    
    # 稳定性分析
    stability: Optional[StabilityAnalysisResult] = None
    
    # Walk-Forward 验证
    walk_forward: Optional[WalkForwardResult] = None
    
    # 元数据
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def summary(self) -> str:
        """生成完整摘要"""
        lines = [
            "\n",
            "=" * 70,
            "稳健性检验完整报告",
            "=" * 70,
            f"生成时间: {self.created_at}",
            "\n",
        ]
        
        if self.param_sensitivity:
            lines.append(self.param_sensitivity.summary())
            lines.append("\n")
        
        if self.stability:
            lines.append(self.stability.summary())
            lines.append("\n")
        
        if self.walk_forward:
            lines.append(self.walk_forward.summary())
            lines.append("\n")
        
        lines.append("=" * 70)
        return "\n".join(lines)
    
    def save(self, output_dir: Path):
        """保存报告到磁盘"""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # 保存参数敏感性结果
        if self.param_sensitivity:
            df = self.param_sensitivity.to_dataframe()
            df.to_csv(output_dir / "param_sensitivity.csv", index=False)
            
            with open(output_dir / "param_sensitivity_summary.json", "w") as f:
                json.dump({
                    "best_params": self.param_sensitivity.best_params,
                    "best_score": self.param_sensitivity.best_score,
                    "avg_score": self.param_sensitivity.avg_score,
                    "std_score": self.param_sensitivity.std_score,
                    "param_importance": self.param_sensitivity.param_importance,
                }, f, indent=2)
        
        # 保存稳定性分析结果
        if self.stability:
            df = self.stability.to_dataframe()
            df.to_csv(output_dir / "stability_analysis.csv", index=False)
            
            with open(output_dir / "stability_summary.json", "w") as f:
                json.dump({
                    "avg_score": self.stability.avg_score,
                    "std_score": self.stability.std_score,
                    "stability_score": self.stability.stability_score,
                    "is_stable": self.stability.is_stable,
                }, f, indent=2)
        
        # 保存 Walk-Forward 结果
        if self.walk_forward:
            df = self.walk_forward.to_dataframe()
            df.to_csv(output_dir / "walk_forward.csv", index=False)
            
            with open(output_dir / "walk_forward_summary.json", "w") as f:
                json.dump({
                    "avg_train_score": self.walk_forward.avg_train_score,
                    "avg_test_score": self.walk_forward.avg_test_score,
                    "std_test_score": self.walk_forward.std_test_score,
                    "overfitting_score": self.walk_forward.overfitting_score,
                    "is_overfitting": self.walk_forward.is_overfitting,
                    "is_consistent": self.walk_forward.is_consistent,
                }, f, indent=2)
        
        # 保存完整摘要
        with open(output_dir / "robustness_report.txt", "w") as f:
            f.write(self.summary())


def check_robustness(
    strategy_factory: Callable[[Dict[str, Any]], Any],
    price_data: pd.DataFrame,
    param_grid: Optional[Dict[str, List[Any]]] = None,
    objective: str = 'sharpe_ratio',
    check_param_sensitivity: bool = True,
    check_stability: bool = True,
    check_walk_forward: bool = True,
    n_splits: int = 5,
    stability_periods: Optional[List[Tuple[str, str]]] = None,
    verbose: int = 1,
    **backtest_kwargs
) -> RobustnessReport:
    """
    执行完整的稳健性检验
    
    参数
    ----
    strategy_factory : Callable
        策略工厂函数，接收参数字典返回策略对象
    price_data : pd.DataFrame
        价格数据
    param_grid : Dict, optional
        参数网格，用于参数敏感性分析
        例如: {'buy_threshold': [0.02, 0.03, 0.04], 'sell_threshold': [0.01, 0.02]}
    objective : str
        优化目标，默认 'sharpe_ratio'
    check_param_sensitivity : bool
        是否执行参数敏感性分析
    check_stability : bool
        是否执行稳定性分析
    check_walk_forward : bool
        是否执行 Walk-Forward 验证
    n_splits : int
        验证折数
    stability_periods : List[Tuple], optional
        稳定性分析的时间段列表
        例如: [('2020-01-01', '2020-12-31'), ('2021-01-01', '2021-12-31')]
    verbose : int
        日志级别
    **backtest_kwargs
        传递给回测函数的其他参数
    
    返回
    ----
    RobustnessReport
        稳健性检验报告
    """
    
    report = RobustnessReport()
    
    # 1. 参数敏感性分析
    if check_param_sensitivity and param_grid:
        if verbose >= 1:
            logger.info("执行参数敏感性分析...")
        
        param_sensitivity = _analyze_param_sensitivity(
            strategy_factory=strategy_factory,
            price_data=price_data,
            param_grid=param_grid,
            objective=objective,
            verbose=verbose,
            **backtest_kwargs
        )
        report.param_sensitivity = param_sensitivity
        
        if verbose >= 1:
            logger.info(param_sensitivity.summary())
    
    # 2. 稳定性分析
    if check_stability:
        if verbose >= 1:
            logger.info("执行稳定性分析...")
        
        stability = _analyze_stability(
            strategy_factory=strategy_factory,
            price_data=price_data,
            periods=stability_periods,
            objective=objective,
            verbose=verbose,
            **backtest_kwargs
        )
        report.stability = stability
        
        if verbose >= 1:
            logger.info(stability.summary())
    
    # 3. Walk-Forward 验证
    if check_walk_forward and param_grid:
        if verbose >= 1:
            logger.info("执行 Walk-Forward 验证...")
        
        walk_forward = _perform_walk_forward(
            strategy_factory=strategy_factory,
            price_data=price_data,
            param_grid=param_grid,
            objective=objective,
            n_splits=n_splits,
            verbose=verbose,
            **backtest_kwargs
        )
        report.walk_forward = walk_forward
        
        if verbose >= 1:
            logger.info(walk_forward.summary())
    
    return report


def _analyze_param_sensitivity(
    strategy_factory: Callable,
    price_data: pd.DataFrame,
    param_grid: Dict[str, List[Any]],
    objective: str = 'sharpe_ratio',
    verbose: int = 1,
    **backtest_kwargs
) -> ParameterSensitivityResult:
    """
    执行参数敏感性分析
    
    测试参数网格中所有参数组合的表现
    """
    
    # 生成参数组合
    param_names = list(param_grid.keys())
    param_values = [param_grid[name] for name in param_names]
    combinations = list(product(*param_values))
    
    if verbose >= 1:
        logger.info(f"测试 {len(combinations)} 个参数组合...")
    
    results = []
    
    for i, values in enumerate(combinations):
        params = dict(zip(param_names, values))
        
        try:
            strategy = strategy_factory(params)
            backtest_result = strategy.run_backtest(
                price_data=price_data,
                start_date=str(price_data.index[0].date()),
                end_date=str(price_data.index[-1].date()),
                **backtest_kwargs
            )
            
            # 提取得分
            if objective == 'sharpe_ratio':
                score = backtest_result.sharpe_ratio
            elif objective == 'total_return':
                score = backtest_result.total_return
            elif objective == 'annual_return':
                score = backtest_result.annual_return
            else:
                score = getattr(backtest_result, objective, 0.0)
            
            result = params.copy()
            result['score'] = score
            results.append(result)
            
            if verbose >= 2:
                logger.debug(f"  [{i+1}/{len(combinations)}] {params} -> {score:.4f}")
        
        except Exception as e:
            if verbose >= 2:
                logger.debug(f"  [{i+1}/{len(combinations)}] {params} -> 失败: {str(e)}")
            
            result = params.copy()
            result['score'] = -999.0
            results.append(result)
    
    return ParameterSensitivityResult(
        param_grid=param_grid,
        results=results,
    )


def _analyze_stability(
    strategy_factory: Callable,
    price_data: pd.DataFrame,
    periods: Optional[List[Tuple[str, str]]] = None,
    objective: str = 'sharpe_ratio',
    verbose: int = 1,
    **backtest_kwargs
) -> StabilityAnalysisResult:
    """
    执行稳定性分析
    
    在不同时间段测试策略的表现一致性
    """
    
    # 如果未指定时间段，自动分割
    if periods is None:
        periods = _auto_split_periods(price_data, n_periods=5)
    
    if verbose >= 1:
        logger.info(f"在 {len(periods)} 个时间段测试稳定性...")
    
    period_results = []
    
    for i, (start_date, end_date) in enumerate(periods):
        try:
            # 提取时间段数据
            period_data = price_data[
                (price_data.index >= start_date) & (price_data.index <= end_date)
            ]
            
            if len(period_data) == 0:
                if verbose >= 2:
                    logger.debug(f"  [{i+1}/{len(periods)}] {start_date} ~ {end_date} -> 无数据")
                continue
            
            # 使用默认参数运行回测
            strategy = strategy_factory({})
            backtest_result = strategy.run_backtest(
                price_data=period_data,
                start_date=start_date,
                end_date=end_date,
                **backtest_kwargs
            )
            
            # 提取得分
            if objective == 'sharpe_ratio':
                score = backtest_result.sharpe_ratio
            elif objective == 'total_return':
                score = backtest_result.total_return
            else:
                score = getattr(backtest_result, objective, 0.0)
            
            result = {
                'period_start': start_date,
                'period_end': end_date,
                'score': score,
            }
            period_results.append(result)
            
            if verbose >= 2:
                logger.debug(f"  [{i+1}/{len(periods)}] {start_date} ~ {end_date} -> {score:.4f}")
        
        except Exception as e:
            if verbose >= 2:
                logger.debug(f"  [{i+1}/{len(periods)}] {start_date} ~ {end_date} -> 失败: {str(e)}")
    
    return StabilityAnalysisResult(period_results=period_results)


def _perform_walk_forward(
    strategy_factory: Callable,
    price_data: pd.DataFrame,
    param_grid: Dict[str, List[Any]],
    objective: str = 'sharpe_ratio',
    n_splits: int = 5,
    verbose: int = 1,
    **backtest_kwargs
) -> WalkForwardResult:
    """
    执行 Walk-Forward 验证
    
    在滚动窗口上进行参数优化和测试
    """
    
    validator = WalkForwardValidator(
        strategy_factory=strategy_factory,
        param_grid=param_grid,
        objective=objective,
        n_splits=n_splits,
        verbose=verbose,
    )
    
    result = validator.validate(
        price_data=price_data,
        **backtest_kwargs
    )
    
    return result


def _auto_split_periods(
    price_data: pd.DataFrame,
    n_periods: int = 5
) -> List[Tuple[str, str]]:
    """
    自动分割时间段
    
    将数据均匀分割为 n_periods 个时间段
    """
    
    dates = price_data.index
    n_samples = len(dates)
    period_size = n_samples // n_periods
    
    periods = []
    for i in range(n_periods):
        start_idx = i * period_size
        end_idx = (i + 1) * period_size if i < n_periods - 1 else n_samples
        
        start_date = str(dates[start_idx].date())
        end_date = str(dates[end_idx - 1].date())
        
        periods.append((start_date, end_date))
    
    return periods
