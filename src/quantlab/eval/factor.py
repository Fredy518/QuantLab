"""
因子评估模块
===========

提供因子有效性评估工具，包括：
- IC/IR 计算与统计
- IC 衰减分析
- 分层回测
- 显著性检验

核心接口:
- FactorReport: 因子评估报告数据类
- evaluate_factor(): 主评估函数

设计说明:
- 使用 Stable Core 实现（quantlab.eval.ic_analyzer 等），避免核心依赖 strategy_lab
- 提供统一的高阶接口，隐藏底层复杂性
- 支持多周期、多目标的因子评估
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
import warnings

import numpy as np
import pandas as pd
from scipy import stats

# 导入稳定内核中的 IC 分析实现（strategy_lab 为可选工具箱，不应被核心依赖）
from quantlab.eval.ic_analyzer import (
    CrossSectionalICAnalyzer,
    ICStats,
    calculate_ic,
)


@dataclass
class FactorReport:
    """
    因子评估报告
    
    包含因子有效性的完整评估结果，包括 IC、IR、衰减、分层回测等。
    
    Attributes:
        factor_name: 因子名称
        target_name: 目标名称
        ic_mean: IC 均值
        ic_std: IC 标准差
        icir: IC 信息比率 (IC_mean / IC_std)
        t_stat: t 统计量
        p_value: p 值
        positive_ratio: IC 为正的比例
        n_valid: 有效样本数
        ic_series: IC 时序数据
        ic_decay: IC 衰减分析结果
        layered_returns: 分层回测收益
        significance: 显著性检验结果
    """
    
    # 基本信息
    factor_name: str
    target_name: str
    
    # IC 统计
    ic_mean: float
    ic_std: float
    icir: float
    t_stat: float
    p_value: float
    positive_ratio: float
    n_valid: int
    
    # 时序数据
    ic_series: pd.Series = field(default_factory=pd.Series)
    
    # 衰减分析
    ic_decay: Optional[pd.DataFrame] = None
    
    # 分层回测
    layered_returns: Optional[pd.DataFrame] = None
    
    # 显著性检验
    significance: Dict[str, Any] = field(default_factory=dict)
    
    def __str__(self) -> str:
        """字符串表示"""
        return (
            f"FactorReport(factor={self.factor_name}, target={self.target_name})\n"
            f"  IC_mean: {self.ic_mean:.4f}\n"
            f"  IC_std: {self.ic_std:.4f}\n"
            f"  ICIR: {self.icir:.4f}\n"
            f"  t_stat: {self.t_stat:.4f}\n"
            f"  p_value: {self.p_value:.4f}\n"
            f"  positive_ratio: {self.positive_ratio:.2%}\n"
            f"  n_valid: {self.n_valid}"
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'factor_name': self.factor_name,
            'target_name': self.target_name,
            'ic_mean': self.ic_mean,
            'ic_std': self.ic_std,
            'icir': self.icir,
            't_stat': self.t_stat,
            'p_value': self.p_value,
            'positive_ratio': self.positive_ratio,
            'n_valid': self.n_valid,
            'significance': self.significance,
        }


def _calculate_ic(
    factor: pd.Series,
    returns: pd.Series,
    method: str = 'spearman'
) -> float:
    """
    计算单期 IC
    
    Args:
        factor: 因子值序列
        returns: 收益率序列
        method: 相关系数方法 ('spearman' 或 'pearson')
        
    Returns:
        IC 值
    """
    # 对齐并去除缺失值
    valid_mask = factor.notna() & returns.notna()
    x = factor[valid_mask].values
    y = returns[valid_mask].values
    
    if len(x) < 3:
        return np.nan
    
    try:
        if method == 'spearman':
            ic, _ = stats.spearmanr(x, y)
        elif method == 'pearson':
            ic, _ = stats.pearsonr(x, y)
        else:
            raise ValueError(f"不支持的方法: {method}")
        
        return float(ic) if not np.isnan(ic) else np.nan
    except Exception as e:
        warnings.warn(f"IC 计算失败: {e}")
        return np.nan


def _calculate_ic_decay(
    factor: pd.Series,
    returns_dict: Dict[str, pd.Series],
    method: str = 'spearman'
) -> pd.DataFrame:
    """
    计算 IC 衰减（不同持有期的 IC）
    
    Args:
        factor: 因子值序列
        returns_dict: 不同持有期的收益率字典，如 {'1D': ret_1d, '5D': ret_5d, ...}
        method: 相关系数方法
        
    Returns:
        IC 衰减 DataFrame，包含 period 和 ic 列
    """
    results = []
    
    for period, returns in returns_dict.items():
        ic = _calculate_ic(factor, returns, method=method)
        results.append({
            'period': period,
            'ic': ic
        })
    
    return pd.DataFrame(results)


def _layered_backtest(
    factor: pd.Series,
    returns: pd.Series,
    n_quantiles: int = 5
) -> pd.DataFrame:
    """
    分层回测
    
    按因子值分层，计算每层的平均收益率。
    
    Args:
        factor: 因子值序列
        returns: 收益率序列
        n_quantiles: 分层数
        
    Returns:
        分层回测结果 DataFrame，包含 quantile 和 mean_return 列
    """
    # 对齐数据
    df = pd.DataFrame({'factor': factor, 'returns': returns}).dropna()
    
    if len(df) < n_quantiles:
        return pd.DataFrame()
    
    # 分层
    df['quantile'] = pd.qcut(df['factor'], q=n_quantiles, labels=False, duplicates='drop')
    
    # 计算每层平均收益
    layered = df.groupby('quantile')['returns'].agg(['mean', 'std', 'count']).reset_index()
    layered.columns = ['quantile', 'mean_return', 'std_return', 'count']
    
    # 计算多空收益（最高层 - 最低层）
    if len(layered) >= 2:
        long_short_return = layered.iloc[-1]['mean_return'] - layered.iloc[0]['mean_return']
        layered.loc[-1] = {
            'quantile': 'long_short',
            'mean_return': long_short_return,
            'std_return': np.nan,
            'count': np.nan
        }
    
    return layered


def _significance_test(
    ic_series: pd.Series,
    alpha: float = 0.05
) -> Dict[str, Any]:
    """
    显著性检验
    
    对 IC 序列进行 t 检验，判断是否显著不为零。
    
    Args:
        ic_series: IC 时序数据
        alpha: 显著性水平
        
    Returns:
        显著性检验结果字典
    """
    if ic_series.empty or len(ic_series) < 2:
        return {
            'is_significant': bool(False),
            'alpha': alpha,
            'test_type': 't_test',
            'p_value': 1.0,
            't_stat': 0.0,
            'message': '样本不足，无法进行检验'
        }
    
    # t 检验
    t_stat, p_value = stats.ttest_1samp(ic_series.dropna(), 0)
    is_significant = bool(p_value < alpha)
    
    return {
        'is_significant': is_significant,
        'alpha': alpha,
        'test_type': 't_test',
        't_stat': float(t_stat),
        'p_value': float(p_value),
        'message': f"{'显著' if is_significant else '不显著'} (p={p_value:.4f})"
    }


def evaluate_factor(
    factor: pd.Series,
    returns: pd.Series,
    factor_name: str = 'factor',
    target_name: str = 'returns',
    returns_dict: Optional[Dict[str, pd.Series]] = None,
    n_quantiles: int = 5,
    method: str = 'spearman',
    alpha: float = 0.05,
    date_col: Optional[str] = None,
    df: Optional[pd.DataFrame] = None,
) -> FactorReport:
    """
    评估因子有效性
    
    计算因子与收益的 IC、IR、衰减、分层回测等指标。
    
    Args:
        factor: 因子值序列（DatetimeIndex）
        returns: 收益率序列（DatetimeIndex）
        factor_name: 因子名称
        target_name: 目标名称
        returns_dict: 不同持有期的收益率字典（用于 IC 衰减分析）
        n_quantiles: 分层数
        method: IC 计算方法 ('spearman' 或 'pearson')
        alpha: 显著性水平
        date_col: 日期列名（用于横截面 IC 计算）
        df: 完整数据框（用于横截面 IC 计算）
        
    Returns:
        FactorReport 对象
        
    Examples:
        >>> factor = pd.Series([0.1, 0.2, -0.1, 0.3], index=dates)
        >>> returns = pd.Series([0.05, 0.15, -0.05, 0.25], index=dates)
        >>> report = evaluate_factor(factor, returns, factor_name='momentum')
        >>> print(report.ic_mean, report.icir)
    """
    
    # 对齐数据
    aligned = pd.DataFrame({
        'factor': factor,
        'returns': returns
    }).dropna()
    
    if len(aligned) < 3:
        warnings.warn("样本不足，无法进行因子评估")
        return FactorReport(
            factor_name=factor_name,
            target_name=target_name,
            ic_mean=np.nan,
            ic_std=np.nan,
            icir=np.nan,
            t_stat=np.nan,
            p_value=np.nan,
            positive_ratio=np.nan,
            n_valid=len(aligned),
        )
    
    # 1. 计算 IC 统计
    if df is not None and date_col is not None:
        # 使用横截面 IC（如果提供了完整数据框）
        try:
            analyzer = CrossSectionalICAnalyzer(
                df=df,
                factor_col=factor_name,
                returns_col=target_name,
                date_col=date_col,
                method=method
            )
            result = analyzer.run()
            ic_series = result.ic_series
            ic_mean = result.stats.ic_mean
            ic_std = result.stats.ic_std
            icir = result.stats.icir
            t_stat = result.stats.t_stat
            p_value = result.stats.p_value
            positive_ratio = result.stats.positive_ratio
            n_valid = result.stats.n_periods
        except Exception as e:
            warnings.warn(f"横截面 IC 计算失败，使用全样本 IC: {e}")
            # 回退到全样本 IC
            ic_value = _calculate_ic(aligned['factor'], aligned['returns'], method=method)
            ic_series = pd.Series([ic_value])
            ic_mean = ic_value
            ic_std = 0.0
            icir = 0.0
            t_stat = 0.0
            p_value = 1.0
            positive_ratio = 1.0 if ic_value > 0 else 0.0
            n_valid = len(aligned)
    else:
        # 使用全样本 IC
        ic_value = _calculate_ic(aligned['factor'], aligned['returns'], method=method)
        ic_series = pd.Series([ic_value])
        ic_mean = ic_value
        ic_std = 0.0
        icir = 0.0
        t_stat = 0.0
        p_value = 1.0
        positive_ratio = 1.0 if ic_value > 0 else 0.0
        n_valid = len(aligned)
    
    # 2. IC 衰减分析（如果提供了多周期收益）
    ic_decay = None
    if returns_dict is not None:
        ic_decay = _calculate_ic_decay(aligned['factor'], returns_dict, method=method)
    
    # 3. 分层回测
    layered_returns = _layered_backtest(aligned['factor'], aligned['returns'], n_quantiles)
    
    # 4. 显著性检验
    significance = _significance_test(ic_series, alpha=alpha)
    
    return FactorReport(
        factor_name=factor_name,
        target_name=target_name,
        ic_mean=ic_mean,
        ic_std=ic_std,
        icir=icir,
        t_stat=t_stat,
        p_value=p_value,
        positive_ratio=positive_ratio,
        n_valid=n_valid,
        ic_series=ic_series,
        ic_decay=ic_decay,
        layered_returns=layered_returns,
        significance=significance,
    )
