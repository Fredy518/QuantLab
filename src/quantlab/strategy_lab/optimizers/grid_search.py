# -*- coding: utf-8 -*-
"""
网格搜索优化器（改进版）

支持：
- 可插拔的 Validator 接口
- 随机采样 (max_evals)
- 结果缓存
- seed 控制
- 详细结果输出（含成本敏感性/参数扰动）
"""

import time
import hashlib
import random
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
from itertools import product
import numpy as np
import pandas as pd

from .base import OptimizationResult, ParameterSpace
from ..validation.validators import ValidatorBase, HoldoutValidator, create_validator
from ..runner.utils import (
    run_cost_sensitivity,
    run_parameter_perturbation,
)


class GridSearchOptimizer:
    """网格搜索优化器（改进版）
    
    支持可插拔的验证器、随机采样、缓存等功能。
    
    Examples
    --------
    >>> from quantlab.strategy_lab.core import create_factory_from_indicator
    >>> from quantlab.strategy_lab.validation import create_validator
    >>> 
    >>> factory = create_factory_from_indicator('HS300_ERP')
    >>> 
    >>> optimizer = GridSearchOptimizer(
    ...     strategy_factory=factory.create,
    ...     param_grid={'buy_threshold': [0.0, 0.5, 1.0]},
    ...     validator=create_validator('walk_forward', n_splits=5),
    ...     seed=42,
    ... )
    >>> 
    >>> result = optimizer.optimize(price_data)
    >>> print(result.summary())
    """
    
    SUPPORTED_OBJECTIVES = [
        'sharpe_ratio',
        'total_return',
        'annual_return',
    ]
    
    def __init__(
        self,
        strategy_factory: Callable[[Dict[str, Any]], Any],
        param_grid: Dict[str, Union[np.ndarray, List, Any]],
        objective: str = 'sharpe_ratio',
        maximize: bool = True,
        validator: ValidatorBase = None,
        validation_method: str = 'holdout',
        validation_kwargs: Dict[str, Any] = None,
        max_evals: int = None,
        seed: int = None,
        use_cache: bool = True,
        verbose: int = 1,
        overfitting_threshold: float = 0.3,
        stability_threshold: float = 0.3,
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
        maximize : bool
            是否最大化目标
        validator : ValidatorBase, optional
            验证器实例（如果提供，忽略 validation_method）
        validation_method : str
            验证方式: 'holdout', 'walk_forward', 'kfold'
        validation_kwargs : Dict, optional
            传递给验证器的参数
        max_evals : int, optional
            最大评估次数（随机采样）
        seed : int, optional
            随机种子
        use_cache : bool
            是否缓存结果
        verbose : int
            日志级别
        overfitting_threshold : float
            过拟合阈值
        stability_threshold : float
            参数稳定性阈值
        """
        self.strategy_factory = strategy_factory
        self.param_grid = self._parse_param_grid(param_grid)
        self.objective = objective
        self.maximize = maximize
        self.max_evals = max_evals
        self.seed = seed
        self.use_cache = use_cache
        self.verbose = verbose
        self.overfitting_threshold = overfitting_threshold
        self.stability_threshold = stability_threshold
        
        # 设置随机种子
        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)

        # 创建验证器（传递 seed 确保复现性）
        if validator is not None:
            self.validator = validator
        else:
            validation_kwargs = validation_kwargs or {}
            validation_kwargs['overfitting_threshold'] = overfitting_threshold
            # 如果 validator 内部有随机性，也设置 seed
            if seed is not None:
                validation_kwargs.setdefault('seed', seed)
            self.validator = create_validator(validation_method, **validation_kwargs)
        
        # 缓存
        self._cache: Dict[str, Dict] = {}
        
        if objective not in self.SUPPORTED_OBJECTIVES:
            raise ValueError(f"不支持的优化目标: {objective}")
    
    def _parse_param_grid(self, param_grid: Dict) -> Dict[str, ParameterSpace]:
        parsed = {}
        for name, values in param_grid.items():
            if isinstance(values, ParameterSpace):
                parsed[name] = values
            else:
                parsed[name] = ParameterSpace(name=name, values=values)
        return parsed
    
    def _generate_param_combinations(self) -> List[Dict[str, Any]]:
        """生成参数组合（内存优化版本）

        如果设置了 max_evals，使用流式采样避免先生成全集再采样。
        """
        param_names = list(self.param_grid.keys())
        param_values = [list(self.param_grid[name]) for name in param_names]

        if self.max_evals is None:
            # 生成全集
            combinations = []
            for values in product(*param_values):
                combinations.append(dict(zip(param_names, values)))
        else:
            # 流式采样
            combinations = []
            full_size = np.prod([len(v) for v in param_values])

            if self.max_evals >= full_size:
                # 采样数大于等于全集，直接生成全集
                for values in product(*param_values):
                    combinations.append(dict(zip(param_names, values)))
            else:
                # 流式采样，避免内存爆炸
                sampled_indices = set()
                while len(combinations) < self.max_evals:
                    # 生成随机索引
                    idx_tuple = tuple(
                        random.randint(0, len(param_values[i]) - 1)
                        for i in range(len(param_names))
                    )

                    if idx_tuple not in sampled_indices:
                        sampled_indices.add(idx_tuple)
                        values = [param_values[i][idx] for i, idx in enumerate(idx_tuple)]
                        combinations.append(dict(zip(param_names, values)))

        return combinations
    
    def _get_cache_key(self, params: Dict[str, Any]) -> str:
        """生成缓存键"""
        # 将参数转换为可哈希的形式
        processed_params = {}
        for k, v in params.items():
            if isinstance(v, (list, np.ndarray)):
                # 将列表/数组转换为元组
                processed_params[k] = tuple(v) if isinstance(v, list) else tuple(v.tolist())
            else:
                processed_params[k] = v

        param_str = str(sorted(processed_params.items()))
        return hashlib.md5(param_str.encode()).hexdigest()
    
    def _is_better(self, score1: float, score2: float) -> bool:
        if self.maximize:
            return score1 > score2
        return score1 < score2
    
    def _analyze_param_stability(
        self,
        all_results: pd.DataFrame,
        best_params: Dict[str, Any],
    ) -> Tuple[Dict[str, float], bool]:
        """分析参数稳定性"""
        stability = {}
        is_stable = True
        
        if len(all_results) < 3:
            return stability, is_stable
        
        for param_name in self.param_grid.keys():
            if param_name not in all_results.columns:
                continue

            try:
                param_values = sorted(all_results[param_name].unique())
                if len(param_values) < 3:
                    stability[param_name] = 1.0
                    continue

                best_value = best_params.get(param_name)
                if best_value is None:
                    stability[param_name] = 1.0
                    continue

                best_idx = list(param_values).index(best_value)
            except (TypeError, ValueError):
                # 如果参数不可排序或找不到最佳值，跳过稳定性分析
                stability[param_name] = 1.0
                continue
            
            neighbor_scores = []
            for offset in [-1, 0, 1]:
                idx = best_idx + offset
                if 0 <= idx < len(param_values):
                    neighbor_value = param_values[idx]
                    neighbor_result = all_results[all_results[param_name] == neighbor_value]
                    if not neighbor_result.empty:
                        neighbor_scores.append(neighbor_result['score'].mean())
            
            if len(neighbor_scores) >= 2:
                cv = np.std(neighbor_scores) / (abs(np.mean(neighbor_scores)) + 1e-10)
                stability[param_name] = 1.0 - min(cv, 1.0)
                if cv > self.stability_threshold:
                    is_stable = False
            else:
                stability[param_name] = 1.0
        
        return stability, is_stable
    
    def optimize(
        self,
        price_data: pd.DataFrame = None,
        ts_code: str = '000300.SH',
        start_date: str = '2010-01-01',
        end_date: Optional[str] = None,
        data_dir: str = 'data',
        run_robustness: bool = True,
        cost_levels: List[float] = None,
        perturbation_samples: int = 20,
        **backtest_kwargs
    ) -> OptimizationResult:
        """执行优化
        
        Parameters
        ----------
        price_data : pd.DataFrame, optional
            价格数据
        ts_code : str
            标的代码
        start_date : str
            开始日期
        end_date : str, optional
            结束日期
        data_dir : str
            数据目录
        run_robustness : bool
            是否运行稳健性测试（成本敏感性、参数扰动）
        cost_levels : List[float], optional
            成本水平列表
        perturbation_samples : int
            参数扰动采样次数
        **backtest_kwargs
            回测参数
        
        Returns
        -------
        OptimizationResult
        """
        start_time = time.time()
        
        # 加载数据
        if price_data is None:
            from ..runners.run_single import load_price_data
            price_data = load_price_data(ts_code, start_date, end_date, data_dir)
        
        # 生成参数组合
        combinations = self._generate_param_combinations()
        total_combinations = len(combinations)
        full_space_size = np.prod([len(self.param_grid[name]) for name in self.param_grid])

        if self.verbose >= 1:
            print(f"网格搜索优化")
            print(f"原始参数空间: {full_space_size} 个组合")
            if self.max_evals:
                print(f"随机采样: {total_combinations} 个（从 {full_space_size} 个中采样）")
            else:
                print(f"评估组合: {total_combinations} 个")
            print(f"验证方式: {type(self.validator).__name__}")
            print(f"优化目标: {self.objective}")
            if self.seed is not None:
                print(f"随机种子: {self.seed}")
            print("-" * 60)
        
        # 遍历参数组合
        results = []
        best_params = None
        best_score = -np.inf if self.maximize else np.inf
        best_train_score = 0.0
        best_test_score = 0.0
        
        for i, params in enumerate(combinations):
            if self.verbose >= 1:
                progress = (i + 1) / total_combinations * 100
                print(f"\r优化进度: {progress:.1f}% ({i+1}/{total_combinations})", end='', flush=True)
            
            # 检查缓存
            cache_key = self._get_cache_key(params)
            if self.use_cache and cache_key in self._cache:
                cached = self._cache[cache_key]
                train_score = cached['train_score']
                test_score = cached['test_score']
                score = test_score
            else:
                try:
                    # 使用验证器评估
                    validation_result = self.validator.validate(
                        strategy_factory=self.strategy_factory,
                        params=params,
                        price_data=price_data,
                        objective=self.objective,
                        **backtest_kwargs
                    )
                    
                    train_score = validation_result.avg_train_score
                    test_score = validation_result.avg_test_score
                    score = test_score
                    
                    # 缓存结果
                    if self.use_cache:
                        self._cache[cache_key] = {
                            'train_score': train_score,
                            'test_score': test_score,
                        }
                    
                except Exception as e:
                    if self.verbose >= 2:
                        print(f"\n评估失败: {params}, 错误: {e}")
                    train_score = -999.0 if self.maximize else 999.0
                    test_score = -999.0 if self.maximize else 999.0
                    score = test_score
            
            # 记录结果
            result_row = {
                **params,
                'score': score,
                'train_score': train_score,
                'test_score': test_score,
            }
            results.append(result_row)
            
            # 更新最优
            if self._is_better(score, best_score):
                best_score = score
                best_params = params.copy()
                best_train_score = train_score
                best_test_score = test_score
        
        if self.verbose >= 1:
            print()
        
        # 构建结果 DataFrame
        all_results = pd.DataFrame(results)
        
        # 分析参数稳定性
        param_stability, is_stable = self._analyze_param_stability(all_results, best_params)
        
        # 详细结果
        details = {}
        
        # 运行稳健性测试
        if run_robustness and best_params is not None:
            if self.verbose >= 1:
                print("运行稳健性测试...")
            
            # 成本敏感性
            try:
                best_strategy = self.strategy_factory(best_params)
                cost_sensitivity = run_cost_sensitivity(
                    strategy=best_strategy,
                    price_data=price_data,
                    cost_levels=cost_levels,
                    start_date=start_date,
                    end_date=end_date,
                )
                details['cost_sensitivity'] = cost_sensitivity
            except Exception as e:
                if self.verbose >= 2:
                    print(f"成本敏感性测试失败: {e}")
            
            # 参数扰动
            try:
                perturbation_returns = run_parameter_perturbation(
                    strategy_factory=self.strategy_factory,
                    base_params=best_params,
                    perturbation_pct=0.1,
                    n_samples=perturbation_samples,
                    price_data=price_data,
                    start_date=start_date,
                    end_date=end_date,
                )
                if perturbation_returns:
                    details['perturbation'] = {
                        'mean': np.mean(perturbation_returns),
                        'std': np.std(perturbation_returns),
                        'min': np.min(perturbation_returns),
                        'max': np.max(perturbation_returns),
                    }
            except Exception as e:
                if self.verbose >= 2:
                    print(f"参数扰动测试失败: {e}")
        
        end_time = time.time()
        
        # 计算成功评估数
        successful_evaluations = len(all_results.dropna(subset=['score']))

        # 构建结果
        result = OptimizationResult(
            best_params=best_params,
            best_score=best_score,
            best_metric=self.objective,
            all_results=all_results,
            train_score=best_train_score,
            test_score=best_test_score,
            overfitting_threshold=self.overfitting_threshold,
            param_stability=param_stability,
            is_stable=is_stable,
            total_space_size=int(full_space_size),
            evaluated_combinations=total_combinations,
            successful_evaluations=successful_evaluations,
            optimization_time=end_time - start_time,
        )
        
        # 添加详细结果
        result.details = details
        
        if self.verbose >= 1:
            print(result.summary())
            
            if details.get('cost_sensitivity'):
                print("\n成本敏感性:")
                for cost, ret in sorted(details['cost_sensitivity'].items()):
                    print(f"  成本 {cost*100:.2f}%: {ret:.2f}%")
            
            if details.get('perturbation'):
                p = details['perturbation']
                print(f"\n参数扰动 (±10%):")
                print(f"  均值: {p['mean']:.2f}%, 标准差: {p['std']:.2f}%")
                print(f"  范围: [{p['min']:.2f}%, {p['max']:.2f}%]")
        
        return result
    
    def clear_cache(self):
        """清除缓存"""
        self._cache.clear()
    
    def plot_param_heatmap(
        self,
        result: OptimizationResult,
        param1: str,
        param2: str,
        metric: str = 'score',
        figsize: Tuple[int, int] = (10, 8),
    ):
        """绘制参数热力图"""
        try:
            import matplotlib.pyplot as plt
            import seaborn as sns
        except ImportError:
            print("需要安装 matplotlib 和 seaborn")
            return
        
        df = result.all_results
        
        if param1 not in df.columns or param2 not in df.columns:
            print(f"参数 {param1} 或 {param2} 不在结果中")
            return
        
        pivot = df.pivot_table(values=metric, index=param1, columns=param2, aggfunc='mean')
        
        fig, ax = plt.subplots(figsize=figsize)
        sns.heatmap(pivot, annot=True, fmt='.3f', cmap='RdYlGn', ax=ax)
        ax.set_title(f'参数热力图: {metric}')
        plt.tight_layout()
        plt.show()
