"""Unit tests for FeatureTransformer."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantlab.strategy_lab.data import FeatureTransformer
from quantlab.strategy_lab.data.feature_store import TransformError


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def sample_df() -> pd.DataFrame:
    """Standard test dataframe with varied values."""
    np.random.seed(42)
    dates = pd.date_range("2020-01-01", periods=100, freq="D")
    return pd.DataFrame({
        "value": np.random.randn(100) * 10 + 50,
        "ratio": np.random.rand(100),
        "constant": np.ones(100) * 5.0,
        "with_na": np.where(np.random.rand(100) > 0.9, np.nan, np.random.randn(100)),
    }, index=dates)


@pytest.fixture
def short_df() -> pd.DataFrame:
    """Short dataframe for window edge cases."""
    dates = pd.date_range("2020-01-01", periods=5, freq="D")
    return pd.DataFrame({
        "value": [1.0, 2.0, 3.0, 4.0, 5.0],
    }, index=dates)


# ---------------------------------------------------------------------------
# Spec Validation Tests
# ---------------------------------------------------------------------------
class TestSpecValidation:
    def test_missing_column_raises(self):
        with pytest.raises(ValueError, match="missing required 'column'"):
            FeatureTransformer([{"method": "zscore"}])

    def test_unsupported_method_raises(self):
        with pytest.raises(ValueError, match="unsupported method"):
            FeatureTransformer([{"column": "x", "method": "unknown"}])

    def test_rolling_missing_window_raises(self):
        with pytest.raises(ValueError, match="requires 'window'"):
            FeatureTransformer([{"column": "x", "method": "rolling_zscore"}])

    def test_rolling_invalid_window_raises(self):
        with pytest.raises(ValueError, match="window must be int > 1"):
            FeatureTransformer([{"column": "x", "method": "rolling_zscore", "window": 1}])

    def test_duplicate_output_raises(self):
        with pytest.raises(ValueError, match="Duplicate output name"):
            FeatureTransformer([
                {"column": "x", "method": "zscore"},
                {"column": "x", "method": "zscore"},
            ])

    def test_quantile_invalid_range_raises(self):
        with pytest.raises(ValueError, match="quantiles must be in"):
            FeatureTransformer([{"column": "x", "method": "quantile", "quantiles": [0.0, 0.5]}])


# ---------------------------------------------------------------------------
# Transform Method Tests
# ---------------------------------------------------------------------------
class TestZscore:
    def test_zscore_basic(self, sample_df):
        transformer = FeatureTransformer([{"column": "value", "method": "zscore"}])
        result = transformer.fit_transform(sample_df, data_hash="test")
        
        assert "value_Z" in result.columns
        # Z-score should have mean ~0 and std ~1
        z_col = result["value_Z"]
        assert abs(z_col.mean()) < 0.1
        assert abs(z_col.std() - 1.0) < 0.1

    def test_zscore_zero_variance(self, sample_df):
        transformer = FeatureTransformer([{"column": "constant", "method": "zscore"}])
        result = transformer.fit_transform(sample_df, data_hash="test")
        
        # Zero variance should return all zeros (safe handling)
        assert (result["constant_Z"] == 0.0).all()
        assert transformer.state["constant_Z"].get("_zero_variance") is True
        # Verify no inf/NaN
        assert not result["constant_Z"].isna().any()
        assert not np.isinf(result["constant_Z"]).any()


class TestMinmax:
    def test_minmax_basic(self, sample_df):
        transformer = FeatureTransformer([{"column": "ratio", "method": "minmax"}])
        result = transformer.fit_transform(sample_df, data_hash="test")
        
        assert "ratio_MinMax" in result.columns
        # MinMax should be in [0, 1]
        assert result["ratio_MinMax"].min() >= 0
        assert result["ratio_MinMax"].max() <= 1

    def test_minmax_constant(self, sample_df):
        transformer = FeatureTransformer([{"column": "constant", "method": "minmax"}])
        result = transformer.fit_transform(sample_df, data_hash="test")
        
        # Constant column should return all zeros (safe handling)
        assert (result["constant_MinMax"] == 0.0).all()
        assert transformer.state["constant_MinMax"].get("_constant") is True
        # Verify no inf/NaN
        assert not result["constant_MinMax"].isna().any()
        assert not np.isinf(result["constant_MinMax"]).any()


class TestQuantile:
    def test_quantile_basic(self, sample_df):
        transformer = FeatureTransformer([
            {"column": "value", "method": "quantile", "quantiles": [0.25, 0.5, 0.75]}
        ])
        result = transformer.fit_transform(sample_df)
        
        assert "value_Bin" in result.columns
        # Should have 4 bins (0, 1, 2, 3)
        unique_bins = result["value_Bin"].dropna().unique()
        assert len(unique_bins) <= 4


class TestRolling:
    def test_rolling_zscore(self, sample_df):
        transformer = FeatureTransformer([
            {"column": "value", "method": "rolling_zscore", "window": 10}
        ])
        result = transformer.fit_transform(sample_df)
        
        assert "value_RZ" in result.columns
        # First window-1 values should be NaN
        assert result["value_RZ"].iloc[:9].isna().all()
        assert result["value_RZ"].iloc[9:].notna().all()

    def test_rolling_percentile(self, sample_df):
        transformer = FeatureTransformer([
            {"column": "ratio", "method": "rolling_percentile", "window": 10}
        ])
        result = transformer.fit_transform(sample_df)
        
        assert "ratio_RP" in result.columns
        valid = result["ratio_RP"].dropna()
        # Percentile should be in [0, 1]
        assert valid.min() >= 0
        assert valid.max() <= 1

    def test_rolling_sum(self, sample_df):
        transformer = FeatureTransformer([
            {"column": "value", "method": "rolling_sum", "window": 5}
        ])
        result = transformer.fit_transform(sample_df)
        
        assert "value_RS" in result.columns
        # Rolling sum should not have NaN after first few values
        assert result["value_RS"].iloc[4:].notna().all()

    def test_short_window_vs_data(self, short_df):
        # Window larger than data should produce mostly NaN
        transformer = FeatureTransformer([
            {"column": "value", "method": "rolling_zscore", "window": 10}
        ])
        result = transformer.fit_transform(short_df)
        
        assert result["value_RZ"].isna().all()


# ---------------------------------------------------------------------------
# Missing Column Tests
# ---------------------------------------------------------------------------
class TestMissingColumn:
    def test_fit_missing_column_raises(self, sample_df):
        transformer = FeatureTransformer([{"column": "nonexistent", "method": "zscore"}])
        with pytest.raises(TransformError, match="nonexistent"):
            transformer.fit(sample_df, data_hash="test")

    def test_transform_missing_column_raises(self, sample_df):
        transformer = FeatureTransformer([{"column": "value", "method": "zscore"}])
        transformer.fit(sample_df, data_hash="test")
        
        # Remove column for transform
        df2 = sample_df.drop(columns=["value"])
        with pytest.raises(TransformError, match="value"):
            transformer.transform(df2)


# ---------------------------------------------------------------------------
# Save / Load Consistency Tests
# ---------------------------------------------------------------------------
class TestSaveLoad:
    def test_save_load_roundtrip(self, sample_df, tmp_path):
        specs = [
            {"column": "value", "method": "zscore"},
            {"column": "ratio", "method": "minmax"},
            {"column": "value", "method": "rolling_zscore", "window": 10, "output": "value_RZ10"},
        ]
        transformer = FeatureTransformer(specs)
        result1 = transformer.fit_transform(sample_df, data_hash="abc123", seed=42)
        
        # Save
        save_path = tmp_path / "params.json"
        transformer.save(save_path)
        
        # Verify file content
        data = json.loads(save_path.read_text())
        assert data["schema_version"] == "1.0"
        assert data["metadata"]["data_hash"] == "abc123"
        assert data["metadata"]["seed"] == 42
        
        # Load and transform
        transformer2 = FeatureTransformer.load(save_path)
        result2 = transformer2.transform(sample_df)
        
        # Results should be identical
        pd.testing.assert_frame_equal(result1, result2)

    def test_load_preserves_metadata(self, sample_df, tmp_path):
        transformer = FeatureTransformer([{"column": "value", "method": "zscore"}])
        transformer.fit(sample_df, data_hash="test_hash", seed=2025)
        
        save_path = tmp_path / "params.json"
        transformer.save(save_path)
        
        loaded = FeatureTransformer.load(save_path)
        assert loaded.metadata["data_hash"] == "test_hash"
        assert loaded.metadata["seed"] == 2025
        assert "fit_timestamp" in loaded.metadata


# ---------------------------------------------------------------------------
# Custom Output Names
# ---------------------------------------------------------------------------
class TestCustomOutput:
    def test_custom_output_name(self, sample_df):
        transformer = FeatureTransformer([
            {"column": "value", "method": "zscore", "output": "my_zscore"}
        ])
        result = transformer.fit_transform(sample_df, data_hash="test")
        
        assert "my_zscore" in result.columns
        assert "value_Z" not in result.columns


# ---------------------------------------------------------------------------
# New Tests: is_fitted, copy, auto_hash, unfitted errors
# ---------------------------------------------------------------------------
class TestIsFitted:
    def test_is_fitted_false_initially(self):
        transformer = FeatureTransformer([{"column": "x", "method": "zscore"}])
        assert transformer.is_fitted is False

    def test_is_fitted_true_after_fit(self, sample_df):
        transformer = FeatureTransformer([{"column": "value", "method": "zscore"}])
        transformer.fit(sample_df, data_hash="test")
        assert transformer.is_fitted is True

    def test_transform_before_fit_raises(self, sample_df):
        transformer = FeatureTransformer([{"column": "value", "method": "zscore"}])
        with pytest.raises(RuntimeError, match="not been fitted"):
            transformer.transform(sample_df)

    def test_save_before_fit_raises(self, tmp_path):
        transformer = FeatureTransformer([{"column": "x", "method": "zscore"}])
        with pytest.raises(RuntimeError, match="unfitted"):
            transformer.save(tmp_path / "params.json")


class TestCopyAndState:
    def test_copy_is_independent(self, sample_df):
        transformer = FeatureTransformer([{"column": "value", "method": "zscore"}])
        transformer.fit(sample_df, data_hash="test")
        
        copy = transformer.copy()
        
        # Modify original state
        transformer.state["value_Z"]["mean"] = 999.0
        
        # Copy should be unaffected
        assert copy.state["value_Z"]["mean"] != 999.0

    def test_get_state_returns_copy(self, sample_df):
        transformer = FeatureTransformer([{"column": "value", "method": "zscore"}])
        transformer.fit(sample_df, data_hash="test")
        
        state = transformer.get_state()
        state["value_Z"]["mean"] = 999.0
        
        # Original state should be unaffected
        assert transformer.state["value_Z"]["mean"] != 999.0


class TestAutoHash:
    def test_auto_hash_generates_hash(self, sample_df):
        transformer = FeatureTransformer([{"column": "value", "method": "zscore"}])
        transformer.fit(sample_df, auto_hash=True)
        
        assert transformer.metadata["data_hash"] is not None
        assert len(transformer.metadata["data_hash"]) == 12  # MD5[:12]

    def test_explicit_hash_overrides_auto(self, sample_df):
        transformer = FeatureTransformer([{"column": "value", "method": "zscore"}])
        transformer.fit(sample_df, data_hash="my_hash", auto_hash=True)
        
        assert transformer.metadata["data_hash"] == "my_hash"

    def test_no_hash_warns(self, sample_df):
        transformer = FeatureTransformer([{"column": "value", "method": "zscore"}])
        
        with pytest.warns(UserWarning, match="data_hash"):
            transformer.fit(sample_df)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
