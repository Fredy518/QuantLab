# Requirements Document: Strategy Lab HKY 适度重构

## Introduction

`strategy_lab_hky` 在连续增加 `multi_index_timing` 和 `factor_combination` 两个新子模块后，整体组织结构出现混乱。主要问题包括：

1. **模块职责不清**：核心层（core）、特征层（features）、模型层（ml_models）、验证层（validation）、分析层（analyzers）之间的边界模糊
2. **重复代码**：多个模块各自实现相似的功能（如配置加载、模型训练、评估）
3. **导入混乱**：主 `__init__.py` 的 `from .* import *` 导致命名空间污染，难以追踪依赖
4. **运行器分散**：新增的 `run_multi_index_timing.py` 和 `run_factor_combination.py` 与现有 `run_single.py` 等缺乏统一的组织方式
5. **测试组织不当**：所有测试混在 `tests/` 目录，难以按模块维护

本需求文档定义一套"适度重构"方案，通过清晰的分层架构、统一的接口规范和模块化的组织方式，使系统更易维护和扩展。

## Glossary

- **Strategy Lab HKY**: 基于 hikyuu 框架的策略测试平台
- **Core Layer**: 核心基础设施（配置、日志、随机数、指标注册等）
- **Data Layer**: 数据处理层（特征加载、特征构建、数据对齐）
- **Model Layer**: 模型层（ML 模型、模型管理、模型训练）
- **Validation Layer**: 验证层（指标计算、统计检验、回测验证）
- **Analysis Layer**: 分析层（性能分析、归因分析、特征评估）
- **Experiment Layer**: 实验层（多指数择时、因子组合等专项实验）
- **Runner**: 运行器，负责编排各层组件完成端到端流程
- **Adapter Pattern**: 适配器模式，用于复用现有组件而不修改其接口
- **Facade Pattern**: 外观模式，为复杂子系统提供统一简化接口

## Requirements

### Requirement 1: 清晰的分层架构

**User Story:** 作为系统架构师，我希望 strategy_lab_hky 具有清晰的分层结构，使得新增模块能够按照统一的模式集成，而不是各自为政。

#### Acceptance Criteria

1. WHEN 查看 strategy_lab_hky 的目录结构 THEN 系统 SHALL 展现出 7 层清晰的分层（Core → Data → Model → Validation → Analysis → Experiment → Runner），每层职责明确且边界清晰

2. WHEN 新增一个实验模块（如 multi_index_timing 或 factor_combination） THEN 该模块 SHALL 严格遵循分层架构，只依赖下层组件，不跨层依赖

3. WHEN 查看各层的 `__init__.py` THEN 系统 SHALL 仅导出该层的公共接口，不使用 `from .* import *` 的通配符导入，避免命名空间污染

4. WHEN 一个新模块需要复用现有功能 THEN 系统 SHALL 通过适配器模式或外观模式进行集成，而不是复制代码或修改原有组件的接口

5. WHEN 查看 runners 目录 THEN 系统 SHALL 提供统一的 Runner 基类和工厂模式，使得所有运行器（run_single、run_batch、run_multi_index_timing 等）遵循一致的接口规范

### Requirement 2: 统一的配置管理

**User Story:** 作为开发者，我希望所有配置（全局配置、模块配置、实验配置）能够通过统一的方式加载和验证，避免重复代码。

#### Acceptance Criteria

1. WHEN 加载任何配置文件（YAML 或 Python） THEN 系统 SHALL 通过 `core/config_manager.py` 的统一接口进行加载，而不是各模块自行实现

2. WHEN 配置文件包含无效值或缺少必需字段 THEN 系统 SHALL 在加载时立即抛出 `ConfigValidationError`，并提供清晰的错误信息指出问题所在

3. WHEN 多个配置文件存在继承关系（如全局配置 + 模块配置） THEN 系统 SHALL 按照明确的优先级规则进行合并，并记录合并过程

4. WHEN 查看 `configs/` 目录 THEN 系统 SHALL 按照模块组织配置文件（如 `configs/multi_index_timing/` 包含该模块的所有配置），而不是所有配置混在一个目录

### Requirement 3: 统一的模型训练接口

**User Story:** 作为数据科学家，我希望所有模型训练（无论是 LightGBM、RandomForest 还是其他）都能通过统一的接口进行，避免学习多套 API。

#### Acceptance Criteria

1. WHEN 训练任何模型 THEN 系统 SHALL 通过 `model/base_trainer.py` 的统一 `BaseTrainer` 接口进行，所有具体训练器（LGBMTrainer、RFTrainer 等）继承该基类

2. WHEN 调用 `trainer.train(X, y, config)` THEN 系统 SHALL 返回统一的结果对象 `TrainResult`，包含 `model`、`metrics`、`feature_importance` 等标准字段

3. WHEN 使用时间序列交叉验证 THEN 系统 SHALL 通过 `validation/time_series_cv.py` 的统一接口进行，确保所有模型使用相同的 CV 策略

