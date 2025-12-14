"""
策略评估模块测试

测试 quantlab.eval.strategy 模块的核心功能：
- 收益、波动率、夏普比率等绩效指标计算
- 最大回撤、卡尔玛比率等风险指标计算
- 胜率、盈亏比等交易统计
- 归因分析
- evaluate_strategy 主函数

使用 hypothesis 进行属性测试，确保策略评估对任意回测结果都返回有效报告。
"""

import numpy as np
import pandas as pd
import pytest
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings, assume

from quantlab.eval.strategy import (
    StrategyReport,
    evaluate_strategy,
    _calculate_annual_return,
    _calculate_sharpe,
    _calculate_max_drawdown,
    _calculate_win_rate,
    _calculate_profit_factor,
    _perform_attribution,
    _calculate_risk_adjusted_metrics,
)

from quantlab.engines.backtest.interface import BacktestResult


# ============================================================================
# 单元测试
# ============================================================================

class TestCalculateAnnualReturn:
    """年化收益率计算单元测试"""
    
    def test_annual_return_positive(self):
        """测试正收益"""
        equity_curve = pd.Series([1.0, 1.1, 1.2, 1.3, 1.4])
        annual_return = _calculate_annual_return(equity_curve, periods_per_year=252)
        
        # 应该是正的
        assert annual_return > 0
    
    def test_annual_return_negative(self):
        """测试负收益"""
        equity_curve = pd.Series([1.0, 0.9, 0.8, 0.7, 0.6])
        annual_return = _calculate_annual_return(equity_curve, periods_per_year=252)
        
        # 应该是负的
        assert annual_return < 0
    
    def test_annual_return_flat(self):
        """测试平坦收益"""
        equity_curve = pd.Series([1.0, 1.0, 1.0, 1.0, 1.0])
        annual_return = _calculate_annual_return(equity_curve, periods_per_year=252)
        
        # 应该接近 0
        assert np.isclose(annual_return, 0.0)
    
    def test_annual_return_insufficient_data(self):
        """测试数据不足"""
        equity_curve = pd.Series([1.0])
        annual_return = _calculate_annual_return(equity_curve, periods_per_year=252)
        
        # 应该返回 0
        assert annual_return == 0.0


class TestCalculateSharpe:
    """夏普比率计算单元测试"""
    
    def test_sharpe_positive_return(self):
        """测试正收益的夏普比率"""
        equity_curve = pd.Series(np.cumprod(1 + np.random.randn(252) * 0.01))
        sharpe = _calculate_sharpe(equity_curve, risk_free_rate=0.02, periods_per_year=252)
        
        # 应该是有限的数值
        assert np.isfinite(sharpe)
    
    def test_sharpe_zero_volatility(self):
        """测试零波动率的夏普比率"""
        equity_curve = pd.Series([1.0, 1.0, 1.0, 1.0, 1.0])
        sharpe = _calculate_sharpe(equity_curve, risk_free_rate=0.02, periods_per_year=252)
        
        # 波动率为 0 时应该返回 0
        assert sharpe == 0.0
    
    def test_sharpe_insufficient_data(self):
        """测试数据不足"""
        equity_curve = pd.Series([1.0])
        sharpe = _calculate_sharpe(equity_curve, risk_free_rate=0.02, periods_per_year=252)
        
        # 应该返回 0
        assert sharpe == 0.0


class TestCalculateMaxDrawdown:
    """最大回撤计算单元测试"""
    
    def test_max_drawdown_basic(self):
        """测试基本最大回撤"""
        equity_curve = pd.Series([1.0, 1.2, 0.8, 1.0, 1.1])
        max_dd, duration = _calculate_max_drawdown(equity_curve)
        
        # 最大回撤应该是从 1.2 到 0.8
        expected_dd = (0.8 - 1.2) / 1.2
        assert np.isclose(max_dd, abs(expected_dd))
    
    def test_max_drawdown_no_drawdown(self):
        """测试无回撤"""
        equity_curve = pd.Series([1.0, 1.1, 1.2, 1.3, 1.4])
        max_dd, duration = _calculate_max_drawdown(equity_curve)
        
        # 应该是 0
        assert max_dd == 0.0
    
    def test_max_drawdown_duration(self):
        """测试回撤持续时间"""
        equity_curve = pd.Series([1.0, 1.2, 1.1, 1.0, 0.9, 1.0, 1.1])
        max_dd, duration = _calculate_max_drawdown(equity_curve)
        
        # 应该有持续时间
        assert duration > 0
    
    def test_max_drawdown_insufficient_data(self):
        """测试数据不足"""
        equity_curve = pd.Series([1.0])
        max_dd, duration = _calculate_max_drawdown(equity_curve)
        
        # 应该返回 0
        assert max_dd == 0.0
        assert duration == 0


