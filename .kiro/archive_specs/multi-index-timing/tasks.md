# Implementation Plan

## Phase 1: Project Setup and Core Infrastructure

- [x] 1. Create project structure and configuration

  - [x] 1.1 Create `strategy_lab_hky/multi_index_timing/` package with `__init__.py`


    - Create directory structure: features.py, labels.py, model_trainer.py, evaluator.py
    - _Requirements: 1.1_


  - [x] 1.2 Create configuration file `configs/multi_index_timing.yaml`
    - Define prediction windows, quantile lookback, model hyperparameters, CV settings
    - Include schema validation rules
    - _Requirements: 6.1, 6.2_
  - [x] 1.3 Write property test for config validation

    - **Property 21: Config Application**
    - **Validates: Requirements 6.1, 6.2, 6.3, 6.4**

## Phase 2: Feature Loading and Panel Construction

- [x] 2. Implement FeatureLoader

  - [x] 2.1 Implement `FeatureLoader.load_all_features()` method

    - Load all datasets from DataRegistry.DATA_CATALOG
    - Apply ffill for time-series features
    - Filter columns with >30% missing rate
    - Filter rows with >50% missing rate
    - **注意**: 频率上采样 + ffill 逻辑要与 data_infra/cleaners 保持一致，避免同一指标不同代码路径含义不一致
    - _Requirements: 1.2, 1.3, 1.4, 1.5_
  - [x] 2.2 Write property test for feature loading completeness


    - **Property 2: Feature Loading Completeness**
    - **Validates: Requirements 1.2, 1.6**
  - [x] 2.3 Write property test for feature alignment

    - **Property 3: Feature Alignment Consistency**
    - **Validates: Requirements 1.3**

- [x] 3. Implement PanelBuilder





  - [x] 3.1 Implement `PanelBuilder.build_panel()` method


    - Construct MultiIndex (trade_date, index_id) DataFrame
    - Use inner join for date alignment across 5 indices
    - Map index-specific features to corresponding index_id
    - _Requirements: 1.1, 1.5, 1.7, 1.8_
  - [x] 3.2 Implement `PanelBuilder.add_index_onehot()` method


    - Add 5 one-hot columns for index_id encoding
    - _Requirements: 3.1_
  - [x] 3.3 Write property test for panel structure validity


    - **Property 1: Panel Structure Validity**
    - **Validates: Requirements 1.1, 1.5**
  - [x] 3.4 Write property test for index-specific feature mapping


    - **Property 4: Index-Specific Feature Mapping**
    - **Validates: Requirements 1.4**
  - [x] 3.5 Write property test for one-hot encoding correctness


    - **Property 11: One-Hot Encoding Correctness**
    - **Validates: Requirements 3.1**

- [x] 4. Checkpoint - Ensure all tests pass





  - Ensure all tests pass, ask the user if questions arise.

## Phase 3: Label Generation

- [x] 5. Implement LabelGenerator





  - [x] 5.1 Implement `LabelGenerator.generate_regression_labels()` method


    - Compute close-to-close cumulative return for window N
    - Handle last N rows as NaN
    - Return valid_mask for filtering
    - _Requirements: 2.1, 2.6, 2.7_

  - [x] 5.2 Write property test for regression label computation

    - **Property 5: Regression Label Computation**
    - **Validates: Requirements 2.1**
  - [x] 5.3 Implement `LabelGenerator.generate_binary_labels()` method

    - Derive binary labels from regression labels
    - _Requirements: 2.2_
  - [x] 5.4 Write property test for binary label derivation

    - **Property 6: Binary Label Derivation**
    - **Validates: Requirements 2.2**
  - [x] 5.5 Implement `LabelGenerator._compute_rolling_quantiles()` method

    - Compute rolling quantiles per index_id with shift(1) to avoid look-ahead
    - Use configurable lookback window (default 756 days)
    - _Requirements: 2.3, 2.4, 2.8_
  - [x] 5.6 Write property test for rolling quantile no look-ahead

    - **Property 7: Rolling Quantile No Look-Ahead and Per-Index Grouping**
    - **Validates: Requirements 2.3, 2.7**
  - [x] 5.7 Implement `LabelGenerator.generate_multiclass_labels()` method

    - Bin returns into 5 categories using rolling quantiles
    - _Requirements: 2.4, 2.5_
  - [x] 5.8 Write property test for multi-class binning correctness

    - **Property 8: Multi-Class Binning Correctness**
    - **Validates: Requirements 2.4**
  - [x] 5.9 Write property test for prediction window validation

    - **Property 9: Prediction Window Validation**
    - **Validates: Requirements 2.5**

  - [x] 5.10 Write property test for label boundary handling
    - **Property 10: Label Boundary Handling**
    - **Validates: Requirements 2.6**

- [x] 6. Checkpoint - Ensure all tests pass





  - Ensure all tests pass, ask the user if questions arise.

## Phase 4: Model Training

