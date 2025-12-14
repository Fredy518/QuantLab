# Design Document: Multi-Index Timing Prediction System

## Overview

本系统实现一个多指数择时预测框架，核心目标是预测5个A股主要指数（HS300, ZZ500, ZZ1000, CYB, ZZQZ）的未来N日收益方向。系统采用面板数据结构，通过统一模型架构实现跨指数信息共享。

### Key Design Decisions

1. **面板数据结构**：采用 (trade_date, index_id) 长表格式，便于统一模型训练
2. **特征自动发现**：从 DataRegistry 自动加载所有已注册数据集，无需手动维护特征列表
3. **滚动分位数标签**：使用756日滚动窗口计算分类阈值，避免前视偏差
4. **统一模型**：使用 index_id one-hot 编码，让模型学习跨指数的共享模式

## Architecture

### 复用策略：适配 + 组合

本系统采用"适配+组合"的方式与 strategy_lab_hky 集成，而非硬塞进老接口：

| 模块 | 复用方式 | 说明 |
|------|---------|------|
| ModelTrainer | 包装 `ml_models/lgbm.py` | 内部调用现有 LightGBM 封装 |
| Evaluator | 复用 `validation/` | 转换格式后调用现有评估逻辑 |
| ModelSerializer | 复用 `ml_models/model_manager.py` | 沿用 joblib 封装 |
| Config | 扩展 `configs/` | 新增 `multi_index_timing.yaml` |
| Runner | 新增 `runners/run_multi_index_timing.py` | 调用完整 pipeline |
| Signal | 新增 `components/signals/sg_multi_index_model.py` | 接入回测框架 |

### 目录结构

```
strategy_lab_hky/
├── multi_index_timing/          # 新增子包
│   ├── __init__.py
│   ├── features.py              # FeatureLoader + PanelBuilder
│   ├── labels.py                # LabelGenerator
│   ├── model_trainer.py         # ModelTrainer (包装 ml_models)
│   └── evaluator.py             # Evaluator (包装 validation)
├── configs/
│   └── multi_index_timing.yaml  # 新增配置
├── runners/
│   └── run_multi_index_timing.py  # 新增运行器
└── components/signals/
    └── sg_multi_index_model.py  # 新增信号组件
```

### 系统架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                        Config Layer                              │
│  configs/multi_index_timing.yaml                                │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Data Layer (新建)                           │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │ DataRegistry │───▶│FeatureLoader │───▶│ PanelBuilder │      │
│  │ (data_infra) │    │ (features.py)│    │ (features.py)│      │
│  └──────────────┘    └──────────────┘    └──────────────┘      │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Label Layer (新建)                           │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │ IndexReturns │───▶│LabelGenerator│───▶│ RollingQuant │      │
│  │              │    │ (labels.py)  │    │ (756d window)│      │
│  └──────────────┘    └──────────────┘    └──────────────┘      │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Model Layer (包装复用)                       │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │ TimeSeriesCV │───▶│ ModelTrainer │───▶│  ml_models/  │      │
│  │ (walk_forward)│   │(model_trainer)│   │  lgbm.py     │      │
│  └──────────────┘    └──────────────┘    └──────────────┘      │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Evaluation Layer (包装复用)                    │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │  Evaluator   │───▶│ validation/  │    │  Benchmark   │      │
│  │(evaluator.py)│    │ validators   │    │ (Buy&Hold)   │      │
│  └──────────────┘    └──────────────┘    └──────────────┘      │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Signal Integration (新建)                      │
│  ┌──────────────────────────────────────────────────────┐      │
│  │ SG_MultiIndexModelSignal → TimingStrategy → Backtest │      │
│  │ (读取预测结果，生成仓位信号，接入现有回测框架)          │      │
│  └──────────────────────────────────────────────────────┘      │
└─────────────────────────────────────────────────────────────────┘
```

## Components and Interfaces

### 1. FeatureLoader (新建: `multi_index_timing/features.py`)

负责从 DataRegistry 加载所有已注册数据集并合并。

**输入约定**：
- DataRegistry 返回的数据：index 为 trade_date (DatetimeIndex)
- 统一使用 index_id 标识指数（'HS300', 'ZZ500' 等），不使用 ts_code

**缺失值策略**：
- 对时序特征使用 ffill（向前填充）
- 缺失比例超过 30% 的列自动排除
- 缺失比例超过 50% 的行自动排除

```python
from data_infra.registry import DataRegistry

