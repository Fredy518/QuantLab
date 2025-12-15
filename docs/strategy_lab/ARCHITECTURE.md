# Strategy Lab HKY 架构文档

本文档描述 `quantlab.strategy_lab` 的 7 层分层架构设计，说明各层职责和依赖关系。

## 架构概述

`quantlab.strategy_lab` 采用清晰的 7 层分层架构，从底层基础设施到顶层运行器，每层职责明确、边界清晰。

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
│  analysis/ (performance, attribution, feature_evaluator)        │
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
│  model/ (base_trainer, trainer_factory, lgbm, sklearn_tree)     │
│  (ML 模型、模型管理、模型训练)                                   │
└─────────────────────────────────────────────────────────────────┘
                                │
┌─────────────────────────────────────────────────────────────────┐
│                    Layer 2: Data Layer                           │
│  data/ (feature_builder, feature_store, data_adapter)           │
│  (特征加载、特征构建、数据对齐)                                  │
└─────────────────────────────────────────────────────────────────┘
                                │
┌─────────────────────────────────────────────────────────────────┐
│                    Layer 1: Core Layer                           │
│  core/ (config_manager, exceptions, logging, randomness)        │
│  (配置、日志、随机数、指标注册等基础设施)                        │
└─────────────────────────────────────────────────────────────────┘
```

## 设计原则

### 1. 单向依赖

- 上层可以依赖下层，下层不能依赖上层
- 同层模块之间可以相互依赖，但应避免循环依赖
- 跨层依赖必须通过适配器或外观模式进行

### 2. 显式导出

- 各层的 `__init__.py` 仅导出公共接口
- 不使用 `from .* import *` 的通配符导入
- 避免命名空间污染

### 3. 接口统一

- 使用工厂模式创建训练器、运行器等
- 使用模板方法模式定义流程框架
- 返回统一的结果对象（TrainResult、RunResult 等）

### 4. 配置驱动

- 所有配置通过统一的 ConfigManager 加载和验证
- 支持 YAML 和 Python 配置文件
- 支持配置继承和合并

## 各层详解

### Layer 1: Core Layer（核心层）

**目录**: `src/quantlab/strategy_lab/core/`

**职责**: 提供基础设施和工具函数，被所有其他层依赖。

**核心组件**:
- `config_manager.py`: 统一配置管理器
- `exceptions.py`: 配置相关异常定义
- `logging.py`: 统一日志系统
- `randomness.py`: 随机数管理
- `indicator_registry.py`: 指标注册表
- `bootstrap.py`: 系统初始化
- `experiment_tracker.py`: 实验追踪
- `global_config.py`: 全局配置

**依赖关系**: 无外部依赖（最底层）

### Layer 2: Data Layer（数据层）

**目录**: `src/quantlab/strategy_lab/data/`

**职责**: 特征加载、特征构建、数据对齐。

**核心组件**:
- `feature_builder.py`: 特征构建器
- `feature_store.py`: 特征存储
- `data_adapter.py`: 数据适配器
- `transforms.py`: 数据转换
- `db_kdata_loader.py`: K 线数据加载

**依赖关系**: 依赖 Core Layer

**备注**: Stable Core 的特征读取入口为 `quantlab.data.FeatureLoader`；strategy_lab 的 data 层主要面向内部对齐/适配。

### Layer 3: Model Layer（模型层）

**目录**: `src/quantlab/strategy_lab/model/`

**职责**: ML 模型定义、模型训练、模型管理。

**核心组件**:
- `base_trainer.py`: 统一训练器基类
- `trainer_factory.py`: 训练器工厂
- `base.py`: 模型基类
- `lgbm.py`: LightGBM 模型
- `sklearn_tree.py`: sklearn 树模型
- `autogluon_tabular.py`: AutoGluon 模型
- `model_manager.py`: 模型管理器

**依赖关系**: 依赖 Core Layer, Data Layer

**备注**: 旧目录名（如 `ml_models/`）已不再作为包内路径兼容入口，请以当前目录结构为准。

### Layer 4: Validation Layer（验证层）

**目录**: `src/quantlab/strategy_lab/validation/`

**职责**: 指标计算、统计检验、回测验证。

**核心组件**:
- `metrics_calculator.py`: 统一指标计算器
- `validators.py`: 验证器
- `walk_forward.py`: Walk-Forward 验证
- `significance.py`: 统计显著性检验
- `time_series_cv.py`: 时间序列交叉验证
- `report.py`: 验证报告

**依赖关系**: 依赖 Core Layer, Data Layer, Model Layer

### Layer 5: Analysis Layer（分析层）

**目录**: `src/quantlab/strategy_lab/analysis/`

**职责**: 性能分析、归因分析、特征评估。

**核心组件**:
- `performance.py`: 性能分析器
- `attribution.py`: 归因分析器
- `feature_evaluator.py`: 特征评估器
- `economic_metrics.py`: 经济指标计算
- `ic_analyzer.py`: IC/IR 分析

**依赖关系**: 依赖 Core Layer, Data Layer, Model Layer, Validation Layer

**备注**: strategy_lab 的部分分析能力已在 Stable Core 中提供等价实现（`quantlab.eval.*`）。

### Layer 6: Experiment Layer（实验层）

**目录**: `src/quantlab/strategy_lab/experiment/`

**职责**: 专项实验模块，复用下层组件。

**核心组件**:
- `base_pipeline.py`: 管道基类
- `multi_index_timing/`: 多指数择时实验
  - `pipeline.py`: MultiIndexTimingPipeline
  - `config.py`: 配置
  - `features.py`: 特征工程
  - `labels.py`: 标签生成
  - `model_trainer.py`: 模型训练
  - `evaluator.py`: 评估器
- `factor_combination/`: 因子组合实验
  - `pipeline.py`: FactorCombinationPipeline
  - `config_loader.py`: 配置加载
  - `extended_trainer.py`: 扩展训练器
  - `layered_backtest.py`: 分层回测
  - `ensemble_builder.py`: 集成构建
  - `ic_evaluator.py`: IC 评估

**依赖关系**: 依赖所有下层（Core, Data, Model, Validation, Analysis）

### Layer 7: Runner Layer（运行器层）

**目录**: `src/quantlab/strategy_lab/runner/`

**职责**: 编排各层组件，提供命令行和编程接口。

**核心组件**:
- `base_runner.py`: 运行器基类
- `runner_factory.py`: 运行器工厂
- `run_single.py`: 单策略运行器
- `run_batch.py`: 批量运行器
- `run_robustness.py`: 稳健性测试运行器
- `run_multi_index_timing.py`: 多指数择时运行器
- `run_factor_combination.py`: 因子组合运行器
- `run_comparison.py`: 对比运行器

**依赖关系**: 依赖所有下层

**备注**: 请以 `runner/` 目录与 `quantlab.strategy_lab.runner` 包为准。

## 依赖关系图

```
Runner Layer (7)
    │
    ├──────────────────────────────────────┐
    │                                      │
    ▼                                      ▼
