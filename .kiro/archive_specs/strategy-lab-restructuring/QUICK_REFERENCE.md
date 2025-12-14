# 快速参考指南

## 重构方案一页纸总结

### 问题
- 模块职责不清
- 重复代码
- 导入混乱
- 运行器分散
- 测试混乱

### 解决方案
**7 层分层架构**：Core → Data → Model → Validation → Analysis → Experiment → Runner

### 关键改进

| 改进 | 当前 | 重构后 |
|------|------|--------|
| 配置管理 | 分散 | `ConfigManager` |
| 指标计算 | 分散 | `MetricsCalculator` |
| 训练器 | 不统一 | `BaseTrainer` + `TrainerFactory` |
| 运行器 | 不统一 | `BaseRunner` + `RunnerFactory` |
| 管道 | 无 | `BasePipeline` |
| 测试 | 混乱 | 按层组织 |

### 目录变化

```
features/        → data/
ml_models/       → model/
analyzers/       → analysis/
runners/         → runner/
multi_index_timing/      → experiment/multi_index_timing/
factor_combination/      → experiment/factor_combination/
```

### 实施计划

**12 个阶段，30 个任务，5-6 周**

1. 基础设施建设（5 个任务）
2. 数据层重构（2 个任务）
3. 模型层重构（2 个任务）
4. 验证层重构（1 个任务）
5. 分析层重构（1 个任务）
6. 实验层重构（2 个任务）
7. 运行器层重构（2 个任务）
8. 配置文件重组织（1 个任务）
9. 测试重组织（2 个任务）
10. 文档编写（4 个任务）
11. 主模块入口重设计（1 个任务）
12. 最终验证和清理（3 个任务）

---

## 新增关键类和接口

### ConfigManager（core/config_manager.py）

```python
ConfigManager.load_config(path)
ConfigManager.validate_config(config, schema)
ConfigManager.merge_configs(base, override)
```

### MetricsCalculator（validation/metrics_calculator.py）

```python
MetricsCalculator.compute_regression_metrics(y_true, y_pred)
MetricsCalculator.compute_classification_metrics(y_true, y_pred)
```

### BaseTrainer + TrainerFactory（model/）

```python
trainer = TrainerFactory.create_trainer('lightgbm', config)
result: TrainResult = trainer.train(X, y)
```

### BaseRunner + RunnerFactory（runner/）

```python
runner = RunnerFactory.create_runner('multi_index_timing', config)
result: RunResult = runner.run()
```

### BasePipeline（experiment/）

```python
pipeline = MultiIndexTimingPipeline(config)
results = pipeline.run()
```

---

## 依赖关系

```
runner/ (7)
    ↓
experiment/ (6)
    ↓
analysis/ (5)
    ↓
validation/ (4)
    ↓
model/ (3)
    ↓
data/ (2)
    ↓
core/ (1)
```

**规则**：上层依赖下层，下层不依赖上层，无循环依赖

---

## 导入示例

### 当前（混乱）

```python
from strategy_lab_hky.features import FeatureLoader
from strategy_lab_hky.ml_models import LGBMModel
from strategy_lab_hky.validation import MetricsCalculator
from strategy_lab_hky.analyzers import PerformanceAnalyzer
from strategy_lab_hky.runners import run_single
```

### 重构后（清晰）

```python
from strategy_lab_hky.data import FeatureLoader
from strategy_lab_hky.model import TrainerFactory, BaseTrainer
from strategy_lab_hky.validation import MetricsCalculator
from strategy_lab_hky.analysis import PerformanceAnalyzer
from strategy_lab_hky.runner import RunnerFactory, BaseRunner
from strategy_lab_hky.experiment import MultiIndexTimingPipeline
```

---

## 文件迁移清单

### 重命名目录

- [ ] `features/` → `data/`
- [ ] `ml_models/` → `model/`
- [ ] `analyzers/` → `analysis/`
- [ ] `runners/` → `runner/`

