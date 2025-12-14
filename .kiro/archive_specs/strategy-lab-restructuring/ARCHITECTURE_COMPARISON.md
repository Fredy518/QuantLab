# 架构对比：当前 vs 重构后

## 当前架构（混乱）

```
strategy_lab_hky/
├── core/                    ← 基础设施（配置、日志、随机数等）
├── features/                ← 特征处理（混乱）
├── ml_models/               ← 模型层（混乱）
├── ml_pipeline/             ← 管道（混乱）
├── validation/              ← 验证层
├── analyzers/               ← 分析层
├── components/              ← 回测框架组件（混乱）
├── strategies/              ← 策略实现（混乱）
├── ensemble/                ← 集成（混乱）
├── optimizers/              ← 优化器（混乱）
├── multi_index_timing/      ← 实验模块 1（各自为政）
├── factor_combination/      ← 实验模块 2（各自为政）
├── runners/                 ← 运行器（混乱）
├── scripts/                 ← 脚本（混乱）
├── dashboard/               ← 仪表盘
├── examples/                ← 示例（混乱）
└── tests/                   ← 测试（混乱）
```

### 问题

1. **无清晰的分层**：各模块混在一起，职责不清
2. **重复代码**：multi_index_timing 和 factor_combination 各自实现相似功能
3. **导入混乱**：主 `__init__.py` 使用通配符导入，命名空间污染
4. **运行器分散**：run_single、run_batch、run_multi_index_timing 等缺乏统一接口
5. **测试混乱**：所有测试混在 tests/ 目录，难以维护

---

## 重构后架构（清晰）

```
strategy_lab_hky/
│
├── core/                    ← Layer 1: 核心层
│   ├── config_manager.py    ← 统一配置管理
│   ├── logging.py
│   ├── randomness.py
│   ├── indicator_registry.py
│   └── __init__.py          ← 仅导出公共接口
│
├── data/                    ← Layer 2: 数据层（features → data）
│   ├── feature_loader.py
│   ├── feature_builder.py
│   ├── feature_store.py
│   ├── data_adapter.py
│   ├── transforms.py
│   └── __init__.py          ← 仅导出公共接口
│
├── model/                   ← Layer 3: 模型层（ml_models → model）
│   ├── base.py
│   ├── base_trainer.py      ← 统一训练器基类（新建）
│   ├── trainer_factory.py   ← 训练器工厂（新建）
│   ├── lgbm.py
│   ├── sklearn_tree.py
│   ├── model_manager.py
│   └── __init__.py          ← 仅导出公共接口
│
├── validation/              ← Layer 4: 验证层
│   ├── metrics_calculator.py ← 统一指标计算（新建）
│   ├── time_series_cv.py    ← 时间序列 CV（新建）
│   ├── validators.py
│   ├── walk_forward.py
│   ├── significance.py
│   └── __init__.py          ← 仅导出公共接口
│
├── analysis/                ← Layer 5: 分析层（analyzers → analysis）
│   ├── performance.py
│   ├── attribution.py
│   ├── feature_evaluator.py
│   ├── economic_metrics.py  ← 经济指标（新建）
│   ├── ic_analyzer.py       ← IC 分析（新建）
│   └── __init__.py          ← 仅导出公共接口
│
├── experiment/              ← Layer 6: 实验层（新建）
│   ├── base_pipeline.py     ← 统一管道基类（新建）
│   ├── multi_index_timing/
│   │   ├── config.py
│   │   ├── pipeline.py      ← 统一管道接口（新建）
│   │   ├── features.py
│   │   ├── labels.py
│   │   ├── model_trainer.py
│   │   ├── evaluator.py
│   │   └── __init__.py
│   ├── factor_combination/
│   │   ├── config.py
│   │   ├── pipeline.py      ← 统一管道接口（新建）
│   │   ├── config_loader.py
│   │   ├── extended_trainer.py
│   │   ├── layered_backtest.py
│   │   ├── ensemble_builder.py
│   │   └── __init__.py
│   └── __init__.py          ← 仅导出公共接口
│
├── runner/                  ← Layer 7: 运行器层（runners → runner）
│   ├── base_runner.py       ← 统一运行器基类（新建）
│   ├── runner_factory.py    ← 运行器工厂（新建）
│   ├── run_single.py        ← 继承 BaseRunner
│   ├── run_batch.py         ← 继承 BaseRunner
│   ├── run_robustness.py    ← 继承 BaseRunner
│   ├── run_multi_index_timing.py ← 继承 BaseRunner
│   ├── run_factor_combination.py ← 继承 BaseRunner
│   └── __init__.py          ← 仅导出公共接口
│
├── components/              ← 回测框架组件（保留，角色明确）
│   ├── signals/
│   ├── conditions/
│   ├── environments/
│   ├── money_managers/
│   ├── risk/
│   ├── stoploss/
│   └── __init__.py
│
├── strategies/              ← 策略实现（保留，角色明确）
│   ├── config_loader.py
│   ├── timing_strategy.py
│   └── __init__.py
│
├── configs/                 ← 配置文件（重新组织）
│   ├── global.yaml
│   ├── multi_index_timing/
│   │   ├── config.yaml
│   │   └── README.md
│   ├── factor_combination/
│   │   ├── config.yaml
│   │   └── README.md
│   └── ...
│
├── tests/                   ← 测试（重新组织）
│   ├── test_core/
│   ├── test_data/
│   ├── test_model/
│   ├── test_validation/
│   ├── test_analysis/
│   ├── test_experiment/
│   │   ├── test_multi_index_timing/
│   │   └── test_factor_combination/
│   ├── test_runner/
│   ├── fixtures/
│   └── conftest.py
│
├── docs/                    ← 文档（新增）
│   ├── ARCHITECTURE.md
│   ├── LAYERS.md
│   ├── API_REFERENCE.md
│   ├── experiments/
│   │   ├── multi_index_timing.md
│   │   └── factor_combination.md
│   └── ...
│
├── examples/                ← 示例（重新组织）
│   ├── data_layer/
│   ├── model_layer/
│   ├── validation_layer/
│   ├── analysis_layer/
│   ├── experiment_layer/
│   └── runner_layer/
│
├── ensemble/                ← 集成（保留）
├── optimizers/              ← 优化器（保留）
├── scripts/                 ← 脚本（保留）
├── dashboard/               ← 仪表盘（保留）
├── signal_service/          ← 信号服务（保留）
│
├── __init__.py              ← 主模块入口（重新设计）
└── README.md
```

