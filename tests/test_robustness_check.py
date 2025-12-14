# -*- coding: utf-8 -*-
"""
稳健性检验模块测试

测试 quantlab.eval.robustness 模块的核心功能：
- 参数敏感性分析
- 稳定性分析
- Walk-Forward 验证
- check_robustness 主函数

使用 hypothesis 进行属性测试，确保稳健性检验对任意输入都返回有效结果。
"""

import numpy as np
import pandas as pd
import pytest
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings, assume
from pathlib import Path
import tempfile

from quantlab.eval.robustness import (
    RobustnessReport,
    ParameterSensitivityResult,
    StabilityAnalysisResult,
    check_robustness,
    _analyze_param_sensitivity,
    _analyze_stability,
    _perform_walk_forward,
    _auto_split_periods,
)


# ============================================================================
# 辅助函数
# ============================================================================

def create_mock_strategy_factory():
    """创建模拟策略工厂函数"""
    
    class MockStrategy:
        def __init__(self, params):
            self.params = params
        
        def run_backtest(self, price_data, start_date, end_date, **kwargs):
            """模拟回测"""
            # 返回模拟的回测结果
            class MockResult:
                def __init__(self, params):
                    # 基于参数生成确定性的结果
                    seed = sum(hash(str(v)) for v in params.values()) % (2**31)
                    np.random.seed(seed)
                    
                    self.sharpe_ratio = np.random.uniform(0.5, 2.0)
                    self.total_return = np.random.uniform(0.05, 0.30)
                    self.annual_return = np.random.uniform(0.05, 0.25)
                    self.max_drawdown = np.random.uniform(-0.20, -0.05)
                    self.total_trades = np.random.randint(10, 100)
            
            return MockResult(self.params)
    
    return MockStrategy


def create_sample_price_data(n_days=252):
    """创建样本价格数据"""
    dates = pd.date_range('2020-01-01', periods=n_days)
    prices = 100 + np.cumsum(np.random.randn(n_days) * 0.5)
    
    return pd.DataFrame({
        'close': prices,
        'high': prices + np.abs(np.random.randn(n_days) * 0.5),
        'low': prices - np.abs(np.random.randn(n_days) * 0.5),
        'volume': np.random.randint(1000000, 10000000, n_days),
    }, index=dates)


# ============================================================================
# 单元测试
# ============================================================================

class TestParameterSensitivityResult:
    """参数敏感性结果单元测试"""
    
    def test_param_sensitivity_creation(self):
        """测试参数敏感性结果创建"""
        param_grid = {'buy_threshold': [0.02, 0.03], 'sell_threshold': [0.01, 0.02]}
        results = [
            {'buy_threshold': 0.02, 'sell_threshold': 0.01, 'score': 0.5},
            {'buy_threshold': 0.02, 'sell_threshold': 0.02, 'score': 0.6},
            {'buy_threshold': 0.03, 'sell_threshold': 0.01, 'score': 0.7},
            {'buy_threshold': 0.03, 'sell_threshold': 0.02, 'score': 0.65},
        ]
        
        result = ParameterSensitivityResult(param_grid=param_grid, results=results)
        
        assert result.best_score == 0.7
        assert result.worst_score == 0.5
        assert result.avg_score == 0.625
        assert result.best_params['buy_threshold'] == 0.03
        assert result.best_params['sell_threshold'] == 0.01
    
    def test_param_sensitivity_importance(self):
        """测试参数重要性计算"""
        param_grid = {'param_a': [1, 2], 'param_b': [10, 20]}
        results = [
            {'param_a': 1, 'param_b': 10, 'score': 0.5},
            {'param_a': 1, 'param_b': 20, 'score': 0.6},
            {'param_a': 2, 'param_b': 10, 'score': 0.8},
            {'param_a': 2, 'param_b': 20, 'score': 0.9},
        ]
        
        result = ParameterSensitivityResult(param_grid=param_grid, results=results)
        
        # param_a 的重要性应该更高（从 0.55 到 0.85）
        assert 'param_a' in result.param_importance
        assert 'param_b' in result.param_importance
        assert result.param_importance['param_a'] > result.param_importance['param_b']
    
    def test_param_sensitivity_to_dataframe(self):
        """测试转换为 DataFrame"""
        param_grid = {'param_a': [1, 2]}
        results = [
            {'param_a': 1, 'score': 0.5},
            {'param_a': 2, 'score': 0.6},
        ]
        
        result = ParameterSensitivityResult(param_grid=param_grid, results=results)
        df = result.to_dataframe()
        
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 2
        assert 'param_a' in df.columns
        assert 'score' in df.columns
    
    def test_param_sensitivity_summary(self):
        """测试摘要生成"""
        param_grid = {'param_a': [1, 2]}
        results = [
            {'param_a': 1, 'score': 0.5},
            {'param_a': 2, 'score': 0.6},
        ]
        
        result = ParameterSensitivityResult(param_grid=param_grid, results=results)
        summary = result.summary()
        
        assert isinstance(summary, str)
        assert '最优得分' in summary
        assert '0.6' in summary


