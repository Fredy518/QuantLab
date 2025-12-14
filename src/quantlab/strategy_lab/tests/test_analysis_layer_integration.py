"""
分析层集成测试

测试 analysis 层的各个组件：
- PerformanceAnalyzer 的性能分析
- EconomicMetrics 的经济指标计算
- IC/IR 分析功能
"""

import pytest
import numpy as np
import pandas as pd
from datetime import datetime, timedelta


class TestPerformanceAnalysis:
    """测试绩效分析功能"""
    
    @pytest.fixture
    def sample_equity_curve(self):
        """创建示例权益曲线"""
        dates = pd.date_range(start='2020-01-01', periods=252, freq='D')
        # 模拟一个有波动的权益曲线
        np.random.seed(42)
        returns = np.random.normal(0.0005, 0.02, 252)
        equity = 100 * np.cumprod(1 + returns)
        return pd.Series(equity, index=dates)
    
    def test_calculate_metrics_basic(self, sample_equity_curve):
        """测试基本绩效指标计算"""
        from quantlab.strategy_lab.analysis import calculate_metrics
        
        metrics = calculate_metrics(sample_equity_curve)
        
        # 验证返回的指标对象
        assert hasattr(metrics, 'total_return')
        assert hasattr(metrics, 'annual_return')
        assert hasattr(metrics, 'volatility')
        assert hasattr(metrics, 'sharpe_ratio')
        assert hasattr(metrics, 'max_drawdown')
    
    def test_calculate_metrics_empty_curve(self):
        """测试空权益曲线"""
        from quantlab.strategy_lab.analysis import calculate_metrics
        
        empty_curve = pd.Series(dtype=float)
        metrics = calculate_metrics(empty_curve)
        
        assert metrics.total_return == 0.0
        assert metrics.annual_return == 0.0
    
    def test_performance_metrics_to_dict(self, sample_equity_curve):
        """测试指标转换为字典"""
        from quantlab.strategy_lab.analysis import calculate_metrics
        
        metrics = calculate_metrics(sample_equity_curve)
        metrics_dict = metrics.to_dict()
        
        assert isinstance(metrics_dict, dict)
        assert '总收益率 (%)' in metrics_dict
        assert '年化收益率 (%)' in metrics_dict
        assert '夏普比率' in metrics_dict


class TestEconomicMetrics:
    """测试经济指标计算"""
    
    @pytest.fixture
    def sample_returns(self):
        """创建示例收益率序列"""
        np.random.seed(42)
        returns = np.random.normal(0.0005, 0.02, 252)
        return pd.Series(returns)
    
    @pytest.fixture
    def sample_equity(self, sample_returns):
        """创建示例权益曲线"""
        return (1 + sample_returns).cumprod() * 100
    
    def test_annualized_return(self, sample_returns):
        """测试年化收益率计算"""
        from quantlab.strategy_lab.analysis import calculate_annualized_return
        
        ann_return = calculate_annualized_return(sample_returns)
        
        # 年化收益率应该是一个合理的数值
        assert isinstance(ann_return, float)
        assert -1.0 < ann_return < 10.0  # 合理范围
    
    def test_sharpe_ratio(self, sample_returns):
        """测试夏普比率计算"""
        from quantlab.strategy_lab.analysis import calculate_sharpe_ratio
        
        sharpe = calculate_sharpe_ratio(sample_returns, risk_free_rate=0.02)
        
        assert isinstance(sharpe, float)
        assert -10.0 < sharpe < 10.0  # 合理范围
    
    def test_max_drawdown(self, sample_equity):
        """测试最大回撤计算"""
        from quantlab.strategy_lab.analysis import calculate_max_drawdown
        
        max_dd, duration = calculate_max_drawdown(sample_equity)
        
        assert isinstance(max_dd, float)
        assert 0.0 <= max_dd <= 1.0  # 回撤应该在 0-100% 之间
        assert isinstance(duration, int)
        assert duration >= 0
    
    def test_sortino_ratio(self, sample_returns):
        """测试索提诺比率计算"""
        from quantlab.strategy_lab.analysis import calculate_sortino_ratio
        
        sortino = calculate_sortino_ratio(sample_returns)
        
        assert isinstance(sortino, float)
    
    def test_calmar_ratio(self, sample_returns, sample_equity):
        """测试卡尔玛比率计算"""
        from quantlab.strategy_lab.analysis import calculate_calmar_ratio
        
        calmar = calculate_calmar_ratio(sample_returns, sample_equity)
        
        assert isinstance(calmar, float)
    
    def test_economic_metrics_calculator(self, sample_returns):
        """测试经济指标计算器"""
        from quantlab.strategy_lab.analysis import EconomicMetricsCalculator
        
        calculator = EconomicMetricsCalculator.from_returns(sample_returns)
        metrics = calculator.compute_all()
        
        assert hasattr(metrics, 'annualized_return')
        assert hasattr(metrics, 'sharpe_ratio')
        assert hasattr(metrics, 'max_drawdown')
        assert hasattr(metrics, 'sortino_ratio')
        assert hasattr(metrics, 'calmar_ratio')
    
    def test_economic_metrics_to_dict(self, sample_returns):
        """测试经济指标转换为字典"""
        from quantlab.strategy_lab.analysis import EconomicMetricsCalculator
        
        calculator = EconomicMetricsCalculator.from_returns(sample_returns)
        metrics = calculator.compute_all()
        metrics_dict = metrics.to_dict()
        
        assert isinstance(metrics_dict, dict)
        assert '年化收益率 (%)' in metrics_dict
        assert '夏普比率' in metrics_dict


