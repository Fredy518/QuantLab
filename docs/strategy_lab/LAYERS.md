# Strategy Lab HKY 各层详解

本文档详细说明 `quantlab.strategy_lab` 7 层架构中每一层的设计和接口。

## Layer 1: Core Layer（核心层）

### 概述

核心层提供基础设施和工具函数，是整个系统的基石。所有其他层都依赖于核心层。

### 目录结构

```
core/
├── __init__.py
├── config_manager.py    # 统一配置管理
├── exceptions.py        # 异常定义
├── logging.py           # 日志系统
├── randomness.py        # 随机数管理
├── indicator_registry.py # 指标注册表
├── bootstrap.py         # 系统初始化
├── experiment_tracker.py # 实验追踪
└── global_config.py     # 全局配置
```

### 核心接口

#### ConfigManager

统一配置管理器，负责配置的加载、验证和合并。

```python
from quantlab.strategy_lab.core import ConfigManager

# 加载配置文件
config = ConfigManager.load_config('config.yaml')
config = ConfigManager.load_config('config.py', config_type='python')

# 验证配置
validated = ConfigManager.validate_config(config, schema)

# 合并配置（override 优先级更高）
merged = ConfigManager.merge_configs(base_config, override_config)
```

#### 异常类

```python
from quantlab.strategy_lab.core import (
    ConfigValidationError,  # 配置验证失败
    ConfigNotFoundError,    # 配置文件不存在
)
```


### 设计要点

1. **无外部依赖**: 核心层不依赖其他层
2. **单例模式**: ConfigManager 使用静态方法，无需实例化
3. **异常层次**: 所有配置相关异常继承自基类

---

## Layer 2: Data Layer（数据层）

### 概述

数据层负责特征加载、特征构建和数据对齐。将原始数据转换为模型可用的特征。

### 目录结构

```
data/
├── __init__.py
├── feature_loader.py    # 特征加载器
├── feature_builder.py   # 特征构建器
├── feature_store.py     # 特征存储
├── data_adapter.py      # 数据适配器
├── transforms.py        # 数据转换
└── db_kdata_loader.py   # K 线数据加载
```

### 核心接口

#### FeatureLoader

从文件或数据库加载特征数据。

```python
from quantlab.strategy_lab.data import FeatureLoader

loader = FeatureLoader(base_dir='data/')

# 加载单个特征文件
df = loader.load('monthly/valuation.csv')

# 加载多个特征文件
features = loader.load_multiple([
    'monthly/valuation.csv',
    'weekly/market_breadth.csv'
])
```

#### FeatureBuilder

构建和转换特征。

```python
from quantlab.strategy_lab.data import FeatureBuilder

builder = FeatureBuilder(config)

# 构建特征
X, y = builder.build(raw_data)

# 添加滞后特征
X = builder.add_lag_features(X, lags=[1, 5, 20])

# 添加滚动特征
X = builder.add_rolling_features(X, windows=[5, 20, 60])
```

#### DataAdapter

数据对齐和适配。

```python
from quantlab.strategy_lab.data import DataAdapter

adapter = DataAdapter()

# 对齐特征和价格数据
aligned = adapter.align_data(features, prices)

# 处理缺失值
cleaned = adapter.handle_missing(data, method='ffill')
```

### 设计要点

1. **缓存机制**: FeatureLoader 内置缓存，避免重复读取
2. **前向填充**: 低频数据（月度、周度）自动前向填充到日度
3. **向后兼容**: `features/` 目录作为 facade 重定向到 `data/`

---

## Layer 3: Model Layer（模型层）

### 概述

模型层负责 ML 模型的定义、训练和管理。提供统一的训练器接口。

### 目录结构

```
model/
├── __init__.py
├── base_trainer.py      # 训练器基类
├── trainer_factory.py   # 训练器工厂
├── base.py              # 模型基类
├── lgbm.py              # LightGBM 模型
├── sklearn_tree.py      # sklearn 树模型
├── autogluon_tabular.py # AutoGluon 模型
└── model_manager.py     # 模型管理器
```

### 核心接口

#### BaseTrainer

统一训练器基类，定义训练接口。

```python
from quantlab.strategy_lab.model import BaseTrainer, TrainResult
from abc import abstractmethod

class BaseTrainer(ABC):
    def __init__(self, config: dict):
        self.config = config
    
    @abstractmethod
    def train(self, X: pd.DataFrame, y: pd.Series) -> TrainResult:
        """训练模型"""
        pass
    
    @abstractmethod
    def predict(self, model: Any, X: pd.DataFrame) -> np.ndarray:
        """预测"""
        pass
    
    def time_series_cv(self, X, y, n_splits=5) -> List[float]:
        """时间序列交叉验证"""
        pass
```

