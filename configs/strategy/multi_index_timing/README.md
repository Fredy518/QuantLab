# Multi-Index Timing Configuration

多指数择时预测框架配置说明。

## 配置文件

- `config.yaml` - 主配置文件，包含所有可配置参数

## 配置项说明

### prediction（预测配置）

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `windows` | list[int] | [1, 5, 10] | 支持的预测窗口（交易日） |
| `default_window` | int | 5 | 默认预测窗口 |

### labels（标签配置）

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `quantile_lookback` | int | 756 | 滚动分位数回看窗口（约3年） |
| `quantile_thresholds` | list[float] | [0.2, 0.4, 0.6, 0.8] | 分位数阈值，用于多分类标签 |

### model（模型配置）

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `type` | str | "lightgbm" | 模型类型 |
| `task` | str | "regression" | 任务类型（regression/classification） |
| `hyperparams` | dict | - | 模型超参数 |

#### LightGBM 超参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `num_leaves` | 31 | 叶子节点数 |
| `learning_rate` | 0.05 | 学习率 |
| `n_estimators` | 500 | 迭代次数 |
| `min_child_samples` | 20 | 叶子节点最小样本数 |
| `subsample` | 0.8 | 样本采样比例 |
| `colsample_bytree` | 0.8 | 特征采样比例 |
| `reg_alpha` | 0.1 | L1 正则化 |
| `reg_lambda` | 0.1 | L2 正则化 |

### cv（交叉验证配置）

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `strategy` | str | "expanding" | CV策略（expanding/rolling） |
| `n_splits` | int | 5 | 交叉验证折数 |
| `min_train_size` | int | 504 | 最小训练集大小（约2年） |

### evaluation（评估配置）

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `timing_threshold` | float | 0.55 | 择时策略阈值 |
| `benchmark` | str | "buy_and_hold" | 基准策略 |
| `transaction_cost` | float | 0.0 | 交易成本 |

### features（特征配置）

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `exclude_datasets` | list | [] | 排除的数据集 |
| `exclude_columns` | list | [] | 排除的列 |
| `missing_col_threshold` | float | 0.3 | 列缺失率阈值 |
| `missing_row_threshold` | float | 0.5 | 行缺失率阈值 |

### data（数据配置）

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `time_range.start_date` | str | "2015-01-01" | 数据起始日期 |
| `time_range.end_date` | str/null | null | 数据结束日期（null=今天） |
| `test_period_days` | int | 252 | 测试集天数（约1年） |

### output（输出配置）

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `experiments_dir` | str | "outputs/experiments/multi_index_timing" | 实验输出目录 |
| `models_dir` | str | "outputs/models/multi_index_timing" | 模型输出目录 |
| `predictions_dir` | str | "outputs/predictions/multi_index_timing" | 预测输出目录 |

### 其他配置

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `random_seed` | int | 2025 | 随机种子 |
| `logging.level` | str | "INFO" | 日志级别 |
| `mode` | str | "backtest" | 运行模式（backtest/live） |

## 使用示例

```python
from strategy_lab_hky.core import ConfigManager

# 加载配置
config = ConfigManager.load_config("strategy_lab_hky/configs/multi_index_timing/config.yaml")

# 访问配置项
prediction_windows = config["prediction"]["windows"]
model_type = config["model"]["type"]
```

## 配置覆盖

可以通过 `ConfigManager.merge_configs()` 合并全局配置和模块配置：

```python
global_config = ConfigManager.load_config("strategy_lab_hky/configs/global.yaml")
module_config = ConfigManager.load_config("strategy_lab_hky/configs/multi_index_timing/config.yaml")

# 模块配置优先级更高
merged = ConfigManager.merge_configs(global_config, module_config)
```
