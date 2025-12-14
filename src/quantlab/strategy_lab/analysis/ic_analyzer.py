"""
IC/IR 分析模块

提供统一的 IC (Information Coefficient) 和 IR (Information Ratio) 分析接口，包括：
- 横截面 IC 计算
- IC 统计（均值、标准差、t 检验）
- 滚动 IR 计算
- IC 衰减分析
"""

from dataclasses import dataclass
from typing import Optional, List, Dict, Union, Tuple
import numpy as np
import pandas as pd
from scipy import stats


__all__ = [
    'ICStats',
    'ICAnalysisResult',
    'CrossSectionalICAnalyzer',
    'calculate_ic',
    'calculate_rank_ic',
    'calculate_rolling_ic',
    'calculate_ic_decay',
]


@dataclass
class ICStats:
    """IC 统计结果"""
    ic_mean: float  # IC 均值
    ic_std: float  # IC 标准差
    icir: float  # IC 信息比率 (IC_mean / IC_std)
    t_stat: float  # t 统计量
    p_value: float  # p 值
    positive_ratio: float  # IC 为正的比例
    n_periods: int  # 有效期数
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            'IC均值': self.ic_mean,
            'IC标准差': self.ic_std,
            'ICIR': self.icir,
            't统计量': self.t_stat,
            'p值': self.p_value,
            'IC正比例': self.positive_ratio,
            '有效期数': self.n_periods,
        }


@dataclass
class ICAnalysisResult:
    """IC 分析完整结果"""
    feature: str
    target: str
    stats: ICStats
    ic_series: pd.Series  # 时序 IC
    rolling_ir: Optional[pd.Series] = None  # 滚动 IR
    ic_decay: Optional[pd.DataFrame] = None  # IC 衰减


def calculate_ic(
    factor: Union[pd.Series, np.ndarray],
    returns: Union[pd.Series, np.ndarray],
    method: str = 'spearman'
) -> float:
    """
    计算单期 IC（信息系数）
    
    Args:
        factor: 因子值
        returns: 收益率
        method: 相关系数方法，'spearman' 或 'pearson'
        
    Returns:
        IC 值
    """
    if isinstance(factor, np.ndarray):
        factor = pd.Series(factor)
    if isinstance(returns, np.ndarray):
        returns = pd.Series(returns)
    
    # 对齐并去除缺失值
    aligned = pd.DataFrame({'factor': factor, 'returns': returns}).dropna()
    
    if len(aligned) < 3:
        return np.nan
    
    if method == 'spearman':
        ic, _ = stats.spearmanr(aligned['factor'], aligned['returns'])
    elif method == 'pearson':
        ic, _ = stats.pearsonr(aligned['factor'], aligned['returns'])
    else:
        raise ValueError(f"不支持的方法: {method}")
    
    return float(ic) if not np.isnan(ic) else np.nan


def calculate_rank_ic(
    factor: Union[pd.Series, np.ndarray],
    returns: Union[pd.Series, np.ndarray]
) -> float:
    """
    计算 Rank IC（Spearman 相关系数）
    
    Args:
        factor: 因子值
        returns: 收益率
        
    Returns:
        Rank IC 值
    """
    return calculate_ic(factor, returns, method='spearman')


def calculate_rolling_ic(
    factor_df: pd.DataFrame,
    returns_df: pd.DataFrame,
    factor_col: str,
    returns_col: str,
    window: int = 20,
    method: str = 'spearman'
) -> pd.Series:
    """
    计算滚动 IC
    
    Args:
        factor_df: 因子数据框
        returns_df: 收益率数据框
        factor_col: 因子列名
        returns_col: 收益率列名
        window: 滚动窗口大小
        method: 相关系数方法
        
    Returns:
        滚动 IC 序列
    """
    # 合并数据
    merged = pd.merge(
        factor_df[[factor_col]],
        returns_df[[returns_col]],
        left_index=True,
        right_index=True,
        how='inner'
    )
    
    if len(merged) < window:
        return pd.Series(dtype=float)
    
    # 滚动计算 IC
    ic_list = []
    dates = []
    
    for i in range(window, len(merged) + 1):
        window_data = merged.iloc[i-window:i]
        ic = calculate_ic(
            window_data[factor_col],
            window_data[returns_col],
            method=method
        )
        ic_list.append(ic)
        dates.append(merged.index[i-1])
    
    return pd.Series(ic_list, index=dates, name=f'IC_{factor_col}')