#### TrainResult

训练结果数据类。

```python
from dataclasses import dataclass

@dataclass
class TrainResult:
    model: Any                          # 训练好的模型
    metrics: Dict[str, float]           # 评估指标
    feature_importance: pd.DataFrame    # 特征重要性
    cv_scores: List[float]              # CV 分数
```

#### TrainerFactory

训练器工厂，创建不同类型的训练器。

```python
from quantlab.strategy_lab.model import TrainerFactory

# 创建 LightGBM 训练器
trainer = TrainerFactory.create_trainer('lightgbm', config)

# 创建 RandomForest 训练器
trainer = TrainerFactory.create_trainer('random_forest', config)

# 创建 DecisionTree 训练器
trainer = TrainerFactory.create_trainer('decision_tree', config)

# 训练模型
result = trainer.train(X, y)
print(f"R²: {result.metrics['r2']:.4f}")
```

#### ModelManager

模型的保存、加载和版本管理。

```python
from quantlab.strategy_lab.model import ModelManager

manager = ModelManager(model_dir='models/')

# 保存模型
manager.save_model(model, 'lgbm_v1', metadata={'version': '1.0'})

# 加载模型
model = manager.load_model('lgbm_v1')

# 列出所有模型
models = manager.list_models()
```

### 设计要点

1. **工厂模式**: 通过 TrainerFactory 创建训练器，解耦具体实现
2. **统一接口**: 所有训练器返回 TrainResult，字段一致
3. **向后兼容**: `ml_models/` 目录作为 facade 重定向到 `model/`

---

## Layer 4: Validation Layer（验证层）

### 概述

验证层负责指标计算、统计检验和回测验证。

### 目录结构

```
validation/
├── __init__.py
├── metrics_calculator.py # 指标计算器
├── validators.py         # 验证器
├── walk_forward.py       # Walk-Forward 验证
├── significance.py       # 统计显著性检验
├── time_series_cv.py     # 时间序列 CV
└── report.py             # 验证报告
```

### 核心接口

#### MetricsCalculator

统一指标计算器。

```python
from quantlab.strategy_lab.validation import MetricsCalculator

# 计算回归指标
metrics = MetricsCalculator.compute_regression_metrics(y_true, y_pred)
print(f"R²: {metrics.r2:.4f}")
print(f"MSE: {metrics.mse:.4f}")
print(f"MAE: {metrics.mae:.4f}")
print(f"方向准确率: {metrics.directional_accuracy:.2%}")

# 计算分类指标
metrics = MetricsCalculator.compute_classification_metrics(y_true, y_pred, y_prob)
print(f"Accuracy: {metrics.accuracy:.2%}")
print(f"AUC: {metrics.auc:.4f}")
print(f"Precision: {metrics.precision:.4f}")
print(f"Recall: {metrics.recall:.4f}")
```

#### RegressionMetrics / ClassificationMetrics

指标数据类。

```python
from dataclasses import dataclass

@dataclass
class RegressionMetrics:
    r2: float
    mse: float
    mae: float
    directional_accuracy: float

@dataclass
class ClassificationMetrics:
    accuracy: float
    auc: float
    precision: float
    recall: float
    f1: float
```

#### TimeSeriesCV

时间序列交叉验证。

```python
from quantlab.strategy_lab.validation import TimeSeriesCV

cv = TimeSeriesCV(n_splits=5, gap=1)

for train_idx, test_idx in cv.split(X):
    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]
    # 训练和评估
```

#### SignificanceTest

统计显著性检验。

```python
from quantlab.strategy_lab.validation import SignificanceTest

sig = SignificanceTest(random_seed=42)

# Bootstrap 检验
result = sig.bootstrap_test(returns, n_bootstrap=1000)

# Sharpe 差异检验
result = sig.sharpe_difference_test(strategy_returns, benchmark_returns)

# 排列检验
result = sig.permutation_test(strategy_returns, benchmark_returns)
```

### 设计要点

1. **静态方法**: MetricsCalculator 使用静态方法，无需实例化
2. **数据类**: 使用 dataclass 定义指标结果，类型安全
3. **可复现**: 支持设置随机种子，确保结果可复现

---

## Layer 5: Analysis Layer（分析层）

### 概述

分析层负责性能分析、归因分析和特征评估。

### 目录结构

```
analysis/
├── __init__.py
├── performance.py       # 性能分析器
├── attribution.py       # 归因分析器
├── feature_evaluator.py # 特征评估器
├── economic_metrics.py  # 经济指标
└── ic_analyzer.py       # IC/IR 分析
```

