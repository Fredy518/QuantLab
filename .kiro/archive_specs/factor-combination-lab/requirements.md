# Requirements Document

## Introduction

本系统是一个自定义因子组合训练与评估框架，旨在复用 QuantLab 现有基础设施（multi_index_timing、ml_models、validation）的基础上，提供灵活的因子组合实验能力。系统支持：

1. **因子组合定义**：通过 YAML 配置文件定义多个因子组合（如动量组合、波动率组合等）
2. **多模型支持**：扩展 ModelTrainer 支持随机森林、决策树等 sklearn 模型
3. **因子评估**：新增分层回测、IC/IR 分析等因子评估能力
4. **组合集成**：支持基于 out-of-sample R² 加权的多组合集成

### Primary Objective

- **主任务**：因子组合有效性验证与筛选
- **核心指标**：IC/IR、分层收益单调性、因子稳定性
- **任务类型**：本版本仅支持回归任务（预测未来收益），不包含分类任务
- **复用策略**：最大化复用 multi_index_timing 的数据/标签/时间切分机制

### Integration Strategy

本框架采用"扩展而非重建"的策略：

| 组件 | 复用方式 |
|------|---------|
| 数据加载 | 复用 `multi_index_timing/features.py` 的 FeatureLoader |
| 标签生成 | 复用 `multi_index_timing/labels.py` 的 LabelGenerator |
| 时间切分 | 复用 `multi_index_timing/model_trainer.py` 的 time_series_cv |
| 模型训练 | 扩展 ModelTrainer 支持 sklearn 模型 |
| 因子评估 | 扩展 `analyzers/feature_evaluator.py` 新增分层回测 |
| 配置管理 | 新增 `configs/factor_combination.yaml` |

### Cross-Module Constraints

为保证各模块指标口径一致，定义以下统一约束：

1. **Forward Return 定义**：所有模块使用的 forward return 必须与 LabelGenerator 的回归标签完全一致（包括 horizon、计算方式）
2. **样本空间**：IC 计算、分层回测、模型训练使用相同的有效样本集（过滤 NaN 后）
3. **时间区间**：训练/验证/测试区间由 time_series_cv 统一定义，所有评估指标遵循相同切分
4. **随机种子**：Extended_ModelTrainer 必须使用可配置的 random_seed，确保所有随机模型（RF、DT 等）的结果可复现

## Glossary

- **Factor_Combination**: 因子组合，一组逻辑相关的因子列表，如 `['momentum_14', 'slope_r2_10']`
- **Factor_Column**: 因子列，MultiIndex(trade_date, index_id) 上的一维数值特征
- **Layered_Backtest**: 分层回测，按因子值排序分组后计算各组收益
- **IC (Information Coefficient)**: 信息系数，每个 trade_date 横截面上因子值与 forward return 的 Spearman 相关系数
- **IR (Information Ratio)**: 信息比率，全样本 IC 均值除以 IC 标准差，衡量因子稳定性
- **Rolling_IR**: 滚动信息比率，在滚动窗口内计算的 IR
- **Ensemble_Weight**: 集成权重，基于各组合 out-of-sample R² 分配的权重
- **Factor_Score**: 因子得分，多组合加权后的综合预测值
- **Cross_Sectional_IC**: 横截面 IC，单个 trade_date 上所有 index_id 的因子值与收益的相关系数

## Requirements

### Requirement 1

**User Story:** As a quantitative researcher, I want to define factor combinations via YAML configuration, so that I can experiment with different factor groupings without code changes.

#### Acceptance Criteria

1. WHEN the system loads configuration THEN the Config_Loader SHALL read factor combinations from `configs/factor_combination.yaml`
2. WHEN a factor combination is defined THEN the Config_Loader SHALL validate that all specified columns exist in the final feature set (after missing rate filtering)
3. WHEN a column is removed due to missing rate filtering THEN the Config_Loader SHALL log a warning and exclude that column from the combination (not fail)
4. WHEN multiple combinations are defined THEN the Config_Loader SHALL support naming each combination (e.g., "momentum_combo", "volatility_combo")
5. WHEN a combination has zero valid columns after filtering THEN the Config_Loader SHALL raise an error for that combination
6. WHEN loading configuration THEN the Config_Loader SHALL support specifying model type per combination (lightgbm, random_forest, decision_tree)
7. WHEN a combination is defined THEN the Config_Loader SHALL support optional metadata: factor_direction ('momentum'/'contrarian'), normalize (bool), winsorize (bool)

### Requirement 2

**User Story:** As a quantitative researcher, I want to train models using different algorithms (LightGBM, RandomForest, DecisionTree), so that I can compare model performance across algorithms.

#### Acceptance Criteria

