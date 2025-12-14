# Implementation Plan

## Phase 1: Project Setup and Configuration

- [x] 1. Create project structure and configuration





  - [x] 1.1 Create `strategy_lab_hky/factor_combination/` package with `__init__.py`


    - Create directory structure: config_loader.py, extended_trainer.py, layered_backtest.py, ensemble_builder.py, ic_evaluator.py
    - _Requirements: 1.1_

  - [x] 1.2 Create configuration file `configs/factor_combination.yaml`


    - Define experiment settings (including random_seed), IC evaluation config, layered backtest config
    - Include example factor combinations with different model types
    - Include `metadata` nested structure example (factor_direction, normalize, winsorize)
    - Ensure random_seed is passed to ExtendedModelTrainer (Cross-Module Constraint 4)
    - _Requirements: 1.1, 1.6, 1.7_

  - [x] 1.3 Implement `ConfigLoader` class in `config_loader.py`


    - Parse YAML configuration file
    - Expand `metadata` nested structure into `CombinationConfig` fields
    - Support named combinations with model_type per combination
    - _Requirements: 1.1, 1.4, 1.6, 1.7_

  - [x] 1.4 Implement `ConfigLoader.validate_columns()` method


    - Validate factor columns exist in available feature set
    - Log warning and exclude missing columns (graceful degradation)
    - Raise ValueError if combination has zero valid columns
    - _Requirements: 1.2, 1.3, 1.5_

  - [x] 1.5 Write property test for config loading and validation


    - **Property 1: Config Loading and Validation**
    - **Validates: Requirements 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7**

- [x] 2. Checkpoint - Ensure all tests pass





  - Ensure all tests pass, ask the user if questions arise.

## Phase 2: Extended Model Training

- [x] 3. Implement ExtendedModelTrainer





  - [x] 3.1 Implement `ExtendedModelTrainer._create_model()` factory method

    - Support lightgbm → LGBMRegressorModel
    - Support random_forest → SklearnRFRegressorModel
    - Support decision_tree → SklearnDTRegressorModel
    - _Requirements: 2.1, 2.2, 2.3_

  - [x] 3.2 Implement `ExtendedModelTrainer._filter_hyperparams()` method

    - Use `inspect.signature()` to get model's supported parameters
    - Filter out unrecognized keys and log warning
    - _Requirements: 2.5_

  - [x] 3.3 Implement `ExtendedModelTrainer.train()` method

    - Override parent method to use model factory
    - Reuse parent's `_compute_train_metrics()`
    - _Requirements: 2.7_

  - [x] 3.4 Implement `ExtendedModelTrainer.train_combination()` method

    - Use `time_series_cv()` to generate CV splits
    - Train on each fold, compute validation R²
    - Aggregate OOS R² using simple average of fold R² (当前实现用均值)
    - Train final model on full data
    - Return (final_model, train_metrics, oos_r2)
    - **Note**: Ensemble 必须使用 train_combination() 的 OOS R²，不能用 train() 的 in-sample 指标
    - _Requirements: 2.4, 5.1_

  - [x] 3.5 Implement `ExtendedModelTrainer.get_feature_importance()` method

    - Return importance from any supported model type
    - Return empty DataFrame if model returns None
    - _Requirements: 2.6_

  - [x] 3.6 Write property test for model factory correctness

    - **Property 2: Model Factory Correctness**
    - **Validates: Requirements 2.1, 2.2, 2.3, 2.7**

  - [x] 3.7 Write property test for time-series CV reuse

    - **Property 3: Time-Series CV Reuse**
    - **Validates: Requirements 2.4**

  - [x] 3.8 Write property test for hyperparameter filtering

    - **Property 4: Hyperparameter Filtering**
    - **Validates: Requirements 2.5**

  - [x] 3.9 Write property test for feature importance consistency

    - **Property 5: Feature Importance Consistency**
    - **Validates: Requirements 2.6**

- [x] 4. Checkpoint - Ensure all tests pass






  - Ensure all tests pass, ask the user if questions arise.

## Phase 3: IC/IR Evaluation

- [x] 5. Implement ICEvaluator






  - [x] 5.1 Implement `ICEvaluator.compute_cross_sectional_ic()` method

    - Take index intersection of factor_values and forward_returns
    - Filter NaN per trade_date
    - Compute Spearman correlation per trade_date
    - _Requirements: 3.1, 3.2_

  - [x] 5.2 Implement `ICEvaluator.compute_ic_stats()` method

    - Compute IC_mean, IC_std, global_IR
    - Compute t_stat, p_value using Student t-test (假设独立样本，不做 Newey-West 调整)
    - Compute sign_ratio (proportion of positive IC days)
    - _Requirements: 3.4, 3.6, 3.7_

  - [x] 5.3 Implement `ICEvaluator.compute_rolling_ir()` method

    - Compute rolling IC mean and std within window
    - Return rolling IR series
    - _Requirements: 3.3, 3.5_

  - [x] 5.4 Implement `ICEvaluator.filter_effective_factors()` method

    - Filter by IC threshold and p-value threshold
    - _Requirements: 3.8_

  - [x] 5.5 Write property test for cross-sectional IC computation

    - **Property 6: Cross-Sectional IC Computation**
    - **Validates: Requirements 3.1, 3.2**

  - [x] 5.6 Write property test for IC statistics completeness

    - **Property 7: IC Statistics Completeness**
    - **Validates: Requirements 3.4, 3.6, 3.7**

  - [x] 5.7 Write property test for rolling IC/IR computation

    - **Property 8: Rolling IC/IR Computation**
    - **Validates: Requirements 3.3, 3.5**

