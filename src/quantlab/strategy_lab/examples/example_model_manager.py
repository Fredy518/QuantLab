# -*- coding: utf-8 -*-
"""
Example: Using ModelManager for model persistence and versioning.

This example demonstrates:
- Saving models with metadata
- Loading models by ID
- Listing and managing saved models
- Automatic cleanup of old models

运行方式：
python -m quantlab.strategy_lab.examples.example_model_manager
"""

import pandas as pd
import numpy as np
from pathlib import Path

from quantlab.strategy_lab.model import (
    ModelManager,
    ModelMetadata,
    LGBMClassifierModel,
    SklearnRFModel
)
from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig


def create_sample_data():
    """Create sample classification data."""
    np.random.seed(42)
    n_samples = 1000

    # Generate features
    data = pd.DataFrame({
        'feature_1': np.random.normal(0, 1, n_samples),
        'feature_2': np.random.normal(0, 1, n_samples),
        'feature_3': np.random.normal(0, 1, n_samples),
        'feature_4': np.random.normal(0, 1, n_samples),
    })

    # Create target: simple combination of features
    data['target'] = (
        (data['feature_1'] + data['feature_2'] > 0.5) &
        (data['feature_3'] < 0.2)
    ).astype(int)

    return data


def example_basic_save_load():
    """Example: Basic save and load operations."""
    print("=== Basic Save/Load Example ===")

    # Create sample data
    data = create_sample_data()

    # Create feature builder
    feature_builder = FeatureBuilder(
        feature_cols=['feature_1', 'feature_2', 'feature_3', 'feature_4'],
        label_config=LabelConfig(label_col='target')
    )

    X, y = feature_builder.build(data)

    # Create and train model
    model = LGBMClassifierModel(
        num_leaves=31,
        max_depth=-1,
        learning_rate=0.1,
        n_estimators=100
    )

    print("Training model...")
    model.fit(X, y)

    # Create model manager
    manager = ModelManager(base_path="example_models")

    # Save model with metadata
    metadata = ModelMetadata(
        model_name="sample_classifier",
        framework="lightgbm",
        parameters={
            "num_leaves": 31,
            "max_depth": -1,
            "learning_rate": 0.1,
            "n_estimators": 100
        },
        feature_columns=['feature_1', 'feature_2', 'feature_3', 'feature_4'],
        target_column='target',
        training_data_info={
            "n_samples": len(X),
            "n_features": X.shape[1],
            "class_distribution": y.value_counts().to_dict()
        }
    )

    print("Saving model...")
    model_id = manager.save_model(
        model=model,
        model_name="sample_classifier",
        metadata=metadata
    )

    print(f"Model saved with ID: {model_id}")

    # Load model
    print("Loading model...")
    loaded_model = manager.load_model(model_id)

    # Test predictions
    sample_pred = loaded_model.predict(X.head())
    print(f"Sample predictions: {sample_pred}")

    # Get metadata
    meta = manager.get_model_metadata(model_id)
    print(f"Model created at: {meta.created_at}")
    print(f"Model file size: {meta.file_size_bytes} bytes")

    return manager, model_id


def example_model_listing():
    """Example: Listing and filtering models."""
    print("\n=== Model Listing Example ===")

    manager = ModelManager(base_path="example_models")

    # Save a few more models for demonstration
    data = create_sample_data()
    feature_builder = FeatureBuilder(
        feature_cols=['feature_1', 'feature_2'],
        label_config=LabelConfig(label_col='target')
    )
    X, y = feature_builder.build(data)

    # Save RF model
    rf_model = SklearnRFModel(n_estimators=50, max_depth=5)
    rf_model.fit(X, y)
    rf_id = manager.save_model(
        rf_model,
        model_name="sample_rf",
        framework="sklearn",
        parameters={"n_estimators": 50, "max_depth": 5}
    )

    # List all models
    all_models = manager.list_models()
    print(f"Total models: {len(all_models)}")

    for model_info in all_models[:3]:  # Show first 3
        print(f"- {model_info['model_id']}: {model_info['model_type']} "
              f"({model_info['created_at'][:19]})")

    # Filter by model name
    lgbm_models = manager.list_models(model_name="sample_classifier")
    print(f"LightGBM models: {len(lgbm_models)}")

    # Filter by type
    sklearn_models = manager.list_models(model_type="SklearnRFModel")
    print(f"Random Forest models: {len(sklearn_models)}")


def example_cleanup():
    """Example: Model cleanup operations."""
    print("\n=== Cleanup Example ===")

    manager = ModelManager(
        base_path="example_models",
        max_model_age_days=0,  # Delete immediately for demo
        max_total_size_gb=0.001  # Very small limit
    )

    # Check storage stats
    stats = manager.get_storage_stats()
    print(f"Storage stats: {stats}")

    # Dry run cleanup
    print("Dry run cleanup...")
    cleanup_stats = manager.cleanup_old_models(dry_run=True)
    print(f"Would delete: {cleanup_stats}")

    # Actual cleanup (commented out for safety)
    # cleanup_stats = manager.cleanup_old_models(dry_run=False)
    # print(f"Actually deleted: {cleanup_stats}")


def example_compression():
    """Example: Model compression for large models."""
    print("\n=== Compression Example ===")

    # Create a larger model to demonstrate compression
    data = create_sample_data()
    feature_builder = FeatureBuilder(
        feature_cols=['feature_1', 'feature_2', 'feature_3', 'feature_4'],
        label_config=LabelConfig(label_col='target')
    )

    # Create larger dataset
    large_data = pd.concat([data] * 10, ignore_index=True)
    X, y = feature_builder.build(large_data)

    # Train larger model
    large_model = SklearnRFModel(n_estimators=200, max_depth=10)
    large_model.fit(X, y)

    manager = ModelManager(base_path="example_models")

    # Save large model (will be compressed automatically if >50MB)
    large_id = manager.save_model(
        large_model,
        model_name="large_rf_model",
        framework="sklearn",
        parameters={"n_estimators": 200, "max_depth": 10}
    )

    # Check if compressed
    model_path = Path("example_models/models") / f"{large_id}.pkl.gz"
    if model_path.exists():
        print(f"Model was compressed: {model_path}")
        print(f"Compressed size: {model_path.stat().st_size} bytes")
    else:
        print("Model was not compressed (under threshold)")


def main():
    """Run all examples."""
    print("Model Manager Examples")
    print("=" * 50)

    try:
        # Basic operations
        manager, model_id = example_basic_save_load()

        # Listing operations
        example_model_listing()

        # Compression example
        example_compression()

        # Cleanup example
        example_cleanup()

        print("\n=== Examples completed successfully ===")

        # Cleanup example files
        import shutil
        if Path("example_models").exists():
            shutil.rmtree("example_models")
            print("Cleaned up example files")

    except Exception as e:
        print(f"Example failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
