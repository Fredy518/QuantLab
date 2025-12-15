# -*- coding: utf-8 -*-
"""
择时体系完整示例

展示如何使用新开发的各模块：
1. 参数优化框架
2. 指标库与复合指标
3. YAML 配置加载
4. 策略组合
5. 实盘信号服务
"""

import sys
from pathlib import Path

# 添加项目根目录
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

import numpy as np
import pandas as pd


def example_1_optimizer():
    """示例1: 参数优化"""
    print("\n" + "=" * 60)
    print("示例1: 网格搜索参数优化")
    print("=" * 60)
    
    from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy
    from quantlab.strategy_lab.components.signals.sg_indicator import SG_Indicator
    from quantlab.strategy_lab.components.money_managers.mm_position import MM_Fixed
    from quantlab.strategy_lab.optimizers import GridSearchOptimizer
    
    def create_strategy(params):
        signal = SG_Indicator(
            indicator_file=str(project_root / 'standardized' / 'monthly' / 'valuation.csv'),
            column='HS300_ERP_ZScore',
            buy_threshold=params['buy_threshold'],
            sell_threshold=params['sell_threshold'],
            signal_type='momentum',
        )
        return TimingStrategy(name='ERP', signal=signal, money_manager=MM_Fixed(1.0))
    
    optimizer = GridSearchOptimizer(
        strategy_factory=create_strategy,
        param_grid={
            'buy_threshold': [0.0, 0.5, 1.0],
            'sell_threshold': [-0.5, 0.0],
        },
        objective='sharpe_ratio',
        verbose=1,
    )
    
    # 需要数据才能运行
    print("（需要实际数据才能运行优化）")
    return optimizer


def example_2_composite_indicator():
    """示例2: 复合指标"""
    print("\n" + "=" * 60)
    print("示例2: 复合指标 - 市场温度计")
    print("=" * 60)
    
    from quantlab.strategy_lab.core.composite_indicator import (
        CompositeIndicator, 
        IndicatorComponent,
        create_market_temperature
    )
    
    # 自定义复合指标
    custom_indicator = CompositeIndicator(
        name='Custom_Market_Score',
        components=[
            IndicatorComponent('ERP', 0.4, 'monthly/valuation.csv', 'HS300_ERP_ZScore', 'momentum'),
            IndicatorComponent('PCR', 0.3, 'weekly/pcr_weekly.csv', 'PCR_OI_ZScore', 'contrarian'),
            IndicatorComponent('MA50', 0.3, 'daily/market_breadth.csv', 'above_ma50_ratio', 'contrarian'),
        ],
        method='zscore_weighted_sum',
        smoothing='ema_5',
    )
    
    print(f"复合指标名称: {custom_indicator.name}")
    print(f"组成成分: {len(custom_indicator.components)} 个")
    for comp in custom_indicator.components:
        print(f"  - {comp.name}: 权重 {comp.weight:.0%}, 类型 {comp.signal_type}")
    
    return custom_indicator


def example_3_config_loading():
    """示例3: YAML 配置加载"""
    print("\n" + "=" * 60)
    print("示例3: YAML 配置加载策略")
    print("=" * 60)
    
    from quantlab.strategy_lab.strategies.config_loader import (
        load_strategy_from_dict,
        generate_example_configs,
        EXAMPLE_CONFIG_HIERARCHICAL,
    )
    
    # 打印示例配置
    print("分层策略配置示例:")
    print(EXAMPLE_CONFIG_HIERARCHICAL[:500] + "...")
    
    # 生成示例配置文件
    print("\n生成示例配置文件...")
    generate_example_configs(str(project_root / 'strategy_lab_hky' / 'configs'))
    
    return True


