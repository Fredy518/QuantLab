# Multi-Index Timing 实验模块

本文档说明 `multi_index_timing` 模块的设计、使用方式和扩展方法。

## 概述

Multi-Index Timing（多指数择时）是一个用于预测 A 股市场主要指数未来收益方向的实验模块。该模块采用面板数据结构，通过统一模型架构实现跨指数信息共享。

### 核心目标

- 预测未来 N 日（1/5/10）的收益方向
- 基于预测结果构建择时策略
- 支持回测和实盘两种运行模式

### 支持的指数

| 指数代码 | 指数名称 |
|----------|----------|
| HS300 | 沪深300 |
| ZZ500 | 中证500 |
| ZZ1000 | 中证1000 |
| CYB | 创业板 |
| ZZQZ | 中证全指 |

## 架构设计

### 模块位置

```
src/quantlab/strategy_lab/
└── experiment/
    └── multi_index_timing/
        ├── __init__.py
        ├── config.py           # 配置加载与验证
        ├── features.py         # FeatureLoader + PanelBuilder
        ├── labels.py           # LabelGenerator（回归/分类标签）
        ├── model_trainer.py    # ModelTrainer（包装 LightGBM）
        ├── evaluator.py        # Evaluator（统计 + 经济指标）
        ├── pipeline.py         # MultiIndexTimingPipeline
        ├── serializers.py      # ModelSerializer + PredictionSerializer
        └── README.md
```

### 组件关系

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│ ConfigLoader│───▶│FeatureLoader│───▶│ PanelBuilder│
└─────────────┘    └─────────────┘    └─────────────┘
                                            │
                                            ▼
┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│  Evaluator  │◀───│ModelTrainer │◀───│LabelGenerator│
└─────────────┘    └─────────────┘    └─────────────┘
       │
       ▼
┌─────────────┐    ┌─────────────┐
│ Serializers │───▶│   Signal    │
└─────────────┘    └─────────────┘
```

### 继承关系

`MultiIndexTimingPipeline` 继承自 `BasePipeline`，遵循统一的实验管道接口：

```python
from quantlab.strategy_lab.experiment import BasePipeline, PipelineResult

class MultiIndexTimingPipeline(BasePipeline):
    PIPELINE_TYPE = "multi_index_timing"
    STAGES = ["load_data", "build_panel", "generate_labels", 
              "train_model", "evaluate", "save_results"]
    
    def run(self, start_date=None, end_date=None) -> PipelineResult:
        ...
```

## 使用方式

### 方式一：命令行

```bash
# 回测模式，5日预测窗口
python -m quantlab.strategy_lab.runner.run_multi_index_timing --mode backtest --window 5

# Live 模式，10日预测窗口
python -m quantlab.strategy_lab.runner.run_multi_index_timing --mode live --window 10

# 指定日期范围
python -m quantlab.strategy_lab.runner.run_multi_index_timing --start 2020-01-01 --end 2023-12-31

# 详细输出
python -m quantlab.strategy_lab.runner.run_multi_index_timing -v
```

### 方式二：Pipeline 类

```python
from quantlab.strategy_lab.experiment import MultiIndexTimingPipeline

# 使用配置字典
config = {
    'prediction_window': 5,
    'mode': 'backtest',
    'output_dir': 'outputs/experiments/multi_index_timing',
    'model': {
        'task': 'regression',
        'hyperparams': {
            'num_leaves': 31,
            'learning_rate': 0.05,
        }
    },
    'cv': {
        'strategy': 'expanding',
        'n_splits': 5,
    }
}

pipeline = MultiIndexTimingPipeline(config)
result = pipeline.run(start_date='2020-01-01', end_date='2023-12-31')

# 检查结果
if result.is_success:
    print(f"Metrics: {result.metrics}")
    print(f"Output: {result.output_path}")
else:
    print(f"Error: {result.error_message}")
```

### 方式三：使用配置文件

```python
from quantlab.strategy_lab.experiment import MultiIndexTimingPipeline

