# -*- coding: utf-8 -*-
"""
Example: Using TrainerFactory and BaseTrainer

This example demonstrates how to use TrainerFactory to create trainers
and train models using the unified BaseTrainer interface.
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
    """Create sample regression data."""
    np.random.seed(2025)
    
    # Generate features
    X = pd.DataFrame(
        np.random.randn(n_samples, n_features),
        columns=[f'feature_{i}' for i in range(n_features)]
    )
    
    # Generate target (linear combination + noise)
    weights = np.random.randn(n_features)
    y = pd.Series(X.values @ weights + np.random.randn(n_samples) * 0.5)
    
    return X, y


def example_trainer_factory_basic():
    """Basic usage of TrainerFactory."""
    print("=" * 60)
    print("Example 1: Basic TrainerFactory Usage")
    print("=" * 60)
    
    # Check supported trainer types
    supported = TrainerFactory.get_supported_types()
    print(f"Supported trainer types: {supported}\n")
    
    # Create sample data
    X, y = create_sample_data()
    print(f"Data: X.shape={X.shape}, y.shape={y.shape}\n")
    
    # Create a LightGBM trainer using factory
    config = {
        'hyperparams': {
            'num_leaves': 31,
            'learning_rate': 0.05,
            'n_estimators': 100,
        },
        'random_seed': 2025,
    }
    
    trainer = TrainerFactory.create_trainer('lightgbm', config)
    print(f"Created trainer: {type(trainer).__name__}")
    
    # Train the model
    result = trainer.train(X, y, task_type='regression')
    
    print(f"\nTraining Result:")
    print(f"  Model type: {type(result.model).__name__}")
    print(f"  Metrics: {result.metrics}")
    print(f"  Feature importance shape: {result.feature_importance.shape}")


def example_compare_trainers():
    """Compare different trainer types."""
    print("\n" + "=" * 60)
    print("Example 2: Compare Different Trainers")
    print("=" * 60)
    
    # Create sample data
    X, y = create_sample_data(n_samples=300)
    
    # Split into train/test
    split_idx = int(len(X) * 0.8)
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]
    
    print(f"Train: {len(X_train)} samples, Test: {len(X_test)} samples\n")
    
    # Train with different models
    trainer_types = ['lightgbm', 'random_forest', 'decision_tree']
    results = {}
    
    for trainer_type in trainer_types:
        config = {'random_seed': 2025}
        trainer = TrainerFactory.create_trainer(trainer_type, config)
        result = trainer.train(X_train, y_train, task_type='regression')
        
        # Make predictions on test set
        predictions = trainer.predict(result.model, X_test)
        
        # Calculate test R²
        ss_res = np.sum((y_test - predictions) ** 2)
        ss_tot = np.sum((y_test - y_test.mean()) ** 2)
        test_r2 = 1 - (ss_res / ss_tot)
        
        results[trainer_type] = {
            'train_r2': result.metrics.get('r2', 0),
            'test_r2': test_r2,
        }
        
        print(f"{trainer_type}:")
        print(f"  Train R²: {results[trainer_type]['train_r2']:.4f}")
        print(f"  Test R²:  {results[trainer_type]['test_r2']:.4f}")


def example_feature_importance():
    """Analyze feature importance from trained models."""
    print("\n" + "=" * 60)
    print("Example 3: Feature Importance Analysis")
    print("=" * 60)
    
    # Create sample data with meaningful feature names
    np.random.seed(2025)
    n_samples = 500
    
    X = pd.DataFrame({
        'momentum_5d': np.random.randn(n_samples),
        'volatility_20d': np.abs(np.random.randn(n_samples)),
        'volume_ratio': np.random.rand(n_samples) + 0.5,
        'price_zscore': np.random.randn(n_samples),
        'trend_strength': np.random.randn(n_samples),
    })
    
    # Target depends more on some features
    y = pd.Series(
        0.5 * X['momentum_5d'] + 
        0.3 * X['volatility_20d'] + 
        0.1 * X['volume_ratio'] +
        np.random.randn(n_samples) * 0.2
    )
    
    # Train model
    config = {'random_seed': 2025}
    trainer = TrainerFactory.create_trainer('lightgbm', config)
    result = trainer.train(X, y, task_type='regression')
    
    # Get feature importance
    importance = result.feature_importance
    importance_sorted = importance.sort_values('importance', ascending=False)
    
    print("Feature Importance (sorted):")
    print(importance_sorted.to_string())


def example_classification():
    """Train a classification model."""
    print("\n" + "=" * 60)
    print("Example 4: Classification Task")
    print("=" * 60)
    
    # Create sample classification data
    np.random.seed(2025)
    n_samples = 500
    
    X = pd.DataFrame(np.random.randn(n_samples, 4), columns=['f1', 'f2', 'f3', 'f4'])
    
    # Binary classification target
    y = pd.Series((X['f1'] + X['f2'] > 0).astype(int))
    
    print(f"Class distribution:\n{y.value_counts()}\n")
    
    # Train classifier
    config = {'random_seed': 2025}
    trainer = TrainerFactory.create_trainer('lightgbm', config)
    result = trainer.train(X, y, task_type='classification')
    
    print(f"Classification Metrics:")
    for key, value in result.metrics.items():
        print(f"  {key}: {value:.4f}")


if __name__ == '__main__':
    example_trainer_factory_basic()
    example_compare_trainers()
    example_feature_importance()
    example_classification()
