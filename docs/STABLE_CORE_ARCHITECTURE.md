# QuantLab Stable Core 架构指南

> 本文档描述 QuantLab 重构后的核心架构设计（v2.0+）。完整的设计细节请参考 [.kiro/specs/quantlab-research-workspace/design.md](../.kiro/specs/quantlab-research-workspace/design.md)。

## 概述

QuantLab 采用"**稳定内核小而精，研究工作区大而自由**"的架构理念：

- **Stable Core**（`src/quantlab/` + `data_infra/`）：提供数据访问、回测引擎、评估工具等通用原语
- **Research Workspace**（`research/`）：支持快速试错、论文复现、想法验证

## 核心目录结构

```
QuantLab/
├── src/
│   ├── data_infra/              # 数据生产管道（只读 alphadb → 物化 data/）
│   └── quantlab/                # Stable Core
│       ├── core/                # 基础设施（项目根、路径、日志、配置、元数据）
│       ├── data/                # Feature Store 访问层
│       │   ├── providers/       # 数据源适配器（PostgreSQL, Hikyuu）
│       │   ├── loader.py        # 特征加载器
│       │   ├── builder.py       # X/y 组装器
│       │   └── transformer.py   # 特征转换器
│       ├── alphas/              # 可复用因子库
│       ├── engines/             # 回测引擎
│       │   ├── backtest/        # hikyuu（默认）和 qlib（可选）适配器
│       │   └── ml/              # ML 工具箱（规划中）
│       ├── eval/                # 评估工具集（因子、策略、稳健性检验）
│       ├── portfolio/           # 组合构建（规划中）
│       └── strategy_lab/        # 旧框架（保留为可选工具箱）
│
├── data/                        # 研究侧物化数据产品库
│   ├── _meta/                   # 目录、当前快照指针
│   ├── base/                    # 基础层（日历、标的）
│   ├── feature_store/           # 特征仓库（daily/weekly/monthly）
│   ├── derived/                 # 派生存储（qlib_store 等）
│   └── snapshots/               # 不可变快照（用于复现）
│
├── research/                    # 研究工作区（一等公民）
│   ├── papers/                  # 论文复现
│   ├── ideas/                   # 想法验证
│   ├── playground/              # 快速实验
│   └── _template/               # 项目模板
│
└── outputs/                     # 运行产物
    ├── research/                # 研究项目输出
    ├── experiments/             # 共享实验结果
    └── models/                  # 模型存储
```

## 核心组件说明

### 1. 基础设施（`core/`）

提供项目级的通用工具，所有其他模块都可以依赖：

| 模块 | 功能 |
|------|------|
| `project_root.py` | 自动定位项目根目录（向上查找 .git/pyproject.toml） |
| `paths.py` | 统一路径管理，避免硬编码 |
| `bootstrap.py` | 免安装 src-layout 导入支持 |
| `logging.py` | 轻量级日志工具 |
| `config.py` | YAML/JSON 配置加载 |
| `run_metadata.py` | 运行元数据（复现性保障）|

**典型使用**：
```python
from quantlab.core.paths import PathManager
from quantlab.core.run_metadata import RunMetadata

# 自动定位数据目录
data_dir = PathManager.DATA_DIR  # e:\QuantLab\data

# 创建运行元数据（记录 git hash、数据版本、参数等）
meta = RunMetadata.create(
    project_name="my_strategy",
    config={"buy_threshold": 0.03},
    price_source="alphadb"
)
```

### 2. 数据层（`data/`）

#### 2.1 数据提供者接口（`providers/`）

- **PostgresRawProvider**：从 alphadb 读取研究侧数据（返回 DataFrame）
- **HikyuuProvider**：从 hikyuu store 读取回测侧数据（返回原生对象）

两者都遵循极小化接口：`get_bars()`, `get_calendar()`, `get_adjust_factors()`

#### 2.2 特征加载器（`loader.py`）

负责频率对齐和样本切分，防止 lookahead bias：

```python
loader = FeatureLoader(frequency="daily")
features = loader.load_multiple(["momentum", "value"])
aligned = loader.align_frequencies(
    daily_features=["daily_signal"],
    weekly_features=["weekly_breadth"],
    target_freq="daily"  # 周度数据用 forward-fill 对齐到日度
)
```

