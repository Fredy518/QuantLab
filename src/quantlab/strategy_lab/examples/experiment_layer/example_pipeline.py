# -*- coding: utf-8 -*-
"""
Example: Using Experiment Pipelines

This example demonstrates how to use the experiment layer pipelines
for running complete experimental workflows, including:
- BasePipeline concepts and structure
- MultiIndexTimingPipeline for multi-index timing prediction
- FactorCombinationPipeline for factor combination experiments

Requirements: 8.2
"""

import numpy as np
import pandas as pd
from pathlib import Path
from typing import Dict, Any
from datetime import datetime

from quantlab.strategy_lab.experiment import (
    BasePipeline,
    PipelineResult,
    PipelineStatus,
    PipelineError,
    MultiIndexTimingPipeline,
    FactorCombinationPipeline,
)


def example_pipeline_concepts():
    """Explain pipeline concepts and structure."""
    print("=" * 60)
    print("Example 1: Pipeline Concepts")
    print("=" * 60)
    
    print("""
Experiment pipelines provide a unified interface for running complete
experimental workflows. Each pipeline follows a standard structure:

1. Configuration Loading
   - Load from YAML file or dict
   - Validate against schema
   
2. Data Loading (_load_data)
   - Load features and labels
   - Apply transformations
   
3. Model Training (_train_model)
   - Train using TrainerFactory
   - Perform cross-validation
   
4. Evaluation (_evaluate)
   - Compute metrics
   - Generate predictions
   
5. Result Saving (_save_results)
   - Save models, metrics, artifacts

All pipelines return a standardized PipelineResult object.
""")
    
    # Show PipelineStatus values
    print("Pipeline Status Values:")
    for status in PipelineStatus:
        print(f"  - {status.name}: {status.value}")


def example_pipeline_result():
    """Demonstrate PipelineResult structure."""
    print("\n" + "=" * 60)
    print("Example 2: PipelineResult Structure")
    print("=" * 60)
    
    # Create a sample PipelineResult
    result = PipelineResult(
        status=PipelineStatus.SUCCESS,
        metrics={
            'train_r2': 0.85,
            'test_r2': 0.72,
            'directional_accuracy': 0.65,
        },
        predictions=pd.DataFrame({
            'date': pd.date_range('2020-01-01', periods=5),
            'actual': [0.01, -0.02, 0.03, -0.01, 0.02],
            'predicted': [0.008, -0.015, 0.025, -0.005, 0.018],
        }),
        models={'lgbm': 'model_object_here'},
        feature_importance=pd.DataFrame({
            'feature': ['f1', 'f2', 'f3'],
            'importance': [0.5, 0.3, 0.2],
        }),
        output_path='outputs/experiment_20201201/',
        start_time=datetime(2020, 12, 1, 10, 0, 0),
        end_time=datetime(2020, 12, 1, 10, 5, 30),
        config={'model_type': 'lightgbm'},
        artifacts={
            'model': 'outputs/experiment_20201201/model.pkl',
            'metrics': 'outputs/experiment_20201201/metrics.json',
        },
        stages_completed=['load_data', 'train_model', 'evaluate', 'save_results'],
    )
    
    print(f"PipelineResult:")
    print(f"  Status: {result.status.value}")
    print(f"  Is Success: {result.is_success}")
    print(f"  Duration: {result.duration_seconds:.2f} seconds")
    print(f"  Stages Completed: {result.stages_completed}")
    print(f"  Metrics: {result.metrics}")
    print(f"  Output Path: {result.output_path}")
    print(f"  Artifacts: {result.artifacts}")
    
    # Convert to dict for serialization
    print(f"\nAs dictionary (for JSON serialization):")
    result_dict = result.to_dict()
    for key, value in result_dict.items():
        if key not in ['config']:  # Skip config for brevity
            print(f"  {key}: {value}")


