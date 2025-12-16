# -*- coding: utf-8 -*-
"""
示例：使用 TrainerFactory 和 BaseTrainer

本示例展示如何使用 TrainerFactory 创建训练器并使用统一的 BaseTrainer 接口训练模型。
"""

import pandas as pd
import numpy as np

from quantlab.strategy_lab.model import (
    TrainerFactory,
    TrainResult,
    LGBMTrainer,
    RFTrainer,
    DTTrainer,
)


def create_sample_data(n_samples: int = 500, n_features: int = 5):
    """创建示例回归数据集。"""
    np.random.seed(2025)
    
    # 生成特征
    X = pd.DataFrame(
        np.random.randn(n_samples, n_features),
        columns=[f'feature_{i}' for i in range(n_features)]
    )
    
    # 生成目标变量（线性组合 + 噪声）
    weights = np.random.randn(n_features)
    y = pd.Series(X.values @ weights + np.random.randn(n_samples) * 0.5)
    
    return X, y


def example_trainer_factory_basic():
    """TrainerFactory 的基本用法。"""
    print("=" * 60)
    print("示例 1：TrainerFactory 基本用法")
    print("=" * 60)
    
    # 检查支持的训练器类型
    supported = TrainerFactory.get_supported_types()
    print(f"支持的训练器类型: {supported}\n")
    
    # 创建示例数据
    X, y = create_sample_data()
    print(f"数据: X.shape={X.shape}, y.shape={y.shape}\n")
    
    # 使用工厂创建 LightGBM 训练器
    config = {
        'hyperparams': {
            'num_leaves': 31,
            'learning_rate': 0.05,
            'n_estimators': 100,
        },
        'random_seed': 2025,
    }
    
    trainer = TrainerFactory.create_trainer('lightgbm', config)
    print(f"已创建训练器: {type(trainer).__name__}")
    
    # 训练模型
    result = trainer.train(X, y, task_type='regression')
    
    print(f"\n训练结果:")
    print(f"  模型类型: {type(result.model).__name__}")
    print(f"  指标: {result.metrics}")
    print(f"  特征重要性形状: {result.feature_importance.shape}")


def example_compare_trainers():
    """比较不同的训练器类型。"""
    print("\n" + "=" * 60)
    print("示例 2：比较不同的训练器")
    print("=" * 60)
    
    # 创建示例数据
    X, y = create_sample_data(n_samples=300)
    
    # 分割训练/测试集
    split_idx = int(len(X) * 0.8)
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]
    
    print(f"训练集: {len(X_train)} 样本, 测试集: {len(X_test)} 样本\n")
    
    # 使用不同的模型进行训练
    trainer_types = ['lightgbm', 'random_forest', 'decision_tree']
    results = {}
    
    for trainer_type in trainer_types:
        config = {'random_seed': 2025}
        trainer = TrainerFactory.create_trainer(trainer_type, config)
        result = trainer.train(X_train, y_train, task_type='regression')
        
        # 对测试集进行预测
        predictions = trainer.predict(result.model, X_test)
        
        # 计算测试集 R²
        ss_res = np.sum((y_test - predictions) ** 2)
        ss_tot = np.sum((y_test - y_test.mean()) ** 2)
        test_r2 = 1 - (ss_res / ss_tot)
        
        results[trainer_type] = {
            'train_r2': result.metrics.get('r2', 0),
            'test_r2': test_r2,
        }
        
        print(f"{trainer_type}:")
        print(f"  训练集 R²: {results[trainer_type]['train_r2']:.4f}")
        print(f"  测试集 R²:  {results[trainer_type]['test_r2']:.4f}")


def example_feature_importance():
    """分析训练模型的特征重要性。"""
    print("\n" + "=" * 60)
    print("示例 3：特征重要性分析")
    print("=" * 60)
    
    # 创建具有有意义特征名称的示例数据
    np.random.seed(2025)
    n_samples = 500
    
    X = pd.DataFrame({
        'momentum_5d': np.random.randn(n_samples),
        'volatility_20d': np.abs(np.random.randn(n_samples)),
        'volume_ratio': np.random.rand(n_samples) + 0.5,
        'price_zscore': np.random.randn(n_samples),
        'trend_strength': np.random.randn(n_samples),
    })
    
    # 目标变量更多地依赖于某些特征
    y = pd.Series(
        0.5 * X['momentum_5d'] + 
        0.3 * X['volatility_20d'] + 
        0.1 * X['volume_ratio'] +
        np.random.randn(n_samples) * 0.2
    )
    
    # 训练模型
    config = {'random_seed': 2025}
    trainer = TrainerFactory.create_trainer('lightgbm', config)
    result = trainer.train(X, y, task_type='regression')
    
    # 获取特征重要性
    importance = result.feature_importance
    importance_sorted = importance.sort_values('importance', ascending=False)
    
    print("特征重要性（按降序排列）:")
    print(importance_sorted.to_string())


def example_classification():
    """训练分类模型。"""
    print("\n" + "=" * 60)
    print("示例 4：分类任务")
    print("=" * 60)
    
    # 创建示例分类数据
    np.random.seed(2025)
    n_samples = 500
    
    X = pd.DataFrame(np.random.randn(n_samples, 4), columns=['f1', 'f2', 'f3', 'f4'])
    
    # 二分类目标变量
    y = pd.Series((X['f1'] + X['f2'] > 0).astype(int))
    
    print(f"类别分布:\n{y.value_counts()}\n")
    
    # 训练分类器
    config = {'random_seed': 2025}
    trainer = TrainerFactory.create_trainer('lightgbm', config)
    result = trainer.train(X, y, task_type='classification')
    
    print(f"分类指标:")
    for key, value in result.metrics.items():
        print(f"  {key}: {value:.4f}")


if __name__ == '__main__':
    example_trainer_factory_basic()
    example_compare_trainers()
    example_feature_importance()
    example_classification()