class TestCalculateWinRate:
    """胜率计算单元测试"""
    
    def test_win_rate_all_wins(self):
        """测试全胜"""
        trades = pd.DataFrame({
            'action': ['BUY', 'SELL', 'BUY', 'SELL'],
            'price': [100, 110, 100, 120],
            'trigger': ['signal1', 'signal2', 'signal1', 'signal2'],
        })
        
        win_rate = _calculate_win_rate(trades)
        
        # 应该是 100%
        assert win_rate == 1.0
    
    def test_win_rate_all_losses(self):
        """测试全亏"""
        trades = pd.DataFrame({
            'action': ['BUY', 'SELL', 'BUY', 'SELL'],
            'price': [100, 90, 100, 80],
            'trigger': ['signal1', 'signal2', 'signal1', 'signal2'],
        })
        
        win_rate = _calculate_win_rate(trades)
        
        # 应该是 0%
        assert win_rate == 0.0
    
    def test_win_rate_mixed(self):
        """测试混合胜负"""
        trades = pd.DataFrame({
            'action': ['BUY', 'SELL', 'BUY', 'SELL'],
            'price': [100, 110, 100, 90],
            'trigger': ['signal1', 'signal2', 'signal1', 'signal2'],
        })
        
        win_rate = _calculate_win_rate(trades)
        
        # 应该是 50%
        assert win_rate == 0.5
    
    def test_win_rate_no_trades(self):
        """测试无交易"""
        trades = pd.DataFrame({
            'action': [],
            'price': [],
            'trigger': [],
        })
        
        win_rate = _calculate_win_rate(trades)
        
        # 应该返回 None
        assert win_rate is None


class TestCalculateProfitFactor:
    """盈亏比计算单元测试"""
    
    def test_profit_factor_basic(self):
        """测试基本盈亏比"""
        trades = pd.DataFrame({
            'action': ['BUY', 'SELL', 'BUY', 'SELL'],
            'price': [100, 110, 100, 95],
            'trigger': ['signal1', 'signal2', 'signal1', 'signal2'],
        })
        
        pf = _calculate_profit_factor(trades)
        
        # 盈利 10，亏损 5，盈亏比应该是 2.0
        assert np.isclose(pf, 2.0)
    
    def test_profit_factor_no_losses(self):
        """测试无亏损"""
        trades = pd.DataFrame({
            'action': ['BUY', 'SELL', 'BUY', 'SELL'],
            'price': [100, 110, 100, 120],
            'trigger': ['signal1', 'signal2', 'signal1', 'signal2'],
        })
        
        pf = _calculate_profit_factor(trades)
        
        # 应该是无穷大
        assert np.isinf(pf)
    
    def test_profit_factor_no_trades(self):
        """测试无交易"""
        trades = pd.DataFrame({
            'action': [],
            'price': [],
            'trigger': [],
        })
        
        pf = _calculate_profit_factor(trades)
        
        # 应该返回 None
        assert pf is None


