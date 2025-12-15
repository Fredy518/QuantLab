# Factor Combination 实验模块

本文档说明 `factor_combination` 模块的设计、使用方式和扩展方法。

## 概述

Factor Combination（因子组合）是一个灵活的因子组合实验框架，支持多模型训练、IC/IR 分析、分层回测和 R² 加权集成。

### 核心功能

- 支持多种因子组合配置
- 支持多种模型类型（LightGBM、RandomForest、DecisionTree）
- IC/IR 统计分析
- 分层回测验证
- R² 加权集成

### 应用场景

- 因子有效性验证
- 因子组合优化
- 多因子模型构建
- 因子选股策略研究

## 架构设计

### 模块位置

```
src/quantlab/strategy_lab/
└── experiment/
    └── factor_combination/
        ├── __init__.py
        ├── config_loader.py      # 配置加载和验证
        ├── extended_trainer.py   # 扩展模型训练器
        ├── ic_evaluator.py       # IC/IR 评估器
        ├── layered_backtest.py   # 分层回测器
        ├── ensemble_builder.py   # R²加权集成构建器
        └── pipeline.py           # FactorCombinationPipeline
```

### 组件关系

```
┌─────────────────┐    ┌─────────────────┐
│  ConfigLoader   │───▶│ ExtendedTrainer │
└─────────────────┘    └─────────────────┘
                              │
                              ▼
┌─────────────────┐    ┌─────────────────┐
│  ICEvaluator    │◀───│   Predictions   │
└─────────────────┘    └─────────────────┘
                              │
                              ▼
┌─────────────────┐    ┌─────────────────┐
│LayeredBacktester│◀───│   Predictions   │
└─────────────────┘    └─────────────────┘
                              │
                              ▼
                       ┌─────────────────┐
                       │EnsembleBuilder  │
                       └─────────────────┘
```

### 继承关系

`FactorCombinationPipeline` 继承自 `BasePipeline`，遵循统一的实验管道接口：

```python
from quantlab.strategy_lab.experiment import BasePipeline, PipelineResult

class FactorCombinationPipeline(BasePipeline):
    PIPELINE_TYPE = "factor_combination"
    STAGES = ["load_data", "train_combinations", "compute_ic", 
              "layered_backtest", "build_ensemble", "save_results"]
    
    def run(self, start_date=None, end_date=None) -> PipelineResult:
        ...
```

## 使用方式

### 方式一：命令行

```bash
# 使用默认配置
python -m quantlab.strategy_lab.runner.run_factor_combination

# 指定配置文件
python -m quantlab.strategy_lab.runner.run_factor_combination --config src/quantlab/strategy_lab/configs/factor_combination/config.yaml

# 指定日期范围
python -m quantlab.strategy_lab.runner.run_factor_combination --start 2020-01-01 --end 2023-12-31

# 详细输出
python -m quantlab.strategy_lab.runner.run_factor_combination -v
```

### 方式二：Pipeline 类

```python
from quantlab.strategy_lab.experiment import FactorCombinationPipeline

# 使用配置字典
config = {
    'combinations': [
        {
            'name': 'momentum',
            'factors': ['mom_5d', 'mom_10d', 'mom_20d'],
            'model_type': 'lightgbm',
            'hyperparams': {'num_leaves': 31, 'learning_rate': 0.05}
        },
        {
            'name': 'value',
            'factors': ['pe_ttm', 'pb', 'ps_ttm'],
            'model_type': 'random_forest',
            'hyperparams': {'n_estimators': 100, 'max_depth': 10}
        },
        {
            'name': 'volatility',
            'factors': ['vol_20d', 'vol_60d'],
            'model_type': 'decision_tree',
            'hyperparams': {'max_depth': 5}
        }
    ],
    'prediction_window': 5,
    'cv_n_splits': 5,
    'cv_strategy': 'expanding',
    'ic_rolling_window': 20,
    'layered_n_groups': 5,
    'output_dir': 'outputs/experiments/factor_combination'
}

pipeline = FactorCombinationPipeline(config)
result = pipeline.run(start_date='2020-01-01', end_date='2023-12-31')

# 检查结果
if result.is_success:
    print(f"IC Stats: {result.metrics['ic']}")
    print(f"Backtest: {result.metrics['backtest']}")
    print(f"Ensemble Weights: {result.metrics['ensemble']['weights']}")
else:
    print(f"Error: {result.error_message}")
```

