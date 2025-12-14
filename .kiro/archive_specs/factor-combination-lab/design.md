# Design Document: Factor Combination Lab

## Overview

本系统在 QuantLab 现有基础设施上扩展，提供灵活的因子组合实验能力。核心设计原则是"扩展而非重建"，最大化复用 multi_index_timing 的数据/标签/时间切分机制。

### Key Design Decisions

1. **复用优先**：FeatureLoader、LabelGenerator、time_series_cv 全部复用，不重新实现
2. **扩展 ModelTrainer**：通过工厂模式支持多种模型类型（LightGBM、RandomForest、DecisionTree）
3. **扩展 FeatureEvaluator**：新增分层回测能力，复用现有 IC 分析逻辑
4. **YAML 驱动实验**：通过配置文件定义因子组合，无需修改代码

## Architecture

### 复用策略

| 组件 | 复用方式 | 说明 |
|------|---------|------|
| FeatureLoader | 直接复用 | `multi_index_timing/features.py` |
| LabelGenerator | 直接复用 | `multi_index_timing/labels.py` |
| time_series_cv | 直接复用 | `multi_index_timing/model_trainer.py` |
| ModelTrainer | 扩展 | 新增 `ExtendedModelTrainer` 支持多模型 |
| FeatureEvaluator | 扩展 | 新增 `LayeredBacktester` 分层回测 |
| Serializers | 直接复用 | `multi_index_timing/serializers.py` |

### 目录结构

```text
strategy_lab_hky/
├── factor_combination/              # 新增子包
│   ├── __init__.py
│   ├── config_loader.py             # YAML 配置加载与验证
│   ├── extended_trainer.py          # 扩展 ModelTrainer 支持多模型
│   ├── layered_backtest.py          # 分层回测
│   ├── ensemble_builder.py          # R²加权集成
│   └── ic_evaluator.py              # IC/IR 评估（包装现有 ICAnalyzer）
├── configs/
│   └── factor_combination.yaml      # 因子组合配置
└── runners/
    └── run_factor_combination.py    # 实验运行器
```

### 系统架构图

```text
┌─────────────────────────────────────────────────────────────────┐
│                     Config Layer (新建)                          │
│  configs/factor_combination.yaml                                │
│  ┌──────────────────────────────────────────────────────┐      │
│  │ ConfigLoader: 加载 YAML, 验证列存在性, 解析模型类型   │      │
│  └──────────────────────────────────────────────────────┘      │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Data Layer (复用 multi_index_timing)           │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │FeatureLoader │───▶│ PanelBuilder │───▶│LabelGenerator│      │
│  │ (复用)       │    │ (复用)       │    │ (复用)       │      │
│  └──────────────┘    └──────────────┘    └──────────────┘      │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Model Layer (扩展)                             │
│  ┌──────────────────────────────────────────────────────┐      │
│  │ ExtendedModelTrainer                                  │      │
│  │ ├─ model_factory() → LightGBM / RF / DT              │      │
│  │ ├─ time_series_cv() (复用 ModelTrainer)              │      │
│  │ └─ train_combination() → 训练单个因子组合             │      │
│  └──────────────────────────────────────────────────────┘      │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                 Evaluation Layer (扩展)                          │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │ ICEvaluator  │    │LayeredBack-  │    │EnsembleBuilder│     │
│  │ (包装现有)   │    │tester (新建) │    │ (新建)        │     │
│  └──────────────┘    └──────────────┘    └──────────────┘      │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Output Layer (复用)                            │
│  ┌──────────────────────────────────────────────────────┐      │
│  │ outputs/experiments/factor_combination/{run_id}/      │      │
│  │ ├─ ic_summary.csv / ic_summary.json                  │      │
│  │ ├─ layered_daily.csv / layered_cumulative.csv        │      │
│  │ ├─ ensemble_comparison.csv                           │      │
│  │ └─ models/{combo_name}.joblib                        │      │
│  └──────────────────────────────────────────────────────┘      │
└─────────────────────────────────────────────────────────────────┘
```

## Components and Interfaces

### 1. ConfigLoader (新建: `factor_combination/config_loader.py`)

负责加载和验证 YAML 配置文件。

