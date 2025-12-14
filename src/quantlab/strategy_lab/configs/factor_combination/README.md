# Factor Combination Configuration

因子组合实验框架配置说明。

## 配置文件

- `config.yaml` - 主配置文件，包含所有可配置参数

## 配置项说明

### experiment（实验配置）

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `prediction_window` | int | 5 | 预测窗口（交易日） |
| `cv_n_splits` | int | 5 | 交叉验证折数 |
| `cv_strategy` | str | "expanding" | CV策略（expanding/rolling） |
| `random_seed` | int | 2025 | 随机种子 |

### ic_evaluation（IC评估配置）

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `rolling_window` | int | 20 | 滚动IR窗口大小（交易日） |
| `ic_threshold` | float | 0.02 | IC阈值（筛选有效因子） |
| `p_threshold` | float | 0.10 | p值阈值（筛选有效因子） |

### layered_backtest（分层回测配置）

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `n_groups` | int | 5 | 分层数量 |
| `min_samples_per_date` | int | 5 | 每日最少样本数 |

### combinations（因子组合定义）

每个组合包含以下字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| `name` | str | 组合名称 |
| `factors` | list[str] | 因子列表 |
| `model_type` | str | 模型类型（lightgbm/random_forest/decision_tree） |
| `hyperparams` | dict | 模型超参数 |
| `metadata` | dict | 元数据（factor_direction, normalize, winsorize） |

#### 支持的模型类型

- `lightgbm` - LightGBM 梯度提升树
- `random_forest` - 随机森林
- `decision_tree` - 决策树

#### 元数据字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `factor_direction` | str | 因子方向（momentum/contrarian） |
| `normalize` | bool | 是否标准化 |
| `winsorize` | bool | 是否缩尾处理 |

### output（输出配置）

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `experiments_dir` | str | "outputs/experiments/factor_combination" | 实验输出目录 |
| `models_dir` | str | "outputs/models/factor_combination" | 模型输出目录 |

### 其他配置

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `logging.level` | str | "INFO" | 日志级别 |
| `mode` | str | "backtest" | 运行模式（backtest/live） |

## 使用示例

```python
from strategy_lab_hky.core import ConfigManager

# 加载配置
config = ConfigManager.load_config("strategy_lab_hky/configs/factor_combination/config.yaml")

# 访问配置项
combinations = config["combinations"]
ic_threshold = config["ic_evaluation"]["ic_threshold"]
```

## 添加新的因子组合

在 `combinations` 列表中添加新的组合定义：

```yaml
combinations:
  # ... 现有组合 ...
  
  # 新组合
  - name: my_new_combo
    factors:
      - factor_a
      - factor_b
      - factor_c
    model_type: lightgbm
    hyperparams:
      num_leaves: 31
      learning_rate: 0.05
      n_estimators: 500
      random_state: 2025
    metadata:
      factor_direction: momentum
      normalize: true
      winsorize: true
```

## 配置覆盖

可以通过 `ConfigManager.merge_configs()` 合并全局配置和模块配置：

```python
global_config = ConfigManager.load_config("strategy_lab_hky/configs/global.yaml")
module_config = ConfigManager.load_config("strategy_lab_hky/configs/factor_combination/config.yaml")

# 模块配置优先级更高
merged = ConfigManager.merge_configs(global_config, module_config)
```
