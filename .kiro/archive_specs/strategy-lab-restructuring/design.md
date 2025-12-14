# Design Document: Strategy Lab HKY 适度重构

## Overview

本设计文档定义 `strategy_lab_hky` 的重构方案，通过建立清晰的分层架构、统一的接口规范和模块化的组织方式，解决当前的混乱问题。

### Key Design Decisions

1. **7 层分层架构**：Core → Data → Model → Validation → Analysis → Experiment → Runner，每层职责明确
2. **适配器模式**：新增模块通过适配器复用现有功能，而不是修改原有接口
3. **工厂模式**：统一的工厂类用于创建训练器、评估器、运行器等
4. **模板方法模式**：BaseRunner、BaseTrainer 等基类定义流程框架，具体实现由子类完成
5. **配置驱动**：所有配置通过统一的 ConfigManager 加载和验证
6. **显式导出**：各层的 `__init__.py` 仅导出公共接口，避免通配符导入

## Architecture

### 7 层分层架构

```
┌─────────────────────────────────────────────────────────────────┐
│                    Layer 7: Runner Layer                         │
│  run_single, run_batch, run_multi_index_timing, run_factor_...  │
│  (编排各层组件，提供命令行和编程接口)                             │
└─────────────────────────────────────────────────────────────────┘
                                │
┌─────────────────────────────────────────────────────────────────┐
│                  Layer 6: Experiment Layer                       │
│  multi_index_timing/, factor_combination/                       │
│  (专项实验，复用下层组件)                                        │
└─────────────────────────────────────────────────────────────────┘
                                │
┌─────────────────────────────────────────────────────────────────┐
│                   Layer 5: Analysis Layer                        │
│  analyzers/ (performance, attribution, feature_evaluator)       │
│  (性能分析、归因分析、特征评估)                                  │
└─────────────────────────────────────────────────────────────────┘
                                │
┌─────────────────────────────────────────────────────────────────┐
│                 Layer 4: Validation Layer                        │
│  validation/ (metrics, validators, walk_forward, significance)  │
│  (指标计算、统计检验、回测验证)                                  │
└─────────────────────────────────────────────────────────────────┘
                                │
┌─────────────────────────────────────────────────────────────────┐
│                    Layer 3: Model Layer                          │
│  ml_models/ (base, lgbm, sklearn_tree, model_manager)           │
│  (ML 模型、模型管理、模型训练)                                   │
└─────────────────────────────────────────────────────────────────┘
                                │
┌─────────────────────────────────────────────────────────────────┐
│                    Layer 2: Data Layer                           │
│  data/ (feature_loader, feature_builder, data_adapter)          │
│  (特征加载、特征构建、数据对齐)                                  │
└─────────────────────────────────────────────────────────────────┘
                                │
┌─────────────────────────────────────────────────────────────────┐
│                    Layer 1: Core Layer                           │
│  core/ (config, logging, randomness, indicator_registry)        │
│  (配置、日志、随机数、指标注册等基础设施)                        │
└─────────────────────────────────────────────────────────────────┘
```

### 目录结构重构方案

**当前结构（混乱）**：
```
strategy_lab_hky/
├── core/                    # 核心层
├── data_infra/              # 数据基础设施（外部）
├── features/                # 特征层（混乱）
├── ml_models/               # 模型层
├── ml_pipeline/             # 管道（混乱）
├── validation/              # 验证层
├── analyzers/               # 分析层
├── components/              # 组件（混乱）
├── strategies/              # 策略（混乱）
├── ensemble/                # 集成（混乱）
├── optimizers/              # 优化器（混乱）
├── multi_index_timing/      # 实验模块 1
├── factor_combination/      # 实验模块 2
├── runners/                 # 运行器（混乱）
├── scripts/                 # 脚本（混乱）
├── dashboard/               # 仪表盘
├── examples/                # 示例
└── tests/                   # 测试（混乱）
```

