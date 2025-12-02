# -*- coding: utf-8 -*-
"""
Walk-Forward 验证器

基于现有 run_sample_split_test 扩展，实现滚动窗口验证。
"""

import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple
from datetime import datetime
import numpy as np
import pandas as pd

from ..runners.run_single import load_price_data
from ..core.logging import get_logger

logger = get_logger('walk_forward')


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
    """Walk-Forward 验证结果"""
    folds: List[WalkForwardFold]
    
    # 汇总统计
    avg_train_score: float = 0.0
    avg_test_score: float = 0.0
    std_test_score: float = 0.0
    
    # 过拟合分析
    overfitting_score: float = 0.0
    is_overfitting: bool = False
    
    # 参数一致性
    is_consistent: bool = True
    
    # 元数据
    total_time: float = 0.0
    
    def __post_init__(self):
        if self.folds:
            train_scores = [f.train_score for f in self.folds]
            test_scores = [f.test_score for f in self.folds]
            
            self.avg_train_score = np.mean(train_scores)
            self.avg_test_score = np.mean(test_scores)
            self.std_test_score = np.std(test_scores)
            
            if self.avg_train_score != 0:
                self.overfitting_score = (self.avg_train_score - self.avg_test_score) / abs(self.avg_train_score)
            
            self.is_overfitting = abs(self.overfitting_score) > 0.3
            
            # 检查参数一致性
            if len(self.folds) >= 2:
                param_names = list(self.folds[0].best_params.keys())
                for name in param_names:
                    values = [f.best_params.get(name) for f in self.folds]
                    if len(set(values)) > len(values) * 0.5:  # 超过50%参数不同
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
                f"  折 {fold.fold_id}: 训练 {fold.train_score:.4f}, "
                f"测试 {fold.test_score:.4f}"
            )
        
        lines.extend(["", f"总耗时: {self.total_time:.2f} 秒", "=" * 60])
        return "\n".join(lines)
    
    def to_dataframe(self) -> pd.DataFrame:
        records = []
        for fold in self.folds:
            record = {
                'fold_id': fold.fold_id,
                'train_start': fold.train_start,
                'train_end': fold.train_end,
                'test_start': fold.test_start,
                'test_end': fold.test_end,
                'train_score': fold.train_score,
                'test_score': fold.test_score,
            }
            record.update({f'param_{k}': v for k, v in fold.best_params.items()})
            records.append(record)
        return pd.DataFrame(records)