class FeatureLoader:
    def __init__(self, registry: DataRegistry, config: dict):
        self.registry = registry
        self.config = config
        self.exclude_datasets = config.get('exclude_datasets', [])
        self.missing_col_threshold = config.get('missing_col_threshold', 0.3)
        self.missing_row_threshold = config.get('missing_row_threshold', 0.5)
    
    def load_all_features(self, start_date: str, end_date: str) -> pd.DataFrame:
        """
        加载所有已注册数据集，按 trade_date 对齐合并
        
        Returns:
            DataFrame with index=trade_date (DatetimeIndex)
        """
        pass
    
    def get_feature_metadata(self) -> Dict[str, List[str]]:
        """返回 {dataset_name: [column_names]} 映射"""
        pass
```

### 2. PanelBuilder (新建: `multi_index_timing/features.py`)

构建 (trade_date, index_id) 面板数据结构。

**日期对齐策略**：
- 使用 inner join（完全对齐），只保留 5 个指数都有数据的交易日
- 交易日历以沪深300为基准

```python
class PanelBuilder:
    INDEX_SET = ['HS300', 'ZZ500', 'ZZ1000', 'CYB', 'ZZQZ']
    
    def build_panel(
        self, 
        market_features: pd.DataFrame,  # index=trade_date
        index_features: Dict[str, pd.DataFrame]  # key=index_id ('HS300', etc.)
    ) -> pd.DataFrame:
        """
        构建面板数据
        
        Args:
            market_features: 市场通用特征，index=trade_date
            index_features: 指数特异特征，key 为 index_id
        
        Returns:
            DataFrame with MultiIndex (trade_date, index_id)
            Columns: [market_features..., index_specific_features..., index_onehot...]
        """
        pass
    
    def add_index_onehot(self, panel: pd.DataFrame) -> pd.DataFrame:
        """添加 index_id 的 one-hot 编码列"""
        pass
```

### 3. LabelGenerator (新建: `multi_index_timing/labels.py`)

生成回归和分类标签。

**索引约定**：
- 输入 index_returns 必须是 MultiIndex (trade_date, index_id)
- 滚动分位数必须按 index_id 分组计算，避免不同指数的分布被混在一起

```python
class LabelGenerator:
    VALID_WINDOWS = {1, 5, 10}
    
    def __init__(self, config: dict):
        self.prediction_windows = config.get('windows', [1, 5, 10])
        self.quantile_lookback = config.get('quantile_lookback', 756)
        self.quantile_thresholds = config.get('quantile_thresholds', [0.2, 0.4, 0.6, 0.8])
    
    def generate_regression_labels(
        self, 
        index_returns: pd.DataFrame,  # MultiIndex (trade_date, index_id)
        window: int
    ) -> pd.DataFrame:
        """计算未来N日累计收益"""
        if window not in self.VALID_WINDOWS:
            raise ValueError(f"Invalid window {window}, must be in {self.VALID_WINDOWS}")
        pass
    
    def generate_classification_labels(
        self, 
        index_returns: pd.DataFrame,  # MultiIndex (trade_date, index_id)
        window: int,
        num_classes: int = 5
    ) -> pd.DataFrame:
        """使用滚动分位数生成分类标签，按 index_id 分组计算"""
        pass
    
    def _compute_rolling_quantiles(
        self,
        returns: pd.Series,  # 单个指数的收益序列
        lookback: int
    ) -> pd.DataFrame:
        """
        计算滚动分位数阈值
        
        关键：使用 shift(1) 确保只用 t-1 及之前的数据，避免前视偏差
        """
        pass