**重构后结构（清晰）**：
```
strategy_lab_hky/
├── core/                    # Layer 1: 核心层
│   ├── __init__.py
│   ├── config_manager.py    # 统一配置管理
│   ├── logging.py
│   ├── randomness.py
│   ├── indicator_registry.py
│   ├── bootstrap.py
│   ├── experiment_tracker.py
│   └── global_config.py
│
├── data/                    # Layer 2: 数据层（重命名 features → data）
│   ├── __init__.py
│   ├── feature_loader.py    # 特征加载
│   ├── feature_builder.py   # 特征构建
│   ├── feature_store.py     # 特征存储
│   ├── data_adapter.py      # 数据适配
│   ├── transforms.py        # 数据转换
│   └── db_kdata_loader.py   # K 线数据加载
│
├── model/                   # Layer 3: 模型层（重命名 ml_models → model）
│   ├── __init__.py
│   ├── base.py              # 基类
│   ├── base_trainer.py      # 统一训练器基类（新建）
│   ├── trainer_factory.py   # 训练器工厂（新建）
│   ├── lgbm.py
│   ├── sklearn_tree.py
│   ├── autogluon_tabular.py
│   ├── model_manager.py
│   └── serializers.py       # 序列化（新建）
│
├── validation/              # Layer 4: 验证层
│   ├── __init__.py
│   ├── metrics_calculator.py # 统一指标计算（新建）
│   ├── validators.py
│   ├── walk_forward.py
│   ├── significance.py
│   ├── time_series_cv.py    # 时间序列 CV（新建）
│   └── report.py
│
├── analysis/                # Layer 5: 分析层（重命名 analyzers → analysis）
│   ├── __init__.py
│   ├── performance.py
│   ├── attribution.py
│   ├── feature_evaluator.py
│   ├── economic_metrics.py  # 经济指标（新建）
│   └── ic_analyzer.py       # IC 分析（新建）
│
├── experiment/              # Layer 6: 实验层（新建）
│   ├── __init__.py
│   ├── multi_index_timing/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── pipeline.py      # 统一管道接口（新建）
│   │   ├── features.py
│   │   ├── labels.py
│   │   ├── model_trainer.py
│   │   ├── evaluator.py
│   │   ├── serializers.py
│   │   └── README.md
│   │
│   └── factor_combination/
│       ├── __init__.py
│       ├── config.py
│       ├── pipeline.py      # 统一管道接口（新建）
│       ├── config_loader.py
│       ├── extended_trainer.py
│       ├── layered_backtest.py
│       ├── ensemble_builder.py
│       ├── ic_evaluator.py
│       └── README.md
│
├── runner/                  # Layer 7: 运行器层（重命名 runners → runner）
│   ├── __init__.py
│   ├── base_runner.py       # 基类（新建）
│   ├── runner_factory.py    # 工厂（新建）
│   ├── run_single.py
│   ├── run_batch.py
│   ├── run_robustness.py
│   ├── run_multi_index_timing.py
│   ├── run_factor_combination.py
│   └── run_comparison.py    # 对比运行器（新建）
│
├── components/              # 回测框架组件（保留，但明确其角色）
│   ├── __init__.py
│   ├── signals/
│   ├── conditions/
│   ├── environments/
│   ├── money_managers/
│   ├── risk/
│   ├── stoploss/
│   └── layers.py
│
├── strategies/              # 策略实现（保留，但明确其角色）
│   ├── __init__.py
│   ├── config_loader.py
│   ├── timing_strategy.py
│   └── ...
│
├── configs/                 # 配置文件（重新组织）
│   ├── global.yaml          # 全局配置
│   ├── multi_index_timing/
│   │   ├── config.yaml
│   │   └── README.md
│   ├── factor_combination/
│   │   ├── config.yaml
│   │   └── README.md
│   └── ...
│
├── tests/                   # 测试（重新组织）
│   ├── __init__.py
│   ├── test_core/
│   ├── test_data/
│   ├── test_model/
│   ├── test_validation/
│   ├── test_analysis/
│   ├── test_experiment/
│   │   ├── test_multi_index_timing/
│   │   └── test_factor_combination/
│   ├── test_runner/
│   ├── fixtures/
│   └── conftest.py
│
├── docs/                    # 文档（新增）
│   ├── ARCHITECTURE.md      # 架构文档
│   ├── LAYERS.md            # 各层说明
│   ├── API_REFERENCE.md     # API 参考
│   ├── experiments/
│   │   ├── multi_index_timing.md
│   │   └── factor_combination.md
│   └── ...
│
├── examples/                # 示例（重新组织）
│   ├── data_layer/
│   ├── model_layer/
│   ├── validation_layer/
│   ├── analysis_layer/
│   ├── experiment_layer/
│   └── runner_layer/
│
├── scripts/                 # 脚本（保留，但明确其角色）
│   ├── __init__.py
│   ├── data_pipeline.py
│   ├── train_timing_model.py
│   └── ...
│
├── dashboard/               # 仪表盘（保留）
│   ├── __init__.py
│   └── app.py
│
├── ensemble/                # 集成（保留，但明确其角色）
│   ├── __init__.py
│   ├── portfolio.py
│   └── regime.py
│
├── optimizers/              # 优化器（保留，但明确其角色）
│   ├── __init__.py
│   ├── base.py
│   ├── bayesian_opt.py
│   └── grid_search.py
│
├── signal_service/          # 信号服务（保留）
│   ├── __init__.py
│   ├── alert.py
│   └── daily_signal.py
│
├── __init__.py              # 主模块入口（重新设计）
├── .gitignore
└── README.md
```