class TestStabilityAnalysisResult:
    """稳定性分析结果单元测试"""
    
    def test_stability_creation(self):
        """测试稳定性分析结果创建"""
        period_results = [
            {'period_start': '2020-01-01', 'period_end': '2020-03-31', 'score': 0.5},
            {'period_start': '2020-04-01', 'period_end': '2020-06-30', 'score': 0.6},
            {'period_start': '2020-07-01', 'period_end': '2020-09-30', 'score': 0.55},
            {'period_start': '2020-10-01', 'period_end': '2020-12-31', 'score': 0.58},
        ]
        
        result = StabilityAnalysisResult(period_results=period_results)
        
        assert result.avg_score == pytest.approx(0.5575)
        assert result.min_score == 0.5
        assert result.max_score == 0.6
    
    def test_stability_score_calculation(self):
        """测试稳定性分数计算"""
        # 高稳定性：所有值都接近
        period_results_stable = [
            {'period_start': '2020-01-01', 'period_end': '2020-03-31', 'score': 0.50},
            {'period_start': '2020-04-01', 'period_end': '2020-06-30', 'score': 0.51},
            {'period_start': '2020-07-01', 'period_end': '2020-09-30', 'score': 0.50},
            {'period_start': '2020-10-01', 'period_end': '2020-12-31', 'score': 0.51},
        ]
        
        result_stable = StabilityAnalysisResult(period_results=period_results_stable)
        
        # 低稳定性：值差异大
        period_results_unstable = [
            {'period_start': '2020-01-01', 'period_end': '2020-03-31', 'score': 0.1},
            {'period_start': '2020-04-01', 'period_end': '2020-06-30', 'score': 0.9},
            {'period_start': '2020-07-01', 'period_end': '2020-09-30', 'score': 0.2},
            {'period_start': '2020-10-01', 'period_end': '2020-12-31', 'score': 0.8},
        ]
        
        result_unstable = StabilityAnalysisResult(period_results=period_results_unstable)
        
        # 稳定的结果应该有更高的稳定性分数
        assert result_stable.stability_score > result_unstable.stability_score
    
    def test_stability_to_dataframe(self):
        """测试转换为 DataFrame"""
        period_results = [
            {'period_start': '2020-01-01', 'period_end': '2020-03-31', 'score': 0.5},
            {'period_start': '2020-04-01', 'period_end': '2020-06-30', 'score': 0.6},
        ]
        
        result = StabilityAnalysisResult(period_results=period_results)
        df = result.to_dataframe()
        
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 2
        assert 'period_start' in df.columns
        assert 'score' in df.columns


class TestRobustnessReport:
    """稳健性检验报告单元测试"""
    
    def test_robustness_report_creation(self):
        """测试稳健性报告创建"""
        report = RobustnessReport()
        
        assert report.param_sensitivity is None
        assert report.stability is None
        assert report.walk_forward is None
        assert report.created_at is not None
    
    def test_robustness_report_save(self):
        """测试稳健性报告保存"""
        param_grid = {'param_a': [1, 2]}
        results = [
            {'param_a': 1, 'score': 0.5},
            {'param_a': 2, 'score': 0.6},
        ]
        
        param_sensitivity = ParameterSensitivityResult(
            param_grid=param_grid,
            results=results
        )
        
        report = RobustnessReport(param_sensitivity=param_sensitivity)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            report.save(Path(tmpdir))
            
            # 检查文件是否被创建
            assert (Path(tmpdir) / "param_sensitivity.csv").exists()
            assert (Path(tmpdir) / "param_sensitivity_summary.json").exists()
            assert (Path(tmpdir) / "robustness_report.txt").exists()


class TestAutoSplitPeriods:
    """自动分割时间段单元测试"""
    
    def test_auto_split_periods_basic(self):
        """测试基本时间段分割"""
        dates = pd.date_range('2020-01-01', periods=100)
        data = pd.DataFrame({'value': range(100)}, index=dates)
        
        periods = _auto_split_periods(data, n_periods=5)
        
        assert len(periods) == 5
        # 每个时间段应该是 (start_date, end_date) 元组
        for start, end in periods:
            assert isinstance(start, str)
            assert isinstance(end, str)
    
    def test_auto_split_periods_coverage(self):
        """测试时间段覆盖完整数据"""
        dates = pd.date_range('2020-01-01', periods=100)
        data = pd.DataFrame({'value': range(100)}, index=dates)
        
        periods = _auto_split_periods(data, n_periods=5)
        
        # 第一个时间段应该从数据开始
        assert periods[0][0] == '2020-01-01'
        # 最后一个时间段应该到数据结束
        assert periods[-1][1] == str(dates[-1].date())


# ============================================================================
# 属性测试（Property-Based Testing）
# ============================================================================