---

## 依赖关系对比

### 当前（混乱）

```
multi_index_timing/
├── 导入 features/
├── 导入 ml_models/
├── 导入 validation/
├── 导入 analyzers/
└── 导入 runners/

factor_combination/
├── 导入 features/
├── 导入 ml_models/
├── 导入 validation/
├── 导入 analyzers/
└── 导入 runners/

runners/
├── 导入 multi_index_timing/
├── 导入 factor_combination/
├── 导入 features/
├── 导入 ml_models/
├── 导入 validation/
└── 导入 analyzers/

⚠️ 问题：
- 循环依赖风险（runners 导入 multi_index_timing，multi_index_timing 可能导入 runners）
- 跨层依赖混乱
- 难以追踪依赖关系
```

### 重构后（清晰）

```
runner/ (Layer 7)
    ↓ 依赖
experiment/ (Layer 6)
    ├─ multi_index_timing/
    └─ factor_combination/
    ↓ 依赖
analysis/ (Layer 5)
    ↓ 依赖
validation/ (Layer 4)
    ↓ 依赖
model/ (Layer 3)
    ↓ 依赖
data/ (Layer 2)
    ↓ 依赖
core/ (Layer 1)

✓ 优点：
- 严格的单向依赖
- 无循环依赖
- 易于追踪依赖关系
- 易于理解和维护
```

---

## 接口规范对比

### 当前（不统一）

```python
# multi_index_timing 的训练方式
from strategy_lab_hky.multi_index_timing.model_trainer import ModelTrainer
trainer = ModelTrainer(config)
model, metrics = trainer.train(X, y)

# factor_combination 的训练方式
from strategy_lab_hky.factor_combination.extended_trainer import ExtendedModelTrainer
trainer = ExtendedModelTrainer(config, model_type='lightgbm')
model, metrics, oos_r2 = trainer.train_combination(X, y)

# 现有 ml_models 的训练方式
from strategy_lab_hky.ml_models.lgbm import LGBMModel
model = LGBMModel(**hyperparams)
model.fit(X, y)

⚠️ 问题：
- 三种不同的训练接口
- 返回值格式不一致
- 难以统一使用
```

### 重构后（统一）

```python
# 统一的训练方式
from strategy_lab_hky.model import TrainerFactory, TrainResult

# 创建训练器
trainer = TrainerFactory.create_trainer('lightgbm', config)

# 训练模型
result: TrainResult = trainer.train(X, y)

# 访问结果
print(result.model)
print(result.metrics)
print(result.feature_importance)
print(result.cv_scores)

✓ 优点：
- 统一的接口
- 一致的返回值格式
- 易于使用和扩展
```

---

## 运行器接口对比

### 当前（不统一）

