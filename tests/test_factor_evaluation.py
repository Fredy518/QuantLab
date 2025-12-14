"""
因子评估模块测试

测试 quantlab.eval.factor 模块的核心功能：
- IC 计算
- 分层回测
- 显著性检验
- evaluate_factor 主函数

使用 hypothesis 进行属性测试，确保因子评估对任意输入都返回有效报告。
"""

import numpy as np
import pandas as pd
import pytest
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings, assume, HealthCheck

from quantlab.eval.factor import (
    FactorReport,
    evaluate_factor,
    _calculate_ic,
    _calculate_ic_decay,
    _layered_backtest,
    _significance_test,
)


# ============================================================================
# 单元测试
# ============================================================================

class TestCalculateIC:
    """IC 计算单元测试"""
    
    def test_ic_perfect_correlation(self):
        """测试完全正相关"""
        factor = pd.Series([1, 2, 3, 4, 5])
        returns = pd.Series([1, 2, 3, 4, 5])
        ic = _calculate_ic(factor, returns, method='spearman')
        assert np.isclose(ic, 1.0)
    
    def test_ic_perfect_negative_correlation(self):
        """测试完全负相关"""
        factor = pd.Series([1, 2, 3, 4, 5])
        returns = pd.Series([5, 4, 3, 2, 1])
        ic = _calculate_ic(factor, returns, method='spearman')
        assert np.isclose(ic, -1.0)
    
    def test_ic_no_correlation(self):
        """测试无相关性"""
        factor = pd.Series([1, 2, 3, 4, 5])
        returns = pd.Series([3, 1, 4, 1, 5])
        ic = _calculate_ic(factor, returns, method='spearman')
        # 无相关性时 IC 应接近 0
        assert abs(ic) < 0.5
    
    def test_ic_with_nan(self):
        """测试包含 NaN 的数据"""
        factor = pd.Series([1, 2, np.nan, 4, 5])
        returns = pd.Series([1, 2, 3, np.nan, 5])
        ic = _calculate_ic(factor, returns, method='spearman')
        # 应该只使用有效数据计算 IC
        assert not np.isnan(ic)
    
    def test_ic_insufficient_data(self):
        """测试数据不足"""
        factor = pd.Series([1, 2])
        returns = pd.Series([1, 2])
        ic = _calculate_ic(factor, returns, method='spearman')
        # 数据不足时应返回 NaN
        assert np.isnan(ic)
    
    def test_ic_pearson_method(self):
        """测试 Pearson 相关系数方法"""
        factor = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        returns = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        ic = _calculate_ic(factor, returns, method='pearson')
        assert ic == 1.0


class TestLayeredBacktest:
    """分层回测单元测试"""
    
    def test_layered_backtest_basic(self):
        """测试基本分层回测"""
        factor = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
        returns = pd.Series([0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10])
        
        result = _layered_backtest(factor, returns, n_quantiles=5)
        
        # 应该有 5 层 + 1 行多空收益
        assert len(result) == 6
        assert 'quantile' in result.columns
        assert 'mean_return' in result.columns
    
    def test_layered_backtest_long_short(self):
        """测试多空收益"""
        factor = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
        returns = pd.Series([0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10])
        
        result = _layered_backtest(factor, returns, n_quantiles=5)
        
        # 最后一行应该是多空收益
        long_short_row = result[result['quantile'] == 'long_short']
        assert len(long_short_row) == 1
        # 多空收益应该是正的（因为因子与收益正相关）
        assert long_short_row['mean_return'].values[0] > 0
    
    def test_layered_backtest_insufficient_data(self):
        """测试数据不足"""
        factor = pd.Series([1, 2])
        returns = pd.Series([0.01, 0.02])
        
        result = _layered_backtest(factor, returns, n_quantiles=5)
        
        # 数据不足时应返回空 DataFrame
        assert result.empty
    
    def test_layered_backtest_with_nan(self):
        """测试包含 NaN 的数据"""
        factor = pd.Series([1, 2, np.nan, 4, 5, 6, 7, 8, 9, 10])
        returns = pd.Series([0.01, 0.02, 0.03, np.nan, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10])
        
        result = _layered_backtest(factor, returns, n_quantiles=5)
        
        # 应该能处理 NaN 并返回有效结果
        assert not result.empty