```

### 4. ModelTrainer (新建: `multi_index_timing/model_trainer.py`，包装复用 `ml_models/`)

统一模型训练器，内部调用现有 LightGBM 封装。

**CV 切分约定**：
- X 保持 MultiIndex (trade_date, index_id)
- CV 只对日期层做切分，确保同一日期的所有指数在同一折
- train/val 索引返回的是行号（int），便于 iloc 切片

```python
from strategy_lab_hky.ml_models.lgbm import LGBMModel
from strategy_lab_hky.ml_models.model_manager import ModelManager
from strategy_lab_hky.validation.walk_forward import WalkForwardValidator

class ModelTrainer:
    def __init__(self, config: dict):
        self.hyperparams = config.get('hyperparams', {})
        self.cv_strategy = config.get('cv_strategy', 'expanding')
        self.model_manager = ModelManager()
        
    def train(
        self,
        X: pd.DataFrame,  # MultiIndex (trade_date, index_id)
        y: pd.Series,
        task_type: str = 'regression'
    ) -> Tuple[LGBMModel, Dict]:
        """
        训练模型，内部调用 ml_models/lgbm.py
        
        Returns:
            (trained_model, metrics_dict)
        """
        pass
    
    def time_series_cv(
        self,
        X: pd.DataFrame,  # MultiIndex (trade_date, index_id)
        y: pd.Series,
        n_splits: int = 5
    ) -> List[Tuple[np.ndarray, np.ndarray]]:
        """
        生成时间序列交叉验证折
        
        关键：只对日期层切分，同一日期的 5 个指数必须在同一折
        返回：List of (train_row_indices, val_row_indices)
        """
        pass
    
    def get_feature_importance(self, model: LGBMModel) -> pd.DataFrame:
        """获取特征重要性排名，按 gain 降序"""
        pass
```

### 5. Evaluator (新建: `multi_index_timing/evaluator.py`，包装复用 `validation/`)

模型评估器，内部调用现有评估逻辑。

```python
from strategy_lab_hky.validation.validators import MetricsCalculator
from strategy_lab_hky.analyzers.performance import PerformanceAnalyzer

class Evaluator:
    def __init__(self):
        self.metrics_calc = MetricsCalculator()
        self.perf_analyzer = PerformanceAnalyzer()
    
    def evaluate_regression(
        self,
        y_true: pd.Series,
        y_pred: pd.Series
    ) -> Dict[str, float]:
        """复用 validation/validators.py 计算 R², MSE, MAE, 方向准确率"""
        pass
    
    def evaluate_classification(
        self,
        y_true: pd.Series,
        y_pred: pd.Series,
        y_prob: Optional[pd.DataFrame] = None
    ) -> Dict[str, float]:
        """复用 validation/validators.py 计算 accuracy, AUC, extreme_recall"""
        pass
    
    def evaluate_economic(
        self,
        predictions: pd.DataFrame,
        index_returns: pd.DataFrame,
        threshold: float = 0.55
    ) -> Dict[str, Dict[str, float]]:
        """复用 analyzers/performance.py 计算年化收益、夏普、最大回撤"""
        pass
```

### 6. ModelSerializer / PredictionSerializer (复用 `ml_models/model_manager.py`)

持久化组件，直接复用现有封装。

```python
from strategy_lab_hky.ml_models.model_manager import ModelManager

class ModelSerializer:
    """直接使用 ModelManager 的 save/load 方法"""
    def __init__(self, output_dir: str = 'outputs/experiments/multi_index_timing'):
        self.manager = ModelManager(output_dir=output_dir)
    
    def save(self, model, name: str) -> Path:
        return self.manager.save_model(model, name)
    
    def load(self, name: str):
        return self.manager.load_model(name)