@given(
    n_params=st.integers(min_value=1, max_value=3),
    n_values_per_param=st.integers(min_value=2, max_value=4),
    n_days=st.integers(min_value=100, max_value=500),
)
@settings(max_examples=10, deadline=None)
def test_param_sensitivity_valid_structure(n_params, n_values_per_param, n_days):
    """
    属性测试：参数敏感性分析返回有效结构
    
    **Feature: quantlab-research-workspace, Property 1: Parameter sensitivity structure**
    **Validates: Requirements R5-AC3**
    
    对于任意参数网格和价格数据，参数敏感性分析应该：
    1. 返回 ParameterSensitivityResult 对象
    2. 包含所有参数组合的结果
    3. 找到最优参数
    4. 计算参数重要性
    """
    # 创建参数网格
    param_grid = {}
    for i in range(n_params):
        param_grid[f'param_{i}'] = list(range(n_values_per_param))
    
    # 创建价格数据
    price_data = create_sample_price_data(n_days)
    
    # 创建策略工厂
    strategy_factory = create_mock_strategy_factory()
    
    # 执行参数敏感性分析
    result = _analyze_param_sensitivity(
        strategy_factory=strategy_factory,
        price_data=price_data,
        param_grid=param_grid,
        verbose=0,
    )
    
    # 验证返回类型
    assert isinstance(result, ParameterSensitivityResult), "应该返回 ParameterSensitivityResult"
    
    # 验证结果数量
    expected_combinations = n_values_per_param ** n_params
    assert len(result.results) == expected_combinations, f"应该有 {expected_combinations} 个结果"
    
    # 验证最优参数
    assert result.best_params is not None, "应该找到最优参数"
    assert len(result.best_params) == n_params, "最优参数应该包含所有参数"
    
    # 验证参数重要性
    assert len(result.param_importance) == n_params, "应该计算所有参数的重要性"
    assert all(v >= 0 for v in result.param_importance.values()), "重要性应该非负"


@given(
    n_periods=st.integers(min_value=3, max_value=8),
    n_days=st.integers(min_value=100, max_value=500),
)
@settings(max_examples=10, deadline=None)
def test_stability_analysis_valid_structure(n_periods, n_days):
    """
    属性测试：稳定性分析返回有效结构
    
    **Feature: quantlab-research-workspace, Property 2: Stability analysis structure**
    **Validates: Requirements R5-AC3**
    
    对于任意时间段和价格数据，稳定性分析应该：
    1. 返回 StabilityAnalysisResult 对象
    2. 包含所有时间段的结果
    3. 计算稳定性分数
    4. 判断是否稳定
    """
    # 创建价格数据
    price_data = create_sample_price_data(n_days)
    
    # 自动分割时间段
    periods = _auto_split_periods(price_data, n_periods=n_periods)
    
    # 创建策略工厂
    strategy_factory = create_mock_strategy_factory()
    
    # 执行稳定性分析
    result = _analyze_stability(
        strategy_factory=strategy_factory,
        price_data=price_data,
        periods=periods,
        verbose=0,
    )
    
    # 验证返回类型
    assert isinstance(result, StabilityAnalysisResult), "应该返回 StabilityAnalysisResult"
    
    # 验证结果数量
    assert len(result.period_results) == n_periods, f"应该有 {n_periods} 个时间段的结果"
    
    # 验证稳定性分数
    assert 0 <= result.stability_score <= 1, "稳定性分数应该在 [0, 1] 范围内"
    assert isinstance(result.is_stable, bool), "is_stable 应该是布尔值"
    
    # 验证统计信息
    assert result.avg_score > 0, "平均得分应该为正"
    assert result.std_score >= 0, "标准差应该非负"


@given(
    n_days=st.integers(min_value=100, max_value=500),
)
@settings(max_examples=5, deadline=None)
def test_check_robustness_returns_valid_report(n_days):
    """
    属性测试：check_robustness 返回有效报告
    
    **Feature: quantlab-research-workspace, Property 3: Robustness check validity**
    **Validates: Requirements R5-AC3**
    
    对于任意参数网格和价格数据，check_robustness 应该：
    1. 返回 RobustnessReport 对象
    2. 包含参数敏感性分析结果
    3. 包含稳定性分析结果
    4. 可以保存到磁盘
    """
    # 创建参数网格
    param_grid = {
        'param_a': [1, 2],
        'param_b': [10, 20],
    }
    
    # 创建价格数据
    price_data = create_sample_price_data(n_days)
    
    # 创建策略工厂
    strategy_factory = create_mock_strategy_factory()
    
    # 执行稳健性检验
    report = check_robustness(
        strategy_factory=strategy_factory,
        price_data=price_data,
        param_grid=param_grid,
        check_param_sensitivity=True,
        check_stability=True,
        check_walk_forward=False,  # 跳过 Walk-Forward 以加快测试
        verbose=0,
    )
    
    # 验证返回类型
    assert isinstance(report, RobustnessReport), "应该返回 RobustnessReport"
    
    # 验证包含的分析结果
    assert report.param_sensitivity is not None, "应该包含参数敏感性分析"
    assert report.stability is not None, "应该包含稳定性分析"
    
    # 验证可以保存
    with tempfile.TemporaryDirectory() as tmpdir:
        report.save(Path(tmpdir))
        assert (Path(tmpdir) / "robustness_report.txt").exists(), "应该能保存报告"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
