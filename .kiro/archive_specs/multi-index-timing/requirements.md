# Requirements Document

## Introduction

本系统是一个多指数择时预测框架，旨在对中国A股市场的5个主要指数（沪深300、中证500、中证1000、创业板、中证全指）进行未来收益/方向预测。系统采用面板数据结构，支持回归和分类两种预测任务，通过共享模型架构实现跨指数的信息共享，最终输出可用于择时决策的预测信号。

系统将自动整合 DataRegistry 中所有已注册的 fetcher 数据集作为特征来源，包括但不限于：市场宽度、资金流向、期货基差、ETF流向、分析师预期、龙虎榜、风险偏好、波动率、期权隐含波动率等。

### Primary Objective

- **主任务**：5日方向预测（回归任务，以方向准确率为核心统计指标）
- **主要优化目标**：择时策略年化收益 + 夏普比率（经济指标）
- **模型架构**：每个 Prediction_Window 训练独立的 Unified_Model
- **数据切分**：最近1年作为 strictly out-of-sample test set，不参与任何超参数调优

## Glossary

- **Index_Set**: 指数集合 I = {HS300, ZZ500, ZZ1000, CYB, ZZQZ}，分别对应沪深300、中证500、中证1000、创业板指、中证全指
- **Prediction_Window**: 预测窗口 N，表示预测未来N个交易日的收益，N ∈ {1, 5, 10}
- **State_Vector**: 状态向量 x_{t,i}，包含全市场特征和指数特异特征的组合
- **Panel_Data**: 面板数据，以 (trade_date, index_id) 为行索引的长表结构
- **Unified_Model**: 统一模型，使用 index_id 的 one-hot 编码作为特征，同时学习5个指数的映射关系
- **Timing_Signal**: 择时信号，模型输出的预测值，用于指导仓位决策
- **DataRegistry**: 数据注册表，提供统一的数据访问层，包含所有已注册的 fetcher 数据集
- **Rolling_Quantile**: 滚动分位数，使用过去 L 个交易日（默认756日，约3年）的收益分布计算分类阈值，避免前视偏差，L 可通过配置调整

## Requirements

### Requirement 1

**User Story:** As a quantitative researcher, I want to construct panel datasets using all registered fetcher data, so that I can leverage the full feature set for multi-index prediction.

#### Acceptance Criteria

1. WHEN the system loads feature data THEN the Panel_Data_Builder SHALL construct a long-format DataFrame with (trade_date, index_id) as the row index
2. WHEN constructing State_Vector THEN the Feature_Constructor SHALL automatically load all datasets registered in DataRegistry.DATA_CATALOG
3. WHEN merging features from multiple datasets THEN the Feature_Constructor SHALL align data by trade_date using ffill for time-series features
4. WHEN a feature column has missing rate exceeding 30% THEN the Feature_Constructor SHALL exclude that column from State_Vector
5. WHEN a sample row has missing rate exceeding 50% THEN the Feature_Constructor SHALL exclude that row from the panel
6. WHEN merging datasets with different frequencies (daily/weekly/monthly) THEN the Feature_Constructor SHALL upsample to daily using ffill and document the frequency mapping
7. WHEN index-specific features are available THEN the Feature_Constructor SHALL map them to the corresponding index_id in the panel
8. WHEN the panel dataset is constructed THEN the Panel_Data_Builder SHALL ensure all 5 indices in Index_Set have aligned trading dates using inner join
9. WHEN a new fetcher is registered in DataRegistry THEN the Feature_Constructor SHALL automatically include its output in subsequent feature builds
10. WHEN feature count exceeds a configurable threshold THEN the Feature_Constructor SHALL allow limiting datasets or columns via configuration
11. WHEN constructing features THEN the Feature_Constructor SHALL ensure all features are available at T day close (no T+1 or later data used for T day prediction)

### Requirement 2

**User Story:** As a quantitative researcher, I want to generate prediction labels for both regression and classification tasks, so that I can evaluate different modeling approaches.

#### Acceptance Criteria

1. WHEN generating regression labels THEN the Label_Generator SHALL compute y_{t,i} as the close-to-close cumulative return (P_{t+N} - P_t) / P_t for index i, ignoring transaction costs
2. WHEN generating binary classification labels THEN the Label_Generator SHALL compute y_{t,i} as sign(R_{t+1:t+N}^i) where 1 indicates positive return and 0 indicates non-positive
3. WHEN generating multi-class classification labels THEN the Label_Generator SHALL use Rolling_Quantile with lookback window L (default 756 trading days, approximately 3 years) to compute 20th, 40th, 60th, 80th percentile thresholds
4. WHEN computing Rolling_Quantile THEN the Label_Generator SHALL compute thresholds independently for each index in Index_Set
5. WHEN binning returns into 5 categories THEN the Label_Generator SHALL assign: large_drop (≤P20), small_drop (P20-P40), sideways (P40-P60), small_rise (P60-P80), large_rise (>P80)
6. WHEN the Prediction_Window parameter N is specified THEN the Label_Generator SHALL support values in {1, 5, 10}
7. WHEN labels are generated THEN the Label_Generator SHALL mark the last N rows as NaN (unavailable for training) and return a valid_mask for filtering
8. WHEN computing Rolling_Quantile THEN the Label_Generator SHALL use only past data (shift by 1) to avoid look-ahead bias

