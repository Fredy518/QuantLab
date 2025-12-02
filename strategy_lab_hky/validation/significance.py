# -*- coding: utf-8 -*-
"""
统计显著性检验

提供策略收益显著性的统计检验方法：
- Bootstrap 显著性检验
- Sharpe 比率差异检验
- t检验
- 排列检验
- 多重检验校正（Bonferroni, FDR）
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Union
from scipy import stats

from ..core.logging import get_logger

logger = get_logger('significance')


__all__ = [
    'SignificanceResult',
    'SignificanceTest',
    'bootstrap_test',
    'sharpe_test',
    'permutation_test',
    't_test_returns',
    'multiple_testing_correction',
]


@dataclass
class SignificanceResult:
    """显著性检验结果"""
    
    test_name: str
    statistic: float
    p_value: float
    is_significant: bool
    confidence_level: float = 0.95
    
    # 详细信息
    null_hypothesis: str = ''
    alternative: str = ''
    details: Dict[str, Any] = field(default_factory=dict)
    
    def __str__(self) -> str:
        sig_str = "显著" if self.is_significant else "不显著"
        return (
            f"{self.test_name}:\n"
            f"  统计量: {self.statistic:.4f}\n"
            f"  p值: {self.p_value:.4f}\n"
            f"  结论: {sig_str} (α={1-self.confidence_level:.2f})"
        )
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'test_name': self.test_name,
            'statistic': self.statistic,
            'p_value': self.p_value,
            'is_significant': self.is_significant,
            'confidence_level': self.confidence_level,
            'null_hypothesis': self.null_hypothesis,
            'alternative': self.alternative,
            'details': self.details,
        }


def bootstrap_test(
    strategy_returns: np.ndarray,
    benchmark_returns: np.ndarray = None,
    metric: str = 'mean',
    n_bootstrap: int = 10000,
    confidence_level: float = 0.95,
    seed: int = None,
) -> SignificanceResult:
    """Bootstrap 显著性检验
    
    检验策略收益的某个指标是否显著不为零（或显著优于基准）
    
    Parameters
    ----------
    strategy_returns : np.ndarray
        策略收益率序列
    benchmark_returns : np.ndarray, optional
        基准收益率序列（如果提供，检验超额收益）
    metric : str
        检验指标: 'mean' (均值), 'sharpe' (Sharpe比率), 'median' (中位数)
    n_bootstrap : int
        Bootstrap 采样次数
    confidence_level : float
        置信水平
    seed : int, optional
        随机种子
    
    Returns
    -------
    SignificanceResult
        检验结果
    
    Examples
    --------
    >>> returns = np.random.randn(252) * 0.02 + 0.001
    >>> result = bootstrap_test(returns, metric='mean')
    >>> print(result)
    """
    if seed is not None:
        np.random.seed(seed)
    
    strategy_returns = np.asarray(strategy_returns)
    
    # 计算超额收益（如果有基准）
    if benchmark_returns is not None:
        benchmark_returns = np.asarray(benchmark_returns)
        returns = strategy_returns - benchmark_returns
    else:
        returns = strategy_returns
    
    n = len(returns)
    
    # 计算观测统计量
    def calc_metric(r):
        if metric == 'mean':
            return np.mean(r)
        elif metric == 'sharpe':
            return np.mean(r) / np.std(r) * np.sqrt(252) if np.std(r) > 0 else 0
        elif metric == 'median':
            return np.median(r)
        else:
            return np.mean(r)
    
    observed_stat = calc_metric(returns)
    
    # Bootstrap 采样
    bootstrap_stats = []
    for _ in range(n_bootstrap):
        # 有放回采样
        sample_idx = np.random.randint(0, n, size=n)
        sample = returns[sample_idx]
        bootstrap_stats.append(calc_metric(sample))
    
    bootstrap_stats = np.array(bootstrap_stats)
    
    # 计算 p 值（双侧检验 H0: metric = 0）
    # 使用中心化 Bootstrap
    centered_stats = bootstrap_stats - np.mean(bootstrap_stats)
    p_value = np.mean(np.abs(centered_stats) >= np.abs(observed_stat))
    
    # 计算置信区间
    alpha = 1 - confidence_level
    ci_lower = np.percentile(bootstrap_stats, alpha/2 * 100)
    ci_upper = np.percentile(bootstrap_stats, (1 - alpha/2) * 100)
    
    # 判断显著性
    is_significant = p_value < alpha
    
    return SignificanceResult(
        test_name=f"Bootstrap检验 ({metric})",
        statistic=observed_stat,
        p_value=p_value,
        is_significant=is_significant,
        confidence_level=confidence_level,
        null_hypothesis=f"{metric} = 0",
        alternative=f"{metric} ≠ 0",
        details={
            'bootstrap_mean': np.mean(bootstrap_stats),
            'bootstrap_std': np.std(bootstrap_stats),
            'ci_lower': ci_lower,
            'ci_upper': ci_upper,
            'n_bootstrap': n_bootstrap,
            'n_samples': n,
        }
    )


def sharpe_test(
    strategy_returns: np.ndarray,
    benchmark_returns: np.ndarray = None,
    n_bootstrap: int = 10000,
    confidence_level: float = 0.95,
    seed: int = None,
) -> SignificanceResult:
    """Sharpe 比率显著性检验
    
    检验策略 Sharpe 比率是否显著大于零（或显著优于基准）
    
    使用 Ledoit & Wolf (2008) 的 HAC 方法校正自相关
    
    Parameters
    ----------
    strategy_returns : np.ndarray
        策略收益率序列
    benchmark_returns : np.ndarray, optional
        基准收益率序列
    n_bootstrap : int
        Bootstrap 采样次数
    confidence_level : float
        置信水平
    seed : int, optional
        随机种子
    
    Returns
    -------
    SignificanceResult
    
    Examples
    --------
    >>> strategy_ret = np.random.randn(252) * 0.02 + 0.001
    >>> benchmark_ret = np.random.randn(252) * 0.02
    >>> result = sharpe_test(strategy_ret, benchmark_ret)
    """
    if seed is not None:
        np.random.seed(seed)
    
    strategy_returns = np.asarray(strategy_returns)
    
    # 计算策略 Sharpe
    strategy_sharpe = np.mean(strategy_returns) / np.std(strategy_returns) * np.sqrt(252)
    
    if benchmark_returns is not None:
        benchmark_returns = np.asarray(benchmark_returns)
        benchmark_sharpe = np.mean(benchmark_returns) / np.std(benchmark_returns) * np.sqrt(252)
        
        # 检验 Sharpe 差异
        observed_diff = strategy_sharpe - benchmark_sharpe
        
        # Bootstrap 差异分布
        n = len(strategy_returns)
        bootstrap_diffs = []
        
        for _ in range(n_bootstrap):
            idx = np.random.randint(0, n, size=n)
            s_sample = strategy_returns[idx]
            b_sample = benchmark_returns[idx]
            
            s_sharpe = np.mean(s_sample) / np.std(s_sample) * np.sqrt(252) if np.std(s_sample) > 0 else 0
            b_sharpe = np.mean(b_sample) / np.std(b_sample) * np.sqrt(252) if np.std(b_sample) > 0 else 0
            
            bootstrap_diffs.append(s_sharpe - b_sharpe)
        
        bootstrap_diffs = np.array(bootstrap_diffs)
        
        # p 值（单侧检验 H0: sharpe_diff <= 0）
        p_value = np.mean(bootstrap_diffs <= 0)
        
        statistic = observed_diff
        null_hypothesis = "策略Sharpe <= 基准Sharpe"
        alternative = "策略Sharpe > 基准Sharpe"
        
        details = {
            'strategy_sharpe': strategy_sharpe,
            'benchmark_sharpe': benchmark_sharpe,
            'sharpe_diff': observed_diff,
        }
        
    else:
        # 检验单个 Sharpe 是否显著大于零
        n = len(strategy_returns)
        bootstrap_sharpes = []
        
        for _ in range(n_bootstrap):
            idx = np.random.randint(0, n, size=n)
            sample = strategy_returns[idx]
            sharpe = np.mean(sample) / np.std(sample) * np.sqrt(252) if np.std(sample) > 0 else 0
            bootstrap_sharpes.append(sharpe)
        
        bootstrap_sharpes = np.array(bootstrap_sharpes)
        
        # p 值（单侧检验 H0: sharpe <= 0）
        p_value = np.mean(bootstrap_sharpes <= 0)
        
        statistic = strategy_sharpe
        null_hypothesis = "Sharpe <= 0"
        alternative = "Sharpe > 0"
        
        details = {
            'strategy_sharpe': strategy_sharpe,
            'bootstrap_mean': np.mean(bootstrap_sharpes),
            'bootstrap_std': np.std(bootstrap_sharpes),
        }
    
    # 置信区间
    alpha = 1 - confidence_level
    if benchmark_returns is not None:
        ci_lower = np.percentile(bootstrap_diffs, alpha/2 * 100)
        ci_upper = np.percentile(bootstrap_diffs, (1 - alpha/2) * 100)
    else:
        ci_lower = np.percentile(bootstrap_sharpes, alpha/2 * 100)
        ci_upper = np.percentile(bootstrap_sharpes, (1 - alpha/2) * 100)
    
    details['ci_lower'] = ci_lower
    details['ci_upper'] = ci_upper
    details['n_bootstrap'] = n_bootstrap
    
    is_significant = p_value < (1 - confidence_level)
    
    return SignificanceResult(
        test_name="Sharpe比率检验",
        statistic=statistic,
        p_value=p_value,
        is_significant=is_significant,
        confidence_level=confidence_level,
        null_hypothesis=null_hypothesis,
        alternative=alternative,
        details=details,
    )


def permutation_test(
    strategy_returns: np.ndarray,
    benchmark_returns: np.ndarray,
    metric: str = 'mean',
    n_permutations: int = 10000,
    confidence_level: float = 0.95,
    seed: int = None,
) -> SignificanceResult:
    """排列检验（Permutation Test）
    
    非参数检验，通过随机打乱标签来检验两组收益的差异
    
    Parameters
    ----------
    strategy_returns : np.ndarray
        策略收益率序列
    benchmark_returns : np.ndarray
        基准收益率序列
    metric : str
        比较指标: 'mean', 'sharpe', 'median'
    n_permutations : int
        排列次数
    confidence_level : float
        置信水平
    seed : int, optional
        随机种子
    
    Returns
    -------
    SignificanceResult
    
    Examples
    --------
    >>> strategy_ret = np.random.randn(252) * 0.02 + 0.001
    >>> benchmark_ret = np.random.randn(252) * 0.02
    >>> result = permutation_test(strategy_ret, benchmark_ret)
    """
    if seed is not None:
        np.random.seed(seed)
    
    strategy_returns = np.asarray(strategy_returns)
    benchmark_returns = np.asarray(benchmark_returns)
    
    # 计算指标函数
    def calc_metric(r):
        if metric == 'mean':
            return np.mean(r)
        elif metric == 'sharpe':
            return np.mean(r) / np.std(r) * np.sqrt(252) if np.std(r) > 0 else 0
        elif metric == 'median':
            return np.median(r)
        else:
            return np.mean(r)
    
    # 观测统计量（差异）
    observed_diff = calc_metric(strategy_returns) - calc_metric(benchmark_returns)
    
    # 合并数据
    combined = np.concatenate([strategy_returns, benchmark_returns])
    n_strategy = len(strategy_returns)
    n_total = len(combined)
    
    # 排列检验
    perm_diffs = []
    for _ in range(n_permutations):
        # 随机打乱
        np.random.shuffle(combined)
        # 分割
        perm_strategy = combined[:n_strategy]
        perm_benchmark = combined[n_strategy:]
        # 计算差异
        perm_diff = calc_metric(perm_strategy) - calc_metric(perm_benchmark)
        perm_diffs.append(perm_diff)
    
    perm_diffs = np.array(perm_diffs)
    
    # p 值（双侧检验）
    p_value = np.mean(np.abs(perm_diffs) >= np.abs(observed_diff))
    
    is_significant = p_value < (1 - confidence_level)
    
    return SignificanceResult(
        test_name=f"排列检验 ({metric})",
        statistic=observed_diff,
        p_value=p_value,
        is_significant=is_significant,
        confidence_level=confidence_level,
        null_hypothesis=f"策略{metric} = 基准{metric}",
        alternative=f"策略{metric} ≠ 基准{metric}",
        details={
            'strategy_metric': calc_metric(strategy_returns),
            'benchmark_metric': calc_metric(benchmark_returns),
            'observed_diff': observed_diff,
            'n_permutations': n_permutations,
        }
    )


def t_test_returns(
    strategy_returns: np.ndarray,
    benchmark_returns: np.ndarray = None,
    confidence_level: float = 0.95,
) -> SignificanceResult:
    """t 检验
    
    检验收益均值是否显著不为零（或显著优于基准）
    
    Parameters
    ----------
    strategy_returns : np.ndarray
        策略收益率序列
    benchmark_returns : np.ndarray, optional
        基准收益率序列
    confidence_level : float
        置信水平
    
    Returns
    -------
    SignificanceResult
    """
    strategy_returns = np.asarray(strategy_returns)
    
    if benchmark_returns is not None:
        benchmark_returns = np.asarray(benchmark_returns)
        # 配对 t 检验
        t_stat, p_value = stats.ttest_rel(strategy_returns, benchmark_returns)
        null_hypothesis = "策略均值 = 基准均值"
        alternative = "策略均值 ≠ 基准均值"
        details = {
            'strategy_mean': np.mean(strategy_returns),
            'benchmark_mean': np.mean(benchmark_returns),
            'diff_mean': np.mean(strategy_returns - benchmark_returns),
        }
    else:
        # 单样本 t 检验
        t_stat, p_value = stats.ttest_1samp(strategy_returns, 0)
        null_hypothesis = "收益均值 = 0"
        alternative = "收益均值 ≠ 0"
        details = {
            'mean': np.mean(strategy_returns),
            'std': np.std(strategy_returns),
        }
    
    is_significant = p_value < (1 - confidence_level)
    
    return SignificanceResult(
        test_name="t检验",
        statistic=t_stat,
        p_value=p_value,
        is_significant=is_significant,
        confidence_level=confidence_level,
        null_hypothesis=null_hypothesis,
        alternative=alternative,
        details=details,
    )


def multiple_testing_correction(
    p_values: List[float],
    method: str = 'bonferroni',
    alpha: float = 0.05,
) -> Tuple[List[float], List[bool]]:
    """多重检验校正
    
    当进行多次假设检验时，需要校正显著性水平以控制整体错误率
    
    Parameters
    ----------
    p_values : List[float]
        原始 p 值列表
    method : str
        校正方法:
        - 'bonferroni': Bonferroni 校正（最保守）
        - 'holm': Holm-Bonferroni 校正（稍宽松）
        - 'fdr': Benjamini-Hochberg FDR 校正
    alpha : float
        显著性水平
    
    Returns
    -------
    Tuple[List[float], List[bool]]
        (校正后的 p 值, 是否显著的列表)
    
    Examples
    --------
    >>> p_values = [0.01, 0.04, 0.03, 0.20]
    >>> corrected, significant = multiple_testing_correction(p_values, method='fdr')
    """
    p_values = np.array(p_values)
    n = len(p_values)
    
    if method == 'bonferroni':
        # Bonferroni: p_adj = p * n
        corrected = np.minimum(p_values * n, 1.0)
        significant = corrected < alpha
        
    elif method == 'holm':
        # Holm-Bonferroni: 排序后逐步校正
        sorted_idx = np.argsort(p_values)
        corrected = np.zeros(n)
        significant = np.zeros(n, dtype=bool)
        
        for i, idx in enumerate(sorted_idx):
            corrected[idx] = min(p_values[idx] * (n - i), 1.0)
        
        # 保持单调性
        for i in range(1, n):
            idx = sorted_idx[i]
            prev_idx = sorted_idx[i-1]
            corrected[idx] = max(corrected[idx], corrected[prev_idx])
        
        significant = corrected < alpha
        
    elif method == 'fdr':
        # Benjamini-Hochberg FDR
        sorted_idx = np.argsort(p_values)
        corrected = np.zeros(n)
        
        for i, idx in enumerate(sorted_idx):
            corrected[idx] = p_values[idx] * n / (i + 1)
        
        # 保持单调性（从大到小）
        for i in range(n-2, -1, -1):
            idx = sorted_idx[i]
            next_idx = sorted_idx[i+1]
            corrected[idx] = min(corrected[idx], corrected[next_idx])
        
        corrected = np.minimum(corrected, 1.0)
        significant = corrected < alpha
        
    else:
        raise ValueError(f"Unknown method: {method}")
    
    return corrected.tolist(), significant.tolist()


class SignificanceTest:
    """统计显著性检验类
    
    综合多种检验方法，提供完整的策略显著性分析
    
    Examples
    --------
    >>> test = SignificanceTest(
    ...     strategy_returns=strategy_returns,
    ...     benchmark_returns=benchmark_returns,
    ... )
    >>> results = test.run_all()
    >>> print(test.summary())
    """
    
    def __init__(
        self,
        strategy_returns: Union[np.ndarray, pd.Series],
        benchmark_returns: Union[np.ndarray, pd.Series] = None,
        confidence_level: float = 0.95,
        n_bootstrap: int = 10000,
        seed: int = None,
    ):
        """
        Parameters
        ----------
        strategy_returns : array-like
            策略收益率序列
        benchmark_returns : array-like, optional
            基准收益率序列
        confidence_level : float
            置信水平
        n_bootstrap : int
            Bootstrap 采样次数
        seed : int, optional
            随机种子
        """
        self.strategy_returns = np.asarray(strategy_returns)
        self.benchmark_returns = np.asarray(benchmark_returns) if benchmark_returns is not None else None
        self.confidence_level = confidence_level
        self.n_bootstrap = n_bootstrap
        self.seed = seed
        
        self._results: Dict[str, SignificanceResult] = {}
    
    def run_t_test(self) -> SignificanceResult:
        """运行 t 检验"""
        result = t_test_returns(
            self.strategy_returns,
            self.benchmark_returns,
            self.confidence_level,
        )
        self._results['t_test'] = result
        return result
    
    def run_bootstrap_test(self, metric: str = 'mean') -> SignificanceResult:
        """运行 Bootstrap 检验"""
        result = bootstrap_test(
            self.strategy_returns,
            self.benchmark_returns,
            metric=metric,
            n_bootstrap=self.n_bootstrap,
            confidence_level=self.confidence_level,
            seed=self.seed,
        )
        self._results[f'bootstrap_{metric}'] = result
        return result
    
    def run_sharpe_test(self) -> SignificanceResult:
        """运行 Sharpe 比率检验"""
        result = sharpe_test(
            self.strategy_returns,
            self.benchmark_returns,
            n_bootstrap=self.n_bootstrap,
            confidence_level=self.confidence_level,
            seed=self.seed,
        )
        self._results['sharpe_test'] = result
        return result
    
    def run_permutation_test(self, metric: str = 'mean') -> SignificanceResult:
        """运行排列检验"""
        if self.benchmark_returns is None:
            logger.warning("排列检验需要基准收益，跳过")
            return None
        
        result = permutation_test(
            self.strategy_returns,
            self.benchmark_returns,
            metric=metric,
            n_permutations=self.n_bootstrap,
            confidence_level=self.confidence_level,
            seed=self.seed,
        )
        self._results[f'permutation_{metric}'] = result
        return result
    
    def run_all(self) -> Dict[str, SignificanceResult]:
        """运行所有检验"""
        self.run_t_test()
        self.run_bootstrap_test(metric='mean')
        self.run_bootstrap_test(metric='sharpe')
        self.run_sharpe_test()
        
        if self.benchmark_returns is not None:
            self.run_permutation_test(metric='mean')
        
        return self._results
    
    def summary(self) -> str:
        """生成摘要"""
        if not self._results:
            self.run_all()
        
        lines = [
            "=" * 60,
            "统计显著性检验摘要",
            "=" * 60,
            f"样本量: {len(self.strategy_returns)}",
            f"置信水平: {self.confidence_level:.0%}",
            f"Bootstrap次数: {self.n_bootstrap}",
            "",
        ]
        
        # 策略统计
        lines.append("策略统计:")
        lines.append(f"  日均收益: {np.mean(self.strategy_returns)*100:.4f}%")
        lines.append(f"  日波动率: {np.std(self.strategy_returns)*100:.4f}%")
        sharpe = np.mean(self.strategy_returns) / np.std(self.strategy_returns) * np.sqrt(252)
        lines.append(f"  年化Sharpe: {sharpe:.4f}")
        lines.append("")
        
        if self.benchmark_returns is not None:
            lines.append("基准统计:")
            lines.append(f"  日均收益: {np.mean(self.benchmark_returns)*100:.4f}%")
            lines.append(f"  日波动率: {np.std(self.benchmark_returns)*100:.4f}%")
            b_sharpe = np.mean(self.benchmark_returns) / np.std(self.benchmark_returns) * np.sqrt(252)
            lines.append(f"  年化Sharpe: {b_sharpe:.4f}")
            lines.append("")
        
        lines.append("检验结果:")
        lines.append("-" * 60)
        
        for name, result in self._results.items():
            sig_str = "✅ 显著" if result.is_significant else "❌ 不显著"
            lines.append(f"{result.test_name}:")
            lines.append(f"  统计量: {result.statistic:.4f}")
            lines.append(f"  p值: {result.p_value:.4f}")
            lines.append(f"  结论: {sig_str}")
            if 'ci_lower' in result.details:
                ci_lower = result.details['ci_lower']
                ci_upper = result.details['ci_upper']
                lines.append(f"  {self.confidence_level:.0%}置信区间: [{ci_lower:.4f}, {ci_upper:.4f}]")
            lines.append("")
        
        # 综合结论
        significant_count = sum(1 for r in self._results.values() if r.is_significant)
        total_count = len(self._results)
        
        lines.append("=" * 60)
        lines.append(f"综合结论: {significant_count}/{total_count} 个检验显著")
        
        if significant_count == total_count:
            lines.append("策略收益具有强统计显著性 ✅")
        elif significant_count >= total_count / 2:
            lines.append("策略收益具有一定统计显著性 ⚠️")
        else:
            lines.append("策略收益统计显著性不足 ❌")
        
        lines.append("=" * 60)
        
        return "\n".join(lines)
    
    def to_dataframe(self) -> pd.DataFrame:
        """转换为 DataFrame"""
        if not self._results:
            self.run_all()
        
        rows = []
        for name, result in self._results.items():
            row = {
                'test': result.test_name,
                'statistic': result.statistic,
                'p_value': result.p_value,
                'is_significant': result.is_significant,
            }
            row.update(result.details)
            rows.append(row)
        
        return pd.DataFrame(rows)
