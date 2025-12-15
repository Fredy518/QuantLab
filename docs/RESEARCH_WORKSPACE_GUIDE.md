# 研究工作区实践指南

> 本指南帮助研究者快速上手 QuantLab 研究工作区，基于新的架构设计（v2.0+）。

## 什么是研究工作区？

**研究工作区** 是 QuantLab 中用于快速试错、论文复现、想法验证的专用区域（`research/` 目录）。

它的核心特点：
- ✅ **一等公民地位**：与 Stable Core 平等，不是二等模块
- ✅ **自由的代码组织**：不强制继承框架、没有分层约束
- ✅ **成熟后可上收**：验证有效的代码可上收到 Stable Core
- ✅ **完整的复现支持**：每次运行都生成 `run_meta.json`，支持历史追溯

---

## 快速开始

### 1. 使用项目模板

在 `research/papers/` 或 `research/ideas/` 下复制 `_template/` 目录：

```bash
cd research/papers
cp -r ../_template my_strategy_name
cd my_strategy_name
```

或创建新项目：

```bash
mkdir -p research/papers/my_strategy_name/{notebooks,src,configs,outputs}
touch research/papers/my_strategy_name/{README.md,requirements.txt}
```

### 2. 项目结构

```
research/papers/my_strategy_name/
├── README.md                      # 项目说明（模板见下文）
├── requirements.txt               # 项目依赖（可选）
├── configs/
│   └── default.yaml               # 配置文件
├── src/
│   ├── __init__.py
│   ├── strategy.py                # 主策略逻辑
│   └── utils.py                   # 项目私有工具
├── notebooks/
│   └── 01_exploration.ipynb       # 探索性分析
└── outputs/                       # 本地输出（git 忽略）
```

### 3. 第一个策略：ERP 择时

**创建 `src/strategy.py`：**

```python
import pandas as pd
from quantlab.data.providers import PostgresRawProvider
from quantlab.engines.backtest import HikyuuBacktestEngine
from quantlab.eval import evaluate_strategy
from quantlab.core.run_metadata import RunMetadata
from quantlab.core.paths import PathManager

def run_erp_strategy():
    """ERP 择时策略示例"""
    
    # 1. 定义交易逻辑
    def generate_signals(data):
        """简单的 ERP 信号生成"""
        data['erp'] = data['erp'].fillna(method='ffill')
        data['signal'] = 0
        data.loc[data['erp'] > 0.03, 'signal'] = 1  # ERP > 3% 买入
        data.loc[data['erp'] < 0.01, 'signal'] = -1  # ERP < 1% 卖出
        return data['signal']
    
    # 2. 加载数据
    provider = PostgresRawProvider()
    bars = provider.get_bars(
        symbols=['000300.SH'],
        start_date='2015-01-01',
        end_date='2020-12-31'
    )
    
    # 3. 创建元数据
    meta = RunMetadata.create(
        project_name="my_strategy_name",
        config={"buy_threshold": 0.03, "sell_threshold": 0.01},
        price_source="alphadb"
    )
    
    # 4. 运行回测（使用 hikyuu 或直接逻辑）
    # ... 这里简化示意，实际需要对接回测引擎
    
    # 5. 保存元数据
    output_dir = PathManager.get_run_output_path(
        meta.project_name, 
        meta.run_id
    )
    meta.save(output_dir)
    
    print(f"✅ 运行完成，结果保存到：{output_dir}")

if __name__ == "__main__":
    run_erp_strategy()
```

**运行策略：**

```bash
cd research/papers/my_strategy_name
python src/strategy.py
```

---

## 常见研究模式

### 模式 1：因子有效性验证

快速验证一个想法是否有前景：

```python
# src/validate_factor.py
from quantlab.data.loader import FeatureLoader
from quantlab.data.builder import FeatureBuilder
from quantlab.eval import evaluate_factor

# 加载数据
loader = FeatureLoader(frequency="daily")
X, y = FeatureBuilder(loader).build_xy(
    feature_names=["my_new_factor"],
    label_fn=lambda df: df["future_return_5d"]
)

# 评估因子
report = evaluate_factor(X["my_new_factor"], y)

# 快速判断
if report.ir > 0.2:  # IR > 0.2 可接受
    print("✅ 因子可能有效，值得深入研究")
else:
    print("❌ 因子效果不佳")

print(f"IC: {report.ic_mean:.3f}, IR: {report.ir:.3f}")
```