### 关键设计模式

#### 1. 统一的配置管理（ConfigManager）

```python
# core/config_manager.py
class ConfigManager:
    """统一配置管理器"""
    
    @staticmethod
    def load_config(config_path: str, config_type: str = 'yaml') -> dict:
        """加载配置文件"""
        pass
    
    @staticmethod
    def validate_config(config: dict, schema: dict) -> dict:
        """验证配置"""
        pass
    
    @staticmethod
    def merge_configs(base: dict, override: dict) -> dict:
        """合并配置（override 优先级更高）"""
        pass
```

#### 2. 统一的训练器基类（BaseTrainer）

```python
# model/base_trainer.py
from abc import ABC, abstractmethod
from dataclasses import dataclass

@dataclass
class TrainResult:
    """训练结果"""
    model: Any
    metrics: Dict[str, float]
    feature_importance: pd.DataFrame
    cv_scores: List[float]

class BaseTrainer(ABC):
    """统一训练器基类"""
    
    def __init__(self, config: dict):
        self.config = config
    
    @abstractmethod
    def train(self, X: pd.DataFrame, y: pd.Series) -> TrainResult:
        """训练模型"""
        pass
    
    @abstractmethod
    def predict(self, model: Any, X: pd.DataFrame) -> np.ndarray:
        """预测"""
        pass
    
    def time_series_cv(self, X: pd.DataFrame, y: pd.Series, n_splits: int = 5):
        """时间序列交叉验证（复用 validation/time_series_cv.py）"""
        pass
```

#### 3. 训练器工厂（TrainerFactory）

```python
# model/trainer_factory.py
from typing import Type

class TrainerFactory:
    """训练器工厂"""
    
    # 注意：实际实现时，_trainers 应存放类对象而非字符串
    # 示例伪代码如下；真实实现可采用：
    # 1. 直接导入类对象：from .lgbm import LGBMTrainer
    # 2. 或通过 getattr + 模块导入动态加载
    _trainers: Dict[str, Type[BaseTrainer]] = {}
    
    @classmethod
    def register(cls, model_type: str, trainer_class: Type[BaseTrainer]):
        """注册训练器类"""
        cls._trainers[model_type] = trainer_class
    
    @classmethod
    def create_trainer(cls, model_type: str, config: dict) -> BaseTrainer:
        """创建训练器"""
        if model_type not in cls._trainers:
            raise ValueError(f"Unsupported model type: {model_type}")
        trainer_class = cls._trainers[model_type]
        return trainer_class(config)

# 初始化时注册所有支持的训练器
# 在 __init__.py 中执行：
# from .lgbm import LGBMTrainer
# from .sklearn_tree import RFTrainer, DTTrainer
# TrainerFactory.register('lightgbm', LGBMTrainer)
# TrainerFactory.register('random_forest', RFTrainer)
# TrainerFactory.register('decision_tree', DTTrainer)
```

