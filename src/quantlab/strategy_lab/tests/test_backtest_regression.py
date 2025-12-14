"""
回测回归测试

针对典型策略（ERP、MA50、组合）的自动化回测测试，用于验证：
1. 回测功能正常
2. 关键指标在合理范围内
3. 交易逻辑正确
4. 数据完整性
"""

import sys
from pathlib import Path
from typing import Dict, Any
import pandas as pd
import numpy as np

try:
    import pytest
    HAS_PYTEST = True
except ImportError:
    HAS_PYTEST = False
    # 创建占位对象
    class MockPytest:
        @staticmethod
        def skip(msg):
            raise Exception(f"跳过测试: {msg}")
    pytest = MockPytest()

# 添加项目根目录
ROOT_DIR = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))

from quantlab.strategy_lab.runner import SingleRunner
from quantlab.strategy_lab.strategies.timing_strategy import BacktestResult


def run_erp_strategy(ts_code='000300.SH', start_date='2007-01-01', end_date=None, data_dir='data'):
    """Helper function to run ERP strategy using SingleRunner."""
    config = {
        'strategy_type': 'erp',
        'ts_code': ts_code,
        'start_date': start_date,
        'end_date': end_date,
        'data_dir': data_dir,
        'output_dir': 'outputs/test',
    }
    runner = SingleRunner(config)
    # We need to get the backtest result directly
    price_data = runner._load_price_data()
    strategy = runner._create_strategy()
    return runner._run_backtest(strategy, price_data)


def run_ma50_strategy(ts_code='000300.SH', start_date='2007-01-01', end_date=None, data_dir='data'):
    """Helper function to run MA50 strategy using SingleRunner."""
    config = {
        'strategy_type': 'ma50',
        'ts_code': ts_code,
        'start_date': start_date,
        'end_date': end_date,
        'data_dir': data_dir,
        'output_dir': 'outputs/test',
    }
    runner = SingleRunner(config)
    price_data = runner._load_price_data()
    strategy = runner._create_strategy()
    return runner._run_backtest(strategy, price_data)


def run_combined_strategy(ts_code='000300.SH', start_date='2007-01-01', end_date=None, data_dir='data'):
    """Helper function to run combined strategy using SingleRunner."""
    config = {
        'strategy_type': 'combined',
        'ts_code': ts_code,
        'start_date': start_date,
        'end_date': end_date,
        'data_dir': data_dir,
        'output_dir': 'outputs/test',
    }
    runner = SingleRunner(config)
    price_data = runner._load_price_data()
    strategy = runner._create_strategy()
    return runner._run_backtest(strategy, price_data)


# 测试配置
TEST_CONFIG = {
    'ts_code': '000300.SH',
    'start_date': '2010-01-01',
    'end_date': '2020-12-31',
    'data_dir': 'data',
    'initial_capital': 1000000.0,
    'commission': 0.001
}

# 基准值（基于历史回测结果，可根据实际情况调整）
# 注意：如果指标数据不存在或条件不满足，交易次数可能为 0，这是合理的
BASELINE_METRICS = {
    'erp': {
        'min_total_return': -20.0,  # 最低总收益率 %
        'max_total_return': 200.0,  # 最高总收益率 %
        'min_sharpe_ratio': -1.0,   # 最低夏普比率
        'max_sharpe_ratio': 2.0,    # 最高夏普比率
        'min_trades': 0,            # 最少交易次数（允许 0，如果数据不可用或条件不满足）
        'max_trades': 50,            # 最多交易次数
    },
    'ma50': {
        'min_total_return': -30.0,
        'max_total_return': 150.0,
        'min_sharpe_ratio': -1.5,
        'max_sharpe_ratio': 1.5,
        'min_trades': 0,            # 允许 0 交易
        'max_trades': 100,
    },
    'combined': {
        'min_total_return': -25.0,
        'max_total_return': 180.0,
        'min_sharpe_ratio': -1.2,
        'max_sharpe_ratio': 1.8,
        'min_trades': 0,            # 允许 0 交易
        'max_trades': 80,
    }
}