- [x] 6. Checkpoint - Ensure all tests pass




  - Ensure all tests pass, ask the user if questions arise.

## Phase 4: Layered Backtest

- [x] 7. Implement LayeredBacktester








  - [x] 7.1 Implement `LayeredBacktester._compute_daily_layer_returns()` method

    - Take index intersection and filter NaN
    - Sort by factor value per trade_date (descending)
    - Divide into N equal groups (余数分配类似 np.array_split)
    - Skip dates with fewer than min_samples_per_date (默认要求 >= n_groups，否则某层可能为空)
    - Compute equal-weighted mean return per group
    - _Requirements: 4.1, 4.2, 4.3, 4.4_

  - [x] 7.2 Implement `LayeredBacktester._compute_monotonicity()` method

    - Compute Spearman correlation between layer rank and layer mean return
    - _Requirements: 4.6_

  - [x] 7.3 Implement `LayeredBacktester.run()` method

    - Orchestrate daily layer returns computation
    - Compute cumulative returns
    - Compute long-short return (top minus bottom)
    - Return LayeredResult with all outputs
    - _Requirements: 4.5, 4.7_

  - [x] 7.4 Write property test for layered backtest grouping

    - **Property 9: Layered Backtest Grouping**
    - **Validates: Requirements 4.1, 4.3**

  - [x] 7.5 Write property test for layered return computation

    - **Property 10: Layered Return Computation**
    - **Validates: Requirements 4.2, 4.4**

  - [x] 7.6 Write property test for layered output completeness

    - **Property 11: Layered Output Completeness**
    - **Validates: Requirements 4.5, 4.6, 4.7**

- [ ] 8. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Phase 5: Ensemble Building

- [x] 9. Implement EnsembleBuilder






  - [x] 9.1 Implement `EnsembleBuilder.add_combination()` method

    - Store predictions and OOS R² for each combination
    - _Requirements: 5.1_

  - [x] 9.2 Implement `EnsembleBuilder.compute_weights()` method

    - Compute weight_i = max(R²_i, 0) / sum(max(R², 0))
    - Set weight to zero for negative R²
    - Fallback: if all R² <= 0, use highest R² combination with weight 1.0
    - _Requirements: 5.2, 5.4, 5.5_

  - [x] 9.3 Implement `EnsembleBuilder.build_ensemble()` method

    - Take index intersection of all predictions (调用方应在传入前对齐索引，避免隐式 NaN)
    - Compute weighted sum of predictions
    - Return EnsembleResult with weights, individual R², ensemble predictions
    - _Requirements: 5.3, 5.6_

  - [x] 9.4 Write property test for ensemble weight computation

    - **Property 12: Ensemble Weight Computation**
    - **Validates: Requirements 5.1, 5.2, 5.4, 5.5**

  - [x] 9.5 Write property test for ensemble prediction

    - **Property 13: Ensemble Prediction**
    - **Validates: Requirements 5.3**

  - [x] 9.6 Write property test for ensemble output completeness

    - **Property 14: Ensemble Output Completeness**
    - **Validates: Requirements 5.6**

- [ ] 10. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Phase 6: Runner and Integration

- [x] 11. Implement Runner






  - [x] 11.1 Create `run_factor_combination.py` in `runners/`

    - Parse CLI arguments: --config (required), --run-id (optional, defaults to timestamp)
    - Load configuration using ConfigLoader
    - _Requirements: 6.8_

  - [x] 11.2 Implement data loading pipeline in runner

    - Reuse FeatureLoader from multi_index_timing
    - Reuse LabelGenerator from multi_index_timing
    - Call ConfigLoader.validate_columns() against loaded features (需求 1.2/1.3)
    - _Requirements: 6.2, 1.2, 1.3_

  - [x] 11.3 Implement training loop in runner

    - For each combination: train using ExtendedModelTrainer.train_combination()
    - Handle data errors gracefully (log warning, continue)
    - Fail immediately on config errors (zero valid columns)
    - _Requirements: 6.1, 6.6, 6.7_

  - [x] 11.4 Implement evaluation pipeline in runner

    - Compute IC stats using ICEvaluator
    - Run layered backtest using LayeredBacktester
    - Build ensemble using EnsembleBuilder
    - _Requirements: 6.1_

  - [x] 11.5 Implement report generation in runner

    - Save IC summary (CSV + JSON)
    - Save layered backtest results (daily + cumulative CSV)
    - Save ensemble comparison table
    - Save models using existing serialization infrastructure
    - Save config copy to output directory (便于复现)
    - Use output directory: outputs/experiments/factor_combination/{run_id}/
    - _Requirements: 6.3, 6.4, 6.5_

- [x] 12. Final Checkpoint - Ensure all tests pass




  - Ensure all tests pass, ask the user if questions arise.
