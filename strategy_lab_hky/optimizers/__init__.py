# -*- coding: utf-8 -*-
"""
参数优化框架

提供多种优化方法：
- GridSearchOptimizer: 网格搜索
- BayesianOptimizer: 贝叶斯优化（基于 TPE 或简单 GP）
"""

from .base import (
    OptimizationResult,
    ParameterSpace,
)
from .grid_search import GridSearchOptimizer
from .bayesian_opt import (
    BayesianOptimizer,
    OptunaBayesianOptimizer,
    SimpleBayesianOptimizer,
    ParameterSpace as BayesianParameterSpace,
    OptimizationResult as BayesianOptimizationResult,
    create_bayesian_optimizer,
    bayesian_optimize_strategy,
)

# 设置 BayesianOptimizer 为默认别名
BayesianOptimizer = OptunaBayesianOptimizer

__all__ = [
    # 基础类型
    'OptimizationResult',
    'ParameterSpace',
    # 网格搜索
    'GridSearchOptimizer',
    # 贝叶斯优化
    'BayesianOptimizer',
    'OptunaBayesianOptimizer',
    'SimpleBayesianOptimizer',
    'BayesianParameterSpace',
    'BayesianOptimizationResult',
    'create_bayesian_optimizer',
    'bayesian_optimize_strategy',
]