### 模式 2：论文复现

复现论文中的策略或因子：

```
research/papers/paper_title_year/
├── README.md
│   ├── 标题、作者、年份、链接
│   ├── 核心思想
│   ├── 与原文偏差说明
│   └── 复现结果
├── src/
│   └── reproduce.py              # 论文复现代码
└── notebooks/
    └── 01_analysis.ipynb         # 详细分析
```

**README 模板：**

```markdown
# 论文复现：[论文标题]

## 基本信息
- **标题**：
- **作者**：
- **年份**：
- **链接**：
- **关键假设**：

## 与原文的偏差
- 数据来源：原文用美股，我们用 A 股
- 回测期间：原文 2010-2020，我们用 2015-2025
- 其他差异：...

## 复现结果
- 原文夏普比：1.2
- 我们复现夏普比：1.0
- 主要原因：...

## 上收计划
- [ ] 因子 → quantlab/alphas/
- [ ] 工具 → quantlab/utils/
```

### 模式 3：参数优化与稳健性测试

使用 strategy_lab 中的优化工具（暂时）或自己实现优化循环：

```python
# src/optimize_params.py
import itertools
import pandas as pd
from quantlab.engines.backtest import HikyuuBacktestEngine
from quantlab.eval import evaluate_strategy

def backtest_with_params(buy_threshold, sell_threshold):
    """用给定参数运行回测"""
    # 构建策略...
    engine = HikyuuBacktestEngine()
    result = engine.run(strategy, start_date="2015-01-01")
    report = evaluate_strategy(result)
    return report.sharpe_ratio

# 网格搜索
results = []
for buy_th in [0.02, 0.03, 0.04]:
    for sell_th in [0.00, 0.01, 0.02]:
        sharpe = backtest_with_params(buy_th, sell_th)
        results.append({
            'buy_threshold': buy_th,
            'sell_threshold': sell_th,
            'sharpe': sharpe
        })

# 查看结果
df_results = pd.DataFrame(results)
print(df_results.sort_values('sharpe', ascending=False))
```

### 模式 4：Notebook 探索

使用 Jupyter Notebook 进行交互式探索，然后将成熟代码移到 `src/` 中：

```python
# notebooks/01_exploration.ipynb

from quantlab.core.bootstrap import setup_import_path
setup_import_path()  # 无需 pip install，自动导入 quantlab

from quantlab.data.providers import PostgresRawProvider
import pandas as pd

# 探索数据
provider = PostgresRawProvider()
bars = provider.get_bars(['000300.SH'], '2015-01-01', '2020-12-31')
print(bars.head())

# 计算指标
bars['returns'] = bars.groupby(level='symbol')['close'].pct_change()
print(bars[['close', 'returns']].describe())

# 绘图
bars.groupby(level='date')['close'].mean().plot()
```

---

## 数据访问

### 获取数据的三种方式

#### 方式 1：直接从 alphadb（研究模式）

```python
from quantlab.data.providers import PostgresRawProvider

provider = PostgresRawProvider()
bars = provider.get_bars(
    symbols=['000300.SH', '000905.SH'],
    start_date='2015-01-01',
    end_date='2020-12-31',
    frequency='1d'
)
print(bars)
# 返回 MultiIndex DataFrame (date, symbol) with OHLCV columns
```

**优点**：实时、灵活  
**缺点**：依赖 alphadb 连接，性能一般

#### 方式 2：使用 Feature Store（推荐）

```python
from quantlab.data.loader import FeatureLoader

loader = FeatureLoader(frequency='daily')

# 加载已经物化的特征数据
momentum = loader.load('momentum_20')
value = loader.load('value_pb')

# 多个特征合并
X = loader.load_multiple(['momentum_20', 'value_pb', 'quality_roe'])
```

