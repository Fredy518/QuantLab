# Strategy Lab API 参考（可选）

本文档列出 `quantlab.strategy_lab` 的主要公共接口（按 Layer 分组），并给出推荐的导入方式。

> strategy_lab 属于可选工具箱；新项目优先使用 Stable Core（例如 `quantlab.data.FeatureLoader`、`quantlab.eval.*`）。

## 导入方式

- 分层导入（推荐）：`quantlab.strategy_lab.core|data|model|validation|analysis|experiment|runner`
- 顶层导出（便捷）：`from quantlab.strategy_lab import ...`（惰性导入，见 `src/quantlab/strategy_lab/__init__.py`）

> 说明：`runner/*.py` / `experiment/*.py` 不提供 `python -m ...` 入口；统一通过 `python -m quantlab.cli --task <task>` 调用。

---

## Core Layer（`quantlab.strategy_lab.core`）

```python
from quantlab.strategy_lab.core import (
    ConfigManager,
    ConfigError,
    ConfigNotFoundError,
    ConfigValidationError,
    get_logger,
    setup_logging,
    ExperimentTracker,
    get_tracker,
    StrategyFactory,
    StrategyConfig,
)
```

常用示例：

```python
config = ConfigManager.load_config("configs/strategy/multi_index_timing/config.yaml")
```

---

## Data Layer（`quantlab.strategy_lab.data`）

```python
from quantlab.strategy_lab.data import (
    FeatureBuilder,
    LabelConfig,
    FeatureTransformer,
    FeatureSpec,
    TransformError,
    DataAligner,
    IndicatorLoader,
    DbKDataLoader,
    load_index_kdata,
    get_trading_calendar,
)
```

---

## Model Layer（`quantlab.strategy_lab.model`）

```python
from quantlab.strategy_lab.model import (
    BaseMLModel,
    LGBMClassifierModel,
    LGBMRegressorModel,
    SklearnRFModel,
    SklearnDTModel,
    SklearnRFRegressorModel,
    SklearnDTRegressorModel,
    AutoGluonTabularModel,
    ModelManager,
    ModelMetadata,
    BaseTrainer,
    TrainResult,
    TrainerFactory,
)
```

---

## Validation Layer（`quantlab.strategy_lab.validation`）

```python
from quantlab.strategy_lab.validation import (
    MetricsCalculator,
    RegressionMetrics,
    ClassificationMetrics,
    TimeSeriesCV,
    create_cv,
    create_validator,
    SignificanceTest,
)
```

---

## Analysis Layer（`quantlab.strategy_lab.analysis`）

```python
from quantlab.strategy_lab.analysis import (
    PerformanceMetrics,
    calculate_metrics,
    EconomicMetrics,
    EconomicMetricsCalculator,
    ICStats,
    CrossSectionalICAnalyzer,
    FeatureSelector,
    FeatureReducer,
)
```

---

## Experiment Layer（`quantlab.strategy_lab.experiment`）

```python
from quantlab.strategy_lab.experiment import (
    BasePipeline,
    PipelineResult,
    MultiIndexTimingPipeline,
    FactorCombinationPipeline,
)
```

---

## Runner Layer（`quantlab.strategy_lab.runner`）

```python
from quantlab.strategy_lab.runner import (
    BaseRunner,
    RunResult,
    RunStatus,
    RunnerFactory,
    SingleRunner,
    BatchRunner,
    RobustnessRunner,
    MultiIndexTimingRunner,
    FactorCombinationRunner,
    ComparisonRunner,
)
```

---

## 统一 CLI（仓库入口）

```bash
python -m quantlab.cli --task single
python -m quantlab.cli --task multi-index
python -m quantlab.cli --task factor-combo
python -m quantlab.cli --task data-pipeline
```

如需传入更丰富的参数（例如日期范围/策略选项/训练超参），请用编程方式构造 `config` 字典或传入配置文件路径来实例化 Runner/Pipeline。