# 使用 YAML 配置文件
pipeline = MultiIndexTimingPipeline('src/quantlab/strategy_lab/configs/multi_index_timing/config.yaml')
result = pipeline.run()
```

### 方式四：Runner 工厂

```python
from quantlab.strategy_lab.runner import RunnerFactory

runner = RunnerFactory.create_runner('multi_index_timing', config)
result = runner.run()
```

## 配置说明

配置文件位于 `src/quantlab/strategy_lab/configs/multi_index_timing/config.yaml`：

```yaml
# 预测配置
prediction:
  windows: [1, 5, 10]      # 支持的预测窗口
  default_window: 5        # 默认窗口

# 标签配置
labels:
  quantile_lookback: 756   # 滚动分位数回看窗口（约3年）
  quantile_thresholds: [0.2, 0.4, 0.6, 0.8]  # 5分类阈值

# 模型配置
model:
  type: lightgbm
  task: regression         # 或 'classification'
  hyperparams:
    num_leaves: 31
    learning_rate: 0.05
    n_estimators: 500
    max_depth: -1
    min_child_samples: 20
    subsample: 0.8
    colsample_bytree: 0.8

# 交叉验证配置
cv:
  strategy: expanding      # 或 'rolling'
  n_splits: 5
  min_train_size: 504      # 约2年

# 评估配置
evaluation:
  timing_threshold: 0.55   # 择时阈值
  transaction_cost: 0.0    # 交易成本

# 特征配置
features:
  exclude_datasets: []     # 排除的数据集
  missing_col_threshold: 0.3  # 列缺失率阈值
  missing_row_threshold: 0.5  # 行缺失率阈值

# 其他
random_seed: 2025
mode: backtest             # 或 'live'
output_dir: outputs/experiments/multi_index_timing
```

### 运行模式说明

| 模式 | 说明 |
|------|------|
| `backtest` | 使用历史数据进行回测，包含交叉验证，严格区分训练/测试集 |
| `live` | 使用全部可用数据训练，生成最新预测用于实盘 |

## 核心组件

### FeatureLoader

从 DataRegistry 自动加载所有已注册数据集：

```python
from quantlab.strategy_lab.experiment.multi_index_timing import FeatureLoader

loader = FeatureLoader({
    'exclude_datasets': ['some_dataset'],
    'missing_col_threshold': 0.3,
})

features = loader.load_all_features(
    start_date='2020-01-01',
    end_date='2023-12-31',
)
```

### PanelBuilder

构建 (trade_date, index_id) 面板数据结构：

```python
from quantlab.strategy_lab.experiment.multi_index_timing import PanelBuilder

builder = PanelBuilder()
panel = builder.build_panel(features)
# panel.index: MultiIndex (trade_date, index_id)
```

### LabelGenerator

生成回归和分类标签：

```python
from quantlab.strategy_lab.experiment.multi_index_timing import LabelGenerator

generator = LabelGenerator({
    'windows': [1, 5, 10],
    'quantile_lookback': 756,
})

# 回归标签（未来收益）
labels, valid_mask = generator.generate_regression_labels(
    index_returns, window=5
)

# 分类标签（分位数分类）
labels, valid_mask = generator.generate_classification_labels(
    index_returns, window=5
)
```

### ModelTrainer

统一模型训练器：

```python
from quantlab.strategy_lab.experiment.multi_index_timing import ModelTrainer

trainer = ModelTrainer({
    'hyperparams': {...},
    'cv_strategy': 'expanding',
    'n_splits': 5,
})

model, metrics = trainer.train(X, y, task_type='regression')
feature_importance = trainer.get_feature_importance(model)
```

### Evaluator

模型评估器：

```python
from quantlab.strategy_lab.experiment.multi_index_timing import Evaluator

evaluator = Evaluator({
    'timing_threshold': 0.55,
})

# 回归指标
regression_metrics = evaluator.evaluate_regression(y_true, y_pred)