#### 4. 统一的指标计算（MetricsCalculator）

```python
# validation/metrics_calculator.py
from dataclasses import dataclass

@dataclass
class RegressionMetrics:
    r2: float
    mse: float
    mae: float
    directional_accuracy: float

@dataclass
class ClassificationMetrics:
    accuracy: float
    auc: float
    precision: float
    recall: float
    f1: float

class MetricsCalculator:
    """统一指标计算器"""
    
    @staticmethod
    def compute_regression_metrics(y_true, y_pred) -> RegressionMetrics:
        """计算回归指标"""
        pass
    
    @staticmethod
    def compute_classification_metrics(y_true, y_pred, y_prob=None) -> ClassificationMetrics:
        """计算分类指标"""
        pass
```

#### 5. 统一的运行器基类（BaseRunner）

```python
# runner/base_runner.py
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum

class RunStatus(Enum):
    SUCCESS = "success"
    FAILED = "failed"
    PARTIAL = "partial"

@dataclass
class RunResult:
    """运行结果"""
    status: RunStatus
    metrics: Dict[str, Any]
    output_path: str
    error_message: Optional[str] = None

class BaseRunner(ABC):
    """统一运行器基类"""
    
    def __init__(self, config: Union[str, dict]):
        """
        初始化运行器
        
        Args:
            config: 配置路径（str）或已解析的配置字典（dict）
                   - 若为 str，则视为配置文件路径，由 _load_config() 加载
                   - 若为 dict，则直接使用
        """
        self.config = config
    
    @abstractmethod
    def run(self) -> RunResult:
        """执行运行"""
        pass
    
    def _load_config(self) -> dict:
        """
        加载配置（模板方法）
        
        支持两种输入：
        - self.config 为 str：视为路径，通过 ConfigManager.load_config() 加载
        - self.config 为 dict：直接返回
        """
        if isinstance(self.config, str):
            return ConfigManager.load_config(self.config)
        elif isinstance(self.config, dict):
            return self.config
        else:
            raise TypeError(f"config must be str or dict, got {type(self.config)}")
    
    def _save_results(self, results: dict, output_path: str):
        """保存结果（模板方法）"""
        pass
```

#### 6. 运行器工厂（RunnerFactory）

```python
# runner/runner_factory.py
from typing import Type

class RunnerFactory:
    """运行器工厂"""
    
    # 注意：实际实现时，_runners 应存放类对象而非字符串
    # 采用注册模式，避免循环导入
    _runners: Dict[str, Type[BaseRunner]] = {}
    
    @classmethod
    def register(cls, runner_type: str, runner_class: Type[BaseRunner]):
        """注册运行器类"""
        cls._runners[runner_type] = runner_class
    
    @classmethod
    def create_runner(cls, runner_type: str, config: dict) -> BaseRunner:
        """创建运行器"""
        if runner_type not in cls._runners:
            raise ValueError(f"Unsupported runner type: {runner_type}")
        runner_class = cls._runners[runner_type]
        return runner_class(config)

# 初始化时注册所有支持的运行器
# 在 __init__.py 中执行：
# from .run_single import SingleRunner
# from .run_batch import BatchRunner
# from .run_multi_index_timing import MultiIndexTimingRunner
# RunnerFactory.register('single', SingleRunner)
# RunnerFactory.register('batch', BatchRunner)
# RunnerFactory.register('multi_index_timing', MultiIndexTimingRunner)
```

#### 7. 统一的管道接口（Pipeline）

