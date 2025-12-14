# -*- coding: utf-8 -*-
"""
优化器数据结构

提供：
- OptimizationResult: 优化结果数据类
- ParameterSpace: 参数空间定义
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union
from datetime import datetime
import numpy as np
import pandas as pd


@dataclass
class ParameterSpace:
    """参数空间定义
    
    支持多种参数类型：
    - 连续范围: np.arange(start, stop, step)
    - 离散列表: [value1, value2, ...]
    - 单一值: value
    """
    name: str
    values: Union[np.ndarray, List, Any]
    param_type: str = 'continuous'  # 'continuous', 'discrete', 'fixed'
    
    def __post_init__(self):
        """初始化后处理"""
        if isinstance(self.values, np.ndarray):
            self.param_type = 'continuous'
            self.values = list(self.values)
        elif isinstance(self.values, list):
            if len(self.values) == 0:
                raise ValueError(f"ParameterSpace '{self.name}': values 不能是空列表")
            self.param_type = 'discrete'
        else:
            self.param_type = 'fixed'
            self.values = [self.values]

        # 校验值类型（必须是可比较的标量，避免稳定性分析出错）
        for val in self.values:
            if not isinstance(val, (int, float, str, bool)):
                raise ValueError(
                    f"ParameterSpace '{self.name}': 参数值必须是标量类型 "
                    f"(int, float, str, bool)，不能是 {type(val)}"
                )

    def __len__(self) -> int:
        return len(self.values)

    def __iter__(self):
        return iter(self.values)


@dataclass
class OptimizationResult:
    """优化结果

    包含：
    - 最优参数
    - 所有参数组合的结果
    - 过拟合分析
    - 参数稳定性分析
    """
    # 最优参数
    best_params: Dict[str, Any]
    best_score: float
    best_metric: str  # 优化目标指标名称

    # 所有结果
    all_results: pd.DataFrame  # columns: param1, param2, ..., score, train_score, test_score

    # 训练/测试结果
    train_score: float = 0.0
    test_score: float = 0.0

    # 过拟合分析
    overfitting_score: float = 0.0  # (train - test) / train
    is_overfitting: bool = False
    overfitting_threshold: float = 0.3  # 30% 差异视为过拟合

    # 参数稳定性
    param_stability: Dict[str, float] = field(default_factory=dict)
    is_stable: bool = True

    # 统计信息
    total_space_size: int = 0      # 原始参数空间大小
    evaluated_combinations: int = 0  # 实际评估的组合数
    successful_evaluations: int = 0  # 成功评估的次数

    # 元数据
    optimization_time: float = 0.0
    created_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        """计算过拟合分数"""
        if self.train_score != 0:
            self.overfitting_score = (self.train_score - self.test_score) / abs(self.train_score)
            self.is_overfitting = abs(self.overfitting_score) > self.overfitting_threshold
    
    def summary(self) -> str:
        """生成结果摘要"""
        lines = [
            "=" * 60,
            "优化结果摘要",
            "=" * 60,
            f"最优参数: {self.best_params}",
            f"最优得分 ({self.best_metric}): {self.best_score:.4f}",
            f"训练得分: {self.train_score:.4f}",
            f"测试得分: {self.test_score:.4f}",
            f"过拟合分数: {self.overfitting_score:.2%}",
            f"是否过拟合: {'是' if self.is_overfitting else '否'}",
            f"参数稳定性: {'稳定' if self.is_stable else '不稳定'}",
            f"原始参数空间: {self.total_space_size}",
            f"评估组合数: {self.evaluated_combinations}",
            f"成功评估数: {self.successful_evaluations}",
            f"优化耗时: {self.optimization_time:.2f} 秒",
            "=" * 60,
        ]
        return "\n".join(lines)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'best_params': self.best_params,
            'best_score': self.best_score,
            'best_metric': self.best_metric,
            'train_score': self.train_score,
            'test_score': self.test_score,
            'overfitting_score': self.overfitting_score,
            'is_overfitting': self.is_overfitting,
            'param_stability': self.param_stability,
            'is_stable': self.is_stable,
            'total_space_size': self.total_space_size,
            'evaluated_combinations': self.evaluated_combinations,
            'successful_evaluations': self.successful_evaluations,
            'optimization_time': self.optimization_time,
        }