### 移动文件

- [ ] `multi_index_timing/` → `experiment/multi_index_timing/`
- [ ] `factor_combination/` → `experiment/factor_combination/`

### 新建文件

- [ ] `core/config_manager.py`
- [ ] `model/base_trainer.py`
- [ ] `model/trainer_factory.py`
- [ ] `validation/metrics_calculator.py`
- [ ] `validation/time_series_cv.py`
- [ ] `runner/base_runner.py`
- [ ] `runner/runner_factory.py`
- [ ] `experiment/base_pipeline.py`
- [ ] `experiment/multi_index_timing/pipeline.py`
- [ ] `experiment/factor_combination/pipeline.py`
- [ ] `analysis/economic_metrics.py`
- [ ] `analysis/ic_analyzer.py`

### 新建文档

- [ ] `docs/ARCHITECTURE.md`
- [ ] `docs/LAYERS.md`
- [ ] `docs/API_REFERENCE.md`
- [ ] `docs/experiments/multi_index_timing.md`
- [ ] `docs/experiments/factor_combination.md`

### 新建示例

- [ ] `examples/data_layer/`
- [ ] `examples/model_layer/`
- [ ] `examples/validation_layer/`
- [ ] `examples/analysis_layer/`
- [ ] `examples/experiment_layer/`
- [ ] `examples/runner_layer/`

### 重组织测试

- [ ] `tests/test_core/`
- [ ] `tests/test_data/`
- [ ] `tests/test_model/`
- [ ] `tests/test_validation/`
- [ ] `tests/test_analysis/`
- [ ] `tests/test_experiment/`
- [ ] `tests/test_runner/`

---

## 关键决策点

### 1. 向后兼容性
**决策**：在重构过程中保持向后兼容，使用适配器模式进行过渡

**实施**：
- 在新位置创建新的导入路径
- 在旧位置保留兼容性导入（指向新位置）
- 逐步迁移现有代码

### 2. 基类设计
**决策**：使用抽象基类定义统一接口

**实施**：
- `BaseTrainer` 定义训练器接口
- `BaseRunner` 定义运行器接口
- `BasePipeline` 定义管道接口

### 3. 工厂模式
**决策**：使用工厂模式创建对象

**实施**：
- `TrainerFactory` 创建训练器
- `RunnerFactory` 创建运行器
- 支持注册新的类型

### 4. 配置管理
**决策**：集中配置管理

**实施**：
- `ConfigManager` 统一加载和验证
- 支持 YAML 和 Python 配置
- 支持配置合并和继承

### 5. 测试组织
**决策**：按层组织测试

**实施**：
- 每层一个测试目录
- 每个模块一个测试文件
- 共享 fixtures 和 conftest

---

## 预期时间表

| 阶段 | 任务数 | 预计时间 |
|------|--------|---------|
| 1-7（核心重构） | 15 | 2-3 周 |
| 8-9（配置和测试） | 3 | 1 周 |
| 10-11（文档和主模块） | 5 | 1 周 |
| 12（最终验证） | 3 | 1 周 |
| **总计** | **30** | **5-6 周** |

---

## 风险和缓解

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| 导入路径变化 | 高 | 向后兼容，充分测试 |
| 新增复杂性 | 中 | 清晰文档，示例代码 |
| 引入新 bug | 中 | 单元测试，集成测试 |
| 时间投入 | 中 | 分阶段实施，并行工作 |

---

## 成功标准

- [ ] 所有测试通过
- [ ] 无循环依赖
- [ ] 所有导入使用新路径
- [ ] 文档完整
- [ ] 示例代码可运行
- [ ] 代码审查通过

---

## 相关文档

- `requirements.md` - 详细需求
- `design.md` - 详细设计
- `tasks.md` - 实施任务
- `RESTRUCTURING_SUMMARY.md` - 方案总结
- `ARCHITECTURE_COMPARISON.md` - 架构对比