def calculate_ic_decay(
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
        IC 衰减 DataFrame
    """
    results = []
    
    for period, returns in returns_dict.items():
        ic = calculate_ic(factor, returns, method=method)
        results.append({
            'period': period,
            'ic': ic
        })
    
    return pd.DataFrame(results)


class CrossSectionalICAnalyzer:
    """
    横截面 IC 分析器
    
    计算因子在每个时间截面上与未来收益的相关性，
    并汇总统计 IC 的时序特征。
    
    Examples:
        analyzer = CrossSectionalICAnalyzer(
            df=data,
            factor_col='momentum',
            returns_col='fwd_ret_1M',
            date_col='date'
        )
        result = analyzer.run()
        print(result.stats.to_dict())
    """
    
    def __init__(
        self,
        df: pd.DataFrame,
        factor_col: str,
        returns_col: str,
        date_col: Optional[str] = None,
        method: str = 'spearman',
        min_obs: int = 30
    ):
        """
        Args:
            df: 数据框
            factor_col: 因子列名
            returns_col: 收益率列名
            date_col: 日期列名，None 则使用索引
            method: 相关系数方法
            min_obs: 每个截面最小观测数
        """
        self.df = df.copy()
        self.factor_col = factor_col
        self.returns_col = returns_col
        self.method = method
        self.min_obs = min_obs
        
        # 处理日期列
        if date_col and date_col in self.df.columns:
            self.date_col = date_col
        else:
            self.date_col = '__date__'
            self.df[self.date_col] = self.df.index
        
        self.ic_series: Optional[pd.Series] = None
        self.stats: Optional[ICStats] = None
    
    def _compute_cross_sectional_ic(self) -> pd.Series:
        """计算每个时间截面的 IC"""
        ic_dict = {}
        
        for date, group in self.df.groupby(self.date_col):
            valid = group[[self.factor_col, self.returns_col]].dropna()
            
            if len(valid) < self.min_obs:
                continue
            
            ic = calculate_ic(
                valid[self.factor_col],
                valid[self.returns_col],
                method=self.method
            )
            
            if not np.isnan(ic):
                ic_dict[date] = ic
        
        return pd.Series(ic_dict, name=f'IC_{self.factor_col}')
    
    def _compute_stats(self, ic_series: pd.Series) -> ICStats:
        """计算 IC 统计量"""
        if ic_series.empty:
            return ICStats(
                ic_mean=0.0,
                ic_std=0.0,
                icir=0.0,
                t_stat=0.0,
                p_value=1.0,
                positive_ratio=0.0,
                n_periods=0
            )
        
        ic_mean = ic_series.mean()
        ic_std = ic_series.std()
        icir = ic_mean / ic_std if ic_std > 0 else 0.0
        
        # t 检验
        if len(ic_series) > 1:
            t_stat, p_value = stats.ttest_1samp(ic_series.dropna(), 0)
        else:
            t_stat, p_value = 0.0, 1.0
        
        positive_ratio = (ic_series > 0).mean()
        
        return ICStats(
            ic_mean=float(ic_mean),
            ic_std=float(ic_std),
            icir=float(icir),
            t_stat=float(t_stat),
            p_value=float(p_value),
            positive_ratio=float(positive_ratio),
            n_periods=len(ic_series)
        )
    
    def run(self) -> ICAnalysisResult:
        """
        执行 IC 分析
        
        Returns:
            ICAnalysisResult 对象
        """
        # 计算时序 IC
        self.ic_series = self._compute_cross_sectional_ic()
        
        # 计算统计量
        self.stats = self._compute_stats(self.ic_series)
        
        return ICAnalysisResult(
            feature=self.factor_col,
            target=self.returns_col,
            stats=self.stats,
            ic_series=self.ic_series
        )
    
    def compute_rolling_ir(self, window: int = 20) -> pd.Series:
        """
        计算滚动 IR
        
        Args:
            window: 滚动窗口大小
            
        Returns:
            滚动 IR 序列
        """
        if self.ic_series is None:
            self.ic_series = self._compute_cross_sectional_ic()
        
        if len(self.ic_series) < window:
            return pd.Series(dtype=float)
        
        rolling_mean = self.ic_series.rolling(window=window).mean()
        rolling_std = self.ic_series.rolling(window=window).std()
        
        rolling_ir = rolling_mean / rolling_std
        rolling_ir.name = f'IR_{self.factor_col}'
        
        return rolling_ir
    
    def compute_ic_decay(
        self,
        returns_cols: List[str],
        periods: Optional[List[str]] = None
    ) -> pd.DataFrame:
        """
        计算 IC 衰减
        
        Args:
            returns_cols: 不同持有期的收益率列名列表
            periods: 对应的持有期名称
            
        Returns:
            IC 衰减 DataFrame
        """
        if periods is None:
            periods = returns_cols
        
        results = []
        
        for ret_col, period in zip(returns_cols, periods):
            if ret_col not in self.df.columns:
                continue
            
            ic = calculate_ic(
                self.df[self.factor_col],
                self.df[ret_col],
                method=self.method
            )
            
            results.append({
                'period': period,
                'returns_col': ret_col,
                'ic': ic
            })
        
        return pd.DataFrame(results)
    
    def get_summary(self) -> pd.DataFrame:
        """获取汇总表"""
        if self.stats is None:
            self.run()
        
        return pd.DataFrame([{
            'factor': self.factor_col,
            'target': self.returns_col,
            **self.stats.to_dict()
        }])


class MultiFactorICAnalyzer:
    """
    多因子 IC 分析器
    
    批量分析多个因子的 IC 特征。
    
    Examples:
        analyzer = MultiFactorICAnalyzer(
            df=data,
            factor_cols=['momentum', 'value', 'size'],
            returns_col='fwd_ret_1M',
            date_col='date'
        )
        results = analyzer.run()
        summary = analyzer.get_summary()
    """
    
    def __init__(
        self,
        df: pd.DataFrame,
        factor_cols: List[str],
        returns_col: str,
        date_col: Optional[str] = None,
        method: str = 'spearman',
        min_obs: int = 30
    ):
        """
        Args:
            df: 数据框
            factor_cols: 因子列名列表
            returns_col: 收益率列名
            date_col: 日期列名
            method: 相关系数方法
            min_obs: 每个截面最小观测数
        """
        self.df = df
        self.factor_cols = factor_cols
        self.returns_col = returns_col
        self.date_col = date_col
        self.method = method
        self.min_obs = min_obs
        
        self.results: Dict[str, ICAnalysisResult] = {}
    
    def run(self) -> Dict[str, ICAnalysisResult]:
        """
        执行多因子 IC 分析
        
        Returns:
            因子名 -> ICAnalysisResult 的字典
        """
        self.results = {}
        
        for factor_col in self.factor_cols:
            if factor_col not in self.df.columns:
                continue
            
            analyzer = CrossSectionalICAnalyzer(
                df=self.df,
                factor_col=factor_col,
                returns_col=self.returns_col,
                date_col=self.date_col,
                method=self.method,
                min_obs=self.min_obs
            )
            
            self.results[factor_col] = analyzer.run()
        
        return self.results
    
    def get_summary(self) -> pd.DataFrame:
        """获取汇总表"""
        if not self.results:
            self.run()
        
        rows = []
        for factor, result in self.results.items():
            rows.append({
                'factor': factor,
                'target': result.target,
                **result.stats.to_dict()
            })
        
        df = pd.DataFrame(rows)
        
        # 按 ICIR 排序
        if 'ICIR' in df.columns:
            df = df.sort_values('ICIR', ascending=False, key=abs)
        
        return df
    
    def get_ic_correlation(self) -> pd.DataFrame:
        """
        计算因子 IC 之间的相关性
        
        Returns:
            IC 相关性矩阵
        """
        if not self.results:
            self.run()
        
        ic_df = pd.DataFrame({
            factor: result.ic_series
            for factor, result in self.results.items()
        })
        
        return ic_df.corr()