class PredictionSerializer:
    def __init__(self, output_dir: str = 'outputs/experiments/multi_index_timing'):
        self.output_dir = Path(output_dir)
    
    def save(self, predictions: pd.DataFrame, name: str) -> Path:
        path = self.output_dir / f'{name}.parquet'
        predictions.to_parquet(path)
        return path
    
    def load(self, name: str) -> pd.DataFrame:
        return pd.read_parquet(self.output_dir / f'{name}.parquet')
```

### 7. SG_MultiIndexModelSignal (新建: `components/signals/sg_multi_index_model.py`)

信号组件，将 ML 预测接入现有回测框架。

**索引约定**：
- predictions 的 MultiIndex：第一级 trade_date (Timestamp)，第二级 index_id (str)
- 回测引擎传入的 date 可能是 datetime/str/hikyuu.Datetime，需统一转换为 Timestamp

```python
from strategy_lab_hky.components.signals.base import BaseSignal
import pandas as pd

class SG_MultiIndexModelSignal(BaseSignal):
    """
    从 PredictionSerializer 读取预测结果，生成仓位信号
    可与现有 TimingStrategy 回测框架无缝集成
    """
    def __init__(self, prediction_path: str, threshold: float = 0.55):
        self.predictions = pd.read_parquet(prediction_path)
        self.threshold = threshold
    
    def generate_signal(self, date, index_id: str) -> float:
        """
        返回仓位信号：1.0 (满仓) 或 0.0 (空仓)
        
        Args:
            date: 交易日期，自动转换为 Timestamp
            index_id: 指数标识 ('HS300', 'ZZ500', etc.)
        """
        # 统一日期格式
        date = pd.Timestamp(date)
        pred = self.predictions.loc[(date, index_id), 'prediction']
        return 1.0 if pred > self.threshold else 0.0
```

## Data Models

### Panel Data Schema

```
trade_date (datetime): 交易日期
index_id (str): 指数代码，枚举值 ['HS300', 'ZZ500', 'ZZ1000', 'CYB', 'ZZQZ']

# 市场通用特征（来自 DataRegistry 各数据集）
market_breadth_* : 市场宽度指标
money_flow_* : 资金流向指标
futures_basis_* : 期货基差指标
etf_flow_* : ETF资金流向
analyst_* : 分析师预期指标
risk_appetite_* : 风险偏好指标
volatility_* : 波动率指标
... (其他已注册数据集的列)

# 指数特异特征
index_momentum_* : 指数动量特征
index_volatility_* : 指数波动率特征
index_fundamental_* : 指数基本面特征

# 指数 One-Hot 编码
is_HS300 (int): 1 if index_id == 'HS300' else 0
is_ZZ500 (int): 1 if index_id == 'ZZ500' else 0
is_ZZ1000 (int): 1 if index_id == 'ZZ1000' else 0
is_CYB (int): 1 if index_id == 'CYB' else 0
is_ZZQZ (int): 1 if index_id == 'ZZQZ' else 0

# 标签
y_reg_1d (float): 未来1日收益率
y_reg_5d (float): 未来5日收益率
y_reg_10d (float): 未来10日收益率
y_cls_binary_5d (int): 未来5日方向 (0/1)
y_cls_5class_5d (int): 未来5日分类 (0-4)
```

### Config Schema (config.yaml)

```yaml
# 预测配置
prediction:
  windows: [1, 5, 10]
  default_window: 5
  
# 标签配置
labels:
  quantile_lookback: 756
  quantile_thresholds: [0.2, 0.4, 0.6, 0.8]
  
# 模型配置
model:
  type: lightgbm
  task: regression  # or 'classification'
  hyperparams:
    num_leaves: 31
    learning_rate: 0.05
    n_estimators: 500
    min_child_samples: 20
    subsample: 0.8
    colsample_bytree: 0.8
    reg_alpha: 0.1
    reg_lambda: 0.1
    
