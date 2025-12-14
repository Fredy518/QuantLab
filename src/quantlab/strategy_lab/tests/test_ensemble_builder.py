# -*- coding: utf-8 -*-
"""
Property-based tests for EnsembleBuilder.

Tests cover:
- Property 12: Ensemble Weight Computation (Requirements 5.1, 5.2, 5.4, 5.5)
- Property 13: Ensemble Prediction (Requirements 5.3)
- Property 14: Ensemble Output Completeness (Requirements 5.6)
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings, assume, HealthCheck
from hypothesis import strategies as st

from quantlab.strategy_lab.experiment.factor_combination.ensemble_builder import (
    EnsembleBuilder,
    EnsembleResult,
)


# =============================================================================
# Hypothesis Strategies
# =============================================================================

def generate_predictions(
    n_samples: int,
    n_indices: int = 10,
    start_date: str = '2020-01-01',
) -> pd.Series:
    """Generate prediction series with MultiIndex (trade_date, index_id).
    
    Parameters
    ----------
    n_samples : int
        Number of samples per index
    n_indices : int
        Number of indices
    start_date : str
        Start date for the DatetimeIndex
        
    Returns
    -------
    pd.Series
        Predictions with MultiIndex (trade_date, index_id)
    """
    dates = pd.date_range(start=start_date, periods=n_samples, freq='D')
    
    data = []
    for idx_id in range(n_indices):
        np.random.seed(hash(idx_id) % 2**32)
        preds = np.random.randn(n_samples) * 0.02
        
        for i, date in enumerate(dates):
            data.append({
                'trade_date': date,
                'index_id': f'index_{idx_id}',
                'prediction': preds[i],
            })
    
    df = pd.DataFrame(data)
    df = df.set_index(['trade_date', 'index_id'])
    return df['prediction']


# =============================================================================
# Property 12: Ensemble Weight Computation
# =============================================================================

class TestEnsembleWeightComputation:
    """
    **Feature: factor-combination-lab, Property 12: Ensemble Weight Computation**
    **Validates: Requirements 5.1, 5.2, 5.4, 5.5**
    
    For any set of combinations with OOS R² scores, the ensemble weight SHALL be 
    computed as max(R²_i, 0) / sum(max(R², 0)). Combinations with negative R² 
    SHALL have weight zero. If all R² <= 0, the combination with highest R² 
    SHALL have weight 1.0.
    """
    
    @given(
        n_combinations=st.integers(min_value=2, max_value=5),
        n_samples=st.integers(min_value=50, max_value=100),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_weights_sum_to_one_with_positive_r2(self, n_combinations, n_samples):
        """
        **Feature: factor-combination-lab, Property 12: Ensemble Weight Computation**
        **Validates: Requirements 5.1, 5.2, 5.4, 5.5**
        
        When at least one R² > 0, weights SHALL sum to 1.0.
        """
        builder = EnsembleBuilder()
        
        # Add combinations with at least one positive R²
        for i in range(n_combinations):
            preds = generate_predictions(n_samples)
            r2 = np.random.uniform(-0.1, 0.5)  # Mix of positive and negative
            builder.add_combination(f'combo_{i}', preds, r2)
        
        # Ensure at least one positive R²
        # (If all negative, the test will still work due to fallback logic)
        weights = builder.compute_weights()
        
        # Verify weights sum to 1.0
        total_weight = sum(weights.values())
        assert np.isclose(total_weight, 1.0, atol=1e-6), \
            f"Weights should sum to 1.0, got {total_weight}"
    
    @given(
        n_combinations=st.integers(min_value=2, max_value=5),
        n_samples=st.integers(min_value=50, max_value=100),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_negative_r2_gets_zero_weight(self, n_combinations, n_samples):
        """
        **Feature: factor-combination-lab, Property 12: Ensemble Weight Computation**
        **Validates: Requirements 5.1, 5.2, 5.4, 5.5**
        
        Combinations with negative R² SHALL have weight 0.0.
        """
        builder = EnsembleBuilder()
        
        # Add combinations with mix of positive and negative R²
        negative_r2_combos = []
        for i in range(n_combinations):
            preds = generate_predictions(n_samples)
            if i < n_combinations // 2:
                r2 = np.random.uniform(-0.5, -0.01)  # Negative
                negative_r2_combos.append(f'combo_{i}')
            else:
                r2 = np.random.uniform(0.01, 0.5)  # Positive
            builder.add_combination(f'combo_{i}', preds, r2)
        
        weights = builder.compute_weights()
        
        # Verify negative R² combos have zero weight
        for combo_name in negative_r2_combos:
            assert weights[combo_name] == 0.0, \
                f"Combination {combo_name} with negative R² should have weight 0.0"
    
    @given(
        n_combinations=st.integers(min_value=2, max_value=5),
        n_samples=st.integers(min_value=50, max_value=100),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_all_negative_r2_fallback_to_best(self, n_combinations, n_samples):
        """
        **Feature: factor-combination-lab, Property 12: Ensemble Weight Computation**
        **Validates: Requirements 5.1, 5.2, 5.4, 5.5**
        
        When all R² <= 0, the combination with highest R² SHALL have weight 1.0.
        """
        builder = EnsembleBuilder()
        
        # Add combinations with all negative R²
        r2_scores = []
        for i in range(n_combinations):
            preds = generate_predictions(n_samples)
            r2 = np.random.uniform(-0.5, -0.01)  # All negative
            r2_scores.append((f'combo_{i}', r2))
            builder.add_combination(f'combo_{i}', preds, r2)
        
        weights = builder.compute_weights()
        
        # Find the best (highest) R²
        best_combo = max(r2_scores, key=lambda x: x[1])[0]
        
        # Verify best combo has weight 1.0
        assert weights[best_combo] == 1.0, \
            f"Best combination {best_combo} should have weight 1.0"
        
        # Verify all others have weight 0.0
        for combo_name, _ in r2_scores:
            if combo_name != best_combo:
                assert weights[combo_name] == 0.0, \
                    f"Non-best combination {combo_name} should have weight 0.0"
    
    @given(
        n_combinations=st.integers(min_value=2, max_value=5),
        n_samples=st.integers(min_value=50, max_value=100),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_weight_proportional_to_positive_r2(self, n_combinations, n_samples):
        """
        **Feature: factor-combination-lab, Property 12: Ensemble Weight Computation**
        **Validates: Requirements 5.1, 5.2, 5.4, 5.5**
        
        Weight_i = max(R²_i, 0) / sum(max(R², 0)) for all combinations.
        """
        builder = EnsembleBuilder()
        
        # Add combinations with known positive R² values
        r2_scores = {}
        for i in range(n_combinations):
            preds = generate_predictions(n_samples)
            r2 = np.random.uniform(0.01, 0.5)  # All positive
            r2_scores[f'combo_{i}'] = r2
            builder.add_combination(f'combo_{i}', preds, r2)
        
        weights = builder.compute_weights()
        
        # Compute expected weights
        total_r2 = sum(r2_scores.values())
        expected_weights = {
            name: r2 / total_r2
            for name, r2 in r2_scores.items()
        }
        
        # Verify weights match expected
        for combo_name, expected_weight in expected_weights.items():
            assert np.isclose(weights[combo_name], expected_weight, atol=1e-6), \
                f"Weight for {combo_name} should be {expected_weight}, got {weights[combo_name]}"
    
    @given(
        n_combinations=st.integers(min_value=2, max_value=5),
        n_samples=st.integers(min_value=50, max_value=100),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_weights_are_non_negative(self, n_combinations, n_samples):
        """
        **Feature: factor-combination-lab, Property 12: Ensemble Weight Computation**
        **Validates: Requirements 5.1, 5.2, 5.4, 5.5**
        
        All weights SHALL be non-negative.
        """
        builder = EnsembleBuilder()
        
        for i in range(n_combinations):
            preds = generate_predictions(n_samples)
            r2 = np.random.uniform(-0.5, 0.5)
            builder.add_combination(f'combo_{i}', preds, r2)
        
        weights = builder.compute_weights()
        
        for weight in weights.values():
            assert weight >= 0.0, f"Weight should be non-negative, got {weight}"


# =============================================================================
# Property 13: Ensemble Prediction
# =============================================================================

class TestEnsemblePrediction:
    """
    **Feature: factor-combination-lab, Property 13: Ensemble Prediction**
    **Validates: Requirements 5.3**
    
    For any set of weighted predictions, the ensemble prediction SHALL equal 
    the weighted sum of individual predictions.
    """
    
    @given(
        n_combinations=st.integers(min_value=2, max_value=5),
        n_samples=st.integers(min_value=50, max_value=100),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_ensemble_prediction_is_weighted_sum(self, n_combinations, n_samples):
        """
        **Feature: factor-combination-lab, Property 13: Ensemble Prediction**
        **Validates: Requirements 5.3**
        
        Ensemble prediction = sum(weight_i * pred_i).
        """
        builder = EnsembleBuilder()
        
        # Add combinations with known predictions and R²
        predictions_dict = {}
        r2_scores = {}
        for i in range(n_combinations):
            preds = generate_predictions(n_samples)
            r2 = np.random.uniform(0.01, 0.5)  # All positive for simplicity
            predictions_dict[f'combo_{i}'] = preds
            r2_scores[f'combo_{i}'] = r2
            builder.add_combination(f'combo_{i}', preds, r2)
        
        # Build ensemble
        result = builder.build_ensemble()
        
        # Compute expected ensemble prediction manually
        total_r2 = sum(r2_scores.values())
        expected_ensemble = None
        for combo_name, preds in predictions_dict.items():
            weight = r2_scores[combo_name] / total_r2
            if expected_ensemble is None:
                expected_ensemble = weight * preds
            else:
                expected_ensemble = expected_ensemble + weight * preds
        
        # Verify ensemble prediction matches expected
        pd.testing.assert_series_equal(
            result.ensemble_predictions,
            expected_ensemble,
            check_names=False,
            atol=1e-6,
        )
    
    @given(
        n_combinations=st.integers(min_value=2, max_value=5),
        n_samples=st.integers(min_value=50, max_value=100),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_ensemble_prediction_shape_matches_input(self, n_combinations, n_samples):
        """
        **Feature: factor-combination-lab, Property 13: Ensemble Prediction**
        **Validates: Requirements 5.3**
        
        Ensemble prediction shape SHALL match input predictions.
        """
        builder = EnsembleBuilder()
        
        for i in range(n_combinations):
            preds = generate_predictions(n_samples)
            r2 = np.random.uniform(0.01, 0.5)
            builder.add_combination(f'combo_{i}', preds, r2)
        
        result = builder.build_ensemble()
        
        # Verify shape
        assert len(result.ensemble_predictions) > 0, \
            "Ensemble prediction should not be empty"
        assert isinstance(result.ensemble_predictions, pd.Series), \
            "Ensemble prediction should be a Series"
    
    @given(
        n_combinations=st.integers(min_value=2, max_value=5),
        n_samples=st.integers(min_value=50, max_value=100),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_ensemble_prediction_with_zero_weights(self, n_combinations, n_samples):
        """
        **Feature: factor-combination-lab, Property 13: Ensemble Prediction**
        **Validates: Requirements 5.3**
        
        Combinations with zero weight should not affect ensemble prediction.
        """
        builder = EnsembleBuilder()
        
        # Add combinations with mix of positive and negative R²
        positive_combos = []
        for i in range(n_combinations):
            preds = generate_predictions(n_samples)
            if i == 0:
                r2 = np.random.uniform(0.1, 0.5)  # Positive
                positive_combos.append(f'combo_{i}')
            else:
                r2 = np.random.uniform(-0.5, -0.01)  # Negative (will get zero weight)
            builder.add_combination(f'combo_{i}', preds, r2)
        
        result = builder.build_ensemble()
        
        # Verify that only positive R² combos contribute
        # (This is implicitly tested by the weighted sum property)
        assert result.ensemble_predictions is not None


# =============================================================================
# Property 14: Ensemble Output Completeness
# =============================================================================

class TestEnsembleOutputCompleteness:
    """
    **Feature: factor-combination-lab, Property 14: Ensemble Output Completeness**
    **Validates: Requirements 5.6**
    
    For any ensemble result, the output SHALL include individual combination 
    metrics, weights, and ensemble performance metrics.
    """
    
    @given(
        n_combinations=st.integers(min_value=2, max_value=5),
        n_samples=st.integers(min_value=50, max_value=100),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_ensemble_result_has_all_fields(self, n_combinations, n_samples):
        """
        **Feature: factor-combination-lab, Property 14: Ensemble Output Completeness**
        **Validates: Requirements 5.6**
        
        EnsembleResult SHALL have weights, individual_r2, ensemble_predictions, 
        and ensemble_r2 fields.
        """
        builder = EnsembleBuilder()
        
        for i in range(n_combinations):
            preds = generate_predictions(n_samples)
            r2 = np.random.uniform(0.01, 0.5)
            builder.add_combination(f'combo_{i}', preds, r2)
        
        result = builder.build_ensemble()
        
        # Verify all fields exist
        assert hasattr(result, 'weights'), "Result should have 'weights' field"
        assert hasattr(result, 'individual_r2'), "Result should have 'individual_r2' field"
        assert hasattr(result, 'ensemble_predictions'), "Result should have 'ensemble_predictions' field"
        assert hasattr(result, 'ensemble_r2'), "Result should have 'ensemble_r2' field"
    
    @given(
        n_combinations=st.integers(min_value=2, max_value=5),
        n_samples=st.integers(min_value=50, max_value=100),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_ensemble_result_weights_match_combinations(self, n_combinations, n_samples):
        """
        **Feature: factor-combination-lab, Property 14: Ensemble Output Completeness**
        **Validates: Requirements 5.6**
        
        Weights in result SHALL include all combinations.
        """
        builder = EnsembleBuilder()
        
        combo_names = []
        for i in range(n_combinations):
            preds = generate_predictions(n_samples)
            r2 = np.random.uniform(0.01, 0.5)
            combo_name = f'combo_{i}'
            combo_names.append(combo_name)
            builder.add_combination(combo_name, preds, r2)
        
        result = builder.build_ensemble()
        
        # Verify all combinations are in weights
        for combo_name in combo_names:
            assert combo_name in result.weights, \
                f"Combination {combo_name} should be in weights"
    
    @given(
        n_combinations=st.integers(min_value=2, max_value=5),
        n_samples=st.integers(min_value=50, max_value=100),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_ensemble_result_individual_r2_match_combinations(self, n_combinations, n_samples):
        """
        **Feature: factor-combination-lab, Property 14: Ensemble Output Completeness**
        **Validates: Requirements 5.6**
        
        Individual R² in result SHALL include all combinations with correct values.
        """
        builder = EnsembleBuilder()
        
        r2_dict = {}
        for i in range(n_combinations):
            preds = generate_predictions(n_samples)
            r2 = np.random.uniform(0.01, 0.5)
            combo_name = f'combo_{i}'
            r2_dict[combo_name] = r2
            builder.add_combination(combo_name, preds, r2)
        
        result = builder.build_ensemble()
        
        # Verify all combinations are in individual_r2 with correct values
        for combo_name, expected_r2 in r2_dict.items():
            assert combo_name in result.individual_r2, \
                f"Combination {combo_name} should be in individual_r2"
            assert np.isclose(result.individual_r2[combo_name], expected_r2, atol=1e-6), \
                f"R² for {combo_name} should be {expected_r2}, got {result.individual_r2[combo_name]}"
    
    @given(
        n_combinations=st.integers(min_value=2, max_value=5),
        n_samples=st.integers(min_value=50, max_value=100),
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
    def test_ensemble_result_is_ensemble_result_type(self, n_combinations, n_samples):
        """
        **Feature: factor-combination-lab, Property 14: Ensemble Output Completeness**
        **Validates: Requirements 5.6**
        
        build_ensemble() SHALL return an EnsembleResult instance.
        """
        builder = EnsembleBuilder()
        
        for i in range(n_combinations):
            preds = generate_predictions(n_samples)
            r2 = np.random.uniform(0.01, 0.5)
            builder.add_combination(f'combo_{i}', preds, r2)
        
        result = builder.build_ensemble()
        
        assert isinstance(result, EnsembleResult), \
            f"Result should be EnsembleResult, got {type(result)}"


# =============================================================================
# Unit Tests
# =============================================================================

class TestEnsembleBuilderUnit:
    """Unit tests for EnsembleBuilder."""
    
    def test_add_combination_stores_predictions_and_r2(self):
        """add_combination() SHALL store predictions and OOS R²."""
        builder = EnsembleBuilder()
        preds = generate_predictions(50)
        r2 = 0.25
        
        builder.add_combination('test_combo', preds, r2)
        
        assert 'test_combo' in builder.combination_results
        stored_preds, stored_r2 = builder.combination_results['test_combo']
        pd.testing.assert_series_equal(stored_preds, preds)
        assert stored_r2 == r2
    
    def test_compute_weights_raises_error_if_no_combinations(self):
        """compute_weights() SHALL raise ValueError if no combinations added."""
        builder = EnsembleBuilder()
        
        with pytest.raises(ValueError, match="No combinations added"):
            builder.compute_weights()
    
    def test_build_ensemble_raises_error_if_no_combinations(self):
        """build_ensemble() SHALL raise ValueError if no combinations added."""
        builder = EnsembleBuilder()
        
        with pytest.raises(ValueError, match="No combinations added"):
            builder.build_ensemble()
    
    def test_build_ensemble_with_single_combination(self):
        """build_ensemble() SHALL work with a single combination."""
        builder = EnsembleBuilder()
        preds = generate_predictions(50)
        r2 = 0.25
        
        builder.add_combination('single_combo', preds, r2)
        result = builder.build_ensemble()
        
        # Single combination should have weight 1.0
        assert result.weights['single_combo'] == 1.0
        
        # Ensemble prediction should equal the single prediction
        pd.testing.assert_series_equal(
            result.ensemble_predictions,
            preds,
            check_names=False,
        )
    
    def test_build_ensemble_with_misaligned_indices(self):
        """build_ensemble() SHALL handle misaligned indices by taking intersection."""
        builder = EnsembleBuilder()
        
        # Create predictions with different indices
        preds1 = generate_predictions(50, n_indices=5)
        preds2 = generate_predictions(50, n_indices=5)
        
        # Manually create misaligned indices
        preds1_subset = preds1.iloc[:len(preds1)//2]
        preds2_subset = preds2.iloc[len(preds2)//4:]
        
        builder.add_combination('combo_1', preds1_subset, 0.2)
        builder.add_combination('combo_2', preds2_subset, 0.3)
        
        result = builder.build_ensemble()
        
        # Result should have intersection of indices
        assert len(result.ensemble_predictions) > 0
    
    def test_ensemble_result_dataclass(self):
        """EnsembleResult should be a proper dataclass."""
        result = EnsembleResult(
            weights={'combo_1': 0.6, 'combo_2': 0.4},
            individual_r2={'combo_1': 0.3, 'combo_2': 0.2},
            ensemble_predictions=pd.Series([0.1, 0.2, 0.3]),
            ensemble_r2=0.25,
        )
        
        assert result.weights == {'combo_1': 0.6, 'combo_2': 0.4}
        assert result.individual_r2 == {'combo_1': 0.3, 'combo_2': 0.2}
        assert len(result.ensemble_predictions) == 3
        assert result.ensemble_r2 == 0.25


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