class TestSignificanceTest:
    """显著性检验单元测试"""
    
    def test_significance_significant(self):
        """测试显著的 IC"""
        ic_series = pd.Series([0.1, 0.12, 0.11, 0.13, 0.12, 0.11, 0.10, 0.12, 0.11, 0.13])
        result = _significance_test(ic_series, alpha=0.05)
        
        assert 'is_significant' in result
        assert 'p_value' in result
        assert 't_stat' in result
    
    def test_significance_not_significant(self):
        """测试不显著的 IC"""
        ic_series = pd.Series([-0.01, 0.01, -0.02, 0.02, -0.01, 0.01, -0.02, 0.02])
        result = _significance_test(ic_series, alpha=0.05)
        
        assert 'is_significant' in result
        assert result['alpha'] == 0.05
    
    def test_significance_empty_series(self):
        """测试空序列"""
        ic_series = pd.Series(dtype=float)
        result = _significance_test(ic_series, alpha=0.05)
        
        assert result['is_significant'] is False
        assert 'message' in result


class TestFactorReport:
    """FactorReport 数据类单元测试"""
    
    def test_factor_report_creation(self):
        """测试 FactorReport 创建"""
        report = FactorReport(
            factor_name='momentum',
            target_name='fwd_ret_1M',
            ic_mean=0.05,
            ic_std=0.02,
            icir=2.5,
            t_stat=3.0,
            p_value=0.01,
            positive_ratio=0.7,
            n_valid=100,
        )
        
        assert report.factor_name == 'momentum'
        assert report.ic_mean == 0.05
        assert report.icir == 2.5
    
    def test_factor_report_to_dict(self):
        """测试 FactorReport 转换为字典"""
        report = FactorReport(
            factor_name='momentum',
            target_name='fwd_ret_1M',
            ic_mean=0.05,
            ic_std=0.02,
            icir=2.5,
            t_stat=3.0,
            p_value=0.01,
            positive_ratio=0.7,
            n_valid=100,
        )
        
        d = report.to_dict()
        assert d['factor_name'] == 'momentum'
        assert d['ic_mean'] == 0.05
        assert 'significance' in d
    
    def test_factor_report_str(self):
        """测试 FactorReport 字符串表示"""
        report = FactorReport(
            factor_name='momentum',
            target_name='fwd_ret_1M',
            ic_mean=0.05,
            ic_std=0.02,
            icir=2.5,
            t_stat=3.0,
            p_value=0.01,
            positive_ratio=0.7,
            n_valid=100,
        )
        
        s = str(report)
        assert 'momentum' in s
        assert 'IC_mean' in s


