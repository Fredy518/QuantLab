# Multi-Index Timing Prediction System

多指数择时预测框架，用于预测 A 股 5 个主要指数（沪深300、中证500、中证1000、创业板、中证全指）的未来收益方向。

## 概述

本系统采用面板数据结构，通过统一模型架构实现跨指数信息共享。核心目标是预测未来 N 日（1/5/10）的收益方向，并基于预测结果构建择时策略。

### 主要特性

- **面板数据结构**：(trade_date, index_id) 长表格式，便于统一模型训练
- **特征自动发现**：从 DataRegistry 自动加载所有已注册数据集
- **滚动分位数标签**：使用 756 日滚动窗口计算分类阈值，避免前视偏差
- **统一模型**：使用 index_id one-hot 编码，让模型学习跨指数的共享模式
- **完整评估**：统计指标（R², 方向准确率）+ 经济指标（年化收益、夏普比率、最大回撤）

## 快速开始

### 命令行使用

```bash
# 回测模式，5日预测窗口
python -m strategy_lab_hky.runner.run_multi_index_timing --mode backtest --window 5

# Live 模式，10日预测窗口
python -m strategy_lab_hky.runner.run_multi_index_timing --mode live --window 10

# 指定日期范围
python -m strategy_lab_hky.runner.run_multi_index_timing --start 2020-01-01 --end 2023-12-31

# 详细输出
python -m strategy_lab_hky.runner.run_multi_index_timing -v
```

### 编程接口

```python
from strategy_lab_hky.runner.run_multi_index_timing import run_pipeline, run_backtest

# 方式 1：使用便捷函数
results = run_pipeline(mode='backtest', prediction_window=5)
print(results['metrics'])

# 方式 2：使用 Pipeline 类
from strategy_lab_hky.experiment.multi_index_timing import MultiIndexTimingPipeline

pipeline = MultiIndexTimingPipeline(
    prediction_window=5,
    mode='backtest'
)
results = pipeline.run(start_date='2020-01-01', end_date='2023-12-31')
```

## 模块结构

```
multi_index_timing/
├── __init__.py
├── config.py           # 配置加载与验证
├── features.py         # FeatureLoader + PanelBuilder
├── labels.py           # LabelGenerator（回归/分类标签）
├── model_trainer.py    # ModelTrainer（包装 LightGBM）
├── evaluator.py        # Evaluator（统计 + 经济指标）
├── serializers.py      # ModelSerializer + PredictionSerializer
└── README.md           # 本文档
```

### 相关文件

```
configs/
└── multi_index_timing.yaml    # 配置文件

runners/
└── run_multi_index_timing.py  # 流水线运行器

components/signals/
└── sg_multi_index_model.py    # 信号组件（接入回测框架）

tests/
├── test_feature_loader.py
├── test_panel_builder.py
├── test_label_generator.py
├── test_model_trainer.py
├── test_evaluator.py
├── test_serializers.py
├── test_multi_index_timing_config.py
└── test_multi_index_signal.py
```

## 流水线流程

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

## 配置说明

配置文件位于 `configs/multi_index_timing/config.yaml`：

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
    # ...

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
```

### 运行模式说明

- **backtest**: 使用历史数据进行回测，包含交叉验证，严格区分训练/测试集
- **live**: 使用全部可用数据训练，生成最新预测用于实盘

注：`train` 模式通过 runner 脚本控制，不作为 Config 的外显模式字段。

## 输出结构

运行结果保存在 `outputs/experiments/multi_index_timing/{run_id}/`：

```
{run_id}/
├── model.pkl              # 训练好的模型
├── metadata.json          # 模型元数据
└── predictions.parquet    # 预测结果
```

### 预测结果 Schema

```
trade_date (datetime): 交易日期
index_id (str): 指数代码 ['HS300', 'ZZ500', 'ZZ1000', 'CYB', 'ZZQZ']
prediction (float): 模型预测值
prediction_window (int): 预测窗口
```

## 信号组件使用

将预测结果接入回测框架：

```python
from strategy_lab_hky.components.signals.sg_multi_index_model import MultiIndexModelSignal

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

运行所有测试：

```bash
# 运行 multi_index_timing 相关测试
pytest strategy_lab_hky/tests/test_feature_loader.py \
       strategy_lab_hky/tests/test_panel_builder.py \
       strategy_lab_hky/tests/test_label_generator.py \
       strategy_lab_hky/tests/test_model_trainer.py \
       strategy_lab_hky/tests/test_evaluator.py \
       strategy_lab_hky/tests/test_serializers.py \
       strategy_lab_hky/tests/test_multi_index_timing_config.py \
       strategy_lab_hky/tests/test_multi_index_signal.py \
       -v
```

测试覆盖 21 个正确性属性（Property-Based Testing），使用 Hypothesis 框架。

## 设计文档

详细设计请参考：
- `.kiro/specs/multi-index-timing/requirements.md` - 需求文档
- `.kiro/specs/multi-index-timing/design.md` - 设计文档
- `.kiro/specs/multi-index-timing/tasks.md` - 实现任务

## 注意事项

1. **数据一致性**：FeatureLoader 的 ffill 逻辑与 `data_infra/cleaners` 保持一致
2. **前视偏差**：滚动分位数使用 `shift(1)` 确保只用历史数据
3. **索引约定**：
   - Panel 使用 MultiIndex (trade_date, index_id)
   - index_id 使用字符串标识：'HS300', 'ZZ500', 'ZZ1000', 'CYB', 'ZZQZ'
4. **交易成本**：当前 `transaction_cost` 字段未真正进入收益计算，后续可扩展
