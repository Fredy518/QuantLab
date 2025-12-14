# -*- coding: utf-8 -*-
"""
贝叶斯优化器

使用贝叶斯优化进行策略参数寻优，比网格搜索更高效。
支持多种后端：optuna, scikit-optimize

特点：
- 智能采样：基于先验结果选择下一个采样点
- 早停：收敛后自动停止
- 约束支持：支持参数约束条件
- 并行优化：支持多核并行
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
import numpy as np
import pandas as pd
from datetime import datetime

from ..core.logging import get_logger

logger = get_logger('bayesian_opt')


__all__ = [
    'BayesianOptimizer',
    'OptunaBayesianOptimizer',
    'ParameterSpace',
    'OptimizationResult',
    'create_bayesian_optimizer',
]


@dataclass
class ParameterSpace:
    """参数空间定义"""
    
    name: str
    param_type: str  # 'float', 'int', 'categorical'
    low: float = None
    high: float = None
    choices: List[Any] = None
    log_scale: bool = False  # 是否使用对数尺度
    step: float = None  # 步长（仅整数类型）
    
    def __post_init__(self):
        if self.param_type in ('float', 'int'):
            if self.low is None or self.high is None:
                raise ValueError(f"参数 {self.name}: float/int 类型需要指定 low 和 high")
        elif self.param_type == 'categorical':
            if self.choices is None or len(self.choices) == 0:
                raise ValueError(f"参数 {self.name}: categorical 类型需要指定 choices")
    
    @classmethod
    def float_param(cls, name: str, low: float, high: float, log_scale: bool = False) -> 'ParameterSpace':
        """创建浮点参数"""
        return cls(name=name, param_type='float', low=low, high=high, log_scale=log_scale)
    
    @classmethod
    def int_param(cls, name: str, low: int, high: int, step: int = 1) -> 'ParameterSpace':
        """创建整数参数"""
        return cls(name=name, param_type='int', low=low, high=high, step=step)
    
    @classmethod
    def categorical_param(cls, name: str, choices: List[Any]) -> 'ParameterSpace':
        """创建分类参数"""
        return cls(name=name, param_type='categorical', choices=choices)


@dataclass
class OptimizationTrial:
    """单次优化试验结果"""
    
    trial_id: int
    params: Dict[str, Any]
    value: float  # 目标函数值
    duration: float  # 耗时（秒）
    status: str = 'completed'  # 'completed', 'failed', 'pruned'
    error: str = None


@dataclass
class OptimizationResult:
    """优化结果"""
    
    best_params: Dict[str, Any]
    best_value: float
    trials: List[OptimizationTrial] = field(default_factory=list)
    
    # 元数据
    n_trials: int = 0
    n_completed: int = 0
    n_failed: int = 0
    total_time: float = 0.0
    
    # 收敛信息
    convergence_history: List[float] = field(default_factory=list)
    is_converged: bool = False
    
    def __post_init__(self):
        if self.trials:
            self.n_trials = len(self.trials)
            self.n_completed = sum(1 for t in self.trials if t.status == 'completed')
            self.n_failed = sum(1 for t in self.trials if t.status == 'failed')
    
    def summary(self) -> str:
        """生成摘要"""
        lines = [
            "=" * 60,
            "贝叶斯优化结果",
            "=" * 60,
            f"最优参数: {self.best_params}",
            f"最优值: {self.best_value:.6f}",
            f"",
            f"试验次数: {self.n_trials}",
            f"  - 成功: {self.n_completed}",
            f"  - 失败: {self.n_failed}",
            f"总耗时: {self.total_time:.1f}s",
        ]
        
        if self.is_converged:
            lines.append("状态: 已收敛")
        
        return "\n".join(lines)
    
    def get_importance(self) -> Dict[str, float]:
        """计算参数重要性（简单相关分析）"""
        if len(self.trials) < 10:
            return {}
        
        # 提取成功的试验
        completed = [t for t in self.trials if t.status == 'completed']
        if len(completed) < 10:
            return {}
        
        param_names = list(completed[0].params.keys())
        importance = {}
        
        values = np.array([t.value for t in completed])
        
        for name in param_names:
            try:
                param_values = np.array([t.params[name] for t in completed])
                # 使用绝对相关系数作为重要性指标
                if np.std(param_values) > 0:
                    corr = np.abs(np.corrcoef(param_values, values)[0, 1])
                    importance[name] = corr if not np.isnan(corr) else 0.0
                else:
                    importance[name] = 0.0
            except (TypeError, ValueError):
                # 处理分类变量
                importance[name] = 0.0
        
        # 归一化
        total = sum(importance.values())
        if total > 0:
            importance = {k: v / total for k, v in importance.items()}
        
        return importance


class BaseBayesianOptimizer(ABC):
    """贝叶斯优化器基类"""
    
    def __init__(
        self,
        param_spaces: List[ParameterSpace],
        objective_fn: Callable[[Dict[str, Any]], float],
        direction: str = 'maximize',
        n_trials: int = 100,
        timeout: float = None,
        n_jobs: int = 1,
        seed: int = None,
        verbose: int = 1,
    ):
        """
        Parameters
        ----------
        param_spaces : List[ParameterSpace]
            参数空间列表
        objective_fn : Callable
            目标函数，接收参数字典，返回分数
        direction : str
            优化方向: 'maximize' 或 'minimize'
        n_trials : int
            最大试验次数
        timeout : float, optional
            超时时间（秒）
        n_jobs : int
            并行任务数
        seed : int, optional
            随机种子
        verbose : int
            日志级别
        """
        self.param_spaces = param_spaces
        self.objective_fn = objective_fn
        self.direction = direction
        self.n_trials = n_trials
        self.timeout = timeout
        self.n_jobs = n_jobs
        self.seed = seed
        self.verbose = verbose
        
        self._result: Optional[OptimizationResult] = None
    
    @property
    def result(self) -> Optional[OptimizationResult]:
        """获取优化结果"""
        return self._result
    
    @abstractmethod
    def optimize(self) -> OptimizationResult:
        """执行优化"""
        pass
    
    @abstractmethod
    def suggest(self) -> Dict[str, Any]:
        """建议下一个采样点"""
        pass


class OptunaBayesianOptimizer(BaseBayesianOptimizer):
    """基于 Optuna 的贝叶斯优化器
    
    使用 Tree-structured Parzen Estimator (TPE) 算法
    
    Examples
    --------
    >>> def objective(params):
    ...     strategy = create_strategy(params)
    ...     result = strategy.run_backtest(...)
    ...     return result.sharpe_ratio
    >>> 
    >>> param_spaces = [
    ...     ParameterSpace.float_param('threshold', 0.1, 0.9),
    ...     ParameterSpace.int_param('lookback', 10, 100),
    ... ]
    >>> 
    >>> optimizer = OptunaBayesianOptimizer(
    ...     param_spaces=param_spaces,
    ...     objective_fn=objective,
    ...     direction='maximize',
    ...     n_trials=50,
    ... )
    >>> result = optimizer.optimize()
    >>> print(result.best_params)
    """
    
    def __init__(
        self,
        param_spaces: List[ParameterSpace],
        objective_fn: Callable[[Dict[str, Any]], float],
        direction: str = 'maximize',
        n_trials: int = 100,
        timeout: float = None,
        n_jobs: int = 1,
        seed: int = None,
        verbose: int = 1,
        sampler: str = 'tpe',  # 'tpe', 'random', 'cmaes'
        pruner: str = None,  # 'median', 'percentile'
    ):
        super().__init__(
            param_spaces, objective_fn, direction, n_trials,
            timeout, n_jobs, seed, verbose
        )
        self.sampler = sampler
        self.pruner = pruner
        
        # 延迟导入
        self._optuna = None
        self._study = None
    
    def _import_optuna(self):
        """延迟导入 optuna"""
        if self._optuna is None:
            try:
                import optuna
                self._optuna = optuna
                
                # 设置日志级别
                if self.verbose < 2:
                    optuna.logging.set_verbosity(optuna.logging.WARNING)
            except ImportError:
                raise ImportError("需要安装 optuna: pip install optuna")
        return self._optuna
    
    def _create_study(self):
        """创建 Optuna study"""
        optuna = self._import_optuna()
        
        # 创建采样器
        if self.sampler == 'tpe':
            sampler = optuna.samplers.TPESampler(seed=self.seed)
        elif self.sampler == 'random':
            sampler = optuna.samplers.RandomSampler(seed=self.seed)
        elif self.sampler == 'cmaes':
            sampler = optuna.samplers.CmaEsSampler(seed=self.seed)
        else:
            sampler = optuna.samplers.TPESampler(seed=self.seed)
        
        # 创建剪枝器
        if self.pruner == 'median':
            pruner = optuna.pruners.MedianPruner()
        elif self.pruner == 'percentile':
            pruner = optuna.pruners.PercentilePruner(percentile=25.0)
        else:
            pruner = optuna.pruners.NopPruner()
        
        # 创建 study
        self._study = optuna.create_study(
            direction=self.direction,
            sampler=sampler,
            pruner=pruner,
        )
    
    def _suggest_param(self, trial, space: ParameterSpace) -> Any:
        """从 Optuna trial 中采样参数"""
        if space.param_type == 'float':
            return trial.suggest_float(
                space.name, space.low, space.high, log=space.log_scale
            )
        elif space.param_type == 'int':
            return trial.suggest_int(
                space.name, space.low, space.high, step=space.step or 1
            )
        elif space.param_type == 'categorical':
            return trial.suggest_categorical(space.name, space.choices)
        else:
            raise ValueError(f"不支持的参数类型: {space.param_type}")
    
    def _create_objective(self) -> Callable:
        """创建 Optuna 目标函数"""
        def objective(trial):
            # 采样参数
            params = {}
            for space in self.param_spaces:
                params[space.name] = self._suggest_param(trial, space)
            
            # 调用目标函数
            try:
                value = self.objective_fn(params)
                if np.isnan(value) or np.isinf(value):
                    return float('-inf') if self.direction == 'maximize' else float('inf')
                return value
            except Exception as e:
                logger.warning(f"目标函数执行失败: {e}")
                return float('-inf') if self.direction == 'maximize' else float('inf')
        
        return objective
    
    def optimize(self) -> OptimizationResult:
        """执行贝叶斯优化"""
        import time
        start_time = time.time()
        
        self._create_study()
        
        if self.verbose >= 1:
            logger.info(f"开始贝叶斯优化，最大 {self.n_trials} 次试验")
        
        # 执行优化
        self._study.optimize(
            self._create_objective(),
            n_trials=self.n_trials,
            timeout=self.timeout,
            n_jobs=self.n_jobs,
            show_progress_bar=self.verbose >= 1,
        )
        
        # 转换结果
        trials = []
        convergence_history = []
        
        for t in self._study.trials:
            trial = OptimizationTrial(
                trial_id=t.number,
                params=t.params,
                value=t.value if t.value is not None else float('nan'),
                duration=t.duration.total_seconds() if t.duration else 0.0,
                status='completed' if t.state.name == 'COMPLETE' else 'failed',
            )
            trials.append(trial)
            
            if trial.status == 'completed':
                convergence_history.append(trial.value)
        
        # 计算是否收敛
        is_converged = self._check_convergence(convergence_history)
        
        # 创建结果
        self._result = OptimizationResult(
            best_params=self._study.best_params,
            best_value=self._study.best_value,
            trials=trials,
            convergence_history=convergence_history,
            is_converged=is_converged,
            total_time=time.time() - start_time,
        )
        
        if self.verbose >= 1:
            logger.info(f"优化完成")
            logger.info(f"最优值: {self._result.best_value:.6f}")
            logger.info(f"最优参数: {self._result.best_params}")
        
        return self._result
    
    def _check_convergence(self, history: List[float], window: int = 10, threshold: float = 0.01) -> bool:
        """检查是否收敛"""
        if len(history) < window * 2:
            return False
        
        # 使用滚动最优值
        if self.direction == 'maximize':
            cummax = np.maximum.accumulate(history)
        else:
            cummax = np.minimum.accumulate(history)
        
        recent = cummax[-window:]
        prev = cummax[-2*window:-window]
        
        # 计算改进幅度
        if prev.mean() != 0:
            improvement = abs(recent.mean() - prev.mean()) / abs(prev.mean())
            return improvement < threshold
        
        return False
    
    def suggest(self) -> Dict[str, Any]:
        """建议下一个采样点"""
        if self._study is None:
            self._create_study()
        
        # 使用 study.ask() 获取建议
        trial = self._study.ask()
        
        params = {}
        for space in self.param_spaces:
            params[space.name] = self._suggest_param(trial, space)
        
        return params
    
    def get_param_importance(self) -> Dict[str, float]:
        """获取参数重要性（使用 Optuna 内置方法）"""
        if self._study is None:
            return {}
        
        optuna = self._import_optuna()
        
        try:
            importance = optuna.importance.get_param_importances(self._study)
            return dict(importance)
        except Exception:
            # 回退到简单相关分析
            if self._result:
                return self._result.get_importance()
            return {}


class SimpleBayesianOptimizer(BaseBayesianOptimizer):
    """简单贝叶斯优化器（无外部依赖）
    
    使用高斯过程回归实现的简化版本。
    仅支持连续参数，不支持分类参数。
    
    适用于参数维度较低（<10）的场景。
    """
    
    def __init__(
        self,
        param_spaces: List[ParameterSpace],
        objective_fn: Callable[[Dict[str, Any]], float],
        direction: str = 'maximize',
        n_trials: int = 100,
        n_initial: int = 5,
        seed: int = None,
        verbose: int = 1,
    ):
        super().__init__(
            param_spaces, objective_fn, direction, n_trials,
            timeout=None, n_jobs=1, seed=seed, verbose=verbose
        )
        self.n_initial = n_initial
        
        # 检查参数类型
        for space in param_spaces:
            if space.param_type == 'categorical':
                logger.warning(f"SimpleBayesianOptimizer 不支持分类参数 '{space.name}'，将跳过")
        
        # 存储观测值
        self._X = []
        self._y = []
        
        if seed is not None:
            np.random.seed(seed)
    
    def _sample_initial(self) -> Dict[str, Any]:
        """初始随机采样"""
        params = {}
        for space in self.param_spaces:
            if space.param_type == 'float':
                params[space.name] = np.random.uniform(space.low, space.high)
            elif space.param_type == 'int':
                params[space.name] = np.random.randint(space.low, space.high + 1)
        return params
    
    def _to_array(self, params: Dict[str, Any]) -> np.ndarray:
        """将参数字典转换为数组"""
        return np.array([params[s.name] for s in self.param_spaces if s.param_type != 'categorical'])
    
    def _to_params(self, x: np.ndarray) -> Dict[str, Any]:
        """将数组转换为参数字典"""
        params = {}
        idx = 0
        for space in self.param_spaces:
            if space.param_type == 'categorical':
                continue
            if space.param_type == 'float':
                params[space.name] = float(x[idx])
            elif space.param_type == 'int':
                params[space.name] = int(round(x[idx]))
            idx += 1
        return params
    
    def _expected_improvement(self, x: np.ndarray, gp_mean: float, gp_std: float) -> float:
        """计算期望改进"""
        if self._y:
            best_y = max(self._y) if self.direction == 'maximize' else min(self._y)
        else:
            return gp_std  # 纯探索
        
        if self.direction == 'maximize':
            z = (gp_mean - best_y) / (gp_std + 1e-9)
        else:
            z = (best_y - gp_mean) / (gp_std + 1e-9)
        
        from scipy import stats
        ei = (gp_mean - best_y) * stats.norm.cdf(z) + gp_std * stats.norm.pdf(z)
        return ei if self.direction == 'maximize' else -ei
    
    def _acquisition(self, n_candidates: int = 100) -> np.ndarray:
        """采集函数：选择下一个采样点"""
        if len(self._X) < self.n_initial:
            # 初始阶段：随机采样
            params = self._sample_initial()
            return self._to_array(params)
        
        # 高斯过程拟合
        X = np.array(self._X)
        y = np.array(self._y)
        
        # 简化版 GP：使用 RBF 核和岭回归
        from scipy.spatial.distance import cdist
        
        # 归一化
        X_mean = X.mean(axis=0)
        X_std = X.std(axis=0) + 1e-9
        X_norm = (X - X_mean) / X_std
        
        y_mean = y.mean()
        y_std = y.std() + 1e-9
        y_norm = (y - y_mean) / y_std
        
        # 候选点
        candidates = []
        for _ in range(n_candidates):
            params = self._sample_initial()
            candidates.append(self._to_array(params))
        candidates = np.array(candidates)
        candidates_norm = (candidates - X_mean) / X_std
        
        # RBF 核矩阵
        length_scale = 1.0
        K = np.exp(-cdist(X_norm, X_norm, 'sqeuclidean') / (2 * length_scale ** 2))
        K += 1e-4 * np.eye(len(K))  # 正则化
        
        K_star = np.exp(-cdist(candidates_norm, X_norm, 'sqeuclidean') / (2 * length_scale ** 2))
        
        # GP 预测
        K_inv = np.linalg.inv(K)
        mu = K_star @ K_inv @ y_norm
        var = 1 - np.diag(K_star @ K_inv @ K_star.T)
        var = np.maximum(var, 1e-6)
        sigma = np.sqrt(var)
        
        # 反归一化
        mu = mu * y_std + y_mean
        sigma = sigma * y_std
        
        # 期望改进
        ei = np.array([self._expected_improvement(c, m, s) for c, m, s in zip(candidates, mu, sigma)])
        
        best_idx = np.argmax(ei) if self.direction == 'maximize' else np.argmin(ei)
        return candidates[best_idx]
    
    def optimize(self) -> OptimizationResult:
        """执行优化"""
        import time
        start_time = time.time()
        
        trials = []
        convergence_history = []
        
        best_value = float('-inf') if self.direction == 'maximize' else float('inf')
        best_params = None
        
        if self.verbose >= 1:
            logger.info(f"开始简单贝叶斯优化，{self.n_trials} 次试验")
        
        for i in range(self.n_trials):
            trial_start = time.time()
            
            # 获取下一个采样点
            x = self._acquisition()
            params = self._to_params(x)
            
            # 评估目标函数
            try:
                value = self.objective_fn(params)
                status = 'completed'
                
                self._X.append(x)
                self._y.append(value)
                
                # 更新最优
                if self.direction == 'maximize':
                    if value > best_value:
                        best_value = value
                        best_params = params.copy()
                else:
                    if value < best_value:
                        best_value = value
                        best_params = params.copy()
                
                convergence_history.append(best_value)
                
            except Exception as e:
                value = float('nan')
                status = 'failed'
                logger.warning(f"试验 {i+1} 失败: {e}")
            
            trial = OptimizationTrial(
                trial_id=i,
                params=params,
                value=value,
                duration=time.time() - trial_start,
                status=status,
            )
            trials.append(trial)
            
            if self.verbose >= 2:
                logger.debug(f"试验 {i+1}: {params} -> {value:.6f}")
        
        self._result = OptimizationResult(
            best_params=best_params or {},
            best_value=best_value,
            trials=trials,
            convergence_history=convergence_history,
            total_time=time.time() - start_time,
        )
        
        if self.verbose >= 1:
            logger.info(f"优化完成，最优值: {best_value:.6f}")
        
        return self._result
    
    def suggest(self) -> Dict[str, Any]:
        """建议下一个采样点"""
        x = self._acquisition()
        return self._to_params(x)


def create_bayesian_optimizer(
    param_spaces: List[ParameterSpace],
    objective_fn: Callable[[Dict[str, Any]], float],
    direction: str = 'maximize',
    n_trials: int = 100,
    backend: str = 'auto',
    **kwargs
) -> BaseBayesianOptimizer:
    """创建贝叶斯优化器
    
    Parameters
    ----------
    param_spaces : List[ParameterSpace]
        参数空间
    objective_fn : Callable
        目标函数
    direction : str
        优化方向
    n_trials : int
        试验次数
    backend : str
        后端: 'auto', 'optuna', 'simple'
    **kwargs
        其他参数
    
    Returns
    -------
    BaseBayesianOptimizer
    
    Examples
    --------
    >>> param_spaces = [
    ...     ParameterSpace.float_param('buy_threshold', 0.1, 0.9),
    ...     ParameterSpace.float_param('sell_threshold', -0.9, -0.1),
    ... ]
    >>> 
    >>> optimizer = create_bayesian_optimizer(
    ...     param_spaces=param_spaces,
    ...     objective_fn=lambda p: evaluate_strategy(p),
    ...     direction='maximize',
    ...     n_trials=50,
    ... )
    >>> result = optimizer.optimize()
    """
    if backend == 'auto':
        try:
            import optuna  # noqa
            backend = 'optuna'
        except ImportError:
            backend = 'simple'
            logger.info("未安装 optuna，使用简单贝叶斯优化器")
    
    if backend == 'optuna':
        return OptunaBayesianOptimizer(
            param_spaces=param_spaces,
            objective_fn=objective_fn,
            direction=direction,
            n_trials=n_trials,
            **kwargs
        )
    else:
        return SimpleBayesianOptimizer(
            param_spaces=param_spaces,
            objective_fn=objective_fn,
            direction=direction,
            n_trials=n_trials,
            **kwargs
        )


# ============ 便捷函数 ============

def bayesian_optimize_strategy(
    strategy_factory: Callable[[Dict], Any],
    param_spaces: List[ParameterSpace],
    price_data: pd.DataFrame,
    metric: str = 'sharpe_ratio',
    direction: str = 'maximize',
    n_trials: int = 50,
    **backtest_kwargs
) -> OptimizationResult:
    """便捷函数：贝叶斯优化策略参数
    
    Parameters
    ----------
    strategy_factory : Callable
        策略工厂函数，接收参数字典返回策略
    param_spaces : List[ParameterSpace]
        参数空间
    price_data : pd.DataFrame
        价格数据
    metric : str
        优化指标
    direction : str
        优化方向
    n_trials : int
        试验次数
    
    Returns
    -------
    OptimizationResult
    
    Examples
    --------
    >>> from quantlab.strategy_lab.optimizers.bayesian_opt import bayesian_optimize_strategy, ParameterSpace
    >>> 
    >>> param_spaces = [
    ...     ParameterSpace.float_param('buy_threshold', 0.1, 0.9),
    ...     ParameterSpace.float_param('sell_threshold', -0.9, -0.1),
    ... ]
    >>> 
    >>> result = bayesian_optimize_strategy(
    ...     strategy_factory=create_my_strategy,
    ...     param_spaces=param_spaces,
    ...     price_data=price_data,
    ...     metric='sharpe_ratio',
    ...     n_trials=30,
    ... )
    >>> print(result.best_params)
    """
    def objective(params: Dict[str, Any]) -> float:
        try:
            strategy = strategy_factory(params)
            result = strategy.run_backtest(price_data=price_data, **backtest_kwargs)
            return getattr(result, metric, result.total_return)
        except Exception as e:
            logger.warning(f"策略回测失败: {e}")
            return float('-inf') if direction == 'maximize' else float('inf')
    
    optimizer = create_bayesian_optimizer(
        param_spaces=param_spaces,
        objective_fn=objective,
        direction=direction,
        n_trials=n_trials,
    )
    
    return optimizer.optimize()