class TestICAnalysis:
    """测试 IC/IR 分析功能"""
    
    @pytest.fixture
    def sample_factor_data(self):
        """创建示例因子数据"""
        np.random.seed(42)
        n = 500
        
        # 创建有一定预测能力的因子
        factor = np.random.randn(n)
        noise = np.random.randn(n) * 0.5
        returns = 0.1 * factor + noise  # 因子有 10% 的预测能力
        
        dates = pd.date_range(start='2020-01-01', periods=n, freq='D')
        
        return pd.DataFrame({
            'date': dates,
            'factor': factor,
            'returns': returns
        })
    
    def test_calculate_ic(self, sample_factor_data):
        """测试 IC 计算"""
        from quantlab.strategy_lab.analysis import calculate_ic
        
        ic = calculate_ic(
            sample_factor_data['factor'],
            sample_factor_data['returns']
        )
        
        assert isinstance(ic, float)
        assert -1.0 <= ic <= 1.0
        # 由于因子有预测能力，IC 应该为正
        assert ic > 0
    
    def test_calculate_rank_ic(self, sample_factor_data):
        """测试 Rank IC 计算"""
        from quantlab.strategy_lab.analysis import calculate_rank_ic
        
        rank_ic = calculate_rank_ic(
            sample_factor_data['factor'],
            sample_factor_data['returns']
        )
        
        assert isinstance(rank_ic, float)
        assert -1.0 <= rank_ic <= 1.0
    
    def test_cross_sectional_ic_analyzer(self, sample_factor_data):
        """测试横截面 IC 分析器"""
        from quantlab.strategy_lab.analysis import CrossSectionalICAnalyzer
        
        analyzer = CrossSectionalICAnalyzer(
            df=sample_factor_data,
            factor_col='factor',
            returns_col='returns',
            date_col='date',
            min_obs=5
        )
        
        result = analyzer.run()
        
        assert result.feature == 'factor'
        assert result.target == 'returns'
        assert hasattr(result.stats, 'ic_mean')
        assert hasattr(result.stats, 'icir')
        assert hasattr(result.stats, 'p_value')
    
    def test_ic_stats_to_dict(self, sample_factor_data):
        """测试 IC 统计结果转换为字典"""
        from quantlab.strategy_lab.analysis import CrossSectionalICAnalyzer
        
        analyzer = CrossSectionalICAnalyzer(
            df=sample_factor_data,
            factor_col='factor',
            returns_col='returns',
            date_col='date',
            min_obs=5
        )
        
        result = analyzer.run()
        stats_dict = result.stats.to_dict()
        
        assert isinstance(stats_dict, dict)
        assert 'IC均值' in stats_dict
        assert 'ICIR' in stats_dict


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