```python
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Literal
from pathlib import Path
import yaml

@dataclass
class CombinationConfig:
    """单个因子组合配置"""
    name: str
    factors: List[str]
    model_type: Literal['lightgbm', 'random_forest', 'decision_tree'] = 'lightgbm'
    hyperparams: Dict = field(default_factory=dict)
    # 可选元数据（从 YAML 的 metadata 字段展开）
    factor_direction: Optional[Literal['momentum', 'contrarian']] = None
    normalize: bool = False
    winsorize: bool = False
    
    # 注意：YAML 中 metadata 是嵌套结构，ConfigLoader.load() 负责展开：
    # metadata:
    #   factor_direction: momentum
    #   normalize: true
    # → CombinationConfig(factor_direction='momentum', normalize=True, ...)

@dataclass
class ExperimentConfig:
    """完整实验配置"""
    combinations: List[CombinationConfig]
    prediction_window: int = 5
    cv_n_splits: int = 5
    cv_strategy: str = 'expanding'
    ic_rolling_window: int = 20
    layered_n_groups: int = 5
    random_seed: int = 2025

class ConfigLoader:
    """YAML 配置加载器"""
    
    def __init__(self, config_path: str):
        self.config_path = Path(config_path)
    
    def load(self) -> ExperimentConfig:
        """加载并解析配置文件"""
        pass
    
    def validate_columns(
        self, 
        config: ExperimentConfig, 
        available_columns: List[str]
    ) -> ExperimentConfig:
        """
        验证因子列存在性
        
        - 移除不存在的列并记录警告
        - 若组合无有效列则抛出 ValueError
        """
        pass
```

### 2. ExtendedModelTrainer (新建: `factor_combination/extended_trainer.py`)

扩展 ModelTrainer 支持多种模型类型。

```python
from typing import Any, Dict, List, Tuple, Optional, Literal
import pandas as pd
import numpy as np

from strategy_lab_hky.multi_index_timing.model_trainer import ModelTrainer

class ExtendedModelTrainer(ModelTrainer):
    """扩展模型训练器 - 支持多种模型类型"""
    
    SUPPORTED_MODELS = {'lightgbm', 'random_forest', 'decision_tree'}
    
    def __init__(self, config: dict, model_type: str = 'lightgbm'):
        super().__init__(config)
        self.model_type = model_type
        self._validate_model_type()
    
    def _validate_model_type(self):
        if self.model_type not in self.SUPPORTED_MODELS:
            raise ValueError(f"Unsupported model type: {self.model_type}")
    
    def _create_model(self, task_type: str = 'regression') -> Any:
        """
        模型工厂方法
        
        Returns:
            BaseMLModel 实例
        """
        # 过滤不适用于当前模型的超参数
        filtered_params = self._filter_hyperparams()
        
        if self.model_type == 'lightgbm':
            from strategy_lab_hky.ml_models import LGBMRegressorModel
            return LGBMRegressorModel(**filtered_params)
        elif self.model_type == 'random_forest':
            from strategy_lab_hky.ml_models import SklearnRFRegressorModel
            return SklearnRFRegressorModel(**filtered_params)
        elif self.model_type == 'decision_tree':
            from strategy_lab_hky.ml_models import SklearnDTRegressorModel
            return SklearnDTRegressorModel(**filtered_params)
    
    def _filter_hyperparams(self) -> Dict:
        """
        过滤不适用于当前模型的超参数
        
        实现策略：通过 inspect.signature(model_cls.__init__) 获取目标模型
        支持的参数列表，过滤掉不在列表中的 key 并记录 warning。
        """
        pass
    
    def train(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        task_type: str = 'regression',
        eval_set: Optional[Tuple[pd.DataFrame, pd.Series]] = None
    ) -> Tuple[Any, Dict[str, float]]:
        """
        训练模型（覆盖父类方法以支持多模型）
        
        复用父类的 time_series_cv 和 _compute_train_metrics
        """
        pass
    
    def train_combination(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        task_type: str = 'regression'
    ) -> Tuple[Any, Dict[str, float], float]:
        """
        训练因子组合并计算 OOS R²
        
        流程：
        1. 使用 time_series_cv() 划分训练/验证折
        2. 对每个 fold：训练模型，在验证集上计算 R²
        3. 聚合所有 fold 的 val R² 得到 OOS R²（简单平均）
        4. 在全量数据上训练最终模型
        
        Returns:
            (final_model, train_metrics, oos_r2)
            - final_model: 全量数据训练的模型
            - train_metrics: 全量数据上的训练指标
            - oos_r2: 基于 time_series_cv 验证集的 OOS R²（用于 Ensemble 权重）
        """
        pass
    
    def get_feature_importance(self, model: Any) -> pd.DataFrame:
        """
        获取特征重要性（统一接口）
        
        所有支持的模型都实现了 feature_importance() 方法
        """
        pass
```

### 3. ICEvaluator (新建: `factor_combination/ic_evaluator.py`)

包装现有 ICAnalyzer，提供简化接口。