### Requirement 3

**User Story:** As a quantitative researcher, I want to train a unified model that shares information across indices, so that I can leverage cross-index patterns and improve prediction stability.

#### Acceptance Criteria

1. WHEN training the Unified_Model THEN the Model_Trainer SHALL encode index_id as a 5-dimensional one-hot vector and concatenate it with State_Vector
2. WHEN the Unified_Model is trained THEN the Model_Trainer SHALL use LightGBM as the default gradient boosting algorithm
3. WHEN training data is prepared THEN the Model_Trainer SHALL use expanding window or rolling window time-series cross-validation to prevent look-ahead bias
4. WHEN performing time-series CV THEN the Model_Trainer SHALL ensure all 5 indices on the same date are in the same fold (no date leakage across folds)
5. WHEN the model is trained THEN the Model_Trainer SHALL output feature importance rankings sorted by gain or split count
6. WHEN predictions are generated THEN the Unified_Model SHALL output separate predictions for each index in Index_Set
7. WHEN hyperparameters are not specified THEN the Model_Trainer SHALL use sensible defaults suitable for financial time series
8. WHEN training models THEN the Model_Trainer SHALL support deterministic runs via fixed random seeds and log seed/config with each model artifact
9. WHEN training classification models THEN the Model_Trainer SHALL support class weighting to mitigate class imbalance
10. WHEN each Prediction_Window is specified THEN the system SHALL train an independent Unified_Model for that window

### Requirement 4

**User Story:** As a quantitative researcher, I want to evaluate model performance using both statistical and economic metrics, so that I can assess prediction quality and practical value.

#### Acceptance Criteria

1. WHEN evaluating regression models THEN the Evaluator SHALL compute R², MSE, MAE, and directional accuracy (sign prediction accuracy)
2. WHEN evaluating classification models THEN the Evaluator SHALL compute accuracy, AUC, and recall for extreme categories (large_drop, large_rise)
3. WHEN computing economic metrics THEN the Evaluator SHALL construct a simple timing strategy (full position if P(rise) > threshold, else zero position) with daily rebalancing
4. WHEN computing economic metrics THEN the Evaluator SHALL assume zero transaction costs by default, with configurable cost parameter
5. WHEN reporting economic performance THEN the Evaluator SHALL compute annualized return, Sharpe ratio, and maximum drawdown for each index
6. WHEN comparing strategies THEN the Evaluator SHALL benchmark timing strategy performance against buy-and-hold for each index
7. WHEN reporting metrics THEN the Evaluator SHALL clearly distinguish validation period (CV) metrics from hold-out test period metrics
8. WHEN evaluating across indices THEN the Evaluator SHALL compute aggregated metrics for an equal-weighted portfolio of all 5 indices

### Requirement 5

**User Story:** As a quantitative researcher, I want to serialize and deserialize model artifacts and predictions, so that I can persist results and reproduce experiments.

#### Acceptance Criteria

1. WHEN a model is trained THEN the Model_Serializer SHALL save the model artifact to disk in a recoverable format
2. WHEN saving a model THEN the Model_Serializer SHALL store metadata including training_period, feature_list, hyperparameters, random_seed, and code_version_hash
3. WHEN loading a saved model THEN the Model_Serializer SHALL restore the model to a state equivalent to the original trained model
4. WHEN predictions are generated THEN the Prediction_Serializer SHALL save predictions as a DataFrame with (trade_date, index_id, prediction, prediction_window) columns
5. WHEN loading saved predictions THEN the Prediction_Serializer SHALL restore the DataFrame with identical values to the original
6. WHEN saving artifacts THEN the Serializers SHALL use directory structure outputs/experiments/multi_index_timing/{run_id}/ with consistent naming conventions

### Requirement 6

**User Story:** As a quantitative researcher, I want to configure prediction windows and model parameters flexibly, so that I can experiment with different settings without code changes.

#### Acceptance Criteria

1. WHEN the system starts THEN the Config_Loader SHALL read configuration from a YAML file specifying Prediction_Window, feature lists, and model hyperparameters
2. WHEN loading configuration THEN the Config_Loader SHALL validate the YAML against a schema and raise clear errors for invalid values (e.g., unsupported Prediction_Window)
3. WHEN Prediction_Window is changed in configuration THEN the Label_Generator SHALL automatically adjust label computation without code modification
4. WHEN model hyperparameters are specified in configuration THEN the Model_Trainer SHALL apply those parameters during training
5. WHEN feature lists are modified in configuration THEN the Feature_Constructor SHALL include only the specified features in State_Vector
6. WHEN mode is set to 'backtest' THEN the system SHALL use historical data with strict train/test separation; WHEN mode is set to 'live' THEN the system SHALL use all available data for training
