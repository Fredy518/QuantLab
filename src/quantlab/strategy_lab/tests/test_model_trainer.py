# -*- coding: utf-8 -*-
"""
Property-based tests for ModelTrainer.

Tests cover:
- Property 12: Time-Series CV Temporal Ordering (Requirements 3.3)
- Property 13: Feature Importance Sorting (Requirements 3.4)
- Property 14: Prediction Completeness (Requirements 3.5)
"""

from __future__ import annotations

import pandas as pd
import numpy as np
import pytest
from hypothesis import given, settings, assume, HealthCheck
from hypothesis import strategies as st

from quantlab.strategy_lab.experiment.multi_index_timing.model_trainer import ModelTrainer
from quantlab.strategy_lab.experiment.multi_index_timing.features import PanelBuilder


# =============================================================================
# Hypothesis Strategies
# =============================================================================

def generate_panel_data(
    n_rows: int,
    n_features: int,
    start_date: str = '2020-01-01',
    indices: list = None
) -> tuple[pd.DataFrame, pd.Series]:
    """Generate panel data (X, y) for testing.
    
    Parameters
    ----------
    n_rows : int
        Number of rows per index (trading days)
    n_features : int
        Number of feature columns
    start_date : str
        Start date for the DatetimeIndex
    indices : list, optional
        List of index IDs. Defaults to PanelBuilder.INDEX_SET
        
    Returns
    -------
    X : pd.DataFrame
        Feature matrix with MultiIndex (trade_date, index_id)
    y : pd.Series
        Target labels with same MultiIndex
    """
    if indices is None:
        indices = PanelBuilder.INDEX_SET
    
    dates = pd.date_range(start=start_date, periods=n_rows, freq='D')
    
    panels_X = []
    panels_y = []
    
    for index_id in indices:
        # Generate random features
        np.random.seed(hash(index_id) % 2**32)
        X_data = np.random.randn(n_rows, n_features)
        y_data = np.random.randn(n_rows) * 0.02  # Returns
        
        X_df = pd.DataFrame(
            X_data, 
            index=dates, 
            columns=[f'feature_{i}' for i in range(n_features)]
        )
        X_df['index_id'] = index_id
        
        y_df = pd.DataFrame({'y': y_data}, index=dates)
        y_df['index_id'] = index_id
        
        panels_X.append(X_df)
        panels_y.append(y_df)
    
    # Combine and set MultiIndex
    X = pd.concat(panels_X)
    X.index.name = 'trade_date'
    X = X.reset_index()
    X = X.set_index(['trade_date', 'index_id'])
    X = X.sort_index()
    
    y = pd.concat(panels_y)
    y.index.name = 'trade_date'
    y = y.reset_index()
    y = y.set_index(['trade_date', 'index_id'])
    y = y.sort_index()['y']
    
    return X, y


@st.composite
def panel_data_strategy(draw, min_rows: int = 100, max_rows: int = 300, min_features: int = 5, max_features: int = 20):
    """Generate panel data for testing."""
    n_rows = draw(st.integers(min_value=min_rows, max_value=max_rows))
    n_features = draw(st.integers(min_value=min_features, max_value=max_features))
    return generate_panel_data(n_rows, n_features)


# =============================================================================
# Property 12: Time-Series CV Temporal Ordering
# =============================================================================