### 方式三：使用配置文件

```python
from quantlab.strategy_lab.experiment import FactorCombinationPipeline

# 使用 YAML 配置文件
pipeline = FactorCombinationPipeline('src/quantlab/strategy_lab/configs/factor_combination/config.yaml')
result = pipeline.run()
```

### 方式四：Runner 工厂

```python
from quantlab.strategy_lab.runner import RunnerFactory

runner = RunnerFactory.create_runner('factor_combination', config)
result = runner.run()
```

## 配置说明

配置文件位于 `src/quantlab/strategy_lab/configs/factor_combination/config.yaml`：

```yaml
# 因子组合配置
combinations:
  - name: momentum
    factors:
      - mom_5d
      - mom_10d
      - mom_20d
    model_type: lightgbm
    hyperparams:
      num_leaves: 31
      learning_rate: 0.05
      n_estimators: 500
    metadata:
      factor_direction: momentum
      normalize: true
      winsorize: true
  
  - name: value
    factors:
      - pe_ttm
      - pb
      - ps_ttm
    model_type: random_forest
    hyperparams:
      n_estimators: 100
      max_depth: 10
    metadata:
      factor_direction: contrarian
      normalize: true
  
  - name: volatility
    factors:
      - vol_20d
      - vol_60d
    model_type: decision_tree
    hyperparams:
      max_depth: 5

# 实验配置
experiment:
  prediction_window: 5
  cv_n_splits: 5
  cv_strategy: expanding  # 或 'rolling'
  random_seed: 2025

# IC 评估配置
ic_evaluation:
  rolling_window: 20
  ic_threshold: 0.02
  p_threshold: 0.10

# 分层回测配置
layered_backtest:
  n_groups: 5
  min_samples_per_date: 5

# 输出配置
output_dir: outputs/experiments/factor_combination
```

### 支持的模型类型

| 模型类型 | 说明 | 典型超参数 |
|----------|------|------------|
| `lightgbm` | LightGBM 梯度提升 | num_leaves, learning_rate, n_estimators |
| `random_forest` | scikit-learn RandomForest | n_estimators, max_depth |
| `decision_tree` | scikit-learn DecisionTree | max_depth |

## 核心组件

### ConfigLoader

配置加载和验证：

```python
from quantlab.strategy_lab.experiment.factor_combination import ConfigLoader

loader = ConfigLoader('src/quantlab/strategy_lab/configs/factor_combination/config.yaml')
config = loader.load()

# 验证因子列存在性
validated_config = loader.validate_columns(config, available_columns)
```

### ExtendedModelTrainer

扩展模型训练器，支持多种模型类型：

```python
from quantlab.strategy_lab.experiment.factor_combination import ExtendedModelTrainer

trainer = ExtendedModelTrainer(
    config={
        'hyperparams': {'num_leaves': 31},
        'cv_strategy': 'expanding',
        'n_splits': 5,
    },
    model_type='lightgbm'
)

# 训练单个组合
model, metrics = trainer.train(X, y, task_type='regression')

# 训练并计算 OOS R²
model, metrics, oos_r2 = trainer.train_combination(X, y)

# 获取特征重要性
feature_importance = trainer.get_feature_importance(model)
```

### ICEvaluator

IC/IR 评估器：

