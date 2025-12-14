# -*- coding: utf-8 -*-
"""
Property-based tests for Serializers.

Tests cover:
- Property 19: Model Serialization Round-Trip (Requirements 5.1, 5.2)
- Property 20: Prediction Serialization Round-Trip (Requirements 5.3, 5.4)
"""

from __future__ import annotations

import tempfile
import shutil
from pathlib import Path
from datetime import datetime

import pandas as pd
import numpy as np
import pytest
from hypothesis import given, settings, assume, HealthCheck
from hypothesis import strategies as st

from quantlab.strategy_lab.experiment.multi_index_timing.serializers import (
    ModelSerializer,
    PredictionSerializer,
)
from quantlab.strategy_lab.experiment.multi_index_timing.features import PanelBuilder


# =============================================================================
# Hypothesis Strategies
# =============================================================================

# Valid index IDs
INDEX_SET = PanelBuilder.INDEX_SET

# Valid prediction windows
valid_windows_strategy = st.sampled_from([1, 5, 10])

# Run ID strategy (alphanumeric with underscores)
run_id_strategy = st.text(
    alphabet=st.sampled_from('abcdefghijklmnopqrstuvwxyz0123456789_'),
    min_size=5,
    max_size=20
).filter(lambda x: x[0].isalpha() if x else False)

# Feature list strategy
feature_list_strategy = st.lists(
    st.text(alphabet='abcdefghijklmnopqrstuvwxyz_', min_size=3, max_size=15),
    min_size=1,
    max_size=20,
    unique=True
)

# Hyperparams strategy
hyperparams_strategy = st.fixed_dictionaries({
    'num_leaves': st.integers(min_value=8, max_value=64),
    'learning_rate': st.floats(min_value=0.01, max_value=0.3, allow_nan=False),
    'n_estimators': st.integers(min_value=10, max_value=500),
})

# Random seed strategy
seed_strategy = st.integers(min_value=0, max_value=2**31 - 1)


@st.composite
def predictions_dataframe_strategy(draw):
    """Generate a valid predictions DataFrame for testing."""
    n_dates = draw(st.integers(min_value=5, max_value=50))
    prediction_window = draw(valid_windows_strategy)
    
    # Generate dates
    start_date = datetime(2020, 1, 1)
    dates = pd.date_range(start=start_date, periods=n_dates, freq='D')
    
    rows = []
    for date in dates:
        for index_id in INDEX_SET:
            prediction = draw(st.floats(min_value=-0.1, max_value=0.1, allow_nan=False))
            rows.append({
                'trade_date': date,
                'index_id': index_id,
                'prediction': prediction,
                'prediction_window': prediction_window,
            })
    
    return pd.DataFrame(rows)


@st.composite
def multiindex_predictions_strategy(draw):
    """Generate predictions with MultiIndex (trade_date, index_id)."""
    n_dates = draw(st.integers(min_value=5, max_value=30))
    prediction_window = draw(valid_windows_strategy)
    
    start_date = datetime(2020, 1, 1)
    dates = pd.date_range(start=start_date, periods=n_dates, freq='D')
    
    rows = []
    for date in dates:
        for index_id in INDEX_SET:
            prediction = draw(st.floats(min_value=-0.1, max_value=0.1, allow_nan=False))
            rows.append({
                'trade_date': date,
                'index_id': index_id,
                'prediction': prediction,
                'prediction_window': prediction_window,
            })
    
    df = pd.DataFrame(rows)
    df = df.set_index(['trade_date', 'index_id'])
    return df


# =============================================================================
# Property 19: Model Serialization Round-Trip
# =============================================================================