class TestEvaluateFactor:
    """evaluate_factor 主函数单元测试"""
    
    def test_evaluate_factor_basic(self):
        """测试基本因子评估"""
        dates = pd.date_range('2020-01-01', periods=100)
        factor = pd.Series(np.random.randn(100), index=dates)
        returns = pd.Series(np.random.randn(100), index=dates)
        
        report = evaluate_factor(factor, returns, factor_name='test_factor')
        
        assert isinstance(report, FactorReport)
        assert report.factor_name == 'test_factor'
        assert report.n_valid == 100
    
    def test_evaluate_factor_with_nan(self):
        """测试包含 NaN 的因子评估"""
        dates = pd.date_range('2020-01-01', periods=100)
        factor = pd.Series(np.random.randn(100), index=dates)
        returns = pd.Series(np.random.randn(100), index=dates)
        
        # 添加一些 NaN
        factor.iloc[10:15] = np.nan
        returns.iloc[20:25] = np.nan
        
        report = evaluate_factor(factor, returns)
        
        assert isinstance(report, FactorReport)
        assert report.n_valid < 100
    
    def test_evaluate_factor_with_decay(self):
        """测试带 IC 衰减分析的因子评估"""
        dates = pd.date_range('2020-01-01', periods=100)
        factor = pd.Series(np.random.randn(100), index=dates)
        returns_1d = pd.Series(np.random.randn(100), index=dates)
        returns_5d = pd.Series(np.random.randn(100), index=dates)
        returns_20d = pd.Series(np.random.randn(100), index=dates)
        
        returns_dict = {
            '1D': returns_1d,
            '5D': returns_5d,
            '20D': returns_20d,
        }
        
        report = evaluate_factor(
            factor, returns_1d,
            returns_dict=returns_dict,
            factor_name='momentum'
        )
        
        assert isinstance(report, FactorReport)
        assert report.ic_decay is not None
        assert len(report.ic_decay) == 3
    
    def test_evaluate_factor_with_quantiles(self):
        """测试自定义分层数的因子评估"""
        dates = pd.date_range('2020-01-01', periods=100)
        factor = pd.Series(np.random.randn(100), index=dates)
        returns = pd.Series(np.random.randn(100), index=dates)
        
        report = evaluate_factor(
            factor, returns,
            n_quantiles=10
        )
        
        assert isinstance(report, FactorReport)
        assert report.layered_returns is not None
        # 应该有 10 层 + 1 行多空收益
        assert len(report.layered_returns) == 11
    
    def test_evaluate_factor_insufficient_data(self):
        """测试数据不足的因子评估"""
        factor = pd.Series([1, 2])
        returns = pd.Series([0.01, 0.02])
        
        report = evaluate_factor(factor, returns)
        
        assert isinstance(report, FactorReport)
        assert np.isnan(report.ic_mean)


# ============================================================================
# 属性测试（Property-Based Testing）
# ============================================================================

@given(
    n=st.integers(min_value=50, max_value=200),
    seed=st.integers(min_value=0, max_value=2**31 - 1)
)
@settings(max_examples=10, deadline=None)
def test_evaluate_factor_returns_valid_report(n, seed):
    """
    属性测试：evaluate_factor 对任意因子返回有效报告
    
    **Feature: quantlab-research-workspace, Property 1: Factor evaluation returns valid report**
    **Validates: Requirements R5-AC1, R5-AC2**
    
    对于任意随机因子和收益序列，evaluate_factor 应该：
    1. 返回 FactorReport 对象
    2. 包含有效的 IC 统计（或 NaN 如果数据不足）
    3. 包含分层回测结果
    4. 包含显著性检验结果
    """
    np.random.seed(seed)
    
    # 生成随机因子和收益
    dates = pd.date_range('2020-01-01', periods=n)
    factor = pd.Series(np.random.randn(n), index=dates)
    returns = pd.Series(np.random.randn(n), index=dates)
    
    # 随机添加一些 NaN（但不超过 30%）
    nan_ratio = np.random.uniform(0, 0.3)
    nan_count = int(n * nan_ratio)
    if nan_count > 0:
        nan_indices = np.random.choice(n, nan_count, replace=False)
        factor.iloc[nan_indices] = np.nan
        returns.iloc[nan_indices] = np.nan
    
    # 执行因子评估
    report = evaluate_factor(factor, returns, factor_name='test_factor')
    
    # 验证返回类型
    assert isinstance(report, FactorReport), "应该返回 FactorReport 对象"
    
    # 验证基本属性
    assert report.factor_name == 'test_factor', "因子名称应该被保留"
    assert report.n_valid > 0, "应该有有效样本"
    
    # 验证 IC 统计（可能是 NaN 或有效值）
    assert isinstance(report.ic_mean, (float, np.floating)), "IC 均值应该是浮点数"
    assert isinstance(report.ic_std, (float, np.floating)), "IC 标准差应该是浮点数"
    assert isinstance(report.icir, (float, np.floating)), "ICIR 应该是浮点数"
    
    # 验证分层回测结果
    assert report.layered_returns is not None, "应该包含分层回测结果"
    assert isinstance(report.layered_returns, pd.DataFrame), "分层回测结果应该是 DataFrame"
    
    # 验证显著性检验结果
    assert report.significance is not None, "应该包含显著性检验结果"
    assert isinstance(report.significance, dict), "显著性检验结果应该是字典"
    assert 'is_significant' in report.significance, "应该包含 is_significant 字段"
    assert 'p_value' in report.significance, "应该包含 p_value 字段"