**优点**：快速、稳定  
**缺点**：依赖 data_infra 的更新

#### 方式 3：使用快照（重现历史实验）

```python
from quantlab.data.loader import FeatureLoader

# 按 snapshot_id 加载历史版本的数据
loader = FeatureLoader(
    frequency='daily',
    snapshot_id='snap_20250101_v1'  # 指定快照
)
features = loader.load('momentum_20')
```

**优点**：确保数据一致性，支持多项目复现  
**缺点**：需要事先创建快照

---

## 运行与复现

### 每次运行都会生成元数据

```python
from quantlab.core.run_metadata import RunMetadata
from quantlab.core.paths import PathManager

# 创建元数据
meta = RunMetadata.create(
    project_name="my_strategy",
    config={"buy_threshold": 0.03},
    price_source="alphadb",
    random_seed=42
)

# 查看内容
print(meta.run_id)           # 20250114_120000
print(meta.git_hash)         # abc1234...
print(meta.git_branch)       # main
print(meta.data_snapshot_id) # snap_20250101_v1

# 保存到输出目录
output_dir = PathManager.get_run_output_path(meta.project_name, meta.run_id)
meta.save(output_dir)

# 现在可以追溯这次运行的所有信息
```

### 快速重现历史运行

```python
# 查看历史运行
import json
from pathlib import Path

run_dir = Path("outputs/research/my_strategy/20250114_120000")
with open(run_dir / "run_meta.json") as f:
    meta = json.load(f)

# 快速查看当时的配置
print(f"git hash: {meta['git_hash']}")
print(f"数据快照: {meta['data_snapshot_id']}")
print(f"配置: {meta['config']}")

# 使用相同的数据快照重现
from quantlab.data.loader import FeatureLoader
loader = FeatureLoader(
    frequency="daily",
    snapshot_id=meta["data_snapshot_id"]
)
```

---

## 上收到 Stable Core

### 什么时候上收？

代码满足以下条件时考虑上收：

- ✅ **有通用价值**：不只对当前项目有用
- ✅ **经过验证**：在实验中表现稳定
- ✅ **去除硬编码**：参数化所有可配置项
- ✅ **有文档和测试**：包含使用示例和单元测试

### 上收流程

#### 例 1：上收因子到 `quantlab/alphas/`

```python
# 原始代码位置：research/papers/my_strategy/src/factors.py
def my_momentum_factor(prices, window=20):
    """计算动量因子"""
    return prices.pct_change(window)

# 上收后位置：src/quantlab/alphas/momentum.py
def momentum(
    prices: pd.Series,
    window: int = 20,
    min_periods: Optional[int] = None
) -> pd.Series:
    """
    计算动量因子
    
    Args:
        prices: 价格序列（DatetimeIndex）
        window: 回看窗口（默认 20 个交易日）
        min_periods: 最小有效期数
        
    Returns:
        动量因子值
        
    Example:
        >>> prices = pd.Series([100, 101, 102], index=pd.date_range('2020-01-01', periods=3))
        >>> momentum(prices, window=2)
        date
        2020-01-01         NaN
        2020-01-02         NaN
        2020-01-03    0.02000
        dtype: float64
    """
    if min_periods is None:
        min_periods = window
    
    return prices.pct_change(window)

# 元数据
METADATA = AlphaMetadata(
    name="momentum",
    description="20 日动量因子",
    parameters={"window": 20},
    expected_ic_range=(0.02, 0.05),
    applicable_frequencies=["daily", "weekly"],
    reference="https://example.com/paper",
    author="@your_name"
)

# 测试代码：src/quantlab/alphas/test_momentum.py
import pytest
import pandas as pd
from .momentum import momentum

def test_momentum_basic():
    prices = pd.Series([100, 101, 102, 103, 104])
    result = momentum(prices, window=2)
    assert len(result) == 5
    assert pd.isna(result[0])  # 前两个 NaN
    assert pd.isna(result[1])

def test_momentum_values():
    prices = pd.Series([100, 102, 104])
    result = momentum(prices, window=1)
    assert result[1] == 0.02      # (102-100)/100
    assert result[2] == 0.0196... # (104-102)/102
```