class TestModelSerializationRoundTrip:
    """
    **Feature: multi-index-timing, Property 19: Model Serialization Round-Trip**
    **Validates: Requirements 5.1, 5.2**
    
    For any trained model M, saving M to disk and loading it back SHALL produce
    a model M' such that M'(X) == M(X) for any valid input X.
    """
    
    @pytest.fixture(autouse=True)
    def setup_temp_dir(self):
        """Create and cleanup temporary directory for each test."""
        self.temp_dir = tempfile.mkdtemp()
        yield
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    @given(
        run_id=run_id_strategy,
        feature_list=feature_list_strategy,
        hyperparams=hyperparams_strategy,
        seed=seed_strategy,
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_model_round_trip_preserves_predictions(
        self, run_id, feature_list, hyperparams, seed
    ):
        """
        **Feature: multi-index-timing, Property 19: Model Serialization Round-Trip**
        **Validates: Requirements 5.1, 5.2**
        
        For any trained model, save then load SHALL produce identical predictions.
        """
        from quantlab.strategy_lab.model import LGBMRegressorModel
        
        # Create a simple model
        model_params = {
            'num_leaves': hyperparams['num_leaves'],
            'learning_rate': hyperparams['learning_rate'],
            'n_estimators': min(hyperparams['n_estimators'], 20),  # Keep small for speed
            'random_state': seed,
            'verbose': -1,
        }
        model = LGBMRegressorModel(**model_params)
        
        # Generate simple training data
        np.random.seed(seed)
        n_samples = 100
        n_features = len(feature_list)
        X_train = pd.DataFrame(
            np.random.randn(n_samples, n_features),
            columns=feature_list
        )
        y_train = pd.Series(np.random.randn(n_samples) * 0.02)
        
        # Train model
        model.fit(X_train, y_train)
        
        # Get predictions before save
        X_test = pd.DataFrame(
            np.random.randn(20, n_features),
            columns=feature_list
        )
        predictions_before = model.predict(X_test)
        
        # Save model
        serializer = ModelSerializer(output_dir=self.temp_dir)
        serializer.save(
            model=model,
            run_id=run_id,
            feature_list=feature_list,
            hyperparams=model_params,
            seed=seed,
        )
        
        # Load model
        loaded_model = serializer.load(run_id)
        
        # Get predictions after load
        predictions_after = loaded_model.predict(X_test)
        
        # Verify predictions are identical
        np.testing.assert_array_almost_equal(
            predictions_before,
            predictions_after,
            decimal=10,
            err_msg="Predictions should be identical after round-trip"
        )
    
    @given(
        run_id=run_id_strategy,
        feature_list=feature_list_strategy,
        hyperparams=hyperparams_strategy,
        seed=seed_strategy,
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_metadata_preserved_after_round_trip(
        self, run_id, feature_list, hyperparams, seed
    ):
        """
        **Feature: multi-index-timing, Property 19: Model Serialization Round-Trip**
        **Validates: Requirements 5.2**
        
        Metadata (training_period, feature_list, hyperparams, seed, code_version)
        SHALL be preserved after save/load.
        """
        from quantlab.strategy_lab.model import LGBMRegressorModel
        
        # Create and train a simple model
        model_params = {
            'num_leaves': hyperparams['num_leaves'],
            'n_estimators': 10,
            'random_state': seed,
            'verbose': -1,
        }
        model = LGBMRegressorModel(**model_params)
        
        np.random.seed(seed)
        X_train = pd.DataFrame(np.random.randn(50, len(feature_list)), columns=feature_list)
        y_train = pd.Series(np.random.randn(50))
        model.fit(X_train, y_train)
        
        # Define metadata
        training_period = {'start': '2020-01-01', 'end': '2023-12-31'}
        metrics = {'r2': 0.5, 'mse': 0.001}
        
        # Save model with metadata
        serializer = ModelSerializer(output_dir=self.temp_dir)
        serializer.save(
            model=model,
            run_id=run_id,
            training_period=training_period,
            feature_list=feature_list,
            hyperparams=hyperparams,
            seed=seed,
            metrics=metrics,
        )
        
        # Load metadata
        loaded_metadata = serializer.get_metadata(run_id)
        
        # Verify metadata is preserved
        assert loaded_metadata['run_id'] == run_id
        assert loaded_metadata['training_period'] == training_period
        assert loaded_metadata['feature_list'] == feature_list
        assert loaded_metadata['hyperparams'] == hyperparams
        assert loaded_metadata['seed'] == seed
        assert loaded_metadata['metrics'] == metrics
        assert 'created_at' in loaded_metadata
        assert 'checksum' in loaded_metadata
        assert 'code_version' in loaded_metadata
    
    @given(run_id=run_id_strategy)
    @settings(max_examples=20, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_load_nonexistent_model_raises_error(self, run_id):
        """
        **Feature: multi-index-timing, Property 19: Model Serialization Round-Trip**
        **Validates: Requirements 5.1**
        
        Loading a non-existent model SHALL raise FileNotFoundError.
        """
        serializer = ModelSerializer(output_dir=self.temp_dir)
        
        with pytest.raises(FileNotFoundError):
            serializer.load(run_id)
    
    @given(
        run_id=run_id_strategy,
        seed=seed_strategy,
    )
    @settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_list_runs_includes_saved_model(self, run_id, seed):
        """
        **Feature: multi-index-timing, Property 19: Model Serialization Round-Trip**
        **Validates: Requirements 5.1**
        
        After saving a model, list_runs SHALL include that model.
        """
        from quantlab.strategy_lab.model import LGBMRegressorModel
        
        # Create and train a simple model
        model = LGBMRegressorModel(n_estimators=5, verbose=-1, random_state=seed)
        np.random.seed(seed)
        X = pd.DataFrame(np.random.randn(30, 3), columns=['a', 'b', 'c'])
        y = pd.Series(np.random.randn(30))
        model.fit(X, y)
        
        serializer = ModelSerializer(output_dir=self.temp_dir)
        serializer.save(model=model, run_id=run_id)
        
        # List runs
        runs = serializer.list_runs()
        run_ids = [r['run_id'] for r in runs]
        
        assert run_id in run_ids, f"Saved run {run_id} should be in list"
    
    @given(
        run_id=run_id_strategy,
        seed=seed_strategy,
    )
    @settings(max_examples=20, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_delete_removes_model(self, run_id, seed):
        """
        **Feature: multi-index-timing, Property 19: Model Serialization Round-Trip**
        **Validates: Requirements 5.1**
        
        After deleting a model, it SHALL no longer be loadable.
        """
        from quantlab.strategy_lab.model import LGBMRegressorModel
        
        # Create and save a model
        model = LGBMRegressorModel(n_estimators=5, verbose=-1, random_state=seed)
        np.random.seed(seed)
        X = pd.DataFrame(np.random.randn(30, 3), columns=['a', 'b', 'c'])
        y = pd.Series(np.random.randn(30))
        model.fit(X, y)
        
        serializer = ModelSerializer(output_dir=self.temp_dir)
        serializer.save(model=model, run_id=run_id)
        
        # Delete
        result = serializer.delete(run_id)
        assert result is True
        
        # Verify cannot load
        with pytest.raises(FileNotFoundError):
            serializer.load(run_id)



# =============================================================================
# Property 20: Prediction Serialization Round-Trip
# =============================================================================

class TestPredictionSerializationRoundTrip:
    """
    **Feature: multi-index-timing, Property 20: Prediction Serialization Round-Trip**
    **Validates: Requirements 5.3, 5.4**
    
    For any prediction DataFrame D, saving D to disk and loading it back SHALL
    produce a DataFrame D' that is identical to D (same columns, same values, same index).
    """
    
    @pytest.fixture(autouse=True)
    def setup_temp_dir(self):
        """Create and cleanup temporary directory for each test."""
        self.temp_dir = tempfile.mkdtemp()
        yield
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    @given(
        run_id=run_id_strategy,
        n_dates=st.integers(min_value=5, max_value=50),
        prediction_window=valid_windows_strategy,
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_prediction_round_trip_preserves_values(
        self, run_id, n_dates, prediction_window
    ):
        """
        **Feature: multi-index-timing, Property 20: Prediction Serialization Round-Trip**
        **Validates: Requirements 5.3, 5.4**
        
        For any predictions DataFrame, save then load SHALL produce identical values.
        """
        # Generate predictions
        np.random.seed(42)
        start_date = datetime(2020, 1, 1)
        dates = pd.date_range(start=start_date, periods=n_dates, freq='D')
        
        rows = []
        for date in dates:
            for index_id in INDEX_SET:
                rows.append({
                    'trade_date': date,
                    'index_id': index_id,
                    'prediction': np.random.randn() * 0.02,
                    'prediction_window': prediction_window,
                })
        
        original_df = pd.DataFrame(rows)
        
        # Save and load
        serializer = PredictionSerializer(output_dir=self.temp_dir)
        serializer.save(original_df, run_id)
        loaded_df = serializer.load(run_id)
        
        # Verify columns match
        assert set(original_df.columns) == set(loaded_df.columns), \
            "Columns should match after round-trip"
        
        # Verify row count matches
        assert len(original_df) == len(loaded_df), \
            "Row count should match after round-trip"
        
        # Sort both DataFrames for comparison
        original_sorted = original_df.sort_values(['trade_date', 'index_id']).reset_index(drop=True)
        loaded_sorted = loaded_df.sort_values(['trade_date', 'index_id']).reset_index(drop=True)
        
        # Verify values match
        pd.testing.assert_frame_equal(
            original_sorted[['trade_date', 'index_id', 'prediction_window']],
            loaded_sorted[['trade_date', 'index_id', 'prediction_window']],
            check_dtype=False
        )
        
        # Verify predictions match (with floating point tolerance)
        np.testing.assert_array_almost_equal(
            original_sorted['prediction'].values,
            loaded_sorted['prediction'].values,
            decimal=10
        )
    
    @given(
        run_id=run_id_strategy,
        n_dates=st.integers(min_value=5, max_value=30),
        prediction_window=valid_windows_strategy,
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_multiindex_predictions_round_trip(
        self, run_id, n_dates, prediction_window
    ):
        """
        **Feature: multi-index-timing, Property 20: Prediction Serialization Round-Trip**
        **Validates: Requirements 5.3, 5.4**
        
        MultiIndex predictions SHALL be correctly saved and loaded.
        """
        # Generate MultiIndex predictions
        np.random.seed(42)
        start_date = datetime(2020, 1, 1)
        dates = pd.date_range(start=start_date, periods=n_dates, freq='D')
        
        rows = []
        for date in dates:
            for index_id in INDEX_SET:
                rows.append({
                    'trade_date': date,
                    'index_id': index_id,
                    'prediction': np.random.randn() * 0.02,
                    'prediction_window': prediction_window,
                })
        
        original_df = pd.DataFrame(rows)
        original_df = original_df.set_index(['trade_date', 'index_id'])
        
        # Save and load
        serializer = PredictionSerializer(output_dir=self.temp_dir)
        serializer.save(original_df, run_id)
        loaded_df = serializer.load_as_multiindex(run_id)
        
        # Verify index structure
        assert isinstance(loaded_df.index, pd.MultiIndex), \
            "Loaded DataFrame should have MultiIndex"
        assert loaded_df.index.names == ['trade_date', 'index_id'], \
            "Index names should be ['trade_date', 'index_id']"
        
        # Verify values match
        original_sorted = original_df.sort_index()
        loaded_sorted = loaded_df.sort_index()
        
        np.testing.assert_array_almost_equal(
            original_sorted['prediction'].values,
            loaded_sorted['prediction'].values,
            decimal=10
        )
    
    @given(run_id=run_id_strategy)
    @settings(max_examples=20)
    def test_load_nonexistent_predictions_raises_error(self, run_id):
        """
        **Feature: multi-index-timing, Property 20: Prediction Serialization Round-Trip**
        **Validates: Requirements 5.3**
        
        Loading non-existent predictions SHALL raise FileNotFoundError.
        """
        serializer = PredictionSerializer(output_dir=self.temp_dir)
        
        with pytest.raises(FileNotFoundError):
            serializer.load(run_id)
    
    @given(
        run_id=run_id_strategy,
        n_dates=st.integers(min_value=5, max_value=20),
        prediction_window=valid_windows_strategy,
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_predictions_have_required_columns(
        self, run_id, n_dates, prediction_window
    ):
        """
        **Feature: multi-index-timing, Property 20: Prediction Serialization Round-Trip**
        **Validates: Requirements 5.4**
        
        Loaded predictions SHALL have required columns:
        trade_date, index_id, prediction, prediction_window.
        """
        # Generate predictions
        np.random.seed(42)
        start_date = datetime(2020, 1, 1)
        dates = pd.date_range(start=start_date, periods=n_dates, freq='D')
        
        rows = []
        for date in dates:
            for index_id in INDEX_SET:
                rows.append({
                    'trade_date': date,
                    'index_id': index_id,
                    'prediction': np.random.randn() * 0.02,
                    'prediction_window': prediction_window,
                })
        
        original_df = pd.DataFrame(rows)
        
        # Save and load
        serializer = PredictionSerializer(output_dir=self.temp_dir)
        serializer.save(original_df, run_id)
        loaded_df = serializer.load(run_id)
        
        # Verify required columns
        required_cols = {'trade_date', 'index_id', 'prediction', 'prediction_window'}
        assert required_cols.issubset(set(loaded_df.columns)), \
            f"Missing required columns: {required_cols - set(loaded_df.columns)}"
    
    @given(
        run_id=run_id_strategy,
        n_dates=st.integers(min_value=5, max_value=20),
        prediction_window=valid_windows_strategy,
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
    def test_predictions_dtypes_correct(
        self, run_id, n_dates, prediction_window
    ):
        """
        **Feature: multi-index-timing, Property 20: Prediction Serialization Round-Trip**
        **Validates: Requirements 5.4**
        
        Loaded predictions SHALL have correct dtypes.
        """
        # Generate predictions
        np.random.seed(42)
        start_date = datetime(2020, 1, 1)
        dates = pd.date_range(start=start_date, periods=n_dates, freq='D')
        
        rows = []
        for date in dates:
            for index_id in INDEX_SET:
                rows.append({
                    'trade_date': date,
                    'index_id': index_id,
                    'prediction': np.random.randn() * 0.02,
                    'prediction_window': prediction_window,
                })
        
        original_df = pd.DataFrame(rows)
        
        # Save and load
        serializer = PredictionSerializer(output_dir=self.temp_dir)
        serializer.save(original_df, run_id)
        loaded_df = serializer.load(run_id)
        
        # Verify dtypes
        assert pd.api.types.is_datetime64_any_dtype(loaded_df['trade_date']), \
            "trade_date should be datetime"
        assert loaded_df['index_id'].dtype == object or loaded_df['index_id'].dtype.name == 'string', \
            "index_id should be string"
        assert pd.api.types.is_float_dtype(loaded_df['prediction']), \
            "prediction should be float"
        assert pd.api.types.is_integer_dtype(loaded_df['prediction_window']), \
            "prediction_window should be integer"
    
    @given(
        run_id=run_id_strategy,
        n_dates=st.integers(min_value=5, max_value=20),
        prediction_window=valid_windows_strategy,
    )
    @settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow])
    def test_list_predictions_includes_saved_file(
        self, run_id, n_dates, prediction_window
    ):
        """
        **Feature: multi-index-timing, Property 20: Prediction Serialization Round-Trip**
        **Validates: Requirements 5.3**
        
        After saving predictions, list_predictions SHALL include that file.
        """
        # Generate predictions
        np.random.seed(42)
        start_date = datetime(2020, 1, 1)
        dates = pd.date_range(start=start_date, periods=n_dates, freq='D')
        
        rows = []
        for date in dates:
            for index_id in INDEX_SET:
                rows.append({
                    'trade_date': date,
                    'index_id': index_id,
                    'prediction': np.random.randn() * 0.02,
                    'prediction_window': prediction_window,
                })
        
        df = pd.DataFrame(rows)
        
        serializer = PredictionSerializer(output_dir=self.temp_dir)
        serializer.save(df, run_id)
        
        # List predictions
        files = serializer.list_predictions(run_id)
        
        assert 'predictions.parquet' in files, \
            "Saved predictions file should be in list"
    
    @given(
        run_id=run_id_strategy,
        n_dates=st.integers(min_value=5, max_value=20),
        prediction_window=valid_windows_strategy,
    )
    @settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow])
    def test_delete_removes_predictions(
        self, run_id, n_dates, prediction_window
    ):
        """
        **Feature: multi-index-timing, Property 20: Prediction Serialization Round-Trip**
        **Validates: Requirements 5.3**
        
        After deleting predictions, they SHALL no longer be loadable.
        """
        # Generate and save predictions
        np.random.seed(42)
        start_date = datetime(2020, 1, 1)
        dates = pd.date_range(start=start_date, periods=n_dates, freq='D')
        
        rows = []
        for date in dates:
            for index_id in INDEX_SET:
                rows.append({
                    'trade_date': date,
                    'index_id': index_id,
                    'prediction': np.random.randn() * 0.02,
                    'prediction_window': prediction_window,
                })
        
        df = pd.DataFrame(rows)
        
        serializer = PredictionSerializer(output_dir=self.temp_dir)
        serializer.save(df, run_id)
        
        # Delete
        result = serializer.delete(run_id)
        assert result is True
        
        # Verify cannot load
        with pytest.raises(FileNotFoundError):
            serializer.load(run_id)


# =============================================================================
# Edge Cases and Error Handling
# =============================================================================

class TestSerializerEdgeCases:
    """Tests for edge cases and error handling."""
    
    @pytest.fixture(autouse=True)
    def setup_temp_dir(self):
        """Create and cleanup temporary directory for each test."""
        self.temp_dir = tempfile.mkdtemp()
        yield
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_prediction_missing_columns_raises_error(self):
        """Saving predictions without required columns SHALL raise ValueError."""
        df = pd.DataFrame({
            'trade_date': pd.date_range('2020-01-01', periods=5),
            'prediction': [0.01, 0.02, -0.01, 0.03, -0.02],
            # Missing: index_id, prediction_window
        })
        
        serializer = PredictionSerializer(output_dir=self.temp_dir)
        
        with pytest.raises(ValueError, match="Missing required columns"):
            serializer.save(df, 'test_run')
    
    def test_model_serializer_creates_directory(self):
        """ModelSerializer SHALL create output directory if it doesn't exist."""
        new_dir = Path(self.temp_dir) / 'new_subdir' / 'models'
        serializer = ModelSerializer(output_dir=str(new_dir))
        
        assert new_dir.exists(), "Output directory should be created"
    
    def test_prediction_serializer_creates_directory(self):
        """PredictionSerializer SHALL create output directory if it doesn't exist."""
        new_dir = Path(self.temp_dir) / 'new_subdir' / 'predictions'
        serializer = PredictionSerializer(output_dir=str(new_dir))
        
        assert new_dir.exists(), "Output directory should be created"
    
    def test_delete_nonexistent_model_returns_false(self):
        """Deleting non-existent model SHALL return False."""
        serializer = ModelSerializer(output_dir=self.temp_dir)
        result = serializer.delete('nonexistent_run')
        assert result is False
    
    def test_delete_nonexistent_predictions_returns_false(self):
        """Deleting non-existent predictions SHALL return False."""
        serializer = PredictionSerializer(output_dir=self.temp_dir)
        result = serializer.delete('nonexistent_run')
        assert result is False


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
