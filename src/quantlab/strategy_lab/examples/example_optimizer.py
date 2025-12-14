# -*- coding: utf-8 -*-
"""
参数优化器使用示例

演示 GridSearchOptimizer 和 WalkForwardValidator 的使用
"""

import sys
from pathlib import Path

# 添加项目根目录
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

import numpy as np

from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy
from quantlab.strategy_lab.components.signals.sg_indicator import SG_Indicator
from quantlab.strategy_lab.components.money_managers.mm_position import MM_Fixed
from quantlab.strategy_lab.optimizers import GridSearchOptimizer
from quantlab.strategy_lab.validation import WalkForwardValidator, ValidationReport


def create_erp_strategy(params: dict) -> TimingStrategy:
    """ERP 策略工厂函数"""
    indicator_file = str(project_root / 'standardized' / 'monthly' / 'valuation.csv')
    
    signal = SG_Indicator(
        indicator_file=indicator_file,
        column='HS300_ERP_ZScore',
        buy_threshold=params.get('buy_threshold', 0.0),
        sell_threshold=params.get('sell_threshold', 0.0),
        signal_type='momentum',
        name='SG_ERP'
    )
    
    return TimingStrategy(
        name=f"ERP_bt{params.get('buy_threshold')}_st{params.get('sell_threshold')}",
        signal=signal,
        money_manager=MM_Fixed(position_ratio=1.0)
    )


def example_grid_search():
    """网格搜索示例"""
    print("=" * 60)
    print("示例 1: 网格搜索优化")
    print("=" * 60)
    
    optimizer = GridSearchOptimizer(
        strategy_factory=create_erp_strategy,
        param_grid={
            'buy_threshold': [0.0, 0.5, 1.0],
            'sell_threshold': [-0.5, 0.0],
        },
        objective='sharpe_ratio',
        split_ratio=0.7,
        verbose=1,
    )
    
    result = optimizer.optimize(
        ts_code='000300.SH',
        start_date='2016-01-01',
    )
    
    print("\n详细结果:")
    print(result.all_results.to_string())
    
    return result


def example_walk_forward():
    """Walk-Forward 验证示例"""
    print("\n" + "=" * 60)
    print("示例 2: Walk-Forward 验证")
    print("=" * 60)
    
    validator = WalkForwardValidator(
        strategy_factory=create_erp_strategy,
        param_grid={
            'buy_threshold': [0.0, 0.5, 1.0],
            'sell_threshold': [-0.5, 0.0],
        },
        objective='sharpe_ratio',
        n_splits=3,
        verbose=1,
    )
    
    result = validator.validate(
        ts_code='000300.SH',
        start_date='2016-01-01',
    )
    
    return result


def example_validation_report():
    """验证报告示例"""
    print("\n" + "=" * 60)
    print("示例 3: 验证报告")
    print("=" * 60)
    
    # 创建策略
    strategy = create_erp_strategy({'buy_threshold': 0.5, 'sell_threshold': 0.0})
    
    # 创建报告
    report = ValidationReport(
        strategy=strategy,
        strategy_factory=create_erp_strategy,
        base_params={'buy_threshold': 0.5, 'sell_threshold': 0.0},
    )
    
    # 运行验证
    result = report.run(
        ts_code='000300.SH',
        start_date='2016-01-01',
    )
    
    # 打印 Markdown 报告
    print("\n" + report.to_markdown())
    
    # 运行显著性检验
    sig_result = report.run_significance_test()
    print("\n显著性检验:")
    for k, v in sig_result.items():
        print(f"  {k}: {v}")
    
    return report


if __name__ == '__main__':
    print("参数优化器使用示例")
    print("=" * 60)
    
    # 示例1: 网格搜索
    try:
        grid_result = example_grid_search()
    except Exception as e:
        print(f"网格搜索示例失败: {e}")
    
    # 示例2: Walk-Forward 验证
    try:
        wf_result = example_walk_forward()
    except Exception as e:
        print(f"Walk-Forward 示例失败: {e}")
    
    # 示例3: 验证报告
    try:
        report = example_validation_report()
    except Exception as e:
        print(f"验证报告示例失败: {e}")
    
    print("\n" + "=" * 60)
    print("所有示例完成！")
    print("=" * 60)