class TestPerformAttribution:
    """归因分析单元测试"""
    
    def test_attribution_basic(self):
        """测试基本归因分析"""
        trades = pd.DataFrame({
            'action': ['BUY', 'SELL', 'BUY', 'SELL'],
            'price': [100, 110, 100, 120],
            'trigger': ['signal1', 'signal2', 'signal1', 'signal2'],
        })
        
        attribution = _perform_attribution(trades)
        
        # 应该包含买卖触发统计
        assert 'buy_triggers' in attribution
        assert 'sell_triggers' in attribution
        assert attribution['buy_triggers']['signal1'] == 2
        assert attribution['sell_triggers']['signal2'] == 2
    
    def test_attribution_empty_trades(self):
        """测试空交易"""
        trades = pd.DataFrame({
            'action': [],
            'price': [],
            'trigger': [],
        })
        
        attribution = _perform_attribution(trades)
        
        # 应该返回空字典
        assert attribution == {}


class TestCalculateRiskAdjustedMetrics:
    """风险调整指标计算单元测试"""
    
    def test_risk_adjusted_metrics_basic(self):
        """测试基本风险调整指标"""
        equity_curve = pd.Series(np.cumprod(1 + np.random.randn(252) * 0.01))
        metrics = _calculate_risk_adjusted_metrics(
            equity_curve,
            risk_free_rate=0.02,
            periods_per_year=252
        )
        
        # 应该包含索提诺比率和卡尔玛比率
        assert 'sortino_ratio' in metrics
        assert 'calmar_ratio' in metrics
        assert np.isfinite(metrics['sortino_ratio'])
        assert np.isfinite(metrics['calmar_ratio'])
    
    def test_risk_adjusted_metrics_insufficient_data(self):
        """测试数据不足"""
        equity_curve = pd.Series([1.0])
        metrics = _calculate_risk_adjusted_metrics(
            equity_curve,
            risk_free_rate=0.02,
            periods_per_year=252
        )
        
        # 应该返回 0
        assert metrics['sortino_ratio'] == 0.0
        assert metrics['calmar_ratio'] == 0.0


class TestStrategyReport:
    """StrategyReport 数据类单元测试"""
    
    def test_strategy_report_creation(self):
        """测试 StrategyReport 创建"""
        report = StrategyReport(
            strategy_name='test_strategy',
            total_return=0.15,
            annual_return=0.10,
            volatility=0.15,
            max_drawdown=0.10,
            max_drawdown_duration=30,
            sharpe_ratio=1.5,
            sortino_ratio=2.0,
            calmar_ratio=1.0,
            total_trades=100,
            win_rate=0.55,
            profit_factor=1.5,
        )
        
        assert report.strategy_name == 'test_strategy'
        assert report.total_return == 0.15
        assert report.sharpe_ratio == 1.5
    
    def test_strategy_report_to_dict(self):
        """测试 StrategyReport 转换为字典"""
        report = StrategyReport(
            strategy_name='test_strategy',
            total_return=0.15,
            annual_return=0.10,
            volatility=0.15,
            max_drawdown=0.10,
            max_drawdown_duration=30,
            sharpe_ratio=1.5,
            sortino_ratio=2.0,
            calmar_ratio=1.0,
        )
        
        d = report.to_dict()
        assert d['strategy_name'] == 'test_strategy'
        assert d['total_return'] == 0.15
        assert 'sharpe_ratio' in d
    
    def test_strategy_report_str(self):
        """测试 StrategyReport 字符串表示"""
        report = StrategyReport(
            strategy_name='test_strategy',
            total_return=0.15,
            annual_return=0.10,
            volatility=0.15,
            max_drawdown=0.10,
            max_drawdown_duration=30,
            sharpe_ratio=1.5,
            sortino_ratio=2.0,
            calmar_ratio=1.0,
        )
        
        s = str(report)
        assert 'test_strategy' in s
        assert '15.00%' in s