- [x] 7. Implement ModelTrainer





  - [x] 7.1 Implement `ModelTrainer.time_series_cv()` method


    - Generate expanding/rolling window CV splits
    - Ensure same-date indices are in same fold
    - Return row indices for train/val splits
    - **注意**: 不要使用 sklearn 的 KFold 或 TimeSeriesSplit，必须自定义实现以保证"日期顺序 + 同日同折"
    - _Requirements: 3.3, 3.4_
  - [x] 7.2 Write property test for time-series CV temporal ordering


    - **Property 12: Time-Series CV Temporal Ordering**
    - **Validates: Requirements 3.3**
  - [x] 7.3 Implement `ModelTrainer.train()` method


    - Wrap strategy_lab_hky.ml_models.lgbm.LGBMModel
    - Support regression and classification tasks
    - Apply class weighting for classification
    - Use fixed random seed for reproducibility
    - _Requirements: 3.2, 3.6, 3.7, 3.8, 3.9_

  - [x] 7.4 Implement `ModelTrainer.get_feature_importance()` method

    - Extract and sort feature importance by gain
    - _Requirements: 3.5_

  - [x] 7.5 Write property test for feature importance sorting

    - **Property 13: Feature Importance Sorting**
    - **Validates: Requirements 3.4**
  - [x] 7.6 Write property test for prediction completeness


    - **Property 14: Prediction Completeness**
    - **Validates: Requirements 3.5**

- [x] 8. Checkpoint - Ensure all tests pass


  - Ensure all tests pass, ask the user if questions arise.

## Phase 5: Evaluation

- [x] 9. Implement Evaluator





  - [x] 9.1 Implement `Evaluator.evaluate_regression()` method


    - Wrap strategy_lab_hky.validation.validators for R², MSE, MAE
    - Compute directional accuracy
    - _Requirements: 4.1_
  - [x] 9.2 Write property test for regression metrics computation


    - **Property 15: Regression Metrics Computation**
    - **Validates: Requirements 4.1**
  - [x] 9.3 Implement `Evaluator.evaluate_classification()` method


    - Compute accuracy, AUC, extreme category recall
    - _Requirements: 4.2_
  - [x] 9.4 Write property test for classification metrics computation


    - **Property 16: Classification Metrics Computation**
    - **Validates: Requirements 4.2**
  - [x] 9.5 Implement `Evaluator.evaluate_economic()` method


    - Construct timing strategy with configurable threshold
    - Wrap strategy_lab_hky.analyzers.performance for Sharpe, MDD
    - Compute per-index and aggregated (equal-weighted) metrics
    - _Requirements: 4.3, 4.4, 4.5, 4.6, 4.7, 4.8_
  - [x] 9.6 Write property test for timing strategy signal generation


    - **Property 17: Timing Strategy Signal Generation**
    - **Validates: Requirements 4.3**
  - [x] 9.7 Write property test for economic metrics computation


    - **Property 18: Economic Metrics Computation**
    - **Validates: Requirements 4.4**

- [x] 10. Checkpoint - Ensure all tests pass





  - Ensure all tests pass, ask the user if questions arise.

## Phase 6: Serialization

- [x] 11. Implement Serializers

  - [x] 11.1 Implement `ModelSerializer` class
    - Wrap strategy_lab_hky.ml_models.model_manager
    - Save model with metadata (training_period, feature_list, hyperparams, seed, code_version)
    - Use directory structure outputs/experiments/multi_index_timing/{run_id}/
    - _Requirements: 5.1, 5.2, 5.6_

  - [x] 11.2 Write property test for model serialization round-trip
    - **Property 19: Model Serialization Round-Trip**
    - **Validates: Requirements 5.1, 5.2**

  - [x] 11.3 Implement `PredictionSerializer` class
    - Save predictions as parquet with (trade_date, index_id, prediction, prediction_window)
    - _Requirements: 5.3, 5.4, 5.5_

  - [x] 11.4 Write property test for prediction serialization round-trip

    - **Property 20: Prediction Serialization Round-Trip**
    - **Validates: Requirements 5.3, 5.4**

- [x] 12. Checkpoint - Ensure all tests pass





  - Ensure all tests pass, ask the user if questions arise.

## Phase 7: Signal Integration and Runner

- [x] 13. Implement Signal Component






  - [x] 13.1 Create `SG_MultiIndexModelSignal` in `components/signals/`

    - Load predictions from PredictionSerializer
    - Generate position signals based on threshold
    - Handle date format conversion for backtest engine
    - **注意**: prediction parquet 的 MultiIndex schema 必须与 Data Models 一致 (trade_date: Timestamp, index_id: str)，否则回测时会踩索引 bug
    - _Requirements: 4.3_

- [x] 14. Implement Runner

  - [x] 14.1 Create `run_multi_index_timing.py` in `runners/`
    - Orchestrate full pipeline: FeatureLoader → PanelBuilder → LabelGenerator → ModelTrainer → Evaluator
    - Support train/backtest/live modes
    - Generate experiment reports
    - _Requirements: 6.6_

- [x] 15. Final Checkpoint - Ensure all tests pass





  - Ensure all tests pass, ask the user if questions arise.
