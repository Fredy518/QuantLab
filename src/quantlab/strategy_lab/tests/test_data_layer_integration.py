# -*- coding: utf-8 -*-
"""
Integration tests for the data layer.

Tests cover:
- FeatureBuilder and FeatureTransformer integration
- Data alignment functionality
- Module imports and public API
"""

import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def sample_weekly_data() -> pd.DataFrame:
    """Generate sample weekly data for testing."""
    np.random.seed(2025)
    n_weeks = 100
    
    dates = pd.date_range(
        start="2020-01-01",
        periods=n_weeks,
        freq="W-FRI",
    )
    
    # Simulate price with trend and noise
    trend = np.linspace(100, 150, n_weeks)
    noise = np.random.randn(n_weeks) * 5
    close = trend + noise
    
    data = {
        "close": close,
        "open": close * (1 + np.random.randn(n_weeks) * 0.01),
        "high": close * (1 + np.abs(np.random.randn(n_weeks)) * 0.02),
        "low": close * (1 - np.abs(np.random.randn(n_weeks)) * 0.02),
        "volume": np.random.randint(1000000, 5000000, n_weeks),
        "indicator_1": np.clip(np.random.randn(n_weeks) * 0.15 + 0.5, 0, 1),
        "indicator_2": np.random.randn(n_weeks) * 20 + 10,
        "indicator_3": np.random.randn(n_weeks) * 0.01 + 0.03,
    }
    
    df = pd.DataFrame(data, index=dates)
    df.index.name = "date"
    
    return df


@pytest.fixture
def sample_csv_file(sample_weekly_data, tmp_path) -> Path:
    """Create a sample CSV file for testing."""
    csv_path = tmp_path / "test_data.csv"
    sample_weekly_data.to_csv(csv_path)
    return csv_path


# ---------------------------------------------------------------------------
# Module Import Tests
# ---------------------------------------------------------------------------
class TestDataLayerImports:
    """Test that all public API can be imported from quantlab.strategy_lab.data."""
    
    def test_import_feature_builder(self):
        """Test FeatureBuilder import."""
        from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
        assert FeatureBuilder is not None
        assert LabelConfig is not None
    
    def test_import_feature_transformer(self):
        """Test FeatureTransformer import."""
        from quantlab.strategy_lab.data import FeatureTransformer, FeatureSpec, TransformError
        assert FeatureTransformer is not None
        assert FeatureSpec is not None
        assert TransformError is not None
    
    def test_import_data_aligner(self):
        """Test DataAligner import."""
        from quantlab.strategy_lab.data import DataAligner, IndicatorLoader
        assert DataAligner is not None
        assert IndicatorLoader is not None
    
    def test_import_transforms(self):
        """Test transform functions import."""
        from quantlab.strategy_lab.data import (
            rolling_zscore,
            rolling_percentile,
            rolling_sum,
            zscore,
            minmax_scale,
            quantile_bins,
        )
        assert rolling_zscore is not None
        assert rolling_percentile is not None
        assert rolling_sum is not None
        assert zscore is not None
        assert minmax_scale is not None
        assert quantile_bins is not None


# ---------------------------------------------------------------------------
# FeatureBuilder Integration Tests
# ---------------------------------------------------------------------------
class TestFeatureBuilderIntegration:
    """Integration tests for FeatureBuilder."""
    
    def test_build_features_and_labels(self, sample_weekly_data):
        """Test building features and labels from data."""
        from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
        
        # Add label column
        df = sample_weekly_data.copy()
        df["label"] = (df["close"].shift(-4) > df["close"]).astype(int)
        df = df.dropna()
        
        # Create builder
        label_config = LabelConfig(label_col="label", horizon=0)
        builder = FeatureBuilder(
            feature_cols=["indicator_1", "indicator_2", "indicator_3"],
            label_config=label_config,
            dropna=False,
        )
        
        # Build
        X, y = builder.build(df)
        
        # Verify
        assert isinstance(X, pd.DataFrame)
        assert isinstance(y, pd.Series)
        assert len(X) == len(y)
        assert len(X) > 0
        assert set(X.columns) == {"indicator_1", "indicator_2", "indicator_3"}
    
    def test_latest_features_extraction(self, sample_weekly_data):
        """Test extracting latest features for inference."""
        from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
        
        label_config = LabelConfig(label_col="close", horizon=0)
        builder = FeatureBuilder(
            feature_cols=["indicator_1", "indicator_2"],
            label_config=label_config,
        )
        
        latest = builder.latest_features(sample_weekly_data)
        
        assert len(latest) == 1
        assert "indicator_1" in latest.columns
        assert "indicator_2" in latest.columns