```python
from quantlab.strategy_lab.experiment.factor_combination import ICEvaluator

evaluator = ICEvaluator(
    rolling_window=20,
    ic_threshold=0.02,
    p_threshold=0.10
)

# 计算横截面 IC 序列
ic_series = evaluator.compute_cross_sectional_ic(factor_values, forward_returns)

# 计算 IC 统计量
ic_stats = evaluator.compute_ic_stats(ic_series)
print(f"IC Mean: {ic_stats.ic_mean:.4f}")
print(f"IC Std: {ic_stats.ic_std:.4f}")
print(f"IR: {ic_stats.global_ir:.4f}")
print(f"T-Stat: {ic_stats.t_stat:.4f}")
print(f"P-Value: {ic_stats.p_value:.4f}")

# 计算滚动 IR
rolling_ir = evaluator.compute_rolling_ir(ic_series)

# 筛选有效因子
effective_factors = evaluator.filter_effective_factors(ic_stats_dict)
```

### LayeredBacktester

分层回测器：

```python
from quantlab.strategy_lab.experiment.factor_combination import LayeredBacktester

backtester = LayeredBacktester(
    n_groups=5,
    min_samples_per_date=5
)

result = backtester.run(factor_values, forward_returns)

print(f"Monotonicity: {result.monotonicity_corr:.4f}")
print(f"Layer Mean Returns: {result.layer_mean_returns}")
print(f"Long-Short Return: {result.long_short_return.sum():.4f}")
```

### EnsembleBuilder

R² 加权集成构建器：

```python
from quantlab.strategy_lab.experiment.factor_combination import EnsembleBuilder

builder = EnsembleBuilder()

# 添加各组合的预测结果
builder.add_combination('momentum', momentum_preds, oos_r2=0.05)
builder.add_combination('value', value_preds, oos_r2=0.03)
builder.add_combination('volatility', vol_preds, oos_r2=0.02)

# 构建集成
result = builder.build_ensemble()

print(f"Weights: {result.weights}")
print(f"Individual R²: {result.individual_r2}")
print(f"Ensemble Predictions: {result.ensemble_predictions}")
```

## 输出结构

运行结果保存在 `outputs/experiments/factor_combination/{run_id}/`：

```
{run_id}/
├── metrics.json                    # 综合评估指标
├── ensemble_predictions.parquet    # 集成预测结果
├── feature_importance.csv          # 特征重要性
├── oos_r2.json                     # 各组合 OOS R²
├── predictions_momentum.parquet    # momentum 组合预测
├── predictions_value.parquet       # value 组合预测
└── predictions_volatility.parquet  # volatility 组合预测
```

### 指标输出 Schema

```json
{
  "ic": {
    "momentum": {
      "ic_mean": 0.05,
      "ic_std": 0.15,
      "global_ir": 0.33,
      "t_stat": 2.5,
      "p_value": 0.01,
      "sign_ratio": 0.65,
      "n_periods": 500
    },
    ...
  },
  "backtest": {
    "momentum": {
      "monotonicity_corr": 0.8,
      "layer_mean_returns": {...},
      "long_short_total_return": 0.25
    },
    ...
  },
  "ensemble": {
    "weights": {"momentum": 0.5, "value": 0.3, "volatility": 0.2},
    "individual_r2": {"momentum": 0.05, "value": 0.03, "volatility": 0.02}
  }
}
```

## 扩展方法

### 添加新的模型类型

1. 在 `model/` 目录创建新的模型类
2. 在 `TrainerFactory` 中注册
3. 在 `ExtendedModelTrainer.SUPPORTED_MODELS` 中添加

```python
# extended_trainer.py
class ExtendedModelTrainer(ModelTrainer):
    SUPPORTED_MODELS = {'lightgbm', 'random_forest', 'decision_tree', 'xgboost'}
    
    def _create_model(self, task_type='regression'):
        if self.model_type == 'xgboost':
            from quantlab.strategy_lab.model import XGBRegressorModel
            return XGBRegressorModel(**self._filter_hyperparams())
        ...
```

### 添加新的评估指标

1. 在 `ICEvaluator` 中添加新方法
2. 在 Pipeline 中调用

```python
class ICEvaluator:
    def compute_rank_ic(self, factor_values, forward_returns):
        """计算 Rank IC"""
        # 实现 Rank IC 计算
        pass
```