class TestBacktestRegression:
    """回测回归测试类"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """测试前准备"""
        self.config = TEST_CONFIG.copy()
        self.baselines = BASELINE_METRICS.copy()
    
    def check_data_availability(self, data_dir: str = 'data') -> Dict[str, bool]:
        """
        检查数据文件可用性
        
        Returns
        -------
        Dict[str, bool]
            数据可用性字典
        """
        data_path = Path(ROOT_DIR) / data_dir
        availability = {
            'valuation': (data_path / 'monthly' / 'valuation.csv').exists(),
            'market_breadth': (data_path / 'weekly' / 'market_breadth.csv').exists(),
        }
        return availability
    
    def validate_result(self, result: BacktestResult, strategy_name: str):
        """
        验证回测结果
        
        Parameters
        ----------
        result : BacktestResult
            回测结果
        strategy_name : str
            策略名称
        """
        baseline = self.baselines[strategy_name]
        
        # 检查结果对象完整性
        assert result is not None, f"{strategy_name} 回测结果为空"
        assert hasattr(result, 'total_return'), "缺少 total_return 属性"
        assert hasattr(result, 'sharpe_ratio'), "缺少 sharpe_ratio 属性"
        assert hasattr(result, 'total_trades'), "缺少 total_trades 属性"
        assert hasattr(result, 'equity_curve'), "缺少 equity_curve 属性"
        assert hasattr(result, 'trades'), "缺少 trades 属性"
        
        # 检查权益曲线
        assert not result.equity_curve.empty, "权益曲线为空"
        assert len(result.equity_curve) > 0, "权益曲线无数据"
        assert result.equity_curve.index.is_monotonic_increasing, "权益曲线日期不单调递增"
        
        # 检查关键指标范围
        assert baseline['min_total_return'] <= result.total_return <= baseline['max_total_return'], \
            f"总收益率 {result.total_return:.2f}% 超出范围 [{baseline['min_total_return']}, {baseline['max_total_return']}]"
        
        assert baseline['min_sharpe_ratio'] <= result.sharpe_ratio <= baseline['max_sharpe_ratio'], \
            f"夏普比率 {result.sharpe_ratio:.2f} 超出范围 [{baseline['min_sharpe_ratio']}, {baseline['max_sharpe_ratio']}]"
        
        assert baseline['min_trades'] <= result.total_trades <= baseline['max_trades'], \
            f"交易次数 {result.total_trades} 超出范围 [{baseline['min_trades']}, {baseline['max_trades']}]"
        
        # 检查交易记录
        assert len(result.trades) == result.total_trades, "交易记录数量不匹配"
        
        # 检查买入卖出配对（如果有交易）
        if result.total_trades > 0:
            buy_trades = [t for t in result.trades if t.action == 'BUY']
            sell_trades = [t for t in result.trades if t.action == 'SELL']
            assert abs(len(buy_trades) - len(sell_trades)) <= 1, \
                f"买卖交易数量不平衡: 买入 {len(buy_trades)}, 卖出 {len(sell_trades)}"
        
        # 检查权益曲线单调性（允许波动，但不应有异常跳跃）
        if len(result.equity_curve) > 1:
            equity_pct_change = result.equity_curve.pct_change().dropna()
            if len(equity_pct_change) > 0:
                extreme_changes = equity_pct_change[abs(equity_pct_change) > 0.5]  # 单日变化超过 50%
                assert len(extreme_changes) < len(equity_pct_change) * 0.01, \
                    f"权益曲线存在异常波动: {len(extreme_changes)} 次极端变化"
        
        return True
    
    def test_erp_strategy_basic(self):
        """测试 ERP 策略基本功能"""
        # 检查数据可用性
        data_avail = self.check_data_availability(self.config['data_dir'])
        if not data_avail['valuation']:
            if HAS_PYTEST:
                pytest.skip(f"ERP 策略所需数据文件不存在: {self.config['data_dir']}/monthly/valuation.csv")
            else:
                print(f"警告: ERP 策略所需数据文件不存在，跳过测试")
                return
        
        result = run_erp_strategy(
            ts_code=self.config['ts_code'],
            start_date=self.config['start_date'],
            end_date=self.config['end_date'],
            data_dir=self.config['data_dir']
        )
        
        self.validate_result(result, 'erp')
        
        # ERP 策略特定检查（如果有交易）
        if result.total_trades > 0:
            assert 'SG' in result.trigger_counts, "ERP 策略应记录 SG 触发"
        else:
            # 如果没有交易，记录警告但不失败（可能是数据或条件问题）
            print(f"警告: ERP 策略在测试期间未产生交易（可能是数据不可用或条件不满足）")
    
    def test_erp_strategy_metrics(self):
        """测试 ERP 策略关键指标"""
        result = run_erp_strategy(
            ts_code=self.config['ts_code'],
            start_date=self.config['start_date'],
            end_date=self.config['end_date'],
            data_dir=self.config['data_dir']
        )
        
        # 检查指标计算正确性
        assert isinstance(result.total_return, (int, float)), "总收益率应为数值"
        assert isinstance(result.annual_return, (int, float)), "年化收益率应为数值"
        assert isinstance(result.sharpe_ratio, (int, float)), "夏普比率应为数值"
        assert isinstance(result.max_drawdown, (int, float)), "最大回撤应为数值"
        assert isinstance(result.win_rate, (int, float)), "胜率应为数值"
        
        # 检查数值合理性
        assert -100 <= result.total_return <= 1000, "总收益率应在合理范围"
        assert 0 <= result.max_drawdown <= 100, "最大回撤应在 0-100% 范围"
        assert 0 <= result.win_rate <= 100, "胜率应在 0-100% 范围"
    
    def test_ma50_strategy_basic(self):
        """测试 MA50 策略基本功能"""
        # 检查数据可用性
        data_avail = self.check_data_availability(self.config['data_dir'])
        if not data_avail['market_breadth']:
            if HAS_PYTEST:
                pytest.skip(f"MA50 策略所需数据文件不存在: {self.config['data_dir']}/weekly/market_breadth.csv")
            else:
                print(f"警告: MA50 策略所需数据文件不存在，跳过测试")
                return
        
        result = run_ma50_strategy(
            ts_code=self.config['ts_code'],
            start_date=self.config['start_date'],
            end_date=self.config['end_date'],
            data_dir=self.config['data_dir']
        )
        
        self.validate_result(result, 'ma50')
        
        # MA50 策略特定检查（如果有交易）
        if result.total_trades > 0:
            assert 'SG' in result.trigger_counts, "MA50 策略应记录 SG 触发"
        else:
            print(f"警告: MA50 策略在测试期间未产生交易（可能是数据不可用或条件不满足）")
    
    def test_ma50_strategy_metrics(self):
        """测试 MA50 策略关键指标"""
        result = run_ma50_strategy(
            ts_code=self.config['ts_code'],
            start_date=self.config['start_date'],
            end_date=self.config['end_date'],
            data_dir=self.config['data_dir']
        )
        
        # 检查指标计算
        assert isinstance(result.total_return, (int, float)), "总收益率应为数值"
        assert isinstance(result.sharpe_ratio, (int, float)), "夏普比率应为数值"
        assert result.total_trades >= 0, "交易次数应为非负整数"
    
    def test_combined_strategy_basic(self):
        """测试组合策略基本功能"""
        # 检查数据可用性
        data_avail = self.check_data_availability(self.config['data_dir'])
        if not (data_avail['valuation'] and data_avail['market_breadth']):
            if HAS_PYTEST:
                pytest.skip(f"组合策略所需数据文件不存在: valuation={data_avail['valuation']}, market_breadth={data_avail['market_breadth']}")
            else:
                print(f"警告: 组合策略所需数据文件不存在，跳过测试")
                return
        
        result = run_combined_strategy(
            ts_code=self.config['ts_code'],
            start_date=self.config['start_date'],
            end_date=self.config['end_date'],
            data_dir=self.config['data_dir']
        )
        
        self.validate_result(result, 'combined')
        
        # 组合策略特定检查
        assert result.total_trades >= 0, "组合策略交易次数应为非负"
        # 如果有交易，应记录触发来源
        if result.total_trades > 0:
            assert len(result.trigger_counts) > 0, "组合策略应记录触发来源"
        else:
            print(f"警告: 组合策略在测试期间未产生交易（可能是数据不可用或条件不满足）")
    
    def test_combined_strategy_components(self):
        """测试组合策略组件完整性"""
        # 检查数据可用性
        data_avail = self.check_data_availability(self.config['data_dir'])
        if not (data_avail['valuation'] and data_avail['market_breadth']):
            if HAS_PYTEST:
                pytest.skip(f"组合策略所需数据文件不存在")
            else:
                print(f"警告: 组合策略所需数据文件不存在，跳过测试")
                return
        
        result = run_combined_strategy(
            ts_code=self.config['ts_code'],
            start_date=self.config['start_date'],
            end_date=self.config['end_date'],
            data_dir=self.config['data_dir']
        )
        
        # 检查触发来源多样性（如果有交易）
        trigger_sources = [k for k, v in result.trigger_counts.items() if v > 0]
        if result.total_trades > 0:
            # 组合策略可能包含 EV、CN、SG、ST 等多种触发
            assert len(trigger_sources) >= 1, "组合策略应记录至少一种触发来源"
        else:
            # 如果没有交易，触发来源为空是合理的
            print(f"警告: 组合策略在测试期间未产生交易，触发来源为空（可能是数据不可用或条件不满足）")
    
    def test_equity_curve_consistency(self):
        """测试权益曲线一致性"""
        strategies = {
            'erp': run_erp_strategy,
            'ma50': run_ma50_strategy,
            'combined': run_combined_strategy
        }
        
        for name, strategy_func in strategies.items():
            result = strategy_func(
                ts_code=self.config['ts_code'],
                start_date=self.config['start_date'],
                end_date=self.config['end_date'],
                data_dir=self.config['data_dir']
            )
            
            # 检查权益曲线
            equity = result.equity_curve
            assert len(equity) > 0, f"{name} 权益曲线为空"
            
            # 检查权益不应为负
            assert (equity > 0).all(), f"{name} 权益曲线存在负值"
            
            # 检查权益曲线与基准对比
            if result.benchmark is not None and len(result.benchmark) > 0:
                assert len(equity) == len(result.benchmark), \
                    f"{name} 权益曲线与基准长度不匹配"
    
    def test_trade_record_integrity(self):
        """测试交易记录完整性"""
        result = run_erp_strategy(
            ts_code=self.config['ts_code'],
            start_date=self.config['start_date'],
            end_date=self.config['end_date'],
            data_dir=self.config['data_dir']
        )
        
        # 检查交易记录
        for trade in result.trades:
            assert trade.action in ['BUY', 'SELL'], f"交易动作应为 BUY 或 SELL，实际: {trade.action}"
            assert trade.price > 0, f"交易价格应为正数，实际: {trade.price}"
            assert 0 <= trade.position <= 1, f"仓位比例应在 [0, 1] 范围，实际: {trade.position}"
            assert trade.trigger in ['SG', 'ST', 'TP', 'EV', 'CN'], \
                f"触发来源应为有效值，实际: {trade.trigger}"
            assert isinstance(trade.date, pd.Timestamp), "交易日期应为 Timestamp"
    
    def test_benchmark_comparison(self):
        """测试基准对比功能"""
        result = run_erp_strategy(
            ts_code=self.config['ts_code'],
            start_date=self.config['start_date'],
            end_date=self.config['end_date'],
            data_dir=self.config['data_dir']
        )
        
        # 检查基准数据
        if result.benchmark is not None and len(result.benchmark) > 0:
            assert len(result.benchmark) == len(result.equity_curve), \
                "基准数据长度应与权益曲线一致"
            assert (result.benchmark > 0).all(), "基准数据不应为负"
    
    def test_different_date_ranges(self):
        """测试不同日期范围"""
        date_ranges = [
            ('2010-01-01', '2015-12-31'),
            ('2015-01-01', '2020-12-31'),
            ('2010-01-01', '2020-12-31'),
        ]
        
        for start, end in date_ranges:
            result = run_erp_strategy(
                ts_code=self.config['ts_code'],
                start_date=start,
                end_date=end,
                data_dir=self.config['data_dir']
            )
            
            assert result is not None, f"日期范围 {start} 到 {end} 回测失败"
            assert len(result.equity_curve) > 0, f"日期范围 {start} 到 {end} 权益曲线为空"
            
            # 检查日期范围
            equity_dates = result.equity_curve.index
            assert equity_dates[0] >= pd.Timestamp(start), \
                f"权益曲线起始日期应 >= {start}"
            if end:
                assert equity_dates[-1] <= pd.Timestamp(end), \
                    f"权益曲线结束日期应 <= {end}"


@pytest.mark.parametrize("strategy_name,strategy_func", [
    ("erp", run_erp_strategy),
    ("ma50", run_ma50_strategy),
    ("combined", run_combined_strategy),
])
def test_strategy_smoke(strategy_name, strategy_func):
    """参数化测试：所有策略冒烟测试"""
    result = strategy_func(
        ts_code=TEST_CONFIG['ts_code'],
        start_date=TEST_CONFIG['start_date'],
        end_date=TEST_CONFIG['end_date'],
        data_dir=TEST_CONFIG['data_dir']
    )
    
    # 基本完整性检查
    assert result is not None, f"{strategy_name} 回测结果为空"
    assert hasattr(result, 'total_return'), f"{strategy_name} 缺少 total_return"
    assert hasattr(result, 'equity_curve'), f"{strategy_name} 缺少 equity_curve"
    assert not result.equity_curve.empty, f"{strategy_name} 权益曲线为空"


if __name__ == '__main__':
    # 直接运行测试
    pytest.main([__file__, '-v', '--tb=short'])

