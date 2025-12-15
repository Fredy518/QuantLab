# Strategy Lab 7 层结构（可选）

本文档用“目录 + 职责 + 推荐导入”的方式概览 `quantlab.strategy_lab` 的 7 层结构，帮助快速定位源码入口。

> strategy_lab 属于可选工具箱；新项目优先使用 Stable Core（`quantlab.data.FeatureLoader`、`quantlab.eval.*` 等）。

## 总览

```
src/quantlab/strategy_lab/
├── core/         # Layer 1：基础设施
├── data/         # Layer 2：特征/对齐/加载
├── model/        # Layer 3：模型与训练
├── validation/   # Layer 4：指标与验证
├── analysis/     # Layer 5：分析与评估
├── experiment/   # Layer 6：专项实验管道
└── runner/       # Layer 7：编排与运行入口
```

> 迁移说明：旧目录名（`features/`、`ml_models/`、`analyzers/`、`runners/`）已不再作为包内路径兼容入口，请以当前目录结构为准。

---

## Layer 1：Core（`quantlab.strategy_lab.core`）

- 职责：配置加载、日志、异常、实验追踪、路径/输出等基础设施。
- 入口示例：

```python
from quantlab.strategy_lab.core import ConfigManager, get_logger, ExperimentTracker
```

---

## Layer 2：Data（`quantlab.strategy_lab.data`）

- 职责：特征构建/转换、指标加载与缓存、数据对齐、（可选）从数据库加载 K 线。
- 入口示例：

```python
from quantlab.strategy_lab.data import (
    FeatureBuilder, LabelConfig,
    FeatureTransformer,
    DataAligner, IndicatorLoader,
    DbKDataLoader,
)
```

> 备注：Stable Core 的数据读取入口为 `quantlab.data.FeatureLoader`；strategy_lab 的 data 层主要用于内部实验/对齐。

---

## Layer 3：Model（`quantlab.strategy_lab.model`）

- 职责：模型包装器、训练器工厂、模型管理（持久化/元数据）。
- 入口示例：

```python
from quantlab.strategy_lab.model import (
    BaseMLModel,
    LGBMClassifierModel, LGBMRegressorModel,
    AutoGluonTabularModel,
    ModelManager, ModelMetadata,
    BaseTrainer, TrainResult, TrainerFactory,
)
```

---

## Layer 4：Validation（`quantlab.strategy_lab.validation`）

- 职责：指标计算、交叉验证、统计检验、验证报告。
- 入口示例：

```python
from quantlab.strategy_lab.validation import MetricsCalculator, TimeSeriesCV, SignificanceTest
```

---

## Layer 5：Analysis（`quantlab.strategy_lab.analysis`）

- 职责：绩效指标、经济指标、IC/IR 分析、特征筛选/降维等。
- 入口示例：

```python
from quantlab.strategy_lab.analysis import calculate_metrics, EconomicMetricsCalculator, CrossSectionalICAnalyzer
```

---

## Layer 6：Experiment（`quantlab.strategy_lab.experiment`）

- 职责：专项实验（管道式编排），复用下层组件。
- 当前主要实验：
  - `multi_index_timing`：多指数择时
  - `factor_combination`：因子组合
- 入口示例：

```python
from quantlab.strategy_lab.experiment import MultiIndexTimingPipeline, FactorCombinationPipeline
```

---

## Layer 7：Runner（`quantlab.strategy_lab.runner`）

- 职责：将策略/实验“编排成一次可运行的任务”，统一输出、日志与结果对象。
- 入口示例：

```python
from quantlab.strategy_lab.runner import RunnerFactory, SingleRunner
```

---

## 统一 CLI（仓库入口）

runner/pipeline 模块本身不提供 `python -m ...` 入口；统一通过 QuantLab CLI 调用：

```bash
python -m quantlab.cli --task single
python -m quantlab.cli --task multi-index
python -m quantlab.cli --task factor-combo
python -m quantlab.cli --task data-pipeline
```

---

## 可选归档模块

部分“可选/历史”功能已迁移到 `archive/strategy_lab_optional/`（例如 dashboard、ensemble、signal_service 等），不再作为主包运行路径的一部分。