# ---------------------------------------------------------------------------
# FeatureTransformer Integration Tests
# ---------------------------------------------------------------------------
class TestFeatureTransformerIntegration:
    """Integration tests for FeatureTransformer."""
    
    def test_fit_transform_multiple_specs(self, sample_weekly_data):
        """Test fitting and transforming with multiple specs."""
        from quantlab.strategy_lab.data import FeatureTransformer
        
        specs = [
            {"column": "indicator_1", "method": "zscore", "output": "ind1_z"},
            {"column": "indicator_2", "method": "minmax", "output": "ind2_norm"},
            {"column": "indicator_3", "method": "rolling_zscore", "window": 10, "output": "ind3_rz"},
        ]
        
        transformer = FeatureTransformer(specs)
        result = transformer.fit_transform(sample_weekly_data, auto_hash=True)
        
        # Verify all output columns exist
        assert "ind1_z" in result.columns
        assert "ind2_norm" in result.columns
        assert "ind3_rz" in result.columns
        
        # Verify transformer is fitted
        assert transformer.is_fitted
        assert transformer.metadata.get("data_hash") is not None
    
    def test_save_load_roundtrip(self, sample_weekly_data, tmp_path):
        """Test saving and loading transformer state."""
        from quantlab.strategy_lab.data import FeatureTransformer
        
        specs = [
            {"column": "indicator_1", "method": "zscore"},
            {"column": "indicator_2", "method": "minmax"},
        ]
        
        # Fit and transform
        transformer = FeatureTransformer(specs)
        result1 = transformer.fit_transform(sample_weekly_data, data_hash="test_v1")
        
        # Save
        save_path = tmp_path / "transformer.json"
        transformer.save(save_path)
        
        # Load and transform
        loaded = FeatureTransformer.load(save_path)
        result2 = loaded.transform(sample_weekly_data)
        
        # Results should be identical
        pd.testing.assert_frame_equal(result1, result2)
        
        # Metadata should be preserved
        assert loaded.metadata["data_hash"] == "test_v1"


# ---------------------------------------------------------------------------
# FeatureBuilder + FeatureTransformer Integration
# ---------------------------------------------------------------------------
class TestBuilderTransformerIntegration:
    """Integration tests for FeatureBuilder and FeatureTransformer together."""
    
    def test_full_pipeline(self, sample_weekly_data):
        """Test full pipeline: transform -> build -> train-ready data."""
        from quantlab.strategy_lab.data import FeatureBuilder, FeatureTransformer, LabelConfig
        
        # Step 1: Transform features
        specs = [
            {"column": "indicator_1", "method": "rolling_zscore", "window": 10, "output": "ind1_rz"},
            {"column": "indicator_2", "method": "zscore", "output": "ind2_z"},
        ]
        transformer = FeatureTransformer(specs)
        transformed = transformer.fit_transform(sample_weekly_data, auto_hash=True)
        
        # Step 2: Merge transformed features with original data
        data = sample_weekly_data.copy()
        data["ind1_rz"] = transformed["ind1_rz"]
        data["ind2_z"] = transformed["ind2_z"]
        
        # Step 3: Create labels
        data["future_return"] = data["close"].shift(-4) / data["close"] - 1
        data["label"] = (data["future_return"] > 0).astype(int)
        data = data.dropna()
        
        # Step 4: Build features
        label_config = LabelConfig(label_col="label", horizon=0)
        builder = FeatureBuilder(
            feature_cols=["ind1_rz", "ind2_z", "indicator_3"],
            label_config=label_config,
            dropna=False,
        )
        
        X, y = builder.build(data)
        
        # Verify
        assert len(X) > 0
        assert len(X) == len(y)
        assert set(X.columns) == {"ind1_rz", "ind2_z", "indicator_3"}
        assert y.dtype in [np.int64, np.int32, int]


# ---------------------------------------------------------------------------
# DataAligner Integration Tests
# ---------------------------------------------------------------------------
class TestDataAlignerIntegration:
    """Integration tests for DataAligner."""
    
    def test_load_series(self, sample_csv_file, tmp_path):
        """Test loading a series from CSV."""
        from quantlab.strategy_lab.data import IndicatorLoader
        
        loader = IndicatorLoader(base_dir=tmp_path)
        df = loader.load_df("test_data.csv")
        
        assert isinstance(df, pd.DataFrame)
        assert "indicator_1" in df.columns
        assert len(df) > 0
    
    def test_list_columns(self, sample_csv_file, tmp_path):
        """Test listing columns from a file."""
        from quantlab.strategy_lab.data import IndicatorLoader
        
        loader = IndicatorLoader(base_dir=tmp_path)
        columns = loader.list_columns("test_data.csv")
        
        assert "close" in columns
        assert "indicator_1" in columns
        assert "indicator_2" in columns


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