def example_4_strategy_portfolio():
    """示例4: 策略组合"""
    print("\n" + "=" * 60)
    print("示例4: 策略组合")
    print("=" * 60)
    
    from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy
    from quantlab.strategy_lab.components.signals.sg_indicator import SG_Indicator
    from quantlab.strategy_lab.components.money_managers.mm_position import MM_Fixed
    from quantlab.strategy_lab.ensemble import StrategyPortfolio
    
    # 创建多个策略
    def create_erp_strategy():
        signal = SG_Indicator(
            indicator_file='data/feature_store/monthly/valuation.csv',
            column='HS300_ERP_ZScore',
            buy_threshold=0.5,
            sell_threshold=-0.5,
            signal_type='momentum',
        )
        return TimingStrategy(name='ERP', signal=signal, money_manager=MM_Fixed(1.0))
    
    def create_ma50_strategy():
        signal = SG_Indicator(
            indicator_file='data/feature_store/daily/market_breadth.csv',
            column='above_ma50_ratio',
            buy_threshold=0.3,
            sell_threshold=0.7,
            signal_type='contrarian',
        )
        return TimingStrategy(name='MA50', signal=signal, money_manager=MM_Fixed(1.0))
    
    # 创建组合
    portfolio = StrategyPortfolio(
        strategies={
            'ERP策略': create_erp_strategy(),
            'MA50策略': create_ma50_strategy(),
        },
        allocation='equal',
    )
    
    print(f"组合包含 {len(portfolio.strategies)} 个策略")
    print("权重分配:")
    for name, weight in portfolio.weights.items():
        print(f"  {name}: {weight:.0%}")
    
    return portfolio


def example_5_regime_detector():
    """示例5: 市场状态识别"""
    print("\n" + "=" * 60)
    print("示例5: 市场状态识别")
    print("=" * 60)
    
    from quantlab.strategy_lab.ensemble import RegimeDetector
    
    detector = RegimeDetector(
        method='rule_based',
        ma_short=20,
        ma_long=60,
        volatility_threshold=0.02,
    )
    
    print("市场状态识别器配置:")
    print(f"  方法: {detector.method}")
    print(f"  短期均线: {detector.ma_short}")
    print(f"  长期均线: {detector.ma_long}")
    print(f"  波动率阈值: {detector.volatility_threshold}")
    print("\n状态定义:")
    print("  - bull: 牛市（MA20 > MA60，波动率适中）")
    print("  - bear: 熊市（MA20 < MA60，波动率上升）")
    print("  - sideways: 震荡市（其他情况）")
    
    return detector


def example_6_signal_service():
    """示例6: 实盘信号服务"""
    print("\n" + "=" * 60)
    print("示例6: 实盘信号服务")
    print("=" * 60)
    
    from quantlab.strategy_lab.signal_service import DailySignalService, DailySignal
    
    # 创建示例信号
    signal = DailySignal(
        date='2024-01-15',
        strategy_name='ERP择时策略',
        position_ratio=0.8,
        action='increase',
        confidence=0.75,
        triggers=['ERP > 0.5', '仓位管理器目标: 80%'],
        indicator_values={'ERP_ZScore': 0.85, 'MA50_Ratio': 0.35},
    )
    
    print("信号示例:")
    print(signal.summary())
    
    return signal


def example_7_indicator_registry():
    """示例7: 指标注册表"""
    print("\n" + "=" * 60)
    print("示例7: 指标注册表（四大类）")
    print("=" * 60)
    
    from quantlab.strategy_lab.core import get_default_registry
    
    registry = get_default_registry()
    
    print("指标分类:")
    for category in registry.CATEGORIES:
        indicators = registry.get_by_category(category)
        print(f"\n【{category}】({len(indicators)} 个)")
        for ind in indicators[:3]:  # 只显示前3个
            print(f"  - {ind.name}: {ind.description}")
        if len(indicators) > 3:
            print(f"  ... 还有 {len(indicators) - 3} 个")
    
    return registry


def main():
    """运行所有示例"""
    print("=" * 60)
    print("Strategy Lab HKY 择时体系完整示例")
    print("=" * 60)
    
    # 运行各示例
    example_1_optimizer()
    example_2_composite_indicator()
    example_3_config_loading()
    example_4_strategy_portfolio()
    example_5_regime_detector()
    example_6_signal_service()
    example_7_indicator_registry()
    
    print("\n" + "=" * 60)
    print("所有示例完成！")
    print("=" * 60)
    print("\n新增模块概览:")
    print("  - optimizers/          参数优化框架")
    print("  - validation/          验证框架（Walk-Forward）")
    print("  - ensemble/            组合策略框架")
    print("  - signal_service/      实盘信号服务")
    print("  - core/composite_indicator.py  复合指标")
    print("  - strategies/config_loader.py  YAML配置加载")


if __name__ == '__main__':
    main()