1. WHEN model type is set to 'random_forest' THEN the Extended_ModelTrainer SHALL use SklearnRFRegressorModel from ml_models
2. WHEN model type is set to 'decision_tree' THEN the Extended_ModelTrainer SHALL use SklearnDTRegressorModel from ml_models
3. WHEN model type is set to 'lightgbm' THEN the Extended_ModelTrainer SHALL use LGBMRegressorModel (existing behavior)
4. WHEN training any model THEN the Extended_ModelTrainer SHALL reuse the existing time_series_cv method for temporal splitting
5. WHEN hyperparameters contain keys not recognized by a model THEN the Extended_ModelTrainer SHALL ignore those keys and log a warning (not fail)
6. WHEN extracting feature importance THEN the Extended_ModelTrainer SHALL return importance from any supported model type (or None if unavailable)
7. WHEN training any model THEN the Extended_ModelTrainer SHALL provide unified interface: fit(X, y, ...), predict(X), feature_importance()

### Requirement 3

**User Story:** As a quantitative researcher, I want to evaluate factors using IC/IR analysis, so that I can assess factor predictive power and stability.

#### Acceptance Criteria

1. WHEN computing IC THEN the Factor_Evaluator SHALL calculate cross-sectional Spearman correlation per trade_date, then aggregate over time
2. WHEN computing IC THEN the Factor_Evaluator SHALL use forward returns identical to LabelGenerator's regression labels (same horizon, same calculation method)
3. WHEN computing rolling IC THEN the Factor_Evaluator SHALL use a configurable window (default 20 trading days)
4. WHEN computing global IR THEN the Factor_Evaluator SHALL calculate IC_mean / IC_std over the full sample period
5. WHEN computing rolling IR THEN the Factor_Evaluator SHALL calculate IC_mean / IC_std within each rolling window
6. WHEN reporting IC statistics THEN the Factor_Evaluator SHALL include: IC_mean, IC_std, global_IR, t_stat, p_value, sign_ratio (proportion of positive IC days)
7. WHEN computing t_stat and p_value THEN the Factor_Evaluator SHALL use Student t-test assuming independent samples (no Newey-West adjustment in this version)
8. WHEN filtering effective factors THEN the Factor_Evaluator SHALL support configurable IC and p-value thresholds

### Requirement 4

**User Story:** As a quantitative researcher, I want to perform layered backtesting on factor predictions, so that I can verify factor monotonicity and economic value.

#### Acceptance Criteria

1. WHEN performing layered backtest THEN the Layered_Backtester SHALL sort samples by factor value per trade_date and divide into N equal groups (default N=5)
2. WHEN computing group returns THEN the Layered_Backtester SHALL calculate equal-weighted mean return for each group per period
3. WHEN a trade_date has fewer than N valid samples THEN the Layered_Backtester SHALL skip that date and log a warning
4. WHEN computing forward returns THEN the Layered_Backtester SHALL use returns identical to LabelGenerator's regression labels
5. WHEN reporting layered results THEN the Layered_Backtester SHALL output daily returns and cumulative returns for each layer
6. WHEN evaluating monotonicity THEN the Layered_Backtester SHALL compute Spearman correlation between layer rank (1 to N) and layer mean return
7. WHEN computing long-short return THEN the Layered_Backtester SHALL calculate top_layer_return minus bottom_layer_return per period

### Requirement 5

**User Story:** As a quantitative researcher, I want to ensemble multiple factor combinations using R²-weighted averaging, so that I can create a composite factor with improved stability.

#### Acceptance Criteria

1. WHEN training multiple combinations THEN the Ensemble_Builder SHALL record out-of-sample R² score (from validation folds via time_series_cv) for each combination
2. WHEN computing ensemble weights THEN the Ensemble_Builder SHALL calculate weight_i = max(R²_i, 0) / sum(max(R², 0))
3. WHEN generating ensemble prediction THEN the Ensemble_Builder SHALL compute weighted sum of individual predictions
4. WHEN a combination has negative R² THEN the Ensemble_Builder SHALL set its weight to zero
5. WHEN all combinations have non-positive R² THEN the Ensemble_Builder SHALL fallback to the single combination with highest R² (weight=1.0)
6. WHEN reporting ensemble results THEN the Ensemble_Builder SHALL output individual combination metrics, weights, and ensemble performance metrics

### Requirement 6

**User Story:** As a quantitative researcher, I want to run factor combination experiments via a single runner script, so that I can execute the full pipeline with one command.

#### Acceptance Criteria

1. WHEN the runner is executed THEN the system SHALL load configuration, train models, evaluate factors, and generate reports
2. WHEN running experiments THEN the runner SHALL reuse FeatureLoader and LabelGenerator from multi_index_timing
3. WHEN saving results THEN the runner SHALL use the existing serialization infrastructure
4. WHEN generating reports THEN the runner SHALL output: IC summary (CSV + JSON), layered backtest results (daily + cumulative CSV), ensemble performance comparison table
5. WHEN an experiment completes THEN the runner SHALL save all artifacts to `outputs/experiments/factor_combination/{run_id}/`
6. WHEN a combination fails due to data issues (not config errors) THEN the runner SHALL log warning and continue with remaining combinations
7. WHEN a combination fails due to config errors (missing columns after filtering = 0) THEN the runner SHALL fail immediately with clear error message
8. WHEN the runner is invoked THEN it SHALL support CLI arguments: --config (required), --run-id (optional, defaults to timestamp)

