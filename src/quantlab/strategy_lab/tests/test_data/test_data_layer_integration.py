# -*- coding: utf-8 -*-
"""
Integration tests for the data layer.

Tests cover:
- FeatureBuilder and FeatureTransformer integration
- Data alignment functionality
- Module imports and public API

Requirements: 1.2, 7.1, 7.3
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


# ---------------------------------------------------------------------------
# FeatureBuilder Integration Tests
# ---------------------------------------------------------------------------
class TestFeatureBuilderIntegration:
    """Integration tests for FeatureBuilder."""
    
    def test_build_features_and_labels(self, sample_weekly_data):
        """Test building features and labels from data."""
        from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
        
        df = sample_weekly_data.copy()
        df["label"] = (df["close"].shift(-4) > df["close"]).astype(int)
        df = df.dropna()
        
        label_config = LabelConfig(label_col="label", horizon=0)
        builder = FeatureBuilder(
            feature_cols=["indicator_1", "indicator_2", "indicator_3"],
            label_config=label_config,
            dropna=False,
        )
        
        X, y = builder.build(df)
        
        assert isinstance(X, pd.DataFrame)
        assert isinstance(y, pd.Series)
        assert len(X) == len(y)
        assert len(X) > 0
        assert set(X.columns) == {"indicator_1", "indicator_2", "indicator_3"}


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
        
        assert "ind1_z" in result.columns
        assert "ind2_norm" in result.columns
        assert "ind3_rz" in result.columns
        assert transformer.is_fitted
    
    def test_save_load_roundtrip(self, sample_weekly_data, tmp_path):
        """Test saving and loading transformer state."""
        from quantlab.strategy_lab.data import FeatureTransformer
        
        specs = [
            {"column": "indicator_1", "method": "zscore"},
            {"column": "indicator_2", "method": "minmax"},
        ]
        
        transformer = FeatureTransformer(specs)
        result1 = transformer.fit_transform(sample_weekly_data, data_hash="test_v1")
        
        save_path = tmp_path / "transformer.json"
        transformer.save(save_path)
        
        loaded = FeatureTransformer.load(save_path)
        result2 = loaded.transform(sample_weekly_data)
        
        pd.testing.assert_frame_equal(result1, result2)
        assert loaded.metadata["data_hash"] == "test_v1"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