### 自定义集成策略

继承 `EnsembleBuilder` 并重写权重计算方法：

```python
class CustomEnsembleBuilder(EnsembleBuilder):
    def compute_weights(self):
        """自定义权重计算"""
        # 例如：使用 IC 作为权重
        ic_scores = self._compute_ic_scores()
        total = sum(max(ic, 0) for ic in ic_scores.values())
        return {name: max(ic, 0) / total for name, ic in ic_scores.items()}
```

### 添加新的回测方法

1. 创建新的回测类
2. 在 Pipeline 中集成

```python
class TimeSeriesBacktester:
    """时间序列回测器"""
    
    def run(self, predictions, returns):
        # 实现时间序列回测逻辑
        pass
```

### 创建新的 Pipeline 阶段

继承 `FactorCombinationPipeline` 并添加新阶段：

```python
class CustomFactorCombinationPipeline(FactorCombinationPipeline):
    STAGES = [..., "custom_analysis", ...]
    
    def run(self, **kwargs):
        # 在适当位置调用自定义阶段
        ...
        self._log_stage_start("custom_analysis")
        custom_result = self._custom_analysis(data)
        self._log_stage_end("custom_analysis")
        ...
    
    def _custom_analysis(self, data):
        # 自定义分析逻辑
        pass
```

## 数据类型说明

### CombinationConfig

```python
@dataclass
class CombinationConfig:
    name: str                    # 组合名称
    factors: List[str]           # 因子列表
    model_type: str              # 模型类型
    hyperparams: Dict            # 模型超参数
    factor_direction: str        # 因子方向（momentum/contrarian）
    normalize: bool              # 是否标准化
    winsorize: bool              # 是否缩尾
```

### ICStats

```python
@dataclass
class ICStats:
    ic_mean: float       # IC 均值
    ic_std: float        # IC 标准差
    global_ir: float     # 全局 IR
    t_stat: float        # t 统计量
    p_value: float       # p 值
    sign_ratio: float    # 正 IC 占比
    n_periods: int       # 期数
```

### LayeredResult

```python
@dataclass
class LayeredResult:
    daily_returns: pd.DataFrame      # 每日各层收益
    cumulative_returns: pd.DataFrame # 累计收益
    layer_mean_returns: pd.Series    # 各层平均收益
    monotonicity_corr: float         # 单调性相关系数
    long_short_return: pd.Series     # 多空收益序列
```

### EnsembleResult

```python
@dataclass
class EnsembleResult:
    weights: Dict[str, float]        # 组合权重
    individual_r2: Dict[str, float]  # 各组合 OOS R²
    ensemble_predictions: pd.Series  # 集成预测
    ensemble_r2: float               # 集成 R²
```

## 测试

运行模块测试：

```bash
# 运行所有 factor_combination 测试
pytest src/quantlab/strategy_lab/tests/test_experiment/test_factor_combination/ -v

# 运行特定测试
pytest src/quantlab/strategy_lab/tests/test_experiment/test_factor_combination/test_pipeline.py -v
```

## 注意事项

1. **因子对齐**：所有因子必须具有相同的 MultiIndex (trade_date, index_id)
2. **NaN 处理**：
   - IC 计算时自动过滤 NaN
   - 分层回测时跳过样本不足的日期
3. **模型超参数**：
   - 不同模型类型支持不同的超参数
   - 不支持的超参数会被自动过滤并记录警告
4. **集成权重**：
   - 使用 max(R², 0) 计算权重，负 R² 权重为 0
   - 若所有 R² ≤ 0，选择最高 R² 的组合

## 相关文档

- [架构文档](../strategy_lab/ARCHITECTURE.md) - 整体架构设计
- [API 参考](../strategy_lab/API_REFERENCE.md) - API 详细说明
- [各层说明](../strategy_lab/LAYERS.md) - 分层架构详解
- [Multi-Index Timing](./multi_index_timing.md) - 多指数择时模块