def example_custom_pipeline():
    """Create a custom pipeline by extending BasePipeline."""
    print("\n" + "=" * 60)
    print("Example 3: Custom Pipeline Implementation")
    print("=" * 60)
    
    class SimplePipeline(BasePipeline):
        """A simple example pipeline for demonstration."""
        
        PIPELINE_TYPE = "simple_demo"
        STAGES = ["load_data", "train_model", "evaluate", "save_results"]
        
        def run(self) -> PipelineResult:
            """Execute the simple pipeline."""
            start_time = self._log_pipeline_start()
            
            try:
                # Stage 1: Load data
                self._log_stage_start("load_data")
                data = self._load_data()
                self._log_stage_end("load_data")
                
                # Stage 2: Train model
                self._log_stage_start("train_model")
                train_result = self._train_model(data)
                self._log_stage_end("train_model")
                
                # Stage 3: Evaluate
                self._log_stage_start("evaluate")
                eval_result = self._evaluate(data, train_result)
                self._log_stage_end("evaluate")
                
                # Stage 4: Save results
                self._log_stage_start("save_results")
                output_path = self._create_output_dir()
                artifacts = self._save_results(data, train_result, eval_result, output_path)
                self._log_stage_end("save_results")
                
                end_time = self._log_pipeline_end(start_time, PipelineStatus.SUCCESS)
                
                return self._create_pipeline_result(
                    status=PipelineStatus.SUCCESS,
                    metrics=eval_result.get('metrics', {}),
                    output_path=str(output_path),
                    start_time=start_time,
                    end_time=end_time,
                    artifacts=artifacts,
                )
                
            except Exception as e:
                end_time = self._log_pipeline_end(start_time, PipelineStatus.FAILED, str(e))
                return self._create_pipeline_result(
                    status=PipelineStatus.FAILED,
                    error_message=str(e),
                    start_time=start_time,
                    end_time=end_time,
                )
        
        def _load_data(self) -> Dict[str, Any]:
            """Load sample data."""
            np.random.seed(2025)
            n_samples = 100
            X = pd.DataFrame(np.random.randn(n_samples, 3), columns=['f1', 'f2', 'f3'])
            y = pd.Series(X['f1'] * 0.5 + X['f2'] * 0.3 + np.random.randn(n_samples) * 0.2)
            return {'X': X, 'y': y}
        
        def _train_model(self, data: Dict[str, Any]) -> Dict[str, Any]:
            """Train a simple model."""
            from sklearn.linear_model import Ridge
            model = Ridge(alpha=1.0)
            model.fit(data['X'], data['y'])
            return {'model': model, 'metrics': {'train_score': model.score(data['X'], data['y'])}}
        
        def _evaluate(self, data: Dict[str, Any], train_result: Dict[str, Any]) -> Dict[str, Any]:
            """Evaluate the model."""
            model = train_result['model']
            predictions = model.predict(data['X'])
            r2 = model.score(data['X'], data['y'])
            return {'metrics': {'r2': r2}, 'predictions': predictions}
        
        def _save_results(self, data, train_result, eval_result, output_path) -> Dict[str, str]:
            """Save results (mock implementation)."""
            # In real implementation, would save to files
            return {'model': str(output_path / 'model.pkl')}
    
    # Run the custom pipeline
    config = {'output_dir': 'outputs/'}
    pipeline = SimplePipeline(config)
    
    print("Running SimplePipeline...")
    print("(Note: This is a demonstration - actual file saving is mocked)\n")
    
    # Show pipeline info
    print(f"Pipeline Type: {pipeline.PIPELINE_TYPE}")
    print(f"Stages: {pipeline.STAGES}")
    print(f"Config: {pipeline.config}")


def example_multi_index_timing_pipeline():
    """Demonstrate MultiIndexTimingPipeline usage."""
    print("\n" + "=" * 60)
    print("Example 4: MultiIndexTimingPipeline")
    print("=" * 60)
    
    print("""
MultiIndexTimingPipeline is designed for multi-index timing prediction.
It implements a complete workflow for predicting index returns.

Pipeline Stages:
1. load_data      - Load features from DataRegistry
2. build_panel    - Build panel data structure
3. generate_labels - Generate forward return labels
4. train_model    - Train prediction model
5. evaluate       - Evaluate model performance
6. save_results   - Save models and predictions
""")
    
    # Configuration example
    config = {
        # Prediction settings
        'prediction_window': 5,  # 5-day forward return prediction
        'mode': 'backtest',      # 'backtest' or 'live'
        
        # Model configuration
        'model': {
            'task': 'regression',
            'hyperparams': {
                'num_leaves': 31,
                'learning_rate': 0.05,
                'n_estimators': 100,
                'min_child_samples': 20,
            },
        },
        
        # Cross-validation settings
        'cv': {
            'strategy': 'expanding',  # 'expanding' or 'rolling'
            'n_splits': 5,
            'min_train_size': 504,    # Minimum training samples
        },
        
        # Feature configuration
        'features': {
            'groups': ['momentum', 'volatility', 'breadth'],
            'missing_threshold': 0.3,
        },
        
        # Evaluation settings
        'evaluation': {
            'metrics': ['r2', 'mse', 'directional_accuracy'],
        },
        
        # Output settings
        'output_dir': 'outputs/experiments/multi_index_timing',
        'random_seed': 2025,
    }
    
    print("Configuration Example:")
    print("-" * 40)
    for key, value in config.items():
        print(f"  {key}: {value}")
    
    print("\nUsage:")
    print("-" * 40)
    print("""
# Create pipeline with config dict
pipeline = MultiIndexTimingPipeline(config)

# Or load from YAML file
pipeline = MultiIndexTimingPipeline('configs/multi_index_timing/config.yaml')

# Run the pipeline
result = pipeline.run(
    start_date='2020-01-01',
    end_date='2023-12-31',
)

# Check result
if result.is_success:
    print(f"Success! Metrics: {result.metrics}")
    print(f"Output saved to: {result.output_path}")
    
    # Access predictions
    predictions = result.predictions
    
    # Access feature importance
    feature_importance = result.feature_importance
    
    # Access artifacts
    model_path = result.artifacts.get('model')
else:
    print(f"Failed: {result.error_message}")
""")
    
    # Show pipeline properties
    print("\nPipeline Properties:")
    print("-" * 40)
    pipeline = MultiIndexTimingPipeline(config)
    print(f"  PIPELINE_TYPE: {pipeline.PIPELINE_TYPE}")
    print(f"  STAGES: {pipeline.STAGES}")
    print(f"  prediction_window: {pipeline.prediction_window}")
    print(f"  mode: {pipeline.mode}")