```python
# experiment/base_pipeline.py
from abc import ABC, abstractmethod

class BasePipeline(ABC):
    """实验管道基类"""
    
    def __init__(self, config: dict):
        self.config = config
    
    @abstractmethod
    def run(self) -> Dict[str, Any]:
        """执行管道"""
        pass
    
    def _load_data(self):
        """加载数据"""
        pass
    
    def _train_model(self):
        """训练模型"""
        pass
    
    def _evaluate(self):
        """评估"""
        pass
    
    def _save_results(self):
        """保存结果"""
        pass
```

### 模块间依赖关系

```
Runner Layer
    ↓
Experiment Layer (multi_index_timing, factor_combination)
    ↓
Analysis Layer (performance, attribution, feature_evaluator)
    ↓
Validation Layer (metrics, validators, walk_forward)
    ↓
Model Layer (trainers, model_manager)
    ↓
Data Layer (feature_loader, feature_builder)
    ↓
Core Layer (config, logging, randomness)
```

**关键约束**：
- 上层可以依赖下层，下层不能依赖上层
- 同层模块之间可以相互依赖，但应避免循环依赖
- 跨层依赖必须通过适配器或外观模式进行

## Components and Interfaces

### Layer 1: Core Layer

**职责**：提供基础设施和工具函数

**公共接口**：
- `ConfigManager.load_config()`
- `ConfigManager.validate_config()`
- `get_logger()`
- `set_random_seed()`
- `IndicatorRegistry.register()`

### Layer 2: Data Layer

**职责**：特征加载、特征构建、数据对齐

**公共接口**：
- `FeatureLoader.load_features()`
- `FeatureBuilder.build_features()`
- `DataAdapter.align_data()`

### Layer 3: Model Layer

**职责**：ML 模型、模型训练、模型管理

**公共接口**：
- `TrainerFactory.create_trainer()`
- `BaseTrainer.train()`
- `ModelManager.save_model()`
- `ModelManager.load_model()`

### Layer 4: Validation Layer

**职责**：指标计算、统计检验、回测验证

**公共接口**：
- `MetricsCalculator.compute_regression_metrics()`
- `MetricsCalculator.compute_classification_metrics()`
- `TimeSeriesCV.split()`
- `SignificanceTest.run()`

### Layer 5: Analysis Layer

**职责**：性能分析、归因分析、特征评估

**公共接口**：
- `PerformanceAnalyzer.analyze()`
- `AttributionAnalyzer.analyze()`
- `FeatureEvaluator.evaluate()`

### Layer 6: Experiment Layer

**职责**：专项实验（multi_index_timing、factor_combination）

**公共接口**：
- `MultiIndexTimingPipeline.run()`
- `FactorCombinationPipeline.run()`

### Layer 7: Runner Layer

**职责**：编排各层组件，提供命令行和编程接口

**公共接口**：
- `RunnerFactory.create_runner()`
- `BaseRunner.run()`

## Data Models

### ConfigSchema