Experiment Layer (6)                  Analysis Layer (5)
    │                                      │
    ├──────────────────────────────────────┤
    │                                      │
    ▼                                      ▼
Validation Layer (4)                  Model Layer (3)
    │                                      │
    ├──────────────────────────────────────┤
    │                                      │
    ▼                                      ▼
Data Layer (2)                        Data Layer (2)
    │                                      │
    └──────────────────────────────────────┘
                    │
                    ▼
              Core Layer (1)
```

## 关键设计模式

### 1. 工厂模式

用于创建训练器、运行器等对象，避免直接依赖具体实现类。

```python
# 训练器工厂
from quantlab.strategy_lab.model import TrainerFactory

trainer = TrainerFactory.create_trainer('lightgbm', config)
result = trainer.train(X, y)

# 运行器工厂
from quantlab.strategy_lab.runner import RunnerFactory

runner = RunnerFactory.create_runner('single', config)
result = runner.run()
```

### 2. 模板方法模式

基类定义流程框架，子类实现具体逻辑。

```python
# BaseRunner 定义流程
class BaseRunner(ABC):
    def run(self) -> RunResult:
        config = self._load_config()
        # ... 执行流程 ...
        self._save_results(results, output_path)
        return RunResult(...)
    
    @abstractmethod
    def _execute(self, config: dict) -> dict:
        """子类实现具体执行逻辑"""
        pass