def example_factor_combination_pipeline():
    """Demonstrate FactorCombinationPipeline usage."""
    print("\n" + "=" * 60)
    print("Example 5: FactorCombinationPipeline")
    print("=" * 60)
    
    print("""
FactorCombinationPipeline is designed for factor combination experiments.
It trains multiple factor combinations and builds an ensemble model.

Pipeline Stages:
1. load_data          - Load features and generate labels
2. train_combinations - Train model for each factor combination
3. compute_ic         - Compute IC/IR statistics
4. layered_backtest   - Run layered backtest
5. build_ensemble     - Build ensemble from combinations
6. save_results       - Save all results
""")
    
    # Configuration example
    config = {
        # Factor combinations to test
        'combinations': [
            {
                'name': 'momentum',
                'factors': ['momentum_5d', 'momentum_10d', 'momentum_20d'],
                'model_type': 'lightgbm',
                'hyperparams': {'num_leaves': 15, 'learning_rate': 0.05},
            },
            {
                'name': 'volatility',
                'factors': ['volatility_10d', 'volatility_20d', 'atr_14d'],
                'model_type': 'lightgbm',
                'hyperparams': {'num_leaves': 15, 'learning_rate': 0.05},
            },
            {
                'name': 'breadth',
                'factors': ['advance_decline_ratio', 'new_high_low_diff', 'up_volume_ratio'],
                'model_type': 'random_forest',
                'hyperparams': {'n_estimators': 100, 'max_depth': 5},
            },
        ],
        
        # Prediction settings
        'prediction_window': 5,
        
        # Cross-validation settings
        'cv_n_splits': 5,
        'cv_strategy': 'expanding',
        
        # IC analysis settings
        'ic_rolling_window': 20,
        
        # Layered backtest settings
        'layered_n_groups': 5,
        
        # Output settings
        'output_dir': 'outputs/experiments/factor_combination',
        'random_seed': 2025,
    }
    
    print("Configuration Example:")
    print("-" * 40)
    print(f"  combinations: {len(config['combinations'])} factor groups")
    for combo in config['combinations']:
        print(f"    - {combo['name']}: {combo['factors']}")
    print(f"  prediction_window: {config['prediction_window']}")
    print(f"  cv_n_splits: {config['cv_n_splits']}")
    print(f"  ic_rolling_window: {config['ic_rolling_window']}")
    print(f"  layered_n_groups: {config['layered_n_groups']}")
    
    print("\nUsage:")
    print("-" * 40)
    print("""
# Create pipeline with config dict
pipeline = FactorCombinationPipeline(config)

# Or load from YAML file
pipeline = FactorCombinationPipeline('configs/factor_combination/config.yaml')

# Run the pipeline
result = pipeline.run(
    start_date='2020-01-01',
    end_date='2023-12-31',
)

# Check result
if result.is_success:
    print(f"Success!")
    
    # Access IC metrics
    ic_metrics = result.metrics.get('ic', {})
    for combo_name, stats in ic_metrics.items():
        print(f"{combo_name}: IC={stats['ic_mean']:.4f}, IR={stats['global_ir']:.4f}")
    
    # Access backtest results
    backtest = result.metrics.get('backtest', {})
    for combo_name, bt in backtest.items():
        print(f"{combo_name}: Monotonicity={bt['monotonicity_corr']:.4f}")
    
    # Access ensemble predictions
    ensemble_predictions = result.predictions
    
    # Access individual model predictions from artifacts
    for artifact_name, path in result.artifacts.items():
        if artifact_name.startswith('predictions_'):
            print(f"  {artifact_name}: {path}")
else:
    print(f"Failed: {result.error_message}")
""")
    
    # Show pipeline properties
    print("\nPipeline Properties:")
    print("-" * 40)
    pipeline = FactorCombinationPipeline(config)
    print(f"  PIPELINE_TYPE: {pipeline.PIPELINE_TYPE}")
    print(f"  STAGES: {pipeline.STAGES}")