class TestEvaluateStrategy:
    """evaluate_strategy 主函数单元测试"""
    
    def test_evaluate_strategy_basic(self):
        """测试基本策略评估"""
        # 创建模拟回测结果
        dates = pd.date_range('2020-01-01', periods=252)
        equity_curve = pd.Series(np.cumprod(1 + np.random.randn(252) * 0.01), index=dates)
        
        trades = pd.DataFrame({
            'action': ['BUY', 'SELL'] * 50,
            'price': np.random.uniform(100, 120, 100),
            'trigger': ['signal1', 'signal2'] * 50,
        })
        
        positions = pd.DataFrame({
            'date': dates[:100],
            'symbol': 'TEST',
            'quantity': 100,
            'price': np.random.uniform(100, 120, 100),
        })
        
        result = BacktestResult(
            equity_curve=equity_curve,
            trades=trades,
            positions=positions,
            metrics={},
            logs=[],
            output_path=None,
            run_meta={},
        )
        
        report = evaluate_strategy(result, strategy_name='test_strategy')
        
        assert isinstance(report, StrategyReport)
        assert report.strategy_name == 'test_strategy'
        assert report.total_trades == 100
    
    def test_evaluate_strategy_with_benchmark(self):
        """测试带基准的策略评估"""
        dates = pd.date_range('2020-01-01', periods=252)
        equity_curve = pd.Series(np.cumprod(1 + np.random.randn(252) * 0.01), index=dates)
        benchmark_returns = pd.Series(np.random.randn(252) * 0.005, index=dates)
        
        trades = pd.DataFrame({
            'action': ['BUY', 'SELL'] * 50,
            'price': np.random.uniform(100, 120, 100),
            'trigger': ['signal1', 'signal2'] * 50,
        })
        
        positions = pd.DataFrame({
            'date': dates[:100],
            'symbol': 'TEST',
            'quantity': 100,
            'price': np.random.uniform(100, 120, 100),
        })
        
        result = BacktestResult(
            equity_curve=equity_curve,
            trades=trades,
            positions=positions,
            metrics={},
            logs=[],
            output_path=None,
            run_meta={},
        )
        
        report = evaluate_strategy(
            result,
            strategy_name='test_strategy',
            benchmark_returns=benchmark_returns
        )
        
        assert isinstance(report, StrategyReport)
        assert report.information_ratio is not None
    
    def test_evaluate_strategy_insufficient_data(self):
        """测试数据不足的策略评估"""
        equity_curve = pd.Series([1.0])
        trades = pd.DataFrame({
            'action': [],
            'price': [],
            'trigger': [],
        })
        positions = pd.DataFrame()
        
        result = BacktestResult(
            equity_curve=equity_curve,
            trades=trades,
            positions=positions,
            metrics={},
            logs=[],
            output_path=None,
            run_meta={},
        )
        
        report = evaluate_strategy(result)
        
        assert isinstance(report, StrategyReport)
        assert report.total_return == 0.0


# ============================================================================
# 属性测试（Property-Based Testing）
# ============================================================================

