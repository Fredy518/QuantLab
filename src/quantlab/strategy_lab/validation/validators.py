# -*- coding: utf-8 -*-
"""
验证器接口

提供可插拔的验证方式：
- HoldoutValidator: 简单训练/测试分割
- WalkForwardValidator: 滚动窗口验证
- KFoldValidator: K折交叉验证
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd


@dataclass
class ValidationFold:
    """验证折结果"""
    fold_id: int
    train_start: str
    train_end: str
    test_start: str
    test_end: str
    train_score: float
    test_score: float
    train_metrics: Dict[str, float] = field(default_factory=dict)
    test_metrics: Dict[str, float] = field(default_factory=dict)


@dataclass
class ValidationResult:
    """验证结果"""
    folds: List[ValidationFold]
    
    # 汇总统计
    avg_train_score: float = 0.0
    avg_test_score: float = 0.0
    std_test_score: float = 0.0
    
    # 过拟合分析
    overfitting_score: float = 0.0
    is_overfitting: bool = False
    overfitting_threshold: float = 0.3
    
    def __post_init__(self):
        if self.folds:
            train_scores = [f.train_score for f in self.folds]
            test_scores = [f.test_score for f in self.folds]
            
            self.avg_train_score = np.mean(train_scores)
            self.avg_test_score = np.mean(test_scores)
            self.std_test_score = np.std(test_scores)
            
            if self.avg_train_score != 0:
                self.overfitting_score = (
                    self.avg_train_score - self.avg_test_score
                ) / abs(self.avg_train_score)
            
            self.is_overfitting = abs(self.overfitting_score) > self.overfitting_threshold


class ValidatorBase(ABC):
    """验证器基类
    
    定义验证器接口，支持不同的验证方式。
    """
    
    @abstractmethod
    def split(
        self,
        data: pd.DataFrame,
    ) -> List[Tuple[Tuple[int, int], Tuple[int, int]]]:
        """生成数据分割
        
        Parameters
        ----------
        data : pd.DataFrame
            完整数据
        
        Returns
        -------
        List[Tuple]
            [((train_start_idx, train_end_idx), (test_start_idx, test_end_idx)), ...]
        """
        pass
    
    @abstractmethod
    def validate(
        self,
        strategy_factory: Callable,
        params: Dict[str, Any],
        price_data: pd.DataFrame,
        objective: str = 'sharpe_ratio',
        **backtest_kwargs
    ) -> ValidationResult:
        """验证参数组合
        
        Parameters
        ----------
        strategy_factory : Callable
            策略工厂函数
        params : Dict
            参数
        price_data : pd.DataFrame
            价格数据
        objective : str
            优化目标
        **backtest_kwargs
            回测参数
        
        Returns
        -------
        ValidationResult
        """
        pass


class HoldoutValidator(ValidatorBase):
    """简单训练/测试分割验证器"""
    
    def __init__(
        self,
        train_ratio: float = 0.7,
        overfitting_threshold: float = 0.3,
    ):
        """
        Parameters
        ----------
        train_ratio : float
            训练集比例
        overfitting_threshold : float
            过拟合阈值
        """
        self.train_ratio = train_ratio
        self.overfitting_threshold = overfitting_threshold
    
    def split(self, data: pd.DataFrame) -> List[Tuple[Tuple[int, int], Tuple[int, int]]]:
        n = len(data)
        split_idx = int(n * self.train_ratio)
        return [((0, split_idx - 1), (split_idx, n - 1))]
    
    def validate(
        self,
        strategy_factory: Callable,
        params: Dict[str, Any],
        price_data: pd.DataFrame,
        objective: str = 'sharpe_ratio',
        **backtest_kwargs
    ) -> ValidationResult:
        splits = self.split(price_data)
        train_idx, test_idx = splits[0]
        
        train_data = price_data.iloc[train_idx[0]:train_idx[1] + 1]
        test_data = price_data.iloc[test_idx[0]:test_idx[1] + 1]
        
        # 创建策略并回测
        strategy = strategy_factory(params)
        
        train_result = strategy.run_backtest(
            price_data=train_data,
            start_date=str(train_data.index[0].date()),
            end_date=str(train_data.index[-1].date()),
            **backtest_kwargs
        )
        
        test_result = strategy.run_backtest(
            price_data=test_data,
            start_date=str(test_data.index[0].date()),
            end_date=str(test_data.index[-1].date()),
            **backtest_kwargs
        )
        
        train_score = self._get_score(train_result, objective)
        test_score = self._get_score(test_result, objective)
        
        fold = ValidationFold(
            fold_id=1,
            train_start=str(train_data.index[0].date()),
            train_end=str(train_data.index[-1].date()),
            test_start=str(test_data.index[0].date()),
            test_end=str(test_data.index[-1].date()),
            train_score=train_score,
            test_score=test_score,
            train_metrics=self._extract_metrics(train_result),
            test_metrics=self._extract_metrics(test_result),
        )
        
        return ValidationResult(
            folds=[fold],
            overfitting_threshold=self.overfitting_threshold,
        )
    
    def _get_score(self, result, objective: str) -> float:
        if objective == 'sharpe_ratio':
            return result.sharpe_ratio
        elif objective == 'total_return':
            return result.total_return
        elif objective == 'annual_return':
            return result.annual_return
        return 0.0
    
    def _extract_metrics(self, result) -> Dict[str, float]:
        return {
            'sharpe_ratio': result.sharpe_ratio,
            'total_return': result.total_return,
            'annual_return': result.annual_return,
            'max_drawdown': result.max_drawdown,
            'total_trades': result.total_trades,
        }


class WalkForwardValidatorV2(ValidatorBase):
    """Walk-Forward 验证器（改进版）"""
    
    def __init__(
        self,
        n_splits: int = 5,
        method: str = 'anchored',
        overfitting_threshold: float = 0.3,
    ):
        """
        Parameters
        ----------
        n_splits : int
            验证折数
        method : str
            'anchored' (锚定) 或 'rolling' (滚动)
        overfitting_threshold : float
            过拟合阈值
        """
        self.n_splits = n_splits
        self.method = method
        self.overfitting_threshold = overfitting_threshold
    
    def split(self, data: pd.DataFrame) -> List[Tuple[Tuple[int, int], Tuple[int, int]]]:
        n = len(data)
        
        if self.method == 'anchored':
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
        
        else:  # rolling
            fold_size = n // (self.n_splits + 1)
            train_size = int(fold_size * 0.6)
            test_size = fold_size - train_size
            
            splits = []
            for i in range(self.n_splits):
                train_start = i * test_size
                train_end = train_start + train_size - 1
                test_start = train_end + 1
                test_end = min(test_start + test_size - 1, n - 1)
                
                if test_end >= n or train_end >= n:
                    break
                
                splits.append(((train_start, train_end), (test_start, test_end)))
            
            return splits
    
    def validate(
        self,
        strategy_factory: Callable,
        params: Dict[str, Any],
        price_data: pd.DataFrame,
        objective: str = 'sharpe_ratio',
        **backtest_kwargs
    ) -> ValidationResult:
        splits = self.split(price_data)
        folds = []
        
        for i, (train_idx, test_idx) in enumerate(splits):
            train_data = price_data.iloc[train_idx[0]:train_idx[1] + 1]
            test_data = price_data.iloc[test_idx[0]:test_idx[1] + 1]
            
            try:
                strategy = strategy_factory(params)
                
                train_result = strategy.run_backtest(
                    price_data=train_data,
                    start_date=str(train_data.index[0].date()),
                    end_date=str(train_data.index[-1].date()),
                    **backtest_kwargs
                )
                
                test_result = strategy.run_backtest(
                    price_data=test_data,
                    start_date=str(test_data.index[0].date()),
                    end_date=str(test_data.index[-1].date()),
                    **backtest_kwargs
                )
                
                train_score = self._get_score(train_result, objective)
                test_score = self._get_score(test_result, objective)
                
            except Exception as e:
                train_score = -999.0
                test_score = -999.0
            
            fold = ValidationFold(
                fold_id=i + 1,
                train_start=str(train_data.index[0].date()),
                train_end=str(train_data.index[-1].date()),
                test_start=str(test_data.index[0].date()),
                test_end=str(test_data.index[-1].date()),
                train_score=train_score,
                test_score=test_score,
            )
            folds.append(fold)
        
        return ValidationResult(
            folds=folds,
            overfitting_threshold=self.overfitting_threshold,
        )
    
    def _get_score(self, result, objective: str) -> float:
        if objective == 'sharpe_ratio':
            return result.sharpe_ratio
        elif objective == 'total_return':
            return result.total_return
        return 0.0


class KFoldValidator(ValidatorBase):
    """K折交叉验证（时间序列版本）
    
    注意：对于时间序列数据，使用 TimeSeriesSplit 逻辑，
    即每折的测试集在训练集之后。
    """
    
    def __init__(
        self,
        n_splits: int = 5,
        overfitting_threshold: float = 0.3,
    ):
        self.n_splits = n_splits
        self.overfitting_threshold = overfitting_threshold
    
    def split(self, data: pd.DataFrame) -> List[Tuple[Tuple[int, int], Tuple[int, int]]]:
        n = len(data)
        fold_size = n // (self.n_splits + 1)
        
        splits = []
        for i in range(self.n_splits):
            train_end = fold_size * (i + 1) - 1
            test_start = fold_size * (i + 1)
            test_end = fold_size * (i + 2) - 1
            
            if test_end >= n:
                test_end = n - 1
            
            if test_start >= n:
                break
            
            splits.append(((0, train_end), (test_start, test_end)))
        
        return splits
    
    def validate(
        self,
        strategy_factory: Callable,
        params: Dict[str, Any],
        price_data: pd.DataFrame,
        objective: str = 'sharpe_ratio',
        **backtest_kwargs
    ) -> ValidationResult:
        # 与 WalkForwardValidatorV2 类似的实现
        splits = self.split(price_data)
        folds = []
        
        for i, (train_idx, test_idx) in enumerate(splits):
            train_data = price_data.iloc[train_idx[0]:train_idx[1] + 1]
            test_data = price_data.iloc[test_idx[0]:test_idx[1] + 1]
            
            try:
                strategy = strategy_factory(params)
                
                train_result = strategy.run_backtest(
                    price_data=train_data,
                    start_date=str(train_data.index[0].date()),
                    end_date=str(train_data.index[-1].date()),
                    **backtest_kwargs
                )
                
                test_result = strategy.run_backtest(
                    price_data=test_data,
                    start_date=str(test_data.index[0].date()),
                    end_date=str(test_data.index[-1].date()),
                    **backtest_kwargs
                )
                
                train_score = self._get_score(train_result, objective)
                test_score = self._get_score(test_result, objective)
                
            except Exception:
                train_score = -999.0
                test_score = -999.0
            
            fold = ValidationFold(
                fold_id=i + 1,
                train_start=str(train_data.index[0].date()),
                train_end=str(train_data.index[-1].date()),
                test_start=str(test_data.index[0].date()),
                test_end=str(test_data.index[-1].date()),
                train_score=train_score,
                test_score=test_score,
            )
            folds.append(fold)
        
        return ValidationResult(
            folds=folds,
            overfitting_threshold=self.overfitting_threshold,
        )
    
    def _get_score(self, result, objective: str) -> float:
        if objective == 'sharpe_ratio':
            return result.sharpe_ratio
        elif objective == 'total_return':
            return result.total_return
        return 0.0


def create_validator(
    method: str = 'holdout',
    **kwargs
) -> ValidatorBase:
    """创建验证器的便捷函数
    
    Parameters
    ----------
    method : str
        验证方式: 'holdout', 'walk_forward', 'kfold'
    **kwargs
        传递给验证器的参数
    
    Returns
    -------
    ValidatorBase
    """
    # 过滤掉不被特定验证器支持的参数
    holdout_params = {'train_ratio', 'overfitting_threshold'}
    walk_forward_params = {'n_splits', 'train_ratio', 'gap', 'overfitting_threshold'}
    kfold_params = {'n_splits', 'shuffle', 'random_state', 'overfitting_threshold'}
    
    if method == 'holdout':
        filtered_kwargs = {k: v for k, v in kwargs.items() if k in holdout_params}
        return HoldoutValidator(**filtered_kwargs)
    elif method == 'walk_forward':
        filtered_kwargs = {k: v for k, v in kwargs.items() if k in walk_forward_params}
        return WalkForwardValidatorV2(**filtered_kwargs)
    elif method == 'kfold':
        filtered_kwargs = {k: v for k, v in kwargs.items() if k in kfold_params}
        return KFoldValidator(**filtered_kwargs)
    else:
        raise ValueError(f"Unknown validation method: {method}")