```python
from typing import Dict, List, Optional
import pandas as pd
import numpy as np
from scipy import stats

from strategy_lab_hky.analyzers.feature_evaluator import ICAnalyzer

@dataclass
class ICStats:
    """IC 统计结果"""
    ic_mean: float
    ic_std: float
    global_ir: float
    t_stat: float
    p_value: float
    sign_ratio: float
    n_periods: int

class ICEvaluator:
    """
    IC/IR 评估器
    
    与 analyzers/feature_evaluator.py 中 ICAnalyzer 的关系：
    - ICEvaluator 是独立实现，专为 factor_combination 设计
    - 核心逻辑（Spearman 相关、t-test）与 ICAnalyzer 一致
    - 不直接依赖 ICAnalyzer，避免两份逻辑不一致的风险
    - 若需要复用 ICAnalyzer 的某些工具函数，可作为可选依赖引入
    """
    
    def __init__(
        self,
        rolling_window: int = 20,
        ic_threshold: float = 0.02,
        p_threshold: float = 0.10
    ):
        self.rolling_window = rolling_window
        self.ic_threshold = ic_threshold
        self.p_threshold = p_threshold
    
    def compute_cross_sectional_ic(
        self,
        factor_values: pd.Series,  # MultiIndex (trade_date, index_id)
        forward_returns: pd.Series  # 必须与 LabelGenerator 输出一致
    ) -> pd.Series:
        """
        计算横截面 IC 序列
        
        对每个 trade_date，计算所有 index_id 的因子值与收益的 Spearman 相关
        
        数据对齐与 NaN 处理（遵循 Cross-Module Constraints）：
        1. 对 factor_values 与 forward_returns 取 index 交集
        2. 在每个 trade_date 内过滤 NaN（factor 或 return 为 NaN 的样本）
        3. forward_returns 必须来自 LabelGenerator.generate_regression_labels()
        
        Returns:
            pd.Series: index=trade_date, values=IC
        """
        pass
    
    def compute_ic_stats(
        self,
        ic_series: pd.Series
    ) -> ICStats:
        """
        计算 IC 统计量
        
        - IC_mean, IC_std
        - global_IR = IC_mean / IC_std
        - t_stat, p_value (Student t-test)
        - sign_ratio (正 IC 占比)
        """
        pass
    
    def compute_rolling_ir(
        self,
        ic_series: pd.Series,
        window: Optional[int] = None
    ) -> pd.Series:
        """计算滚动 IR"""
        pass
    
    def filter_effective_factors(
        self,
        ic_stats_dict: Dict[str, ICStats]
    ) -> List[str]:
        """筛选有效因子"""
        pass
```

### 4. LayeredBacktester (新建: `factor_combination/layered_backtest.py`)

分层回测组件。

```python
from typing import Dict, Optional
import pandas as pd
import numpy as np
from scipy import stats

@dataclass
class LayeredResult:
    """分层回测结果"""
    daily_returns: pd.DataFrame  # columns = ['layer_1', ..., 'layer_N']
    cumulative_returns: pd.DataFrame
    layer_mean_returns: pd.Series  # 各层平均收益
    monotonicity_corr: float  # 层级与收益的 Spearman 相关
    long_short_return: pd.Series  # 多空收益序列

class LayeredBacktester:
    """分层回测器"""
    
    def __init__(
        self,
        n_groups: int = 5,
        min_samples_per_date: int = 5
    ):
        self.n_groups = n_groups
        self.min_samples_per_date = min_samples_per_date
    
    def run(
        self,
        factor_values: pd.Series,  # MultiIndex (trade_date, index_id)
        forward_returns: pd.Series  # 必须与 LabelGenerator 输出一致
    ) -> LayeredResult:
        """
        执行分层回测
        
        数据对齐与 NaN 处理（遵循 Cross-Module Constraints）：
        1. 对 factor_values 与 forward_returns 取 index 交集
        2. 在每个 trade_date 内过滤 NaN
        3. forward_returns 必须来自 LabelGenerator.generate_regression_labels()
        
        分层逻辑：
        1. 按 trade_date 分组
        2. 每日按因子值降序排序，等分为 N 组
        3. 余数分配：若样本数不能整除 N，余数样本依次分配给前几组
           （类似 np.array_split 的行为，保证各组大小差异最多为 1）
        4. 计算各组等权平均收益
        5. 计算单调性和多空收益
        """
        pass
    
    def _compute_daily_layer_returns(
        self,
        factor_values: pd.Series,
        forward_returns: pd.Series
    ) -> pd.DataFrame:
        """计算每日各层收益"""
        pass
    
    def _compute_monotonicity(
        self,
        layer_mean_returns: pd.Series
    ) -> float:
        """
        计算单调性
        
        Spearman(layer_rank, layer_mean_return)
        """
        pass
```

