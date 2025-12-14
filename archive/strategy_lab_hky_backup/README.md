# Strategy Lab HKY

基于 hikyuu 设计理念的策略测试平台，支持多指标联合择时、多时间尺度分层、入场/出场解耦。

> 📖 **完整文档**：请访问 [`docs/strategy_lab/`](../docs/strategy_lab/) 目录
>
> 🏗️ **架构设计**：[`docs/strategy_lab/ARCHITECTURE.md`](../docs/strategy_lab/ARCHITECTURE.md)

---

## 🎯 核心特性

- **7 层分层架构**：Core → Data → Model → Validation → Analysis → Experiment → Runner
- **统一接口**：工厂模式创建训练器、运行器，返回标准化结果对象
- **配置驱动**：统一的 ConfigManager 加载和验证配置
- **多指标组合**：支持 AND/OR 逻辑组合多个指标信号
- **分层信号**：EV (月度) + CN (周度) + SG (日度) 多时间尺度分层
- **机器学习集成**：支持 LightGBM、AutoGluon、sklearn 等 ML 模型

---

## ⚡ 快速开始

### 环境要求

- Python 3.9+
- 依赖包：pandas, numpy, scipy

### 安装

```bash
# 安装基础依赖
pip install pandas numpy scipy PyYAML

# 可选：ML 功能
pip install lightgbm scikit-learn

# 验证安装
python -c "from quantlab.strategy_lab import ConfigManager; print('✅ 安装成功')"
```

### 推荐导入方式

**新代码应使用 `quantlab.strategy_lab` 导入路径**：

```python
# ✅ 推荐：使用新的导入路径
from quantlab.strategy_lab import (
    ConfigManager,
    TrainerFactory,
    MetricsCalculator,
    RunnerFactory,
)
```

**传统导入方式仍然支持**：

```python
# ⚠️ 仍可用，但不推荐用于新代码
from strategy_lab_hky.core import ConfigManager
```

### 示例 1：使用 ConfigManager 加载配置

```python
from quantlab.strategy_lab import ConfigManager

# 加载 YAML 配置
config = ConfigManager.load_config('configs/global.yaml')

# 验证配置
validated = ConfigManager.validate_config(config, schema)

# 合并配置
merged = ConfigManager.merge_configs(base_config, override_config)
```

### 示例 2：使用 TrainerFactory 训练模型

```python
from quantlab.strategy_lab import TrainerFactory

# 创建 LightGBM 训练器
trainer = TrainerFactory.create_trainer('lightgbm', {
    'num_leaves': 31,
    'learning_rate': 0.05
})

# 训练模型
result = trainer.train(X, y)
print(f"R²: {result.metrics['r2']:.4f}")
print(f"特征重要性: {result.feature_importance}")
```

### 示例 3：使用 MetricsCalculator 计算指标

```python
from quantlab.strategy_lab import MetricsCalculator

# 计算回归指标
metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
print(f"R²: {metrics.r2:.4f}")
print(f"方向准确率: {metrics.directional_accuracy:.2%}")

# 计算分类指标
metrics = MetricsCalculator.compute_classification_metrics(y_true, y_pred, y_prob)
print(f"AUC: {metrics.auc:.4f}")
```

### 示例 4：使用 RunnerFactory 运行实验

```python
from quantlab.strategy_lab import RunnerFactory

# 创建运行器
runner = RunnerFactory.create_runner('single', config)

# 运行实验
result = runner.run()
print(f"状态: {result.status.value}")
print(f"输出: {result.output_path}")
```

### 示例 5：使用 Pipeline 运行完整实验

```python
from quantlab.strategy_lab import MultiIndexTimingPipeline

# 创建管道
pipeline = MultiIndexTimingPipeline(config)

# 运行实验
result = pipeline.run()
print(f"训练 R²: {result.train_metrics['r2']:.4f}")
```

---

## 📁 项目结构