### 核心接口

#### PerformanceAnalyzer

性能分析器。

```python
from quantlab.strategy_lab.analysis import PerformanceAnalyzer

analyzer = PerformanceAnalyzer()

# 分析策略性能
report = analyzer.analyze(equity_curve, benchmark)
print(f"年化收益: {report.annual_return:.2%}")
print(f"夏普比率: {report.sharpe_ratio:.2f}")
print(f"最大回撤: {report.max_drawdown:.2%}")
```

#### AttributionAnalyzer

归因分析器。

```python
from quantlab.strategy_lab.analysis import AttributionAnalyzer

analyzer = AttributionAnalyzer()

# 分析交易归因
attribution = analyzer.analyze(trades)
print(f"信号触发: {attribution['SG']} 次")
print(f"止损触发: {attribution['ST']} 次")
```

#### FeatureEvaluator

特征评估器。

```python
from quantlab.strategy_lab.analysis import FeatureEvaluator

evaluator = FeatureEvaluator()

# 评估特征重要性
importance = evaluator.evaluate(X, y, model)

# 计算特征相关性
correlation = evaluator.compute_correlation(X)
```

#### EconomicMetrics

经济指标计算。

```python
from quantlab.strategy_lab.analysis import EconomicMetrics

# 计算年化收益
annual_return = EconomicMetrics.annualized_return(returns)

# 计算夏普比率
sharpe = EconomicMetrics.sharpe_ratio(returns, risk_free_rate=0.02)

# 计算最大回撤
max_dd = EconomicMetrics.max_drawdown(equity_curve)

# 计算 Calmar 比率
calmar = EconomicMetrics.calmar_ratio(returns, equity_curve)
```

#### ICAnalyzer

IC/IR 分析。

```python
from quantlab.strategy_lab.analysis import ICAnalyzer

analyzer = ICAnalyzer()

# 计算横截面 IC
ic = analyzer.compute_ic(factor_values, returns)

# 计算 IC 统计
stats = analyzer.ic_statistics(ic_series)
print(f"IC 均值: {stats['mean']:.4f}")
print(f"IC IR: {stats['ir']:.4f}")

# 计算滚动 IR
rolling_ir = analyzer.rolling_ir(ic_series, window=20)
```

### 设计要点

1. **分离关注点**: 性能、归因、特征评估分别由不同类处理
2. **向后兼容**: `analyzers/` 目录作为 facade 重定向到 `analysis/`
3. **可扩展**: 易于添加新的分析方法

---

## Layer 6: Experiment Layer（实验层）

### 概述

实验层包含专项实验模块，复用下层组件实现完整的实验流程。

### 目录结构

```
experiment/
├── __init__.py
├── base_pipeline.py           # 管道基类
├── multi_index_timing/        # 多指数择时
│   ├── __init__.py
│   ├── pipeline.py
│   ├── config.py
│   ├── features.py
│   ├── labels.py
│   ├── model_trainer.py
│   └── evaluator.py
└── factor_combination/        # 因子组合
    ├── __init__.py
    ├── pipeline.py
    ├── config_loader.py
    ├── extended_trainer.py
    ├── layered_backtest.py
    ├── ensemble_builder.py
    └── ic_evaluator.py
```

### 核心接口

#### BasePipeline

管道基类，定义实验流程框架。

```python
from quantlab.strategy_lab.experiment import BasePipeline
from abc import abstractmethod

class BasePipeline(ABC):
    def __init__(self, config: dict):
        self.config = config
    
    def run(self) -> PipelineResult:
        """执行管道"""
        data = self._load_data()
        model = self._train_model(data)
        metrics = self._evaluate(model, data)
        self._save_results(metrics)
        return PipelineResult(...)
    
    @abstractmethod
    def _load_data(self):
        pass
    
    @abstractmethod
    def _train_model(self, data):
        pass
    
    @abstractmethod
    def _evaluate(self, model, data):
        pass
```

#### MultiIndexTimingPipeline

多指数择时管道。

```python
from quantlab.strategy_lab.experiment import MultiIndexTimingPipeline

# 创建管道
pipeline = MultiIndexTimingPipeline(config)

# 运行实验
result = pipeline.run()

# 查看结果
print(f"训练 R²: {result.train_metrics['r2']:.4f}")
print(f"测试 R²: {result.test_metrics['r2']:.4f}")
```

#### FactorCombinationPipeline

因子组合管道。