### 5. EnsembleBuilder (新建: `factor_combination/ensemble_builder.py`)

R²加权集成组件。

```python
from typing import Dict, List, Tuple, Optional
import pandas as pd
import numpy as np

@dataclass
class EnsembleResult:
    """集成结果"""
    weights: Dict[str, float]  # {combo_name: weight}
    individual_r2: Dict[str, float]  # {combo_name: oos_r2}
    ensemble_predictions: pd.Series
    ensemble_r2: float

class EnsembleBuilder:
    """R²加权集成构建器"""
    
    def __init__(self):
        self.combination_results: Dict[str, Tuple[pd.Series, float]] = {}
    
    def add_combination(
        self,
        name: str,
        predictions: pd.Series,
        oos_r2: float
    ):
        """添加单个组合的预测结果和 OOS R²"""
        self.combination_results[name] = (predictions, oos_r2)
    
    def compute_weights(self) -> Dict[str, float]:
        """
        计算集成权重
        
        weight_i = max(R²_i, 0) / sum(max(R², 0))
        
        若所有 R² <= 0，则选择最高 R² 的组合，权重为 1.0
        """
        pass
    
    def build_ensemble(self) -> EnsembleResult:
        """
        构建集成预测
        
        ensemble_pred = sum(weight_i * pred_i)
        
        索引对齐要求：
        - 所有组合的 predictions 必须具有相同的 MultiIndex (trade_date, index_id)
        - 若索引不完全一致，取交集后计算加权和
        - 调用方应确保传入前已完成对齐，避免隐式 NaN 导致有效样本不一致
        """
        pass
```

## Data Models

### Config Schema (factor_combination.yaml)

```yaml
# 实验配置
experiment:
  prediction_window: 5
  cv_n_splits: 5
  cv_strategy: expanding
  random_seed: 2025

# IC 评估配置
ic_evaluation:
  rolling_window: 20
  ic_threshold: 0.02
  p_threshold: 0.10

# 分层回测配置
layered_backtest:
  n_groups: 5
  min_samples_per_date: 5

# 因子组合定义
combinations:
  - name: momentum_combo
    factors:
      - momentum_14
      - slope_r2_10
      - rsi_14
    model_type: random_forest
    hyperparams:
      n_estimators: 100
      max_depth: 10
    metadata:
      factor_direction: momentum
      normalize: true
      winsorize: true

  - name: volatility_combo
    factors:
      - volatility_10
      - atr_14
      - bollinger_width
    model_type: lightgbm
    hyperparams:
      num_leaves: 31
      learning_rate: 0.05

  - name: value_combo
    factors:
      - pe_ratio
      - pb_ratio
      - dividend_yield
    model_type: decision_tree
    hyperparams:
      max_depth: 5
```

### Output Schema