@given(
    n=st.integers(min_value=50, max_value=500),
    seed=st.integers(min_value=0, max_value=2**31 - 1)
)
@settings(max_examples=10, deadline=None)
def test_evaluate_strategy_returns_valid_report(n, seed):
    """
    属性测试：evaluate_strategy 对任意回测结果返回有效报告
    
    **Feature: quantlab-research-workspace, Property 1: Strategy evaluation returns valid report**
    **Validates: Requirements R5-AC2, R5-AC4**
    
    对于任意回测结果，evaluate_strategy 应该：
    1. 返回 StrategyReport 对象
    2. 包含有效的绩效指标
    3. 包含有效的风险指标
    4. 包含交易统计（如果有交易）
    """
    np.random.seed(seed)
    
    # 生成随机权益曲线
    dates = pd.date_range('2020-01-01', periods=n)
    daily_returns = np.random.randn(n) * 0.01
    equity_curve = pd.Series(np.cumprod(1 + daily_returns), index=dates)
    
    # 生成随机交易
    max_trades = max(11, min(100, n // 5))  # 确保 max_trades > 10
    n_trades = np.random.randint(10, max_trades)
    trades = pd.DataFrame({
        'action': np.random.choice(['BUY', 'SELL'], n_trades),
        'price': np.random.uniform(100, 120, n_trades),
        'trigger': np.random.choice(['signal1', 'signal2', 'signal3'], n_trades),
    })
    
    # 生成随机持仓
    n_positions = min(50, max(1, n_trades))
    position_indices = np.random.choice(len(dates), n_positions, replace=True)
    positions = pd.DataFrame({
        'date': dates[position_indices],
        'symbol': 'TEST',
        'quantity': np.random.randint(1, 1000, n_positions),
        'price': np.random.uniform(100, 120, n_positions),
    })
    
    # 创建回测结果
    result = BacktestResult(
        equity_curve=equity_curve,
        trades=trades,
        positions=positions,
        metrics={},
        logs=[],
        output_path=None,
        run_meta={},
    )
    
    # 执行策略评估
    report = evaluate_strategy(result, strategy_name='test_strategy')
    
    # 验证返回类型
    assert isinstance(report, StrategyReport), "应该返回 StrategyReport 对象"
    
    # 验证基本属性
    assert report.strategy_name == 'test_strategy', "策略名称应该被保留"
    
    # 验证绩效指标
    assert isinstance(report.total_return, (float, np.floating)), "总收益率应该是浮点数"
    assert isinstance(report.annual_return, (float, np.floating)), "年化收益率应该是浮点数"
    assert isinstance(report.volatility, (float, np.floating)), "波动率应该是浮点数"
    
    # 验证风险指标
    assert isinstance(report.max_drawdown, (float, np.floating)), "最大回撤应该是浮点数"
    assert isinstance(report.max_drawdown_duration, (int, np.integer)), "回撤持续时间应该是整数"
    assert report.max_drawdown >= 0, "最大回撤应该非负"
    
    # 验证风险调整指标
    assert isinstance(report.sharpe_ratio, (float, np.floating)), "夏普比率应该是浮点数"
    assert isinstance(report.sortino_ratio, (float, np.floating)), "索提诺比率应该是浮点数"
    assert isinstance(report.calmar_ratio, (float, np.floating)), "卡尔玛比率应该是浮点数"
    
    # 验证交易统计
    assert isinstance(report.total_trades, (int, np.integer)), "总交易次数应该是整数"
    assert report.total_trades >= 0, "总交易次数应该非负"
    
    # 如果有交易，胜率应该在 [0, 1] 范围内
    if report.win_rate is not None:
        assert 0 <= report.win_rate <= 1, "胜率应该在 [0, 1] 范围内"
    
    # 如果有交易，盈亏比应该非负
    if report.profit_factor is not None:
        assert report.profit_factor >= 0, "盈亏比应该非负"


@given(
    n=st.integers(min_value=50, max_value=500),
    seed=st.integers(min_value=0, max_value=2**31 - 1)
)
@settings(max_examples=10, deadline=None)
def test_strategy_metrics_consistency(n, seed):
    """
    属性测试：策略指标的一致性
    
    **Feature: quantlab-research-workspace, Property 2: Strategy metrics consistency**
    **Validates: Requirements R5-AC2**
    
    对于任意回测结果，策略指标应该满足：
    1. 总收益率应该与权益曲线一致
    2. 最大回撤应该非负
    3. 波动率应该非负
    4. 夏普比率应该是有限的
    """
    np.random.seed(seed)
    
    # 生成随机权益曲线
    dates = pd.date_range('2020-01-01', periods=n)
    daily_returns = np.random.randn(n) * 0.01
    equity_curve = pd.Series(np.cumprod(1 + daily_returns), index=dates)
    
    # 创建回测结果
    result = BacktestResult(
        equity_curve=equity_curve,
        trades=pd.DataFrame({'action': [], 'price': [], 'trigger': []}),
        positions=pd.DataFrame(),
        metrics={},
        logs=[],
        output_path=None,
        run_meta={},
    )
    
    # 执行策略评估
    report = evaluate_strategy(result)
    
    # 验证总收益率与权益曲线一致
    expected_total_return = equity_curve.iloc[-1] / equity_curve.iloc[0] - 1
    assert np.isclose(report.total_return, expected_total_return, rtol=1e-5), \
        "总收益率应该与权益曲线一致"
    
    # 验证最大回撤非负
    assert report.max_drawdown >= 0, "最大回撤应该非负"
    
    # 验证波动率非负
    assert report.volatility >= 0, "波动率应该非负"
    
    # 验证夏普比率是有限的
    assert np.isfinite(report.sharpe_ratio), "夏普比率应该是有限的"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