@given(
    n=st.integers(min_value=50, max_value=500),
    n_quantiles=st.integers(min_value=3, max_value=10),
    seed=st.integers(min_value=0, max_value=2**31 - 1)
)
@settings(max_examples=15, deadline=None, suppress_health_check=[HealthCheck.too_slow])
def test_layered_backtest_valid_structure(n, n_quantiles, seed):
    """
    属性测试：分层回测返回有效结构
    
    **Feature: quantlab-research-workspace, Property 2: Layered backtest structure**
    **Validates: Requirements R5-AC2**
    
    对于任意因子和收益序列，分层回测应该：
    1. 返回 DataFrame
    2. 包含 quantile 和 mean_return 列
    3. 行数 = n_quantiles + 1（多空收益）
    4. 每层的平均收益应该在合理范围内
    """
    np.random.seed(seed)
    
    # 生成随机因子和收益
    factor = pd.Series(np.random.randn(n))
    returns = pd.Series(np.random.randn(n))
    
    # 执行分层回测
    result = _layered_backtest(factor, returns, n_quantiles=n_quantiles)
    
    # 验证返回类型
    assert isinstance(result, pd.DataFrame), "应该返回 DataFrame"
    
    # 验证列结构
    assert 'quantile' in result.columns, "应该包含 quantile 列"
    assert 'mean_return' in result.columns, "应该包含 mean_return 列"
    
    # 验证行数
    expected_rows = n_quantiles + 1  # n_quantiles 层 + 1 行多空收益
    assert len(result) == expected_rows, f"应该有 {expected_rows} 行"
    
    # 验证平均收益的范围（应该在合理范围内）
    mean_returns = result['mean_return'].dropna()
    assert all(np.isfinite(mean_returns)), "所有平均收益应该是有限的"


@given(
    ic_values=st.lists(
        st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        min_size=10,
        max_size=100
    )
)
@settings(max_examples=15, deadline=None)
def test_significance_test_valid_result(ic_values):
    """
    属性测试：显著性检验返回有效结果
    
    **Feature: quantlab-research-workspace, Property 3: Significance test validity**
    **Validates: Requirements R5-AC1**
    
    对于任意 IC 序列，显著性检验应该：
    1. 返回字典
    2. 包含 is_significant、p_value、t_stat 字段
    3. p_value 应该在 [0, 1] 范围内或为 NaN
    4. is_significant 应该是布尔值
    """
    ic_series = pd.Series(ic_values)
    
    # 执行显著性检验
    result = _significance_test(ic_series, alpha=0.05)
    
    # 验证返回类型
    assert isinstance(result, dict), "应该返回字典"
    
    # 验证必要字段
    assert 'is_significant' in result, "应该包含 is_significant 字段"
    assert 'p_value' in result, "应该包含 p_value 字段"
    assert 't_stat' in result, "应该包含 t_stat 字段"
    
    # 验证字段类型和范围
    assert isinstance(result['is_significant'], bool), "is_significant 应该是布尔值"
    # p_value 可能是 NaN（当所有值都相同时）或在 [0, 1] 范围内
    p_val = result['p_value']
    assert np.isnan(p_val) or (0 <= p_val <= 1), "p_value 应该在 [0, 1] 范围内或为 NaN"
    assert isinstance(result['t_stat'], (float, np.floating)), "t_stat 应该是浮点数"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