class WalkForwardValidator:
    """Walk-Forward 验证器
    
    实现 Anchored Walk-Forward 验证：
    - 训练窗口从数据开始固定，逐渐增大
    - 测试窗口在训练窗口之后滚动
    
    Examples
    --------
    >>> validator = WalkForwardValidator(
    ...     strategy_factory=create_strategy,
    ...     param_grid={'buy_threshold': [0.02, 0.03, 0.04]},
    ...     n_splits=5
    ... )
    >>> result = validator.validate(price_data)
    >>> print(result.summary())
    """
    
    def __init__(
        self,
        strategy_factory: Callable[[Dict[str, Any]], Any],
        param_grid: Dict[str, List],
        objective: str = 'sharpe_ratio',
        n_splits: int = 5,
        verbose: int = 1,
    ):
        """
        Parameters
        ----------
        strategy_factory : Callable
            策略工厂函数
        param_grid : Dict
            参数网格
        objective : str
            优化目标
        n_splits : int
            验证折数
        verbose : int
            日志级别
        """
        self.strategy_factory = strategy_factory
        self.param_grid = param_grid
        self.objective = objective
        self.n_splits = n_splits
        self.verbose = verbose
    
    def _generate_param_combinations(self) -> List[Dict[str, Any]]:
        from itertools import product
        
        param_names = list(self.param_grid.keys())
        param_values = [self.param_grid[name] for name in param_names]
        
        combinations = []
        for values in product(*param_values):
            combinations.append(dict(zip(param_names, values)))
        return combinations
    
    def _get_score(self, result) -> float:
        if self.objective == 'sharpe_ratio':
            return result.sharpe_ratio
        elif self.objective == 'total_return':
            return result.total_return
        return result.sharpe_ratio
    
    def _create_splits(self, data: pd.DataFrame) -> List[Tuple[Tuple[int, int], Tuple[int, int]]]:
        """创建 Anchored 方式的数据分割"""
        n = len(data)
        min_train_size = n // (self.n_splits + 2)
        test_size = n // (self.n_splits + 1)
        
        splits = []
        for i in range(self.n_splits):
            train_start = 0
            train_end = min_train_size + i * test_size - 1
            test_start = train_end + 1
            test_end = min(test_start + test_size - 1, n - 1)
            
            if test_start >= n:
                break
            
            splits.append(((train_start, train_end), (test_start, test_end)))
        
        return splits
    
    def validate(
        self,
        price_data: pd.DataFrame = None,
        ts_code: str = '000300.SH',
        start_date: str = '2010-01-01',
        end_date: Optional[str] = None,
        data_dir: str = 'data',
        **backtest_kwargs
    ) -> WalkForwardResult:
        """执行 Walk-Forward 验证"""
        start_time = time.time()
        
        # 加载数据
        if price_data is None:
            price_data = load_price_data(ts_code, start_date, end_date, data_dir)
        
        data = price_data.copy()
        if start_date:
            data = data[data.index >= start_date]
        if end_date:
            data = data[data.index <= end_date]
        
        # 生成参数组合
        combinations = self._generate_param_combinations()
        
        # 创建分割
        splits = self._create_splits(data)
        
        if self.verbose >= 1:
            logger.info(f"Walk-Forward 验证")
            logger.info(f"验证折数: {len(splits)}")
            logger.info(f"参数组合: {len(combinations)} 个")
            logger.info("-" * 60)
        
        # 执行验证
        folds = []
        for fold_idx, (train_indices, test_indices) in enumerate(splits):
            if self.verbose >= 1:
                logger.info(f"验证折 {fold_idx + 1}/{len(splits)}...")
            
            train_data = data.iloc[train_indices[0]:train_indices[1] + 1]
            test_data = data.iloc[test_indices[0]:test_indices[1] + 1]
            
            # 在训练集上寻优
            best_params = None
            best_train_score = -np.inf
            
            for params in combinations:
                try:
                    strategy = self.strategy_factory(params)
                    result = strategy.run_backtest(
                        price_data=train_data,
                        start_date=str(train_data.index[0].date()),
                        end_date=str(train_data.index[-1].date()),
                        **backtest_kwargs
                    )
                    score = self._get_score(result)
                    if score > best_train_score:
                        best_train_score = score
                        best_params = params.copy()
                except Exception:
                    continue
            
            # 在测试集上评估
            if best_params:
                strategy = self.strategy_factory(best_params)
                test_result = strategy.run_backtest(
                    price_data=test_data,
                    start_date=str(test_data.index[0].date()),
                    end_date=str(test_data.index[-1].date()),
                    **backtest_kwargs
                )
                test_score = self._get_score(test_result)
            else:
                best_params = combinations[0]
                best_train_score = 0.0
                test_score = 0.0
            
            fold = WalkForwardFold(
                fold_id=fold_idx + 1,
                train_start=str(train_data.index[0].date()),
                train_end=str(train_data.index[-1].date()),
                test_start=str(test_data.index[0].date()),
                test_end=str(test_data.index[-1].date()),
                best_params=best_params,
                train_score=best_train_score,
                test_score=test_score,
            )
            folds.append(fold)
            
            if self.verbose >= 1:
                logger.info(f"训练 {best_train_score:.3f}, 测试 {test_score:.3f}")
        
        result = WalkForwardResult(
            folds=folds,
            total_time=time.time() - start_time,
        )
        
        if self.verbose >= 1:
            logger.info("")
            logger.info(result.summary())
        
        return result

