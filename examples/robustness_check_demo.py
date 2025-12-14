# -*- coding: utf-8 -*-
"""
稳健性检验演示脚本

演示如何使用 quantlab.eval.robustness 模块进行稳健性检验。

需求: 5.3
"""

import sys
from pathlib import Path

# 添加 src 到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root / 'src'))

import numpy as np
import pandas as pd
from quantlab.eval.robustness import (
    check_robustness,
    ParameterSensitivityResult,
    StabilityAnalysisResult,
)


# ============================================================================
# 模拟策略类
# ============================================================================

class SimpleStrategy:
    """简单的模拟策略"""
    
    def __init__(self, buy_threshold=0.02, sell_threshold=0.01):
        self.buy_threshold = buy_threshold
        self.sell_threshold = sell_threshold
    
    def run_backtest(self, price_data, start_date, end_date, **kwargs):
        """模拟回测"""
        # 生成确定性的结果（基于参数）
        seed = int(self.buy_threshold * 1000 + self.sell_threshold * 100)
        np.random.seed(seed)
        
        class BacktestResult:
            def __init__(self):
                self.sharpe_ratio = np.random.uniform(0.5, 2.0)
                self.total_return = np.random.uniform(0.05, 0.30)
                self.annual_return = np.random.uniform(0.05, 0.25)
                self.max_drawdown = np.random.uniform(-0.20, -0.05)
                self.total_trades = np.random.randint(10, 100)
        
        return BacktestResult()


def create_strategy(params):
    """策略工厂函数"""
    return SimpleStrategy(**params)


def create_sample_data(n_days=252):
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
# 演示 1：参数敏感性分析
# ============================================================================

def demo_param_sensitivity():
    """演示参数敏感性分析"""
    print("\n" + "=" * 70)
    print("演示 1：参数敏感性分析")
    print("=" * 70)
    
    # 创建参数网格
    param_grid = {
        'buy_threshold': [0.01, 0.02, 0.03],
        'sell_threshold': [0.005, 0.01, 0.015],
    }
    
    # 创建样本数据
    price_data = create_sample_data(252)
    
    # 执行参数敏感性分析
    print("\n执行参数敏感性分析...")
    print(f"参数网格: {param_grid}")
    print(f"参数组合数: {3 * 3} = 9 个")
    
    # 手动创建结果（演示）
    results = []
    for buy_th in param_grid['buy_threshold']:
        for sell_th in param_grid['sell_threshold']:
            strategy = create_strategy({'buy_threshold': buy_th, 'sell_threshold': sell_th})
            backtest_result = strategy.run_backtest(price_data, '2020-01-01', '2020-12-31')
            
            results.append({
                'buy_threshold': buy_th,
                'sell_threshold': sell_th,
                'score': backtest_result.sharpe_ratio,
            })
    
    # 创建结果对象
    param_sensitivity = ParameterSensitivityResult(
        param_grid=param_grid,
        results=results
    )
    
    # 显示结果
    print("\n" + param_sensitivity.summary())
    
    # 显示结果表格
    print("\n结果表格:")
    print(param_sensitivity.to_dataframe().to_string())


# ============================================================================
# 演示 2：稳定性分析
# ============================================================================

def demo_stability_analysis():
    """演示稳定性分析"""
    print("\n" + "=" * 70)
    print("演示 2：稳定性分析")
    print("=" * 70)
    
    # 创建样本数据
    price_data = create_sample_data(252)
    
    # 定义时间段
    periods = [
        ('2020-01-01', '2020-03-31'),
        ('2020-04-01', '2020-06-30'),
        ('2020-07-01', '2020-09-30'),
        ('2020-10-01', '2020-12-31'),
    ]
    
    print("\n执行稳定性分析...")
    print(f"时间段数: {len(periods)}")
    
    # 手动创建结果（演示）
    period_results = []
    strategy = create_strategy({'buy_threshold': 0.02, 'sell_threshold': 0.01})
    
    for start_date, end_date in periods:
        period_data = price_data[
            (price_data.index >= start_date) & (price_data.index <= end_date)
        ]
        
        if len(period_data) > 0:
            backtest_result = strategy.run_backtest(period_data, start_date, end_date)
            
            period_results.append({
                'period_start': start_date,
                'period_end': end_date,
                'score': backtest_result.sharpe_ratio,
            })
    
    # 创建结果对象
    stability = StabilityAnalysisResult(period_results=period_results)
    
    # 显示结果
    print("\n" + stability.summary())
    
    # 显示结果表格
    print("\n结果表格:")
    print(stability.to_dataframe().to_string())


# ============================================================================
# 演示 3：完整的稳健性检验
# ============================================================================

def demo_full_robustness_check():
    """演示完整的稳健性检验"""
    print("\n" + "=" * 70)
    print("演示 3：完整的稳健性检验")
    print("=" * 70)
    
    # 创建参数网格
    param_grid = {
        'buy_threshold': [0.01, 0.02],
        'sell_threshold': [0.005, 0.01],
    }
    
    # 创建样本数据
    price_data = create_sample_data(252)
    
    print("\n执行完整的稳健性检验...")
    print(f"参数网格: {param_grid}")
    print(f"数据范围: {price_data.index[0].date()} 到 {price_data.index[-1].date()}")
    
    # 执行稳健性检验
    report = check_robustness(
        strategy_factory=create_strategy,
        price_data=price_data,
        param_grid=param_grid,
        objective='sharpe_ratio',
        check_param_sensitivity=True,
        check_stability=True,
        check_walk_forward=False,  # 跳过 Walk-Forward 以加快演示
        n_splits=3,
        verbose=1,
    )
    
    # 显示完整报告
    print("\n" + report.summary())


# ============================================================================
# 主函数
# ============================================================================

if __name__ == '__main__':
    print("\n" + "=" * 70)
    print("QuantLab 稳健性检验模块演示")
    print("=" * 70)
    
    # 运行演示
    demo_param_sensitivity()
    demo_stability_analysis()
    demo_full_robustness_check()
    
    print("\n" + "=" * 70)
    print("演示完成！")
    print("=" * 70)