#### 例 2：上收工具到 `quantlab/data/`

```python
# 研究项目中的数据处理工具
def align_features_to_target(features_df, target_df):
    """特殊的对齐逻辑"""
    # ...实现

# 上收后，放在 src/quantlab/data/ 中作为扩展
```

### 文档和测试

所有上收的代码都应该包含：

- ✅ Docstring（含示例）
- ✅ 单元测试（核心功能）
- ✅ 简短的 README 或使用指南

例如，上收后的 `quantlab/alphas/README.md`：

```markdown
# Alpha 因子库

提供可复用的因子实现。每个因子都是纯函数，输入为 pandas Series，输出为 Series。

## 已有因子

- `momentum(prices, window=20)`：动量因子
- `value(book_price_ratio)`：价值因子
- ...

## 如何添加新因子

1. 实现纯函数：`def my_factor(data, **params) -> pd.Series:`
2. 添加元数据：`METADATA = AlphaMetadata(...)`
3. 编写测试：`test_my_factor()`
4. 记录 docstring 和使用示例
5. 提交 PR

## 编码规范

- 禁止 lookahead bias：不能使用 `shift(-1)` 等前向引用
- 输入/输出都应该有清晰的类型注解
```

---

## 项目配置文件

### `configs/default.yaml` 示例

```yaml
# 数据配置
data:
  start_date: 2015-01-01
  end_date: 2020-12-31
  frequency: daily
  symbols:
    - 000300.SH
    - 000905.SH
  price_source: alphadb

# 策略参数
strategy:
  name: ERP_择时
  buy_threshold: 0.03
  sell_threshold: 0.01
  
# 回测配置
backtest:
  initial_capital: 1000000
  transaction_cost: 0.001
  slippage: 0.0005
  
# 输出配置
output:
  # 默认使用 outputs/research/{project_name}/{run_id}/
  # 可自定义：
  # custom_dir: ./local_results
```

### `requirements.txt` 示例

```
# 如果项目有特殊依赖
numpy>=1.20
pandas>=1.3
PyYAML>=5.4

# 可选
lightgbm>=3.3     # 如果使用 ML
scikit-learn>=0.24
```

---

## 常见问题

### Q1: 我的项目可以使用 strategy_lab 吗？

**是的**。strategy_lab 在新架构中仍然可用，只是标记为"可选工具箱"。如果你喜欢 7 层架构（EV/CN/SG/ST/MM），可以继续使用。

### Q2: 如何团队协作？

建议做法：
- 每个人在 `research/` 下创建自己的项目目录
- 通用代码定期上收到 `quantlab/` 中，供所有人使用
- 共享数据快照（snapshot_id）确保数据一致性

### Q3: 如何管理项目依赖？

- **核心代码**：用 `requirements.txt` 在根目录（由 ops 管理）
- **研究项目**：可在 `research/{project}/requirements.txt` 中声明额外依赖
- **Notebook**：推荐在开头列出依赖注释

### Q4: 我能否自定义输出目录？

可以。在 `RunMetadata.create()` 时指定：

```python
meta = RunMetadata.create(
    project_name="my_strategy",
    config=config,
    output_dir="./my_custom_results/"  # 自定义目录
)
```

但仍建议使用默认路径 `outputs/research/` 便于管理。

### Q5: 如何追踪不同版本的实验结果？

每次运行自动生成 `run_meta.json`，包含：
- git hash（代码版本）
- run_id（时间戳）
- config（参数）
- data_snapshot_id（数据版本）

使用这些信息即可完全追溯任何历史运行。

---

## 最后更新

- **文档版本**：v2.0（对应架构版本）
- **推荐框架**：Stable Core 原语 + 自由的项目组织
- **上收路径**：研究 → Stable Core → 跨项目复用
- **详细设计**：[STABLE_CORE_ARCHITECTURE.md](./STABLE_CORE_ARCHITECTURE.md)