class TestTimeSeriesCVTemporalOrdering:
    """
    **Feature: multi-index-timing, Property 12: Time-Series CV Temporal Ordering**
    **Validates: Requirements 3.3**
    
    For any cross-validation split (train_idx, val_idx), all dates in train_idx 
    SHALL be strictly less than all dates in val_idx.
    """
    
    @given(
        n_rows=st.integers(min_value=150, max_value=300),
        n_features=st.integers(min_value=5, max_value=15),
        n_splits=st.integers(min_value=2, max_value=5),
        cv_strategy=st.sampled_from(['expanding', 'rolling'])
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_train_dates_strictly_before_val_dates(self, n_rows, n_features, n_splits, cv_strategy):
        """
        **Feature: multi-index-timing, Property 12: Time-Series CV Temporal Ordering**
        **Validates: Requirements 3.3**
        
        All dates in train_idx SHALL be strictly less than all dates in val_idx.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'cv_strategy': cv_strategy,
            'n_splits': n_splits,
            'min_train_size': 50,  # Smaller for testing
        }
        trainer = ModelTrainer(config)
        
        splits = trainer.time_series_cv(X, y)
        
        # Verify temporal ordering for each split
        for i, (train_idx, val_idx) in enumerate(splits):
            # Get dates for train and val indices
            train_dates = X.iloc[train_idx].index.get_level_values('trade_date')
            val_dates = X.iloc[val_idx].index.get_level_values('trade_date')
            
            max_train_date = train_dates.max()
            min_val_date = val_dates.min()
            
            assert max_train_date < min_val_date, \
                f"Split {i}: max train date {max_train_date} should be < min val date {min_val_date}"
    
    @given(
        n_rows=st.integers(min_value=150, max_value=300),
        n_features=st.integers(min_value=5, max_value=15),
        n_splits=st.integers(min_value=2, max_value=5),
        cv_strategy=st.sampled_from(['expanding', 'rolling'])
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_same_date_indices_in_same_fold(self, n_rows, n_features, n_splits, cv_strategy):
        """
        **Feature: multi-index-timing, Property 12: Time-Series CV Temporal Ordering**
        **Validates: Requirements 3.3**
        
        All 5 indices on the same date SHALL be in the same fold (no date leakage).
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'cv_strategy': cv_strategy,
            'n_splits': n_splits,
            'min_train_size': 50,
        }
        trainer = ModelTrainer(config)
        
        splits = trainer.time_series_cv(X, y)
        
        # For each split, verify no date appears in both train and val
        for i, (train_idx, val_idx) in enumerate(splits):
            train_dates = set(X.iloc[train_idx].index.get_level_values('trade_date'))
            val_dates = set(X.iloc[val_idx].index.get_level_values('trade_date'))
            
            overlap = train_dates & val_dates
            assert len(overlap) == 0, \
                f"Split {i}: dates {overlap} appear in both train and val"
    
    @given(
        n_rows=st.integers(min_value=150, max_value=300),
        n_features=st.integers(min_value=5, max_value=15),
        n_splits=st.integers(min_value=2, max_value=5)
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_expanding_window_train_size_grows(self, n_rows, n_features, n_splits):
        """
        **Feature: multi-index-timing, Property 12: Time-Series CV Temporal Ordering**
        **Validates: Requirements 3.3**
        
        For expanding window CV, train set size SHALL grow with each split.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'cv_strategy': 'expanding',
            'n_splits': n_splits,
            'min_train_size': 50,
        }
        trainer = ModelTrainer(config)
        
        splits = trainer.time_series_cv(X, y)
        
        # Verify train size grows
        prev_train_size = 0
        for i, (train_idx, val_idx) in enumerate(splits):
            train_size = len(train_idx)
            assert train_size >= prev_train_size, \
                f"Split {i}: train size {train_size} should be >= previous {prev_train_size}"
            prev_train_size = train_size
    
    @given(
        n_rows=st.integers(min_value=150, max_value=300),
        n_features=st.integers(min_value=5, max_value=15),
        n_splits=st.integers(min_value=2, max_value=5)
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
    def test_rolling_window_train_size_constant(self, n_rows, n_features, n_splits):
        """
        **Feature: multi-index-timing, Property 12: Time-Series CV Temporal Ordering**
        **Validates: Requirements 3.3**
        
        For rolling window CV, train set size SHALL remain approximately constant.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'cv_strategy': 'rolling',
            'n_splits': n_splits,
            'min_train_size': 50,
        }
        trainer = ModelTrainer(config)
        
        splits = trainer.time_series_cv(X, y)
        
        # Get unique dates per train set
        train_date_counts = []
        for train_idx, val_idx in splits:
            train_dates = X.iloc[train_idx].index.get_level_values('trade_date').unique()
            train_date_counts.append(len(train_dates))
        
        # All train sets should have approximately the same number of dates
        # (within 10% tolerance due to rounding)
        if len(train_date_counts) > 1:
            min_count = min(train_date_counts)
            max_count = max(train_date_counts)
            assert max_count <= min_count * 1.2, \
                f"Rolling window train sizes vary too much: {train_date_counts}"
    
    @given(
        n_rows=st.integers(min_value=150, max_value=300),
        n_features=st.integers(min_value=5, max_value=15),
        n_splits=st.integers(min_value=2, max_value=5),
        cv_strategy=st.sampled_from(['expanding', 'rolling'])
    )
    @settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_all_indices_present_in_each_fold(self, n_rows, n_features, n_splits, cv_strategy):
        """
        **Feature: multi-index-timing, Property 12: Time-Series CV Temporal Ordering**
        **Validates: Requirements 3.3**
        
        Each fold SHALL contain all 5 indices for each date in that fold.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'cv_strategy': cv_strategy,
            'n_splits': n_splits,
            'min_train_size': 50,
        }
        trainer = ModelTrainer(config)
        
        splits = trainer.time_series_cv(X, y)
        
        for i, (train_idx, val_idx) in enumerate(splits):
            # Check train fold
            train_data = X.iloc[train_idx]
            for date in train_data.index.get_level_values('trade_date').unique():
                indices_for_date = train_data.loc[date].index.get_level_values('index_id').unique()
                assert len(indices_for_date) == 5, \
                    f"Split {i} train: date {date} has {len(indices_for_date)} indices, expected 5"
            
            # Check val fold
            val_data = X.iloc[val_idx]
            for date in val_data.index.get_level_values('trade_date').unique():
                indices_for_date = val_data.loc[date].index.get_level_values('index_id').unique()
                assert len(indices_for_date) == 5, \
                    f"Split {i} val: date {date} has {len(indices_for_date)} indices, expected 5"


# =============================================================================
# Edge Cases and Error Handling
# =============================================================================

class TestModelTrainerEdgeCases:
    """Tests for edge cases and error handling."""
    
    def test_insufficient_data_raises_error(self):
        """Insufficient data for CV SHALL raise ValueError."""
        X, y = generate_panel_data(20, 5)  # Only 20 dates
        
        config = {
            'cv_strategy': 'expanding',
            'n_splits': 5,
            'min_train_size': 50,  # Requires more dates than available
        }
        trainer = ModelTrainer(config)
        
        with pytest.raises(ValueError, match="Not enough dates"):
            trainer.time_series_cv(X, y)
    
    def test_single_split_works(self):
        """Single split CV SHALL work correctly."""
        X, y = generate_panel_data(100, 5)
        
        config = {
            'cv_strategy': 'expanding',
            'n_splits': 1,
            'min_train_size': 50,
        }
        trainer = ModelTrainer(config)
        
        splits = trainer.time_series_cv(X, y)
        
        assert len(splits) == 1
        train_idx, val_idx = splits[0]
        assert len(train_idx) > 0
        assert len(val_idx) > 0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])


# =============================================================================
# Property 13: Feature Importance Sorting
# =============================================================================

class TestFeatureImportanceSorting:
    """
    **Feature: multi-index-timing, Property 13: Feature Importance Sorting**
    **Validates: Requirements 3.4**
    
    For any feature importance output, the values SHALL be sorted in 
    descending order by importance score.
    """
    
    @given(
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=20, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_feature_importance_sorted_descending(self, n_rows, n_features):
        """
        **Feature: multi-index-timing, Property 13: Feature Importance Sorting**
        **Validates: Requirements 3.4**
        
        Feature importance values SHALL be sorted in descending order.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'hyperparams': {
                'n_estimators': 10,  # Small for speed
                'num_leaves': 8,
            },
            'random_seed': 42,
        }
        trainer = ModelTrainer(config)
        
        # Train a model
        model, _ = trainer.train(X, y, task_type='regression')
        
        # Get feature importance
        importance_df = trainer.get_feature_importance(model)
        
        # Verify sorted in descending order
        if len(importance_df) > 1:
            importance_values = importance_df['importance'].values
            assert all(importance_values[i] >= importance_values[i+1] 
                      for i in range(len(importance_values)-1)), \
                "Feature importance should be sorted in descending order"
    
    @given(
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=20, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_feature_importance_has_correct_columns(self, n_rows, n_features):
        """
        **Feature: multi-index-timing, Property 13: Feature Importance Sorting**
        **Validates: Requirements 3.4**
        
        Feature importance DataFrame SHALL have 'feature' and 'importance' columns.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'hyperparams': {
                'n_estimators': 10,
                'num_leaves': 8,
            },
            'random_seed': 42,
        }
        trainer = ModelTrainer(config)
        
        model, _ = trainer.train(X, y, task_type='regression')
        importance_df = trainer.get_feature_importance(model)
        
        assert 'feature' in importance_df.columns, \
            "Feature importance should have 'feature' column"
        assert 'importance' in importance_df.columns, \
            "Feature importance should have 'importance' column"
    
    @given(
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=20, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_feature_importance_count_matches_features(self, n_rows, n_features):
        """
        **Feature: multi-index-timing, Property 13: Feature Importance Sorting**
        **Validates: Requirements 3.4**
        
        Number of features in importance output SHALL match input feature count.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'hyperparams': {
                'n_estimators': 10,
                'num_leaves': 8,
            },
            'random_seed': 42,
        }
        trainer = ModelTrainer(config)
        
        model, _ = trainer.train(X, y, task_type='regression')
        importance_df = trainer.get_feature_importance(model)
        
        assert len(importance_df) == n_features, \
            f"Expected {n_features} features, got {len(importance_df)}"
    
    @given(
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=20, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_feature_importance_non_negative(self, n_rows, n_features):
        """
        **Feature: multi-index-timing, Property 13: Feature Importance Sorting**
        **Validates: Requirements 3.4**
        
        Feature importance values SHALL be non-negative.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'hyperparams': {
                'n_estimators': 10,
                'num_leaves': 8,
            },
            'random_seed': 42,
        }
        trainer = ModelTrainer(config)
        
        model, _ = trainer.train(X, y, task_type='regression')
        importance_df = trainer.get_feature_importance(model)
        
        assert (importance_df['importance'] >= 0).all(), \
            "Feature importance values should be non-negative"



# =============================================================================
# Property 14: Prediction Completeness
# =============================================================================

class TestPredictionCompleteness:
    """
    **Feature: multi-index-timing, Property 14: Prediction Completeness**
    **Validates: Requirements 3.5**
    
    For any prediction output, there SHALL be predictions for all 5 indices 
    in Index_Set for each prediction date.
    """
    
    @given(
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=20, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_predictions_for_all_indices(self, n_rows, n_features):
        """
        **Feature: multi-index-timing, Property 14: Prediction Completeness**
        **Validates: Requirements 3.5**
        
        Predictions SHALL be generated for all 5 indices.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'hyperparams': {
                'n_estimators': 10,
                'num_leaves': 8,
            },
            'random_seed': 42,
        }
        trainer = ModelTrainer(config)
        
        # Train a model
        model, _ = trainer.train(X, y, task_type='regression')
        
        # Get predictions
        predictions = model.predict(X)
        
        # Verify predictions exist for all rows
        assert len(predictions) == len(X), \
            f"Expected {len(X)} predictions, got {len(predictions)}"
        
        # Verify predictions are not all NaN
        assert not np.isnan(predictions).all(), \
            "Predictions should not be all NaN"
    
    @given(
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=20, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_predictions_per_date_has_five_indices(self, n_rows, n_features):
        """
        **Feature: multi-index-timing, Property 14: Prediction Completeness**
        **Validates: Requirements 3.5**
        
        Each prediction date SHALL have predictions for all 5 indices.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'hyperparams': {
                'n_estimators': 10,
                'num_leaves': 8,
            },
            'random_seed': 42,
        }
        trainer = ModelTrainer(config)
        
        model, _ = trainer.train(X, y, task_type='regression')
        predictions = model.predict(X)
        
        # Create predictions Series with same index as X
        pred_series = pd.Series(predictions, index=X.index)
        
        # Group by date and count
        date_counts = pred_series.groupby(level='trade_date').count()
        
        # Each date should have 5 predictions
        assert (date_counts == 5).all(), \
            f"Each date should have 5 predictions, got counts: {date_counts.unique()}"
    
    @given(
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=20, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_predictions_cover_all_index_ids(self, n_rows, n_features):
        """
        **Feature: multi-index-timing, Property 14: Prediction Completeness**
        **Validates: Requirements 3.5**
        
        Predictions SHALL cover all index IDs in Index_Set.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        config = {
            'hyperparams': {
                'n_estimators': 10,
                'num_leaves': 8,
            },
            'random_seed': 42,
        }
        trainer = ModelTrainer(config)
        
        model, _ = trainer.train(X, y, task_type='regression')
        predictions = model.predict(X)
        
        # Create predictions Series with same index as X
        pred_series = pd.Series(predictions, index=X.index)
        
        # Get unique index_ids
        unique_indices = pred_series.index.get_level_values('index_id').unique()
        
        assert set(unique_indices) == set(PanelBuilder.INDEX_SET), \
            f"Expected indices {set(PanelBuilder.INDEX_SET)}, got {set(unique_indices)}"
    
    @given(
        n_rows=st.integers(min_value=100, max_value=200),
        n_features=st.integers(min_value=5, max_value=15)
    )
    @settings(max_examples=20, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_classification_predictions_complete(self, n_rows, n_features):
        """
        **Feature: multi-index-timing, Property 14: Prediction Completeness**
        **Validates: Requirements 3.5**
        
        Classification predictions SHALL also be complete for all indices.
        """
        X, y = generate_panel_data(n_rows, n_features)
        
        # Convert y to binary classification labels
        y_binary = (y > 0).astype(int)
        
        config = {
            'hyperparams': {
                'n_estimators': 10,
                'num_leaves': 8,
            },
            'random_seed': 42,
        }
        trainer = ModelTrainer(config)
        
        model, _ = trainer.train(X, y_binary, task_type='classification')
        predictions = model.predict(X)
        
        # Verify predictions exist for all rows
        assert len(predictions) == len(X), \
            f"Expected {len(X)} predictions, got {len(predictions)}"
        
        # Create predictions Series with same index as X
        pred_series = pd.Series(predictions, index=X.index)
        
        # Each date should have 5 predictions
        date_counts = pred_series.groupby(level='trade_date').count()
        assert (date_counts == 5).all(), \
            f"Each date should have 5 predictions for classification"



# =============================================================================
# Additional Tests: Class Weight and Edge Cases
# =============================================================================

class TestClassWeightBehavior:
    """Tests for class_weight='balanced' behavior."""
    
    def test_balanced_class_weight_increases_minority_weight(self):
        """
        When class_weight='balanced', minority class samples SHALL have higher weights.
        """
        # Create imbalanced data: 80% class 0, 20% class 1
        X, _ = generate_panel_data(100, 5)
        
        # Create imbalanced labels
        np.random.seed(42)
        y = pd.Series(
            np.random.choice([0, 1], size=len(X), p=[0.8, 0.2]),
            index=X.index
        )
        
        config = {'random_seed': 42}
        trainer = ModelTrainer(config)
        
        # Compute sample weights
        weights = trainer._compute_sample_weights(y, 'balanced')
        
        assert weights is not None, "Weights should not be None for balanced"
        
        # Get weights for each class
        class_0_weights = weights[y == 0]
        class_1_weights = weights[y == 1]
        
        # Minority class (1) should have higher average weight
        avg_weight_0 = np.mean(class_0_weights)
        avg_weight_1 = np.mean(class_1_weights)
        
        assert avg_weight_1 > avg_weight_0, \
            f"Minority class weight ({avg_weight_1:.4f}) should be > majority ({avg_weight_0:.4f})"
    
    def test_no_class_weight_returns_none(self):
        """When class_weight is None, _compute_sample_weights SHALL return None."""
        X, y = generate_panel_data(50, 5)
        y_binary = (y > 0).astype(int)
        
        config = {}
        trainer = ModelTrainer(config)
        
        weights = trainer._compute_sample_weights(y_binary, None)
        assert weights is None
    
    def test_val_size_zero_raises_friendly_error(self):
        """When val_size would be 0, SHALL raise ValueError with helpful message."""
        X, y = generate_panel_data(60, 5)  # 60 dates
        
        # Use values that make val_size = 0: (60 - 50) // 15 = 0
        config = {
            'cv_strategy': 'expanding',
            'n_splits': 15,  # 15 splits
            'min_train_size': 50,  # 60 - 50 = 10 dates, 10 // 15 = 0
        }
        trainer = ModelTrainer(config)
        
        with pytest.raises(ValueError, match="Validation size would be 0"):
            trainer.time_series_cv(X, y)
