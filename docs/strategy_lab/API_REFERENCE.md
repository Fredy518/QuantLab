# Strategy Lab HKY API 参考

本文档列出 `quantlab.strategy_lab` 各层的公共 API 和使用示例。

## 目录

- [Core Layer API](#core-layer-api)
- [Data Layer API](#data-layer-api)
- [Model Layer API](#model-layer-api)
- [Validation Layer API](#validation-layer-api)
- [Analysis Layer API](#analysis-layer-api)
- [Experiment Layer API](#experiment-layer-api)
- [Runner Layer API](#runner-layer-api)

---

## Core Layer API

### ConfigManager

统一配置管理器。

```python
from quantlab.strategy_lab.core import ConfigManager
```

#### `load_config(config_path, config_type='yaml') -> dict`

加载配置文件。

**参数**:
- `config_path` (str): 配置文件路径
- `config_type` (str): 配置类型，'yaml' 或 'python'

**返回**: dict - 配置字典

**示例**:
```python
# 加载 YAML 配置
config = ConfigManager.load_config('src/quantlab/strategy_lab/configs/global.yaml')

# 加载 Python 配置
config = ConfigManager.load_config('src/quantlab/strategy_lab/configs/config.py', config_type='python')
```


#### `validate_config(config, schema) -> dict`

验证配置。

**参数**:
- `config` (dict): 配置字典
- `schema` (dict): 验证模式

**返回**: dict - 验证后的配置

**异常**: `ConfigValidationError` - 配置验证失败

**示例**:
```python
schema = {
    'required': ['model_type', 'data_dir'],
    'types': {'model_type': str, 'n_splits': int}
}
validated = ConfigManager.validate_config(config, schema)
```

#### `merge_configs(base, override) -> dict`

合并配置（override 优先级更高）。

**参数**:
- `base` (dict): 基础配置
- `override` (dict): 覆盖配置

**返回**: dict - 合并后的配置

**示例**:
```python
base = {'model_type': 'lightgbm', 'n_splits': 5}
override = {'n_splits': 10}
merged = ConfigManager.merge_configs(base, override)
# {'model_type': 'lightgbm', 'n_splits': 10}
```

### 异常类

```python
from quantlab.strategy_lab.core import (
    ConfigValidationError,
    ConfigNotFoundError,
)
```

| 异常 | 说明 |
|------|------|
| `ConfigValidationError` | 配置验证失败 |
| `ConfigNotFoundError` | 配置文件不存在 |

---

## Data Layer API

### FeatureLoader

特征加载器。

```python
from quantlab.strategy_lab.data import FeatureLoader
```

#### `__init__(base_dir='data/')`

初始化加载器。

**参数**:
- `base_dir` (str): 数据目录

#### `load(file_path, **kwargs) -> pd.DataFrame`

加载单个特征文件。

**参数**:
- `file_path` (str): 相对于 base_dir 的文件路径
- `**kwargs`: 传递给 pandas 的参数

**返回**: pd.DataFrame

**示例**:
```python
loader = FeatureLoader('data/')
df = loader.load('monthly/valuation.csv')
```

#### `load_multiple(file_paths) -> Dict[str, pd.DataFrame]`

加载多个特征文件。

**参数**:
- `file_paths` (List[str]): 文件路径列表

**返回**: Dict[str, pd.DataFrame] - 文件名到 DataFrame 的映射

**示例**:
```python
features = loader.load_multiple([
    'monthly/valuation.csv',
    'weekly/market_breadth.csv'
])
```

### FeatureBuilder

特征构建器。

```python
from quantlab.strategy_lab.data import FeatureBuilder
```

#### `__init__(config)`

初始化构建器。

**参数**:
- `config` (dict): 特征配置

#### `build(data) -> Tuple[pd.DataFrame, pd.Series]`

构建特征和标签。

**参数**:
- `data` (pd.DataFrame): 原始数据

**返回**: Tuple[pd.DataFrame, pd.Series] - (特征, 标签)

**示例**:
```python
builder = FeatureBuilder({
    'feature_cols': ['ERP', 'MA50_Ratio'],
    'label_col': 'future_return_5d'
})
X, y = builder.build(raw_data)
```

### DataAdapter

数据适配器。

```python
from quantlab.strategy_lab.data import DataAdapter
```

#### `align_data(features, prices) -> pd.DataFrame`

对齐特征和价格数据。

**参数**:
- `features` (pd.DataFrame): 特征数据
- `prices` (pd.DataFrame): 价格数据

**返回**: pd.DataFrame - 对齐后的数据

**示例**:
```python
adapter = DataAdapter()
aligned = adapter.align_data(features, prices)
```

---

## Model Layer API

### TrainerFactory

训练器工厂。

```python
from quantlab.strategy_lab.model import TrainerFactory
```

#### `create_trainer(model_type, config) -> BaseTrainer`

创建训练器。

**参数**:
- `model_type` (str): 模型类型 ('lightgbm', 'random_forest', 'decision_tree')
- `config` (dict): 模型配置

**返回**: BaseTrainer - 训练器实例

**示例**:
```python
trainer = TrainerFactory.create_trainer('lightgbm', {
    'num_leaves': 31,
    'learning_rate': 0.05,
    'n_estimators': 100
})
```

### BaseTrainer

训练器基类。

```python
from quantlab.strategy_lab.model import BaseTrainer
```

#### `train(X, y) -> TrainResult`

训练模型。

**参数**:
- `X` (pd.DataFrame): 特征
- `y` (pd.Series): 标签

**返回**: TrainResult - 训练结果

**示例**:
```python
result = trainer.train(X_train, y_train)
print(f"R²: {result.metrics['r2']:.4f}")
```

#### `predict(model, X) -> np.ndarray`

预测。

**参数**:
- `model`: 训练好的模型
- `X` (pd.DataFrame): 特征

**返回**: np.ndarray - 预测值

**示例**:
```python
y_pred = trainer.predict(result.model, X_test)
```

#### `time_series_cv(X, y, n_splits=5) -> List[float]`

时间序列交叉验证。

**参数**:
- `X` (pd.DataFrame): 特征
- `y` (pd.Series): 标签
- `n_splits` (int): 折数

**返回**: List[float] - 各折的分数

### TrainResult

训练结果数据类。

```python
from quantlab.strategy_lab.model import TrainResult
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `model` | Any | 训练好的模型 |
| `metrics` | Dict[str, float] | 评估指标 |
| `feature_importance` | pd.DataFrame | 特征重要性 |
| `cv_scores` | List[float] | CV 分数 |

### ModelManager

模型管理器。

```python
from quantlab.strategy_lab.model import ModelManager
```

#### `save_model(model, name, metadata=None)`

保存模型。

**参数**:
- `model`: 模型对象
- `name` (str): 模型名称
- `metadata` (dict): 元数据

#### `load_model(name) -> Any`

加载模型。

**参数**:
- `name` (str): 模型名称

**返回**: 模型对象

---

## Validation Layer API

### MetricsCalculator

指标计算器。

```python
from quantlab.strategy_lab.validation import MetricsCalculator
```

#### `compute_regression_metrics(y_true, y_pred) -> RegressionMetrics`

计算回归指标。

**参数**:
- `y_true`: 真实值
- `y_pred`: 预测值

**返回**: RegressionMetrics

**示例**:
```python
metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
print(f"R²: {metrics.r2:.4f}")
print(f"MSE: {metrics.mse:.4f}")
print(f"MAE: {metrics.mae:.4f}")
print(f"方向准确率: {metrics.directional_accuracy:.2%}")
```

#### `compute_classification_metrics(y_true, y_pred, y_prob=None) -> ClassificationMetrics`

计算分类指标。

**参数**:
- `y_true`: 真实标签
- `y_pred`: 预测标签
- `y_prob`: 预测概率（可选）

**返回**: ClassificationMetrics

**示例**:
```python
metrics = MetricsCalculator.compute_classification_metrics(y_true, y_pred, y_prob)
print(f"Accuracy: {metrics.accuracy:.2%}")
print(f"AUC: {metrics.auc:.4f}")
```

### RegressionMetrics

回归指标数据类。

| 字段 | 类型 | 说明 |
|------|------|------|
| `r2` | float | R² 决定系数 |
| `mse` | float | 均方误差 |
| `mae` | float | 平均绝对误差 |
| `directional_accuracy` | float | 方向准确率 |

### ClassificationMetrics

分类指标数据类。

| 字段 | 类型 | 说明 |
|------|------|------|
| `accuracy` | float | 准确率 |
| `auc` | float | AUC |
| `precision` | float | 精确率 |
| `recall` | float | 召回率 |
| `f1` | float | F1 分数 |

### TimeSeriesCV

时间序列交叉验证。

```python
from quantlab.strategy_lab.validation import TimeSeriesCV
```

#### `__init__(n_splits=5, gap=0)`

初始化。

**参数**:
- `n_splits` (int): 折数
- `gap` (int): 训练集和测试集之间的间隔

#### `split(X) -> Iterator[Tuple[np.ndarray, np.ndarray]]`

生成训练/测试索引。

**参数**:
- `X`: 数据

**返回**: Iterator - (train_idx, test_idx) 元组

**示例**:
```python
cv = TimeSeriesCV(n_splits=5, gap=1)
for train_idx, test_idx in cv.split(X):
    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    # 训练和评估
```

---

## Analysis Layer API

### PerformanceAnalyzer

性能分析器。

```python
from quantlab.strategy_lab.analysis import PerformanceAnalyzer
```

#### `analyze(equity_curve, benchmark=None) -> PerformanceReport`

分析策略性能。

**参数**:
- `equity_curve` (pd.Series): 权益曲线
- `benchmark` (pd.Series): 基准曲线（可选）

**返回**: PerformanceReport

**示例**:
```python
analyzer = PerformanceAnalyzer()
report = analyzer.analyze(equity_curve, benchmark)
print(f"年化收益: {report.annual_return:.2%}")
print(f"夏普比率: {report.sharpe_ratio:.2f}")
```

### EconomicMetrics

经济指标计算。

```python
from quantlab.strategy_lab.analysis import EconomicMetrics
```

#### `annualized_return(returns) -> float`

计算年化收益。

**参数**:
- `returns` (pd.Series): 收益率序列

**返回**: float - 年化收益率

#### `sharpe_ratio(returns, risk_free_rate=0.0) -> float`

计算夏普比率。

**参数**:
- `returns` (pd.Series): 收益率序列
- `risk_free_rate` (float): 无风险利率

**返回**: float - 夏普比率

#### `max_drawdown(equity_curve) -> float`

计算最大回撤。

**参数**:
- `equity_curve` (pd.Series): 权益曲线

**返回**: float - 最大回撤

**示例**:
```python
annual_ret = EconomicMetrics.annualized_return(returns)
sharpe = EconomicMetrics.sharpe_ratio(returns, risk_free_rate=0.02)
max_dd = EconomicMetrics.max_drawdown(equity_curve)
```

### ICAnalyzer

IC/IR 分析。

```python
from quantlab.strategy_lab.analysis import ICAnalyzer
```

#### `compute_ic(factor_values, returns) -> float`

计算横截面 IC。

**参数**:
- `factor_values` (pd.Series): 因子值
- `returns` (pd.Series): 收益率

**返回**: float - IC 值

#### `ic_statistics(ic_series) -> dict`

计算 IC 统计。

**参数**:
- `ic_series` (pd.Series): IC 序列

**返回**: dict - 包含 mean, std, ir, t_stat 等

**示例**:
```python
analyzer = ICAnalyzer()
ic = analyzer.compute_ic(factor_values, returns)
stats = analyzer.ic_statistics(ic_series)
print(f"IC 均值: {stats['mean']:.4f}")
print(f"IC IR: {stats['ir']:.4f}")
```

---

## Experiment Layer API

### BasePipeline

管道基类。

```python
from quantlab.strategy_lab.experiment import BasePipeline
```

#### `run() -> PipelineResult`

执行管道。

**返回**: PipelineResult - 管道结果

### MultiIndexTimingPipeline

多指数择时管道。

```python
from quantlab.strategy_lab.experiment import MultiIndexTimingPipeline
```

#### `__init__(config)`

初始化管道。

**参数**:
- `config` (dict): 配置字典

#### `run() -> PipelineResult`

执行多指数择时实验。

**返回**: PipelineResult

**示例**:
```python
pipeline = MultiIndexTimingPipeline({
    'indices': ['000300.SH', '000905.SH'],
    'model_type': 'lightgbm',
    'start_date': '2015-01-01',
    'end_date': '2023-12-31'
})
result = pipeline.run()
print(f"训练 R²: {result.train_metrics['r2']:.4f}")
```

### FactorCombinationPipeline

因子组合管道。

```python
from quantlab.strategy_lab.experiment import FactorCombinationPipeline
```

#### `__init__(config)`

初始化管道。

**参数**:
- `config` (dict): 配置字典

#### `run() -> PipelineResult`

执行因子组合实验。

**返回**: PipelineResult

**示例**:
```python
pipeline = FactorCombinationPipeline({
    'factors': ['ERP', 'MA50_Ratio', 'PCR'],
    'combination_method': 'equal_weight',
    'start_date': '2015-01-01'
})
result = pipeline.run()
print(f"IC 均值: {result.ic_mean:.4f}")
```

---

## Runner Layer API

### RunnerFactory

运行器工厂。

```python
from quantlab.strategy_lab.runner import RunnerFactory
```

#### `create_runner(runner_type, config) -> BaseRunner`

创建运行器。

**参数**:
- `runner_type` (str): 运行器类型
- `config` (Union[str, dict]): 配置路径或配置字典

**返回**: BaseRunner - 运行器实例

**支持的运行器类型**:
- `'single'`: 单策略运行器
- `'batch'`: 批量运行器
- `'robustness'`: 稳健性测试运行器
- `'multi_index_timing'`: 多指数择时运行器
- `'factor_combination'`: 因子组合运行器
- `'comparison'`: 对比运行器

**示例**:
```python
runner = RunnerFactory.create_runner('single', 'config.yaml')
result = runner.run()
```

### BaseRunner

运行器基类。

```python
from quantlab.strategy_lab.runner import BaseRunner
```

#### `__init__(config)`

初始化运行器。

**参数**:
- `config` (Union[str, dict]): 配置路径或配置字典

#### `run() -> RunResult`

执行运行。

**返回**: RunResult - 运行结果

### RunResult

运行结果数据类。

```python
from quantlab.strategy_lab.runner import RunResult, RunStatus
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `status` | RunStatus | 运行状态 |
| `metrics` | Dict[str, Any] | 指标 |
| `output_path` | str | 输出路径 |
| `error_message` | Optional[str] | 错误信息 |

### RunStatus

运行状态枚举。

```python
from quantlab.strategy_lab.runner import RunStatus
```

| 值 | 说明 |
|------|------|
| `SUCCESS` | 成功 |
| `FAILED` | 失败 |
| `PARTIAL` | 部分成功 |

### 命令行接口

所有运行器都支持命令行调用：

```bash
# 单策略运行
python -m quantlab.strategy_lab.runner.run_single --config config.yaml

# 批量运行
python -m quantlab.strategy_lab.runner.run_batch --config batch_config.yaml

# 稳健性测试
python -m quantlab.strategy_lab.runner.run_robustness --config robustness_config.yaml

# 多指数择时
python -m quantlab.strategy_lab.runner.run_multi_index_timing --config mit_config.yaml

# 因子组合
python -m quantlab.strategy_lab.runner.run_factor_combination --config fc_config.yaml

# 对比运行
python -m quantlab.strategy_lab.runner.run_comparison --config comparison_config.yaml
```

---

## 完整示例

### 示例 1: 单策略回测

```python
from quantlab.strategy_lab.core import ConfigManager
from quantlab.strategy_lab.data import FeatureLoader, FeatureBuilder
from quantlab.strategy_lab.model import TrainerFactory
from quantlab.strategy_lab.validation import MetricsCalculator
from quantlab.strategy_lab.analysis import PerformanceAnalyzer

# 1. 加载配置
config = ConfigManager.load_config('src/quantlab/strategy_lab/configs/single_strategy.yaml')

# 2. 加载数据
loader = FeatureLoader(config['data_dir'])
features = loader.load('monthly/valuation.csv')

# 3. 构建特征
builder = FeatureBuilder(config['feature_config'])
X, y = builder.build(features)

# 4. 训练模型
trainer = TrainerFactory.create_trainer('lightgbm', config['model_params'])
result = trainer.train(X, y)

# 5. 评估
metrics = MetricsCalculator.compute_regression_metrics(y, result.model.predict(X))
print(f"R²: {metrics.r2:.4f}")

# 6. 分析
analyzer = PerformanceAnalyzer()
report = analyzer.analyze(equity_curve)
print(f"夏普比率: {report.sharpe_ratio:.2f}")
```

### 示例 2: 使用 Runner 简化流程

```python
from quantlab.strategy_lab.runner import RunnerFactory

# 一行代码完成整个流程
runner = RunnerFactory.create_runner('single', 'src/quantlab/strategy_lab/configs/single_strategy.yaml')
result = runner.run()

print(f"状态: {result.status.value}")
print(f"R²: {result.metrics['r2']:.4f}")
print(f"输出: {result.output_path}")
```

### 示例 3: 多指数择时实验

```python
from quantlab.strategy_lab.experiment import MultiIndexTimingPipeline

pipeline = MultiIndexTimingPipeline({
    'indices': ['000300.SH', '000905.SH', '000852.SH'],
    'model_type': 'lightgbm',
    'feature_config': {
        'feature_cols': ['ERP', 'MA50_Ratio', 'PCR'],
        'label_col': 'future_return_5d'
    },
    'start_date': '2015-01-01',
    'end_date': '2023-12-31'
})

result = pipeline.run()
for idx, metrics in result.index_metrics.items():
    print(f"{idx}: R²={metrics['r2']:.4f}, 夏普={metrics['sharpe']:.2f}")
```