```python
from quantlab.strategy_lab.experiment import FactorCombinationPipeline

# 创建管道
pipeline = FactorCombinationPipeline(config)

# 运行实验
result = pipeline.run()

# 查看结果
print(f"IC 均值: {result.ic_mean:.4f}")
print(f"IC IR: {result.ic_ir:.4f}")
```

### 设计要点

1. **模板方法**: BasePipeline 定义流程，子类实现具体步骤
2. **复用下层**: 实验模块复用 Data、Model、Validation、Analysis 层
3. **独立配置**: 每个实验模块有独立的配置目录

---

## Layer 7: Runner Layer（运行器层）

### 概述

运行器层编排各层组件，提供命令行和编程接口。

### 目录结构

```
runner/
├── __init__.py
├── base_runner.py              # 运行器基类
├── runner_factory.py           # 运行器工厂
├── run_single.py               # 单策略运行器
├── run_batch.py                # 批量运行器
├── run_robustness.py           # 稳健性测试
├── run_multi_index_timing.py   # 多指数择时
├── run_factor_combination.py   # 因子组合
└── run_comparison.py           # 对比运行器
```

### 核心接口

#### BaseRunner

运行器基类。

```python
from quantlab.strategy_lab.runner import BaseRunner, RunResult, RunStatus
from abc import abstractmethod

class BaseRunner(ABC):
    def __init__(self, config: Union[str, dict]):
        self.config = config
    
    @abstractmethod
    def run(self) -> RunResult:
        """执行运行"""
        pass
    
    def _load_config(self) -> dict:
        """加载配置"""
        if isinstance(self.config, str):
            return ConfigManager.load_config(self.config)
        return self.config
    
    def _save_results(self, results: dict, output_path: str):
        """保存结果"""
        pass
```

#### RunResult / RunStatus

运行结果数据类。

```python
from dataclasses import dataclass
from enum import Enum

class RunStatus(Enum):
    SUCCESS = "success"
    FAILED = "failed"
    PARTIAL = "partial"

@dataclass
class RunResult:
    status: RunStatus
    metrics: Dict[str, Any]
    output_path: str
    error_message: Optional[str] = None
```

#### RunnerFactory

运行器工厂。

```python
from quantlab.strategy_lab.runner import RunnerFactory

# 创建单策略运行器
runner = RunnerFactory.create_runner('single', config)

# 创建批量运行器
runner = RunnerFactory.create_runner('batch', config)

# 创建多指数择时运行器
runner = RunnerFactory.create_runner('multi_index_timing', config)

# 运行
result = runner.run()
print(f"状态: {result.status.value}")
print(f"输出: {result.output_path}")
```

### 命令行接口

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
```

### 设计要点

1. **双接口**: 支持命令行和编程接口
2. **统一结果**: 所有运行器返回 RunResult
3. **配置灵活**: 支持配置文件路径或配置字典
4. **向后兼容**: `runners/` 目录作为 facade 重定向到 `runner/`

---

## 层间交互示例

### 完整的实验流程

```python
from quantlab.strategy_lab.core import ConfigManager
from quantlab.strategy_lab.data import FeatureLoader, FeatureBuilder
from quantlab.strategy_lab.model import TrainerFactory
from quantlab.strategy_lab.validation import MetricsCalculator, TimeSeriesCV
from quantlab.strategy_lab.analysis import PerformanceAnalyzer, ICAnalyzer
from quantlab.strategy_lab.runner import RunnerFactory

# 1. 加载配置（Core Layer）
config = ConfigManager.load_config('config.yaml')

# 2. 加载数据（Data Layer）
loader = FeatureLoader(config['data_dir'])
features = loader.load_multiple(config['feature_files'])
builder = FeatureBuilder(config['feature_config'])
X, y = builder.build(features)

# 3. 训练模型（Model Layer）
trainer = TrainerFactory.create_trainer(config['model_type'], config['model_params'])
cv = TimeSeriesCV(n_splits=5)
cv_scores = []
for train_idx, test_idx in cv.split(X):
    result = trainer.train(X.iloc[train_idx], y.iloc[train_idx])
    y_pred = trainer.predict(result.model, X.iloc[test_idx])
    metrics = MetricsCalculator.compute_regression_metrics(y.iloc[test_idx], y_pred)
    cv_scores.append(metrics.r2)

# 4. 分析结果（Analysis Layer）
analyzer = PerformanceAnalyzer()
report = analyzer.analyze(equity_curve, benchmark)

# 5. 或者使用 Runner 一键执行（Runner Layer）
runner = RunnerFactory.create_runner('single', config)
result = runner.run()
```

这个示例展示了如何从底层到顶层使用各层组件，以及如何使用 Runner 简化整个流程。
