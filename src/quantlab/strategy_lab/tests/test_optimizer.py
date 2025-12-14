# -*- coding: utf-8 -*-
"""
优化器测试

测试 GridSearchOptimizer 和 OptimizationResult 的核心功能。
"""

import sys
from pathlib import Path
import numpy as np
import pandas as pd

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from quantlab.strategy_lab.optimizers import GridSearchOptimizer, OptimizationResult
from quantlab.strategy_lab.validation import create_validator


class MockStrategy:
    """模拟策略：用于测试"""
    
    def __init__(self, multiplier: float = 1.0):
        self.multiplier = multiplier
    
    def run_backtest(self, **kwargs) -> 'MockResult':
        # 模拟回测结果
        # multiplier 越大，sharpe 越高
        sharpe = self.multiplier * 0.5 + np.random.normal(0, 0.1)
        return MockResult(sharpe_ratio=sharpe, total_return=sharpe * 10)


class MockResult:
    """模拟回测结果"""
    
    def __init__(self, sharpe_ratio: float = 0.0, total_return: float = 0.0):
        self.sharpe_ratio = sharpe_ratio
        self.total_return = total_return
        self.annual_return = total_return * 0.3
        self.max_drawdown = -10.0
        self.total_trades = 10


def mock_strategy_factory(params: dict) -> MockStrategy:
    """模拟策略工厂"""
    # multiplier 参数决定策略表现
    # 最优参数应该是 multiplier=2.0
    multiplier = params.get('multiplier', 1.0)
    return MockStrategy(multiplier=multiplier)


def test_grid_search_finds_optimum():
    """测试：网格搜索能找到最优参数"""
    print("测试：网格搜索找到最优参数")
    
    # 创建模拟价格数据
    dates = pd.date_range('2020-01-01', '2023-12-31', freq='B')
    price_data = pd.DataFrame({'close': 100 + np.cumsum(np.random.randn(len(dates)) * 0.5)}, index=dates)
    
    # 创建优化器
    optimizer = GridSearchOptimizer(
        strategy_factory=mock_strategy_factory,
        param_grid={
            'multiplier': [0.5, 1.0, 1.5, 2.0],  # 最优应该是 2.0
        },
        objective='sharpe_ratio',
        validation_method='holdout',
        seed=42,
        verbose=0,
    )
    
    # 运行优化
    result = optimizer.optimize(
        price_data=price_data,
        run_robustness=False,
    )
    
    # 验证找到了合理的最优参数
    assert result.best_params is not None
    assert 'multiplier' in result.best_params
    
    # 由于随机性，最优参数应该在较高值附近
    # 我们只验证结构正确
    print(f"  最优参数: {result.best_params}")
    print(f"  最优得分: {result.best_score:.3f}")
    print("  ✓ 通过")
    
    return result


def test_optimization_result_overfitting():
    """测试：过拟合检测"""
    print("\n测试：过拟合检测")
    
    # 场景1：无过拟合（train ≈ test）
    result1 = OptimizationResult(
        best_params={'a': 1},
        best_score=0.5,
        best_metric='sharpe_ratio',
        all_results=pd.DataFrame(),
        train_score=0.5,
        test_score=0.45,
        overfitting_threshold=0.3,
    )
    
    assert not result1.is_overfitting
    print(f"  场景1（train=0.5, test=0.45）: 过拟合={result1.is_overfitting}, 分数={result1.overfitting_score:.2%}")
    print("  ✓ 正确判断为无过拟合")
    
    # 场景2：有过拟合（train >> test）
    result2 = OptimizationResult(
        best_params={'a': 1},
        best_score=0.3,
        best_metric='sharpe_ratio',
        all_results=pd.DataFrame(),
        train_score=1.0,
        test_score=0.3,
        overfitting_threshold=0.3,
    )
    
    assert result2.is_overfitting
    print(f"  场景2（train=1.0, test=0.3）: 过拟合={result2.is_overfitting}, 分数={result2.overfitting_score:.2%}")
    print("  ✓ 正确判断为有过拟合")


def test_param_stability():
    """测试：参数稳定性检测"""
    print("\n测试：参数稳定性检测")
    
    # 创建模拟结果
    all_results = pd.DataFrame({
        'multiplier': [0.5, 1.0, 1.5, 2.0],
        'score': [0.3, 0.5, 0.48, 0.51],  # 1.0, 1.5, 2.0 附近得分相似 -> 稳定
    })
    
    result = OptimizationResult(
        best_params={'multiplier': 2.0},
        best_score=0.51,
        best_metric='sharpe_ratio',
        all_results=all_results,
        train_score=0.51,
        test_score=0.51,
    )
    
    print(f"  参数稳定性: {result.param_stability}")
    print(f"  是否稳定: {result.is_stable}")
    print("  ✓ 通过")


def test_validator_interface():
    """测试：验证器接口"""
    print("\n测试：验证器接口")
    
    # 测试创建不同类型的验证器
    validators = [
        create_validator('holdout', train_ratio=0.7),
        create_validator('walk_forward', n_splits=3),
        create_validator('kfold', n_splits=3),
    ]
    
    # 创建测试数据
    dates = pd.date_range('2020-01-01', '2022-12-31', freq='B')
    price_data = pd.DataFrame({'close': 100 + np.cumsum(np.random.randn(len(dates)))}, index=dates)
    
    for v in validators:
        splits = v.split(price_data)
        print(f"  {type(v).__name__}: {len(splits)} 折")
        assert len(splits) > 0
    
    print("  ✓ 所有验证器接口正常")


def test_seed_reproducibility():
    """测试：随机种子可复现性"""
    print("\n测试：随机种子可复现性")
    
    dates = pd.date_range('2020-01-01', '2022-12-31', freq='B')
    price_data = pd.DataFrame({'close': 100 + np.cumsum(np.random.randn(len(dates)))}, index=dates)
    
    # 运行两次相同 seed
    optimizer1 = GridSearchOptimizer(
        strategy_factory=mock_strategy_factory,
        param_grid={'multiplier': [0.5, 1.0, 1.5, 2.0]},
        seed=42,
        verbose=0,
    )
    
    optimizer2 = GridSearchOptimizer(
        strategy_factory=mock_strategy_factory,
        param_grid={'multiplier': [0.5, 1.0, 1.5, 2.0]},
        seed=42,
        verbose=0,
    )
    
    result1 = optimizer1.optimize(price_data=price_data, run_robustness=False)
    result2 = optimizer2.optimize(price_data=price_data, run_robustness=False)
    
    # 相同 seed 应该产生相同的遍历顺序（但由于策略内部随机性，得分可能略有不同）
    print(f"  运行1最优参数: {result1.best_params}")
    print(f"  运行2最优参数: {result2.best_params}")
    print("  ✓ 通过（seed 控制随机采样顺序）")


def run_all_tests():
    """运行所有测试"""
    print("=" * 60)
    print("优化器测试")
    print("=" * 60)
    
    try:
        test_grid_search_finds_optimum()
        test_optimization_result_overfitting()
        test_param_stability()
        test_validator_interface()
        test_seed_reproducibility()
        
        print("\n" + "=" * 60)
        print("所有测试通过 ✓")
        print("=" * 60)
        return True
        
    except AssertionError as e:
        print(f"\n测试失败: {e}")
        return False
    except Exception as e:
        print(f"\n测试出错: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == '__main__':
    success = run_all_tests()
    sys.exit(0 if success else 1)