#### 2.3 特征构建器（`builder.py`）

组装 X 和 y，处理日期过滤和 NaN 对齐：

```python
builder = FeatureBuilder(loader)
X, y = builder.build_xy(
    feature_names=["factor1", "factor2"],
    label_fn=builder.build_label_forward_return(periods=5),
    start_date="2015-01-01"
)
```

### 3. 因子库（`alphas/`）

提供通用、可测试的纯函数因子实现，每个因子包含元数据：

```python
# src/quantlab/alphas/momentum.py
def momentum(prices: pd.Series, window: int = 20) -> pd.Series:
    """动量因子"""
    return prices.pct_change(window)

METADATA = AlphaMetadata(
    name="momentum",
    expected_ic_range=(0.02, 0.05),
    applicable_frequencies=["daily", "weekly"]
)
```

### 4. 回测引擎（`engines/backtest/`）

#### 统一接口

- **BacktestEngine**：抽象基类，所有引擎实现 `run()` 方法
- **BacktestResult**：统一结果格式（equity_curve, trades, positions, metrics, run_meta）

#### 默认实现

- **HikyuuBacktestEngine**：事件驱动回测（传统/规则策略）
- **QlibBacktestEngine**（可选）：AI/ML 策略

```python
engine = HikyuuBacktestEngine()
result = engine.run(
    strategy=my_strategy,
    start_date="2015-01-01",
    end_date="2020-12-31",
    initial_capital=1_000_000
)

# 统一结果接口
print(result.metrics["total_return"])
result.save("outputs/research/my_project/20250101_120000/")
```

### 5. 评估工具（`eval/`）

以研究问题为中心的高阶接口：

| 工具 | 功能 |
|------|------|
| `evaluate_factor()` | 计算 IC/IR、分层回测、显著性检验 |
| `evaluate_strategy()` | 收益、风险调整指标、归因分析 |
| `check_robustness()` | 参数扰动、稳定性分析 |

```python
from quantlab.eval import evaluate_factor, FactorReport

report = evaluate_factor(
    factor=factor_series,
    returns=returns_series,
    periods=1,
    n_quantiles=5
)
print(f"IC: {report.ic_mean:.3f}, IR: {report.ir:.3f}")
```

---

## 数据流与职责分工

### 三层数据观

```
alphadb (PostgreSQL)
    ↓ [data_infra 只读访问]
data/ (研究侧物化数据产品库)
    ↓ [研究项目消费，按 snapshot_id]
Feature Store 访问层
    ↓ [FeatureLoader/Builder]
研究项目 / 回测引擎
```

### 明确的职责边界

| 职责 | 所有者 | 不做什么 |
|------|--------|---------|
| 数据源访问（alphadb/hikyuu） | Provider 接口 | 不做指标计算 |
| 频率对齐、lookahead 防止 | FeatureLoader | 不做标签生成 |
| X/y 组装 | FeatureBuilder | 不做特征变换 |
| 特征变换（标准化等） | FeatureTransformer | 不做去极值 |
| 因子实现 | alphas/ | 不做评估 |
| 回测执行 | BacktestEngine | 不做撮合细节优化 |
| 指标计算与报告 | eval/ | 不做自定义回测 |

---

## 运行元数据与复现性

每次 run 必须生成 `run_meta.json`，记录：

```json
{
    "run_id": "20250114_153000",
    "project_name": "my_strategy",
    "git_hash": "abc1234",
    "git_branch": "main",
    "git_dirty": false,
    "price_source": "alphadb",
    "data_snapshot_id": "snap_20250101_v1",
    "config": {...},
    "random_seed": 42,
    "output_dir": "outputs/research/my_strategy/20250114_153000/"
}
```

这保证：
- 代码版本可追溯（git hash）
- 数据版本可复现（snapshot_id）
- 参数配置不会遗漏（config snapshot）
- 随机结果可重现（random_seed）

---

## 研究项目与 Upstreaming

### 研究项目模板