4. WHEN 多个模块需要训练模型 THEN 系统 SHALL 通过工厂模式（`model/trainer_factory.py`）创建合适的训练器，而不是各模块自行导入和实例化

### Requirement 4: 统一的评估和验证接口

**User Story:** 作为分析师，我希望所有评估指标（统计指标、经济指标、IC/IR 等）都能通过统一的接口计算，确保一致性。

#### Acceptance Criteria

1. WHEN 计算任何评估指标 THEN 系统 SHALL 通过 `validation/metrics_calculator.py` 的统一接口进行，而不是各模块自行实现

2. WHEN 计算回归模型的指标 THEN 系统 SHALL 返回标准的 `RegressionMetrics` 对象，包含 R²、MSE、MAE、方向准确率等

3. WHEN 计算分类模型的指标 THEN 系统 SHALL 返回标准的 `ClassificationMetrics` 对象，包含 Accuracy、AUC、Precision、Recall 等

4. WHEN 计算经济指标（年化收益、夏普比率、最大回撤） THEN 系统 SHALL 通过 `analysis/economic_metrics.py` 的统一接口进行，确保所有模块使用相同的计算方法

### Requirement 5: 模块化的实验框架

**User Story:** 作为研究员，我希望新增的实验模块（multi_index_timing、factor_combination）能够按照统一的模式组织，便于理解和维护。

#### Acceptance Criteria

1. WHEN 查看 `experiment/` 目录 THEN 系统 SHALL 包含 `multi_index_timing/` 和 `factor_combination/` 两个子目录，每个子目录遵循统一的结构（config、pipeline、evaluator 等）

2. WHEN 一个实验模块需要复用数据处理功能 THEN 系统 SHALL 通过 `data/` 层的公共接口进行，而不是各模块自行实现

3. WHEN 一个实验模块需要复用模型训练功能 THEN 系统 SHALL 通过 `model/` 层的公共接口进行，而不是各模块自行实现

4. WHEN 查看实验模块的 `__init__.py` THEN 系统 SHALL 仅导出该模块的公共 API（如 Pipeline、Config 等），隐藏内部实现细节

### Requirement 6: 统一的运行器框架

**User Story:** 作为用户，我希望所有运行器（run_single、run_batch、run_multi_index_timing 等）都能通过统一的方式调用，支持命令行和编程接口。

#### Acceptance Criteria

1. WHEN 查看 `runners/` 目录 THEN 系统 SHALL 提供 `base_runner.py` 定义 `BaseRunner` 基类，所有具体运行器继承该基类

2. WHEN 调用任何运行器 THEN 系统 SHALL 支持两种方式：命令行（`python -m strategy_lab_hky.runners.run_xxx --arg value`）和编程接口（`runner.run(config)`）

3. WHEN 运行器执行完成 THEN 系统 SHALL 返回统一的 `RunResult` 对象，包含 `status`、`metrics`、`output_path` 等标准字段

4. WHEN 多个运行器需要共享逻辑（如配置加载、结果保存） THEN 系统 SHALL 通过 `BaseRunner` 的模板方法模式进行复用，而不是各运行器自行实现

### Requirement 7: 清晰的测试组织

**User Story:** 作为测试工程师，我希望测试能够按照模块组织，便于维护和执行特定模块的测试。

#### Acceptance Criteria

1. WHEN 查看 `tests/` 目录 THEN 系统 SHALL 按照模块组织测试文件（如 `tests/test_data/`、`tests/test_model/`、`tests/test_experiment/` 等），而不是所有测试混在一个目录

2. WHEN 执行特定模块的测试 THEN 系统 SHALL 支持通过 `pytest tests/test_data/` 等命令执行，而不需要运行所有测试

3. WHEN 查看测试文件 THEN 系统 SHALL 使用清晰的命名规范（如 `test_feature_loader.py` 对应 `data/feature_loader.py`），便于追踪

4. WHEN 新增一个实验模块 THEN 系统 SHALL 在 `tests/test_experiment/` 下创建对应的测试目录（如 `tests/test_experiment/test_multi_index_timing/`），遵循统一的测试组织方式

### Requirement 8: 文档和示例的统一

**User Story:** 作为新手开发者，我希望能够通过清晰的文档和示例快速理解系统架构和使用方式。

#### Acceptance Criteria

1. WHEN 查看 `docs/` 目录 THEN 系统 SHALL 包含 `ARCHITECTURE.md` 文档，清晰描述分层架构、各层职责、依赖关系

2. WHEN 查看 `examples/` 目录 THEN 系统 SHALL 包含按照分层组织的示例（如 `examples/data_layer/`、`examples/model_layer/` 等），展示如何使用各层的 API

3. WHEN 新增一个实验模块 THEN 系统 SHALL 在 `docs/experiments/` 下创建对应的文档（如 `docs/experiments/multi_index_timing.md`），说明模块的设计、使用方式、扩展方法

4. WHEN 查看 `README.md` THEN 系统 SHALL 提供清晰的快速开始指南，指向相应的文档和示例