```text
strategy_lab_hky/
├── core/                    # Layer 1: 核心层（配置、日志、异常）
├── data/                    # Layer 2: 数据层（特征加载、构建）
├── model/                   # Layer 3: 模型层（训练器、模型管理）
├── validation/              # Layer 4: 验证层（指标计算、CV）
├── analysis/                # Layer 5: 分析层（性能、归因、IC）
├── experiment/              # Layer 6: 实验层（多指数择时、因子组合）
│   ├── multi_index_timing/
│   └── factor_combination/
├── runner/                  # Layer 7: 运行器层（编排、CLI）
├── components/              # 回测框架组件（EV/CN/SG/ST/MM）
├── strategies/              # 策略实现
├── configs/                 # 配置文件
├── examples/                # 示例代码
└── tests/                   # 测试套件
```

---

## 🖥️ 命令行使用

```bash
# 单策略运行
python -m strategy_lab_hky.runner.run_single --config config.yaml

# 批量运行
python -m strategy_lab_hky.runner.run_batch --config batch_config.yaml

# 稳健性测试
python -m strategy_lab_hky.runner.run_robustness --config robustness_config.yaml

# 多指数择时
python -m strategy_lab_hky.runner.run_multi_index_timing --config mit_config.yaml

# 因子组合
python -m strategy_lab_hky.runner.run_factor_combination --config fc_config.yaml
```

---

## 📚 文档索引

| 文档 | 说明 |
|------|------|
| [README.md](../docs/strategy_lab/README.md) | 完整使用指南 |
| [ARCHITECTURE.md](../docs/strategy_lab/ARCHITECTURE.md) | 7 层架构设计 |
| [LAYERS.md](../docs/strategy_lab/LAYERS.md) | 各层详细说明 |
| [API_REFERENCE.md](../docs/strategy_lab/API_REFERENCE.md) | API 参考 |
| [multi_index_timing.md](../docs/experiments/multi_index_timing.md) | 多指数择时实验 |
| [factor_combination.md](../docs/experiments/factor_combination.md) | 因子组合实验 |

---

## 📂 示例代码

按分层组织的示例代码位于 `examples/` 目录：

| 目录 | 示例 |
|------|------|
| `examples/data_layer/` | FeatureBuilder、Transforms 使用示例 |
| `examples/model_layer/` | TrainerFactory 使用示例 |
| `examples/validation_layer/` | MetricsCalculator、TimeSeriesCV 使用示例 |
| `examples/analysis_layer/` | EconomicMetrics 使用示例 |
| `examples/experiment_layer/` | Pipeline 使用示例 |
| `examples/runner_layer/` | RunnerFactory 使用示例 |

运行示例：

```bash
# 数据层示例
python -m strategy_lab_hky.examples.data_layer.example_feature_builder

# 模型层示例
python -m strategy_lab_hky.examples.model_layer.example_trainer_factory

# 验证层示例
python -m strategy_lab_hky.examples.validation_layer.example_metrics_calculator
```

---

## 🧪 测试

```bash
# 运行所有测试
pytest strategy_lab_hky/tests/ -v

# 运行特定层的测试
pytest strategy_lab_hky/tests/test_core/ -v
pytest strategy_lab_hky/tests/test_model/ -v
pytest strategy_lab_hky/tests/test_validation/ -v

# 运行实验层测试
pytest strategy_lab_hky/tests/test_experiment/ -v
```

---

## 🔄 向后兼容

**推荐使用新的导入路径**：

```python
# ✅ 推荐
from quantlab.strategy_lab import (
    FeatureLoader,
    LGBMModel,
    PerformanceAnalyzer,
    SingleRunner,
)
```

**传统导入路径仍然支持**：

```python
# ⚠️ 仍可用，但不推荐
from strategy_lab_hky.data import FeatureLoader
from strategy_lab_hky.model import LGBMModel
from strategy_lab_hky.analysis import PerformanceAnalyzer
from strategy_lab_hky.runner import SingleRunner
```

---

## 📄 许可证

本项目仅供学习和研究使用。