```yaml
# 全局配置
global:
  random_seed: 2025
  log_level: INFO
  output_dir: outputs/

# 数据配置
data:
  feature_loader:
    missing_col_threshold: 0.3
    missing_row_threshold: 0.5
  
# 模型配置
model:
  default_type: lightgbm
  hyperparams:
    lightgbm:
      num_leaves: 31
      learning_rate: 0.05

# 验证配置
validation:
  cv_strategy: expanding
  n_splits: 5
  
# 分析配置
analysis:
  performance:
    benchmark: buy_and_hold
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Layer Dependency Acyclicity
*For any* two layers L_i and L_j where i < j, modules in layer L_j SHALL NOT import from layer L_i, ensuring a strict acyclic dependency graph.
**Validates: Requirements 1.2**

### Property 2: Config Loading Consistency
*For any* configuration file, loading it through ConfigManager SHALL produce identical results across multiple invocations, and invalid configurations SHALL raise ConfigValidationError with clear error messages.
**Validates: Requirements 2.1, 2.2**

### Property 3: Trainer Interface Uniformity
*For any* trainer created through TrainerFactory, calling `train(X, y)` SHALL return a TrainResult object with consistent fields (model, metrics, feature_importance, cv_scores).
**Validates: Requirements 3.1, 3.2**

### Property 4: Metrics Calculation Consistency
*For any* (y_true, y_pred) pair, computing metrics through MetricsCalculator SHALL produce identical results across multiple invocations and match standard implementations (sklearn, etc.).
**Validates: Requirements 4.1, 4.2**

### Property 5: Runner Result Uniformity
*For any* runner created through RunnerFactory, calling `run()` SHALL return a RunResult object with consistent fields (status, metrics, output_path, error_message).
**Validates: Requirements 6.1, 6.2**

### Property 6: Module Encapsulation
*For any* module, its `__init__.py` SHALL only export public interfaces, and importing from internal modules (e.g., `from module._internal import X`) SHALL be discouraged through documentation.
**Validates: Requirements 1.3**

### Property 7: Test Organization Correspondence
*For any* module in the source tree, there SHALL be a corresponding test module in `tests/` with the same relative path structure.
**Validates: Requirements 7.1, 7.3**

## Implementation Notes

### 工厂模式实现细节

**TrainerFactory 和 RunnerFactory 的实现建议**：

1. **避免字符串映射**：不要使用 `_trainers = {'lightgbm': 'LGBMTrainer'}` 这样的字符串映射
2. **使用类对象**：直接存放类对象 `_trainers: Dict[str, Type[BaseTrainer]] = {}`
3. **注册模式**：提供 `register()` 方法，在 `__init__.py` 中初始化时注册所有支持的类
4. **避免循环导入**：通过注册模式可以避免在工厂类中直接导入所有实现类

### BaseRunner 的配置参数

**self.config 的语义**：

1. **支持两种输入**：
   - `str`：视为配置文件路径，由 `_load_config()` 通过 `ConfigManager.load_config()` 加载
   - `dict`：已解析的配置字典，直接使用

2. **类型标注**：使用 `Union[str, dict]` 明确表示支持两种类型

3. **实现建议**：在 `_load_config()` 中检查类型，根据不同类型采取不同处理

### 目录清理策略

**删除过时目录时的操作**：

1. **保留 facade 文件**：仅保留 `__init__.py` 文件作为向后兼容 facade
2. **删除实现文件**：删除或归档所有历史实现文件（如 `feature_loader.py` 等）
3. **更新 facade 导入**：确保 facade 中的导入指向新位置

### CLI 调用路径

**支持新旧两种调用方式**：

1. **新方式**（推荐）：`python -m strategy_lab_hky.runner.run_single`
2. **旧方式**（兼容）：`python -m strategy_lab_hky.runners.run_single`（通过 facade）
3. **文档建议**：在文档中推荐使用新的调用形式，标记旧方式为 deprecated

## Error Handling

### Core Layer Errors
- **ConfigValidationError**: 配置验证失败
- **ConfigNotFoundError**: 配置文件不存在

### Data Layer Errors
- **FeatureLoadError**: 特征加载失败
- **DataAlignmentError**: 数据对齐失败

### Model Layer Errors
- **TrainerCreationError**: 训练器创建失败
- **TrainingError**: 模型训练失败

### Validation Layer Errors
- **MetricsComputationError**: 指标计算失败
- **CVError**: 交叉验证失败

### Runner Layer Errors
- **RunnerCreationError**: 运行器创建失败
- **RunError**: 运行执行失败

## Testing Strategy

### Unit Tests
- 每个模块对应一个测试文件
- 测试公共接口和关键内部函数
- 测试错误处理路径

### Integration Tests
- 测试层间的集成（如 Data → Model → Validation）
- 测试完整的运行流程

### Property-Based Tests
- 使用 Hypothesis 生成随机输入
- 验证关键属性（如 Layer Dependency Acyclicity）