```python
# run_single.py
from strategy_lab_hky.runners.run_single import run_single
results = run_single(config_path)

# run_multi_index_timing.py
from strategy_lab_hky.runners.run_multi_index_timing import run_pipeline
results = run_pipeline(mode='backtest', prediction_window=5)

# run_factor_combination.py
from strategy_lab_hky.runners.run_factor_combination import run_experiment
results = run_experiment(config_path)

⚠️ 问题：
- 三种不同的运行接口
- 返回值格式不一致
- 难以统一使用
```

### 重构后（统一）

```python
# 统一的运行方式
from strategy_lab_hky.runner import RunnerFactory, RunStatus

# 创建运行器
runner = RunnerFactory.create_runner('multi_index_timing', config)

# 执行运行
result = runner.run()

# 访问结果
print(result.status)  # RunStatus.SUCCESS
print(result.metrics)
print(result.output_path)
print(result.error_message)

✓ 优点：
- 统一的接口
- 一致的返回值格式
- 易于使用和扩展
```

---

## 配置管理对比

### 当前（分散）

```python
# multi_index_timing 的配置加载
from strategy_lab_hky.multi_index_timing.config import load_config
config = load_config('configs/multi_index_timing.yaml')

# factor_combination 的配置加载
from strategy_lab_hky.factor_combination.config_loader import ConfigLoader
loader = ConfigLoader('configs/factor_combination.yaml')
config = loader.load()

# 其他模块的配置加载
import yaml
with open('configs/global.yaml') as f:
    config = yaml.safe_load(f)

⚠️ 问题：
- 多种配置加载方式
- 配置验证逻辑分散
- 难以统一管理
```

### 重构后（统一）

```python
# 统一的配置加载方式
from strategy_lab_hky.core import ConfigManager

# 加载配置
config = ConfigManager.load_config('configs/multi_index_timing.yaml')

# 验证配置
validated_config = ConfigManager.validate_config(config, schema)

# 合并配置
merged_config = ConfigManager.merge_configs(base_config, override_config)

✓ 优点：
- 统一的配置加载接口
- 集中的配置验证
- 易于管理和扩展
```

---

## 测试组织对比

### 当前（混乱）

```
tests/
├── test_feature_loader.py
├── test_feature_transformer.py
├── test_ml_models.py
├── test_model_trainer.py
├── test_evaluator.py
├── test_extended_trainer.py
├── test_ensemble_builder.py
├── test_ic_evaluator.py
├── test_layered_backtest.py
├── test_factor_combination_config.py
├── test_multi_index_timing_config.py
├── test_multi_index_signal.py
├── test_backtest_smoke.py
├── test_backtest_regression.py
├── test_data_alignment.py
├── test_optimizer.py
├── test_pcr_strategy.py
└── ...

⚠️ 问题：
- 所有测试混在一个目录
- 难以按模块维护
- 难以执行特定模块的测试
```

### 重构后（清晰）

```
tests/
├── test_core/
│   ├── test_config_manager.py
│   └── test_logging.py
├── test_data/
│   ├── test_feature_loader.py
│   ├── test_feature_builder.py
│   └── test_data_adapter.py
├── test_model/
│   ├── test_base_trainer.py
│   ├── test_trainer_factory.py
│   └── test_model_manager.py
├── test_validation/
│   ├── test_metrics_calculator.py
│   ├── test_time_series_cv.py
│   └── test_validators.py
├── test_analysis/
│   ├── test_performance_analyzer.py
│   ├── test_economic_metrics.py
│   └── test_ic_analyzer.py
├── test_experiment/
│   ├── test_multi_index_timing/
│   │   ├── test_config.py
│   │   ├── test_pipeline.py
│   │   └── test_features.py
│   └── test_factor_combination/
│       ├── test_config.py
│       ├── test_pipeline.py
│       └── test_ensemble_builder.py
├── test_runner/
│   ├── test_base_runner.py
│   ├── test_runner_factory.py
│   └── test_run_single.py
├── fixtures/
│   ├── conftest.py
│   └── sample_data.py
└── conftest.py

✓ 优点：
- 按层组织测试
- 易于维护和执行
- 清晰的测试结构
```

---

## 总结

| 方面 | 当前 | 重构后 |
|------|------|--------|
| **架构** | 无清晰分层 | 7 层清晰分层 |
| **职责** | 混乱 | 明确 |
| **依赖** | 混乱，有循环风险 | 清晰，严格单向 |
| **接口** | 不统一 | 统一 |
| **配置** | 分散 | 集中 |
| **测试** | 混乱 | 按层组织 |
| **文档** | 缺乏 | 完整 |
| **可维护性** | 低 | 高 |
| **可扩展性** | 低 | 高 |
| **可测试性** | 低 | 高 |