```

### 3. 适配器模式

用于复用现有组件而不修改其接口。

```python
# 数据适配器
from quantlab.strategy_lab.data import DataAdapter

adapter = DataAdapter()
aligned_data = adapter.align_data(features, prices)
```

### 4. 外观模式

为复杂子系统提供统一简化接口。

```python
# Pipeline 作为实验模块的外观
from quantlab.strategy_lab.experiment import MultiIndexTimingPipeline

pipeline = MultiIndexTimingPipeline(config)
result = pipeline.run()  # 内部协调多个组件
```

## 配置管理

### 配置文件组织

```
configs/strategy/
├── global.yaml              # 全局配置
├── multi_index_timing/      # 多指数择时配置
│   ├── config.yaml
│   └── README.md
├── factor_combination/      # 因子组合配置
│   ├── config.yaml
│   └── README.md
└── ...
```

### 配置加载

```python
from quantlab.strategy_lab.core import ConfigManager

# 加载配置
config = ConfigManager.load_config('configs/strategy/multi_index_timing/config.yaml')

# 验证配置
validated = ConfigManager.validate_config(config, schema)

# 合并配置
merged = ConfigManager.merge_configs(base_config, override_config)
```

## 测试组织

测试按照模块组织，与源码结构对应：

```
tests/
├── conftest.py              # 共享 fixtures
├── test_core/               # Core 层测试
├── test_data/               # Data 层测试
├── test_model/              # Model 层测试
├── test_validation/         # Validation 层测试
├── test_analysis/           # Analysis 层测试
├── test_experiment/         # Experiment 层测试
│   ├── test_multi_index_timing/
│   └── test_factor_combination/
└── test_runner/             # Runner 层测试
```

## 向后兼容

strategy_lab 已完成目录结构迁移（`features/`→`data/`、`ml_models/`→`model/`、`analyzers/`→`analysis/`、`runners/`→`runner/`）。

当前仓库不再保留旧路径 facade；请按新包路径更新导入（参考 [`docs/MIGRATION_GUIDE.md`](../MIGRATION_GUIDE.md)）。

```python
from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig, FeatureTransformer, DataAligner
from quantlab.strategy_lab.model import TrainerFactory, ModelManager
from quantlab.strategy_lab.runner import SingleRunner
```

## CLI 调用

runner/pipeline 模块本身不提供 `python -m ...` 入口；统一通过 QuantLab CLI 调用：

```bash
# 包内入口
python -m quantlab.cli --task single

# 根目录兼容入口
python quantlab_cli.py --task single
```

如需传入更多参数（例如策略类型/日期范围/自定义配置），请通过编程方式构造 `config` 字典或直接传入配置文件路径来实例化 Runner/Pipeline。

## 扩展指南

### 添加新的训练器

1. 在 `model/` 目录创建新的训练器类，继承 `BaseTrainer`
2. 实现 `train()` 和 `predict()` 方法
3. 在 `model/__init__.py` 中注册到 `TrainerFactory`

### 添加新的运行器

1. 在 `runner/` 目录创建新的运行器类，继承 `BaseRunner`
2. 实现 `run()` 方法
3. 在 `runner/__init__.py` 中注册到 `RunnerFactory`

### 添加新的实验模块

1. 在 `experiment/` 目录创建新的子目录
2. 创建 `pipeline.py`，实现继承 `BasePipeline` 的管道类
3. 在 `experiment/__init__.py` 中导出新的管道类