```text
outputs/experiments/factor_combination/{run_id}/
├── config.yaml                    # 实验配置副本
├── ic_summary.csv                 # IC 统计汇总
├── ic_summary.json                # IC 统计 JSON 格式
├── layered_daily.csv              # 分层每日收益
├── layered_cumulative.csv         # 分层累计收益
├── ensemble_comparison.csv        # 集成对比表
└── models/
    ├── momentum_combo.joblib      # 模型文件
    ├── volatility_combo.joblib
    └── value_combo.joblib
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Config Loading and Validation

*For any* valid YAML configuration file with N named combinations, the ConfigLoader SHALL parse all N combinations with their names, factors, model_type, and optional metadata preserved. Invalid columns SHALL be filtered with warnings, and combinations with zero valid columns SHALL raise ValueError.

**Validates: Requirements 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7**

### Property 2: Model Factory Correctness

*For any* model_type in {'lightgbm', 'random_forest', 'decision_tree'}, the ExtendedModelTrainer SHALL instantiate the correct model class (LGBMRegressorModel, SklearnRFRegressorModel, SklearnDTRegressorModel respectively), and all models SHALL provide unified fit/predict/feature_importance interface.

**Validates: Requirements 2.1, 2.2, 2.3, 2.7**

### Property 3: Time-Series CV Reuse

*For any* model type, the ExtendedModelTrainer SHALL use the same time_series_cv method from ModelTrainer, ensuring temporal ordering (all train dates < all val dates) and same-date-same-fold constraint.

**Validates: Requirements 2.4**

### Property 4: Hyperparameter Filtering

*For any* hyperparameter dictionary containing keys not recognized by the target model, the ExtendedModelTrainer SHALL ignore those keys without raising errors and log a warning.

**Validates: Requirements 2.5**

### Property 5: Feature Importance Consistency

*For any* trained model of supported type, the get_feature_importance method SHALL return a DataFrame with 'feature' and 'importance' columns sorted by importance descending, or empty DataFrame if unavailable.

**Validates: Requirements 2.6**

### Property 6: Cross-Sectional IC Computation

*For any* factor values and forward returns with MultiIndex (trade_date, index_id), the ICEvaluator SHALL compute Spearman correlation per trade_date across all index_id, using forward returns identical to LabelGenerator's regression labels.

**Validates: Requirements 3.1, 3.2**

### Property 7: IC Statistics Completeness

*For any* IC series, the computed statistics SHALL include IC_mean, IC_std, global_IR (= IC_mean/IC_std), t_stat, p_value (Student t-test), and sign_ratio (proportion of positive IC days).

**Validates: Requirements 3.4, 3.6, 3.7**

### Property 8: Rolling IC/IR Computation

*For any* IC series and rolling window W, the rolling IR SHALL be computed as rolling_mean(IC, W) / rolling_std(IC, W) for each window.

**Validates: Requirements 3.3, 3.5**

### Property 9: Layered Backtest Grouping

*For any* factor values and N groups, the LayeredBacktester SHALL sort samples by factor value per trade_date and divide into N equal groups (with remainder distributed to last groups). Dates with fewer than min_samples_per_date valid samples SHALL be skipped.

**Validates: Requirements 4.1, 4.3**

### Property 10: Layered Return Computation

*For any* layered grouping, the group return SHALL be the equal-weighted mean of forward returns (identical to LabelGenerator's regression labels) for samples in that group.

**Validates: Requirements 4.2, 4.4**

### Property 11: Layered Output Completeness

*For any* layered backtest result, the output SHALL include daily returns and cumulative returns for each layer, plus monotonicity correlation (Spearman between layer rank and layer mean return) and long-short return (top layer minus bottom layer).

**Validates: Requirements 4.5, 4.6, 4.7**

### Property 12: Ensemble Weight Computation

*For any* set of combinations with OOS R² scores, the ensemble weight SHALL be computed as max(R²_i, 0) / sum(max(R², 0)). Combinations with negative R² SHALL have weight zero. If all R² <= 0, the combination with highest R² SHALL have weight 1.0.

**Validates: Requirements 5.1, 5.2, 5.4, 5.5**

### Property 13: Ensemble Prediction

*For any* set of weighted predictions, the ensemble prediction SHALL equal the weighted sum of individual predictions.

**Validates: Requirements 5.3**

### Property 14: Ensemble Output Completeness

*For any* ensemble result, the output SHALL include individual combination metrics, weights, and ensemble performance metrics.

**Validates: Requirements 5.6**

## Error Handling

### Config Layer Errors

- **InvalidConfigError**: YAML 格式错误或缺少必需字段
- **EmptyCombinationError**: 因子组合过滤后无有效列
- **UnsupportedModelError**: 不支持的模型类型

### Model Layer Errors

- **TrainingError**: 模型训练失败（如特征全为 NaN）
- **HyperparamWarning**: 超参数包含不识别的键（警告，不中断）

### Evaluation Layer Errors

- **InsufficientDataError**: 数据量不足以计算 IC 或分层
- **NoValidDatesError**: 所有日期样本数不足，无法分层

## Testing Strategy

### Property-Based Testing Framework

本项目使用 **Hypothesis** 作为属性测试框架，配置每个属性测试运行至少 100 次迭代。

### Unit Tests

- 测试 ConfigLoader 的 YAML 解析和验证
- 测试 ExtendedModelTrainer 的模型工厂
- 测试 ICEvaluator 的统计计算
- 测试 LayeredBacktester 的分组逻辑
- 测试 EnsembleBuilder 的权重计算

### Property-Based Tests

每个正确性属性对应一个属性测试，使用 Hypothesis 生成随机输入：

1. **数据生成策略**：
   - 生成随机因子值（MultiIndex 结构）
   - 生成随机收益序列
   - 生成随机配置文件

2. **测试标注格式**：
   每个属性测试必须包含注释：
   ```python
   # **Feature: factor-combination-lab, Property {N}: {property_text}**
   ```

3. **关键属性测试**：
   - Property 3 (Time-Series CV Reuse): 验证 CV 复用正确性
   - Property 6 (Cross-Sectional IC): 验证 IC 计算使用正确的收益数据
   - Property 12 (Ensemble Weight): 验证权重计算公式正确性

### Integration Tests

- 端到端测试：从配置加载到报告生成的完整流程
- 复用验证：确认正确调用 multi_index_timing 组件