# 经济指标
economic_metrics = evaluator.evaluate_economic(predictions, index_returns)
```

## 输出结构

运行结果保存在 `outputs/experiments/multi_index_timing/{run_id}/`：

```
{run_id}/
├── model.pkl              # 训练好的模型
├── metadata.json          # 模型元数据
├── predictions.parquet    # 预测结果
├── feature_importance.csv # 特征重要性
└── metrics.json           # 评估指标
```

### 预测结果 Schema

| 字段 | 类型 | 说明 |
|------|------|------|
| trade_date | datetime | 交易日期 |
| index_id | str | 指数代码 |
| prediction | float | 模型预测值 |
| prediction_window | int | 预测窗口 |

## 扩展方法

### 添加新的特征

1. 在 `data_infra/fetchers/` 中创建新的 fetcher
2. 在 `data_infra/registry.py` 中注册数据集
3. FeatureLoader 会自动发现并加载新特征

### 添加新的模型类型

1. 在 `model/` 目录创建新的训练器类
2. 在 `TrainerFactory` 中注册
3. 在 `model_trainer.py` 中添加支持

```python
# model_trainer.py
from quantlab.strategy_lab.model import TrainerFactory

class ModelTrainer:
    def train(self, X, y, task_type='regression'):
        trainer = TrainerFactory.create_trainer(
            self.config.get('model_type', 'lightgbm'),
            self.config
        )
        return trainer.train(X, y)
```

### 自定义评估指标

1. 在 `src/quantlab/strategy_lab/validation/metrics_calculator.py` 中添加新指标
2. 在 `evaluator.py` 中调用新指标

```python
from quantlab.strategy_lab.validation import MetricsCalculator

class Evaluator:
    def evaluate_custom(self, y_true, y_pred):
        metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
        # 添加自定义指标
        metrics['custom_metric'] = self._compute_custom(y_true, y_pred)
        return metrics
```

### 创建新的 Pipeline 阶段

继承 `MultiIndexTimingPipeline` 并重写相关方法：

```python
class CustomMultiIndexTimingPipeline(MultiIndexTimingPipeline):
    STAGES = [..., "custom_stage", ...]
    
    def run(self, **kwargs):
        # 在适当位置调用自定义阶段
        ...
        self._log_stage_start("custom_stage")
        custom_result = self._custom_stage(data)
        self._log_stage_end("custom_stage")
        ...
    
    def _custom_stage(self, data):
        # 自定义逻辑
        pass
```

## 信号组件集成

将预测结果接入回测框架：

```python
from quantlab.strategy_lab.components.signals.sg_multi_index_model import MultiIndexModelSignal

# 加载预测结果
signal = MultiIndexModelSignal(
    prediction_path='outputs/experiments/multi_index_timing/{run_id}/predictions.parquet',
    threshold=0.55,
    prediction_window=5
)

# 获取信号
position = signal.generate_signal(date='2024-01-15', index_id='HS300')
# 返回 1.0（满仓）或 0.0（空仓）

# 批量获取
signals = signal.get_signals(
    dates=['2024-01-15', '2024-01-16'],
    index_id='HS300'
)
```

## 测试

运行模块测试：

```bash
# 运行所有 multi_index_timing 测试
pytest src/quantlab/strategy_lab/tests/test_experiment/test_multi_index_timing/ -v

# 运行特定测试
pytest src/quantlab/strategy_lab/tests/test_experiment/test_multi_index_timing/test_pipeline.py -v
```

## 注意事项

1. **数据一致性**：FeatureLoader 的 ffill 逻辑与 `data_infra/cleaners` 保持一致
2. **前视偏差**：滚动分位数使用 `shift(1)` 确保只用历史数据
3. **索引约定**：
   - Panel 使用 MultiIndex (trade_date, index_id)
   - index_id 使用字符串标识：'HS300', 'ZZ500', 'ZZ1000', 'CYB', 'ZZQZ'
4. **交易成本**：当前 `transaction_cost` 字段未真正进入收益计算，后续可扩展

## 相关文档

- [架构文档](../strategy_lab/ARCHITECTURE.md) - 整体架构设计
- [API 参考](../strategy_lab/API_REFERENCE.md) - API 详细说明
- [各层说明](../strategy_lab/LAYERS.md) - 分层架构详解
