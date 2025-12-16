# 策略实验室API

<cite>
**本文档引用的文件**
- [config_manager.py](file://src/quantlab/strategy_lab/core/config_manager.py)
- [feature_builder.py](file://src/quantlab/strategy_lab/data/feature_builder.py)
- [model_manager.py](file://src/quantlab/strategy_lab/model/model_manager.py)
- [metrics_calculator.py](file://src/quantlab/strategy_lab/validation/metrics_calculator.py)
- [experiment_tracker.py](file://src/quantlab/strategy_lab/core/experiment_tracker.py)
- [runner_factory.py](file://src/quantlab/strategy_lab/runner/runner_factory.py)
- [__init__.py](file://src/quantlab/strategy_lab/__init__.py)
- [core/__init__.py](file://src/quantlab/strategy_lab/core/__init__.py)
- [data/__init__.py](file://src/quantlab/strategy_lab/data/__init__.py)
- [model/__init__.py](file://src/quantlab/strategy_lab/model/__init__.py)
- [validation/__init__.py](file://src/quantlab/strategy_lab/validation/__init__.py)
- [experiment/__init__.py](file://src/quantlab/strategy_lab/experiment/__init__.py)
- [runner/__init__.py](file://src/quantlab/strategy_lab/runner/__init__.py)
- [example_feature_builder.py](file://src/quantlab/strategy_lab/examples/data_layer/example_feature_builder.py)
- [example_trainer_factory.py](file://src/quantlab/strategy_lab/examples/model_layer/example_trainer_factory.py)
- [example_runner_factory.py](file://src/quantlab/strategy_lab/examples/runner_layer/example_runner_factory.py)
</cite>

## 目录
1. [简介](#简介)
2. [分层架构概述](#分层架构概述)
3. [核心层](#核心层)
4. [数据层](#数据层)
5. [模型层](#模型层)
6. [验证层](#验证层)
7. [分析层](#分析层)
8. [实验层](#实验层)
9. [运行层](#运行层)
10. [各层调用关系与数据流](#各层调用关系与数据流)
11. [端到端调用示例](#端到端调用示例)
12. [实验性API说明](#实验性api说明)
13. [导入模式](#导入模式)

## 简介
策略实验室（strategy_lab）是一个基于七层分层架构的量化策略开发与测试平台。该平台旨在提供一个统一、模块化且可扩展的框架，用于从数据处理、特征工程、模型训练到回测验证的完整量化研究流程。本API文档详细介绍了各层的关键接口、调用关系和使用模式，为开发者提供全面的参考。

**Section sources**
- [__init__.py](file://src/quantlab/strategy_lab/__init__.py#L3-L27)

## 分层架构概述
策略实验室采用清晰的七层分层架构，每一层都有明确的职责和接口，确保了系统的模块化和可维护性。

```mermaid
graph TD
subgraph "Layer 7: 运行层 (Runner Layer)"
Runner[RunnerFactory<br>BaseRunner]
end
subgraph "Layer 6: 实验层 (Experiment Layer)"
Experiment[BasePipeline<br>MultiIndexTimingPipeline<br>FactorCombinationPipeline]
end
subgraph "Layer 5: 分析层 (Analysis Layer)"
Analysis[PerformanceMetrics<br>ICAnalyzer<br>EconomicMetricsCalculator]
end
subgraph "Layer 4: 验证层 (Validation Layer)"
Validation[MetricsCalculator<br>TimeSeriesCV<br>SignificanceTest]
end
subgraph "Layer 3: 模型层 (Model Layer)"
Model[BaseMLModel<br>TrainerFactory<br>ModelManager]
end
subgraph "Layer 2: 数据层 (Data Layer)"
Data[FeatureBuilder<br>DataAligner<br>DbKDataLoader]
end
subgraph "Layer 1: 核心层 (Core Layer)"
Core[ConfigManager<br>ExperimentTracker<br>get_logger]
end
Runner --> Experiment
Experiment --> Analysis
Experiment --> Validation
Experiment --> Model
Experiment --> Data
Experiment --> Core
Analysis --> Model
Analysis --> Data
Analysis --> Core
Validation --> Model
Validation --> Data
Validation --> Core
Model --> Data
Model --> Core
Data --> Core
```

**Diagram sources**
- [__init__.py](file://src/quantlab/strategy_lab/__init__.py#L7-L26)

## 核心层
核心层提供整个系统的基础服务，包括配置管理、日志记录和实验追踪。

### ConfigManager
`ConfigManager` 是统一的配置管理器，用于加载、验证和合并配置文件。它支持 YAML 和 Python 两种配置格式。

**接口方法：**
- `load_config(config_path, config_type='auto')`: 从指定路径加载配置文件。
- `validate_config(config, schema)`: 根据提供的 schema 验证配置。
- `merge_configs(base, override, deep=True)`: 合并两个配置字典，`override` 的值优先级更高。
- `load_strategy_config(config_name)`: 便捷方法，用于从 `configs/strategy/` 目录加载策略配置。
- `load_data_schema()`: 便捷方法，用于加载数据模式配置。

**Section sources**
- [config_manager.py](file://src/quantlab/strategy_lab/core/config_manager.py#L42-L530)

### ExperimentTracker
`ExperimentTracker` 用于轻量级地记录和管理机器学习实验的元数据，支持实验的创建、更新、查询和比较。

**接口方法：**
- `create_experiment(name, config, ...)`: 创建一个新的实验记录。
- `update_experiment(experiment_id, **kwargs)`: 更新指定实验的字段。
- `log_metrics(experiment_id, train_metrics, validation_metrics, backtest_metrics)`: 记录训练、验证和回测指标。
- `list_experiments(...)`: 根据各种条件（如名称、模型类型、状态）列出实验。
- `compare_experiments(experiment_ids, metrics)`: 比较多个实验的结果，返回一个 `pandas.DataFrame`。
- `get_best_experiment(metric, metric_type, higher_is_better, filters)`: 根据指定指标找出表现最佳的实验。
- `export_to_csv(output_path, filters)`: 将实验记录导出为 CSV 文件。
- `generate_report(experiment_ids, output_path)`: 生成 Markdown 格式的实验报告。

**Section sources**
- [experiment_tracker.py](file://src/quantlab/strategy_lab/core/experiment_tracker.py#L89-L695)

## 数据层
数据层负责特征的构建、转换和数据的加载与对齐。

### FeatureBuilder
`FeatureBuilder` 是一个轻量级的特征/标签构造助手，用于从 DataFrame 中提取特征矩阵 (X) 和标签向量 (y)。

**关键组件：**
- `LabelConfig`: 定义如何构造标签的配置类。
  - `label_col`: 用作标签的列名。
  - `horizon`: 预测的步长（向前看的行数）。
  - `label_fn`: 自定义的标签生成函数。

**接口方法：**
- `__init__(feature_cols, label_config, dropna=True)`: 初始化构造器。
- `build(df)`: 从输入的 DataFrame 构造特征矩阵 X 和标签向量 y。
- `latest_features(df)`: 获取用于推理的最新特征行（最后一行）。

**Section sources**
- [feature_builder.py](file://src/quantlab/strategy_lab/data/feature_builder.py#L30-L117)

## 模型层
模型层提供机器学习模型的训练、管理和持久化功能。

### ModelManager
`ModelManager` 负责 ML 模型的持久化、版本控制和元数据跟踪。

**关键组件：**
- `ModelMetadata`: 包含模型元数据的数据类，如模型名称、类型、创建时间、参数、指标、特征列等。

**接口方法：**
- `__init__(base_path="models", compress_large_models=True, ...)`：初始化模型管理器。
- `save_model(model, model_name, metadata, **metadata_kwargs)`: 保存训练好的模型及其元数据，返回一个唯一的 `model_id`。
- `load_model(model_id)`: 根据 `model_id` 加载模型。
- `get_model_metadata(model_id)`: 获取指定模型的元数据。
- `list_models(model_name=None, model_type=None)`: 列出所有可用的模型及其信息。
- `delete_model(model_id)`: 删除指定的模型及其元数据。
- `cleanup_old_models(dry_run=False)`: 根据最大模型年龄和总大小限制清理旧模型。
- `get_storage_stats()`: 获取存储统计信息。

**Section sources**
- [model_manager.py](file://src/quantlab/strategy_lab/model/model_manager.py#L71-L447)

## 验证层
验证层提供统一的指标计算和模型验证方法。

### MetricsCalculator
`MetricsCalculator` 提供了一个统一的接口来计算回归和分类指标。

**关键组件：**
- `RegressionMetrics`: 包含回归指标（R², MSE, RMSE, MAE, 方向准确率等）的数据类。
- `ClassificationMetrics`: 包含分类指标（准确率、AUC、精确率、召回率、F1分数等）的数据类。
- `MetricsComputationError`: 当指标计算失败时抛出的异常。

**接口方法：**
- `compute_regression_metrics(y_true, y_pred)`: 计算并返回 `RegressionMetrics` 对象。
- `compute_classification_metrics(y_true, y_pred, y_prob=None)`: 计算并返回 `ClassificationMetrics` 对象。

**Section sources**
- [metrics_calculator.py](file://src/quantlab/strategy_lab/validation/metrics_calculator.py#L161-L352)

## 分析层
分析层提供对策略和模型的深入分析功能。

### 关键接口
分析层的关键接口在 `__init__.py` 文件中定义，主要包括：
- `PerformanceMetrics`: 性能指标计算。
- `calculate_metrics`: 计算多种性能指标的函数。
- `EconomicMetricsCalculator`: 经济指标计算器。
- `CrossSectionalICAnalyzer`: 截面IC分析器，用于评估因子的有效性。

**Section sources**
- [__init__.py](file://src/quantlab/strategy_lab/analysis/__init__.py#L1-L4)

## 实验层
实验层将低层组件组合成完整的实验工作流。

### 关键接口
实验层的关键接口在 `__init__.py` 文件中定义，主要包括：
- `BasePipeline`: 所有实验管道的基类。
- `PipelineResult`: 实验管道执行结果的容器。
- `MultiIndexTimingPipeline`: 用于多指数择时预测的实验管道。
- `FactorCombinationPipeline`: 用于因子组合和集成的实验管道。

**Section sources**
- [__init__.py](file://src/quantlab/strategy_lab/experiment/__init__.py#L1-L39)

## 运行层
运行层是最高层，负责编排整个实验流程，提供命令行和编程接口。

### RunnerFactory
`RunnerFactory` 是一个工厂模式，用于创建不同类型的运行器（Runner）。

**接口方法：**
- `register(runner_type, runner_class)`: 注册一个新的运行器类型。
- `unregister(runner_type)`: 注销一个运行器类型。
- `create_runner(runner_type, config)`: 根据类型和配置创建一个运行器实例。
- `get_supported_types()`: 获取所有支持的运行器类型列表。
- `is_supported(runner_type)`: 检查指定的运行器类型是否被支持。

**Section sources**
- [runner_factory.py](file://src/quantlab/strategy_lab/runner/runner_factory.py#L49-L259)

### BaseRunner
`BaseRunner` 是所有运行器的抽象基类，定义了统一的接口。

**关键组件：**
- `RunResult`: 标准化的运行结果容器，包含状态、指标、输出路径和错误信息。
- `RunStatus`: 运行状态的枚举（如 `SUCCESS`, `FAILED`）。

**接口方法：**
- `run() -> RunResult`: 执行运行器的核心方法，返回一个 `RunResult`。

**Section sources**
- [__init__.py](file://src/quantlab/strategy_lab/runner/__init__.py#L30-L81)

## 各层调用关系与数据流
策略实验室的各层之间通过明确定义的接口进行交互，形成清晰的数据流。

```mermaid
flowchart TD
A[配置加载] --> B[数据层]
B --> C[特征构建]
C --> D[模型层]
D --> E[模型训练]
E --> F[验证层]
F --> G[指标计算]
G --> H[分析层]
H --> I[性能分析]
I --> J[实验层]
J --> K[完整实验流程]
K --> L[运行层]
L --> M[执行与编排]
M --> N[实验追踪]
N --> O[结果存储]
```

**Diagram sources**
- [__init__.py](file://src/quantlab/strategy_lab/__init__.py#L7-L27)
- [example_feature_builder.py](file://src/quantlab/strategy_lab/examples/data_layer/example_feature_builder.py#L15-L133)
- [example_trainer_factory.py](file://src/quantlab/strategy_lab/examples/model_layer/example_trainer_factory.py#L38-L187)
- [example_runner_factory.py](file://src/quantlab/strategy_lab/examples/runner_layer/example_runner_factory.py#L25-L268)

## 端到端调用示例
以下是一个从配置加载、特征构建、模型训练到回测执行的端到端调用示例。

```python
# 1. 导入所需模块
from quantlab.strategy_lab import ConfigManager, FeatureBuilder, TrainerFactory, MetricsCalculator, RunnerFactory

# 2. 加载配置
config = ConfigManager.load_strategy_config("multi_index_timing/config.yaml")

# 3. 构建特征和标签
feature_cols = ['feature_1', 'feature_2', 'feature_3']
label_config = LabelConfig(label_col='target_return', horizon=1)
builder = FeatureBuilder(feature_cols, label_config)
X_train, y_train = builder.build(training_data_df)
X_test, y_test = builder.build(testing_data_df)

# 4. 训练模型
trainer = TrainerFactory.create_trainer('lightgbm', config['model'])
train_result = trainer.train(X_train, y_train, task_type='regression')
model = train_result.model

# 5. 在测试集上评估
predictions = trainer.predict(model, X_test)
metrics = MetricsCalculator.compute_regression_metrics(y_test, predictions)

# 6. 执行完整的回测实验
runner = RunnerFactory.create_runner('single', config['runner'])
run_result = runner.run()

# 7. 记录实验结果
tracker = get_tracker()
exp = tracker.create_experiment(name="My Strategy", config=config, model_type="LightGBM")
tracker.log_metrics(exp.experiment_id, backtest_metrics=run_result.metrics)
```

**Section sources**
- [example_feature_builder.py](file://src/quantlab/strategy_lab/examples/data_layer/example_feature_builder.py#L15-L133)
- [example_trainer_factory.py](file://src/quantlab/strategy_lab/examples/model_layer/example_trainer_factory.py#L38-L187)
- [example_runner_factory.py](file://src/quantlab/strategy_lab/examples/runner_layer/example_runner_factory.py#L25-L268)

## 实验性API说明
目前，策略实验室中所有在 `__init__.py` 文件中通过 `__getattr__` 实现惰性导入的接口（如 `get_tracker`）都应被视为稳定API。然而，任何未在 `__all__` 列表中明确导出的内部模块或函数都属于实验性API，其接口在未来版本中可能会发生变更。建议用户仅使用 `__all__` 中列出的公共接口，以确保代码的向后兼容性。

**Section sources**
- [__init__.py](file://src/quantlab/strategy_lab/__init__.py#L206-L215)
- [core/__init__.py](file://src/quantlab/strategy_lab/core/__init__.py#L116-L132)
- [validation/__init__.py](file://src/quantlab/strategy_lab/validation/__init__.py#L106-L114)

## 导入模式
策略实验室支持两种主要的导入模式：分层导入和顶层导入。

### 分层导入
推荐使用分层导入方式，它明确地指出了所用组件的来源层，提高了代码的可读性和可维护性。

```python
# 分层导入示例
from quantlab.strategy_lab.core import ConfigManager, ExperimentTracker
from quantlab.strategy_lab.data import FeatureBuilder
from quantlab.strategy_lab.model import TrainerFactory
from quantlab.strategy_lab.validation import MetricsCalculator
from quantlab.strategy_lab.runner import RunnerFactory
```

**优点：**
- **清晰性**: 代码的依赖关系一目了然。
- **稳定性**: 不依赖于顶层模块的内部实现。
- **避免命名冲突**: 减少了不同层之间同名类/函数的冲突风险。

**适用场景：** 大型项目、团队协作、需要长期维护的生产代码。

### 顶层导入
顶层导入提供了一种便捷的方式，通过惰性加载从主模块导入常用接口。

```python
# 顶层导入示例
from quantlab.strategy_lab import ConfigManager, TrainerFactory, MetricsCalculator, RunnerFactory
```

**优点：**
- **简洁性**: 减少了导入语句的数量。
- **便捷性**: 快速上手，适合编写脚本和快速原型。

**缺点：**
- **隐式依赖**: 掩盖了实际的依赖层级。
- **潜在的性能开销**: 第一次导入时会触发惰性加载机制。

**适用场景：** 快速原型开发、Jupyter Notebook、小型脚本。

**Section sources**
- [__init__.py](file://src/quantlab/strategy_lab/__init__.py#L30-L60)