# 交叉验证配置
cv:
  strategy: expanding  # or 'rolling'
  n_splits: 5
  min_train_size: 504  # 约2年
  
# 评估配置
evaluation:
  timing_threshold: 0.55
  benchmark: buy_and_hold
  
# 特征配置（可选，默认使用所有已注册数据集）
features:
  exclude_datasets: []  # 排除的数据集
  exclude_columns: []   # 排除的列
```


## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Panel Structure Validity
*For any* valid input data from DataRegistry, the output DataFrame SHALL have a MultiIndex with exactly two levels (trade_date, index_id), and grouping by trade_date SHALL yield exactly 5 rows (one per index in Index_Set).
**Validates: Requirements 1.1, 1.5**

### Property 2: Feature Loading Completeness
*For any* DataRegistry with N registered and available datasets, the Feature_Constructor SHALL load exactly N datasets, and adding a new dataset to the registry SHALL result in N+1 datasets being loaded in subsequent builds.
**Validates: Requirements 1.2, 1.6**

### Property 3: Feature Alignment Consistency
*For any* two datasets with overlapping dates, merging them SHALL produce a result where each date appears at most once, and missing values are filled with NaN consistently.
**Validates: Requirements 1.3**

### Property 4: Index-Specific Feature Mapping
*For any* index-specific feature column (e.g., prefixed with index code), the non-NaN values SHALL only appear in rows where index_id matches the feature's target index.
**Validates: Requirements 1.4**

### Property 5: Regression Label Computation
*For any* price series P and window N, the regression label y_t SHALL equal (P_{t+N} - P_t) / P_t, computed as the cumulative return from t+1 to t+N.
**Validates: Requirements 2.1**

### Property 6: Binary Label Derivation
*For any* regression label y_reg, the binary classification label SHALL equal 1 if y_reg > 0, and 0 otherwise.
**Validates: Requirements 2.2**

### Property 7: Rolling Quantile No Look-Ahead and Per-Index Grouping
*For any* date t, index i, and lookback window L, the quantile thresholds used for classification at (t, i) SHALL be computed using only data from index i at dates strictly before t (i.e., dates in [t-L, t-1]). Different indices SHALL have independent quantile thresholds.
**Validates: Requirements 2.3, 2.7**

### Property 8: Multi-Class Binning Correctness
*For any* return value r and quantile thresholds [P20, P40, P60, P80], the assigned class SHALL be: 0 if r ≤ P20, 1 if P20 < r ≤ P40, 2 if P40 < r ≤ P60, 3 if P60 < r ≤ P80, 4 if r > P80.
**Validates: Requirements 2.4**

### Property 9: Prediction Window Validation
*For any* window value N, the Label_Generator SHALL accept N ∈ {1, 5, 10} and raise ValueError for other values.
**Validates: Requirements 2.5**

### Property 10: Label Boundary Handling
*For any* dataset with T rows and prediction window N, the last N rows SHALL have NaN labels (unavailable for training).
**Validates: Requirements 2.6**

### Property 11: One-Hot Encoding Correctness
*For any* row in the feature matrix, the 5 one-hot columns (is_HS300, is_ZZ500, is_ZZ1000, is_CYB, is_ZZQZ) SHALL sum to exactly 1, and the column with value 1 SHALL match the row's index_id.
**Validates: Requirements 3.1**

### Property 12: Time-Series CV Temporal Ordering
*For any* cross-validation split (train_idx, val_idx), all dates in train_idx SHALL be strictly less than all dates in val_idx.
**Validates: Requirements 3.3**

### Property 13: Feature Importance Sorting
*For any* feature importance output, the values SHALL be sorted in descending order by importance score.
**Validates: Requirements 3.4**

### Property 14: Prediction Completeness
*For any* prediction output, there SHALL be predictions for all 5 indices in Index_Set for each prediction date.
**Validates: Requirements 3.5**

### Property 15: Regression Metrics Computation
*For any* (y_true, y_pred) pair, the computed R², MSE, MAE SHALL match the standard formulas, and directional accuracy SHALL equal the proportion of samples where sign(y_true) == sign(y_pred).
**Validates: Requirements 4.1**

### Property 16: Classification Metrics Computation
*For any* (y_true, y_pred) pair, the computed accuracy and AUC SHALL match sklearn's implementations within floating-point tolerance.
**Validates: Requirements 4.2**

### Property 17: Timing Strategy Signal Generation
*For any* prediction value p and threshold θ, the position signal SHALL be 1 if p > θ, and 0 otherwise.
**Validates: Requirements 4.3**

### Property 18: Economic Metrics Computation
*For any* return series, the annualized return SHALL equal (1 + total_return)^(252/n_days) - 1, Sharpe ratio SHALL equal mean(daily_returns) / std(daily_returns) * sqrt(252), and max drawdown SHALL equal the maximum peak-to-trough decline.
**Validates: Requirements 4.4**

### Property 19: Model Serialization Round-Trip
*For any* trained model M, saving M to disk and loading it back SHALL produce a model M' such that M'(X) == M(X) for any valid input X.
**Validates: Requirements 5.1, 5.2**

### Property 20: Prediction Serialization Round-Trip
*For any* prediction DataFrame D, saving D to disk and loading it back SHALL produce a DataFrame D' that is identical to D (same columns, same values, same index).
**Validates: Requirements 5.3, 5.4**

### Property 21: Config Application
*For any* valid configuration file, the loaded config values SHALL be applied to the corresponding components (Label_Generator uses config.prediction_windows, Model_Trainer uses config.hyperparams, etc.).
**Validates: Requirements 6.1, 6.2, 6.3, 6.4**

## Error Handling

### Data Layer Errors
- **MissingDatasetError**: 当 DataRegistry 中注册的数据集文件不存在时抛出
- **DateAlignmentError**: 当不同数据集的日期无法对齐时抛出
- **InvalidIndexError**: 当 index_id 不在 Index_Set 中时抛出

### Label Layer Errors
- **InvalidWindowError**: 当 prediction_window 不在 {1, 5, 10} 中时抛出
- **InsufficientDataError**: 当数据量不足以计算滚动分位数（< lookback_window）时抛出

### Model Layer Errors
- **TrainingError**: 当模型训练失败时抛出（如特征全为 NaN）
- **PredictionError**: 当模型预测失败时抛出

### Persistence Errors
- **SerializationError**: 当模型或预测结果无法序列化时抛出
- **DeserializationError**: 当加载的文件格式不正确时抛出

## Testing Strategy

### Property-Based Testing Framework
本项目使用 **Hypothesis** 作为属性测试框架，配置每个属性测试运行至少 100 次迭代。

### Unit Tests
- 测试各组件的基本功能
- 测试边界条件（空数据、单行数据等）
- 测试错误处理路径

### Property-Based Tests
每个正确性属性对应一个属性测试，使用 Hypothesis 生成随机输入：

1. **数据生成策略**：
   - 生成随机日期序列（交易日）
   - 生成随机价格/收益序列
   - 生成随机特征矩阵

2. **测试标注格式**：
   每个属性测试必须包含注释：
   ```python
   # **Feature: multi-index-timing, Property {N}: {property_text}**
   ```

3. **关键属性测试**：
   - Property 7 (Rolling Quantile No Look-Ahead): 验证分位数计算不使用未来数据
   - Property 12 (Time-Series CV Temporal Ordering): 验证交叉验证不泄露未来信息
   - Property 19/20 (Serialization Round-Trip): 验证序列化/反序列化一致性

### Integration Tests
- 端到端测试：从数据加载到预测输出的完整流程
- 回测验证：使用历史数据验证择时策略表现