def example_pipeline_usage_patterns():
    """Show common pipeline usage patterns."""
    print("\n" + "=" * 60)
    print("Example 6: Common Pipeline Usage Patterns")
    print("=" * 60)
    
    print("""
Pattern 1: Run with config file
--------------------------------
pipeline = MultiIndexTimingPipeline('configs/multi_index_timing/config.yaml')
result = pipeline.run()


Pattern 2: Run with config dict
-------------------------------
config = {
    'output_dir': 'outputs/',
    'model_type': 'lightgbm',
    'features': ['momentum', 'volatility'],
}
pipeline = FactorCombinationPipeline(config)
result = pipeline.run()


Pattern 3: Check result status
------------------------------
if result.is_success:
    print(f"Success! Metrics: {result.metrics}")
elif result.status == PipelineStatus.PARTIAL:
    print(f"Partial success. Completed stages: {result.stages_completed}")
else:
    print(f"Failed: {result.error_message}")


Pattern 4: Access artifacts
---------------------------
model_path = result.artifacts.get('model')
predictions = result.predictions
feature_importance = result.feature_importance


Pattern 5: Serialize result
---------------------------
import json
result_dict = result.to_dict()
with open('result.json', 'w') as f:
    json.dump(result_dict, f, indent=2)


Pattern 6: Run with date range
------------------------------
result = pipeline.run(
    start_date='2020-01-01',
    end_date='2023-12-31',
)


Pattern 7: Compare multiple pipelines
-------------------------------------
configs = [
    {'prediction_window': 1, 'output_dir': 'outputs/1d/'},
    {'prediction_window': 5, 'output_dir': 'outputs/5d/'},
    {'prediction_window': 10, 'output_dir': 'outputs/10d/'},
]

results = []
for config in configs:
    pipeline = MultiIndexTimingPipeline(config)
    result = pipeline.run()
    results.append(result)

# Compare metrics
for i, result in enumerate(results):
    if result.is_success:
        print(f"Window {configs[i]['prediction_window']}d: {result.metrics}")


Pattern 8: Error handling
-------------------------
try:
    result = pipeline.run()
except PipelineError as e:
    print(f"Pipeline error at stage '{e.stage}': {e.reason}")
except Exception as e:
    print(f"Unexpected error: {e}")
""")


def example_pipeline_comparison():
    """Compare MultiIndexTimingPipeline and FactorCombinationPipeline."""
    print("\n" + "=" * 60)
    print("Example 7: Pipeline Comparison")
    print("=" * 60)
    
    print("""
┌─────────────────────────────────────────────────────────────────────────┐
│                    Pipeline Comparison                                   │
├─────────────────────────────────────────────────────────────────────────┤
│ Feature              │ MultiIndexTimingPipeline │ FactorCombinationPipeline│
├─────────────────────────────────────────────────────────────────────────┤
│ Purpose              │ Single model prediction  │ Multi-model ensemble     │
│ Input                │ All features             │ Factor groups            │
│ Output               │ Single prediction        │ Ensemble prediction      │
│ IC Analysis          │ No                       │ Yes                      │
│ Layered Backtest     │ No                       │ Yes                      │
│ Ensemble Building    │ No                       │ Yes                      │
│ Model Types          │ Single                   │ Multiple per combination │
└─────────────────────────────────────────────────────────────────────────┘

When to use MultiIndexTimingPipeline:
- Simple prediction task with all features
- Quick experimentation
- Single model evaluation

When to use FactorCombinationPipeline:
- Factor research and analysis
- Comparing different factor groups
- Building ensemble models
- IC/IR analysis required
""")


if __name__ == '__main__':
    example_pipeline_concepts()
    example_pipeline_result()
    example_custom_pipeline()
    example_multi_index_timing_pipeline()
    example_factor_combination_pipeline()
    example_pipeline_usage_patterns()
    example_pipeline_comparison()