```
research/papers/my_paper_repro/
├── README.md                      # 项目说明
├── configs/
│   └── default.yaml               # 项目配置
├── src/
│   ├── __init__.py
│   ├── strategy.py                # 策略逻辑
│   └── utils.py                   # 项目私有工具
├── notebooks/
│   └── 01_exploration.ipynb       # 探索性分析
└── outputs/                       # 项目本地输出（可选）
```

### Upstreaming 流程

当项目中的代码验证成熟且具有通用性时，可上收到 Stable Core：

1. **因子** → `quantlab/alphas/`
2. **工具函数** → `quantlab/data/` 或 `quantlab/eval/`
3. **回测逻辑** → `quantlab/engines/`

要求：
- ✅ 移除硬编码路径和项目特定配置
- ✅ 添加单元测试
- ✅ 编写 docstring 和使用示例
- ✅ 记录版本号和破坏性变更

---

## 常见工作流

### 工作流 1：因子评估

```python
from quantlab.data.loader import FeatureLoader
from quantlab.data.builder import FeatureBuilder
from quantlab.eval import evaluate_factor

# 1. 加载数据
loader = FeatureLoader(frequency="daily")
X, y = FeatureBuilder(loader).build_xy(
    feature_names=["my_factor"],
    label_fn=lambda df: df["future_return_5d"]
)

# 2. 评估因子
report = evaluate_factor(X["my_factor"], y)
print(f"IC: {report.ic_mean:.3f}, IR: {report.ir:.3f}")
```

### 工作流 2：策略回测

```python
from quantlab.engines.backtest import HikyuuBacktestEngine
from quantlab.eval import evaluate_strategy

# 1. 初始化引擎
engine = HikyuuBacktestEngine()

# 2. 运行回测
result = engine.run(strategy, start_date="2015-01-01")

# 3. 评估策略
report = evaluate_strategy(result)
print(f"Sharpe: {report.sharpe_ratio:.2f}, Max DD: {report.max_drawdown:.1%}")

# 4. 保存结果
result.save("outputs/research/my_project/20250114_120000/")
```

### 工作流 3：ML 策略（快速原型）

```python
from quantlab.engines.backtest.qlib_adapter import QlibPostgresProvider
from quantlab.eval import evaluate_strategy

# 快速模式：直连 alphadb（适合调参）
provider = QlibPostgresProvider()
# 在这个 provider 上构建 qlib Executor...
```

---

## 与旧架构的关系

### strategy_lab（保留为可选工具箱）

`src/quantlab/strategy_lab/` 仍然可用，提供：
- 7 层框架（EV/CN/SG/ST/MM）
- 组件系统与参数优化
- 稳健性测试工具

但在新架构中，它是**可选**的，而非必经主路。

### 迁移指南

请参考 [MIGRATION_GUIDE.md](./MIGRATION_GUIDE.md) 了解旧项目如何逐步迁移到新架构。

---

## 快速参考

### 导入通用模块

```python
# 路径管理
from quantlab.core.paths import PathManager

# 数据访问
from quantlab.data.providers import PostgresRawProvider, HikyuuProvider
from quantlab.data.loader import FeatureLoader
from quantlab.data.builder import FeatureBuilder

# 因子库
from quantlab.alphas import momentum, value

# 回测与评估
from quantlab.engines.backtest import HikyuuBacktestEngine
from quantlab.eval import evaluate_factor, evaluate_strategy

# 元数据
from quantlab.core.run_metadata import RunMetadata
```

### 无需安装即可导入

研究脚本/Notebook 无需 `pip install`，只需：

```python
import sys
from pathlib import Path

# 自动定位 src/ 并添加到 sys.path
from quantlab.core.bootstrap import setup_import_path
setup_import_path()

# 现在可以导入 quantlab
from quantlab.data.loader import FeatureLoader
```

---

## 最后更新

- **文档版本**：v2.0（对应设计文档版本）
- **架构状态**：✅ 已实现（8/10 阶段完成）
- **详细设计**：[.kiro/specs/quantlab-research-workspace/design.md](../.kiro/specs/quantlab-research-workspace/design.md)
- **需求文档**：[.kiro/specs/quantlab-research-workspace/requirements.md](../.kiro/specs/quantlab-research-workspace/requirements.md)

