# 快速开始指南

> 5 分钟入门 QuantLab 新架构。无需深入理解细节，快速跑起来。

---

## 第一步：项目初始化（2 分钟）

### 1.1 复制项目模板

```bash
# PowerShell（Windows）
Set-Location research/papers
Copy-Item -Recurse -Force ../_template my_first_strategy
Set-Location my_first_strategy

# Bash（Linux/macOS/Git Bash）
# cd research/papers
# cp -r ../_template my_first_strategy
# cd my_first_strategy
```

### 1.2 查看项目结构

```
my_first_strategy/
├── README.md
├── configs/
│   └── default.yaml
├── src/
│   ├── __init__.py
│   ├── strategy.py
│   └── utils.py
├── notebooks/
│   └── 01_exploration.ipynb
└── outputs/
```

---

## 第二步：运行示例代码（2 分钟）

### 2.1 运行策略

```bash
python src/strategy.py
```

**预期输出**：
```
会在 `outputs/research/my_first_strategy/<run_id>/` 下生成 `run_meta.json`（以及可选的结果文件）。
```

### 2.2 查看元数据

```bash
# Bash
cat outputs/research/my_first_strategy/<run_id>/run_meta.json

# PowerShell
Get-Content outputs/research/my_first_strategy/<run_id>/run_meta.json
```

**输出内容**：
```json
{
    "run_id": "20250114_120000",
    "project_name": "my_first_strategy",
    "git_hash": "abc1234",
    "git_branch": "main",
    "price_source": "alphadb",
    "data_snapshot_id": "snap_20250101_v1",
    "config": {...},
    "random_seed": 42
}
```

---

## 第三步：自定义策略（1 分钟）

### 3.1 编辑 `src/strategy.py`

```python
import pandas as pd
from datetime import datetime
from quantlab.core.run_metadata import RunMetadata
from quantlab.core.paths import PathManager
from quantlab.data.providers import PostgresRawProvider
from quantlab.eval import evaluate_factor

def my_strategy():
    """我的第一个策略"""
    
    # 1. 加载数据
    provider = PostgresRawProvider()
    bars = provider.get_bars(
        symbols=['000300.SH'],
        start_date=datetime(2015, 1, 1),
        end_date=datetime(2020, 12, 31),
    )
    
    # 2. 计算因子
    bars['momentum'] = bars.groupby(level='ts_code')['close'].pct_change(20)
    
    # 3. 评估因子
    factor = bars['momentum']
    returns = bars.groupby(level='ts_code')['close'].pct_change(5)
    
    report = evaluate_factor(factor, returns)
    print(f"IC: {report.ic_mean:.3f}, ICIR: {report.icir:.3f}")
    
    # 4. 保存元数据
    meta = RunMetadata.create(
        project_name="my_first_strategy",
        config={"factor": "momentum", "window": 20},
        price_source="alphadb"
    )
    
    output_dir = PathManager.get_run_output_path(meta.project_name, meta.run_id)
    meta.save(output_dir)
    
    print(f"✅ 运行完成，结果保存到：{output_dir}")

if __name__ == "__main__":
    my_strategy()
```

### 3.2 运行自定义代码

```bash
python src/strategy.py
```

---

## 常见任务

### 任务 1：加载数据

```python
from datetime import datetime
from quantlab.data.providers import PostgresRawProvider

# 从 alphadb 直接加载（研究模式，推荐用于快速试错）
provider = PostgresRawProvider()
bars = provider.get_bars(
    symbols=['000300.SH'],
    start_date=datetime(2015, 1, 1),
    end_date=datetime(2020, 12, 31),
)
print(bars)
```

### 任务 2：使用 Feature Store（推荐用于稳定复现）

```python
from quantlab.data.loader import FeatureLoader

# 从已物化的特征数据加载（更快、更稳定）
loader = FeatureLoader(frequency='daily')
momentum = loader.load('momentum_20')
value = loader.load('value_pb')

# 合并多个特征
X = loader.load_multiple(['momentum_20', 'value_pb'])
```

### 任务 3：评估因子

```python
from quantlab.eval import evaluate_factor

report = evaluate_factor(
    factor=factor_series,
    returns=returns_series,
    periods=1,
    n_quantiles=5
)

print(f"IC: {report.ic_mean:.3f}")
print(f"ICIR: {report.icir:.3f}")
print(f"分层收益:\n{report.layered_returns}")
```

### 任务 4：运行回测

```python
from datetime import datetime
from quantlab.engines.backtest import HikyuuBacktestEngine
from quantlab.eval import evaluate_strategy
import pandas as pd
import numpy as np

# 初始化引擎
engine = HikyuuBacktestEngine()

# 运行回测（推荐：注入 price_data 以避免依赖外部数据源）
dates = pd.date_range("2015-01-01", "2020-12-31", freq="B")
price_data = pd.DataFrame({"close": np.linspace(100, 200, len(dates))}, index=dates)

result = engine.run(
    strategy=my_strategy,
    start_date=datetime(2015, 1, 1),
    end_date=datetime(2020, 12, 31),
    initial_capital=1_000_000,
    price_data=price_data,
)

# 评估策略
report = evaluate_strategy(result)
print(f"Sharpe: {report.sharpe_ratio:.2f}")
print(f"Max DD: {report.max_drawdown:.1%}")
print(f"年化收益: {report.annual_return:.1%}")

# 保存结果
result.save("outputs/research/my_first_strategy/<run_id>/")
```

### 任务 5：Notebook 探索

创建 `notebooks/01_exploration.ipynb`：

```python
# 第一个 cell：导入并初始化
from quantlab.core.bootstrap import setup_import_path
setup_import_path()

from quantlab.data.providers import PostgresRawProvider
import pandas as pd
from datetime import datetime

# 第二个 cell：加载数据
provider = PostgresRawProvider()
bars = provider.get_bars(
    symbols=['000300.SH'],
    start_date=datetime(2015, 1, 1),
    end_date=datetime(2020, 12, 31),
)

# 第三个 cell：探索
bars.groupby(level='trade_date')['close'].mean().plot()

# 第四个 cell：计算因子
bars['momentum'] = bars.groupby(level='ts_code')['close'].pct_change(20)
print(bars[['close', 'momentum']].describe())
```

---

## 关键概念速查

### PathManager（路径管理）

```python
from quantlab.core.paths import PathManager

# 核心目录
PathManager.DATA_DIR          # 数据目录
PathManager.OUTPUTS_DIR       # 输出目录
PathManager.RESEARCH_DIR      # 研究工作区

# Feature Store
PathManager.FEATURE_STORE_DAILY    # 日度特征
PathManager.FEATURE_STORE_WEEKLY   # 周度特征
PathManager.FEATURE_STORE_MONTHLY  # 月度特征

# 项目路径
project_path = PathManager.get_research_project_path("my_project")
output_path = PathManager.get_run_output_path("my_project", "20250114_120000")
```

### RunMetadata（运行元数据）

```python
from quantlab.core.run_metadata import RunMetadata

# 创建元数据（自动记录 git hash、数据版本等）
meta = RunMetadata.create(
    project_name="my_strategy",
    config={"param1": 0.03},
    price_source="alphadb",
    random_seed=42
)

# 查看信息
print(meta.run_id)           # 时间戳：20250114_120000
print(meta.git_hash)         # git 版本
print(meta.git_branch)       # git 分支
print(meta.data_snapshot_id) # 数据快照 ID

# 保存到磁盘
meta.save("outputs/my_project/20250114_120000/")
# 生成 run_meta.json 文件
```

### 数据提供者（Providers）

```python
# 方式 1：直接从 alphadb（研究模式，灵活但较慢）
from quantlab.data.providers import PostgresRawProvider

provider = PostgresRawProvider()
from datetime import datetime
bars = provider.get_bars(
    symbols=['000300.SH'],
    start_date=datetime(2015, 1, 1),
    end_date=datetime(2020, 12, 31),
)

# 方式 2：从 Feature Store（推荐，快速且稳定）
from quantlab.data.loader import FeatureLoader

loader = FeatureLoader(frequency='daily')
features = loader.load_multiple(['momentum_20', 'value_pb'])

# 方式 3：使用快照确保数据一致性（生产环境推荐）
loader = FeatureLoader(
    frequency='daily',
    snapshot_id='snap_20250101_v1'
)
```

---

## 排查常见问题

### 问题 1：导入错误 `ModuleNotFoundError: No module named 'quantlab'`

**解决**：在脚本开头添加：

```python
from quantlab.core.bootstrap import setup_import_path
setup_import_path()

# 现在可以导入 quantlab
from quantlab.data.loader import FeatureLoader
```

### 问题 2：数据库连接失败

**检查**：
1. alphadb 是否在线
2. 数据库凭证是否正确
3. 网络连接是否正常

**快速修复**：使用 Feature Store（本地数据）代替直接连接

```python
# 不推荐：直接连接
provider = PostgresRawProvider()  # 可能失败

# 推荐：使用本地数据
loader = FeatureLoader(frequency='daily')
features = loader.load('momentum_20')  # 更稳定
```

### 问题 3：数据不一致

**检查**：
1. 是否使用了相同的 `data_snapshot_id`
2. git 版本是否相同

**快速修复**：查看 `run_meta.json`：

```json
{
    "data_snapshot_id": "snap_20250101_v1",
    "git_hash": "abc1234"
}
```

使用相同的快照和 git 版本重现实验。

---

## 下一步

1. ✅ 完成上述 3 步，你已经可以运行基本的策略
2. 📖 读 [STABLE_CORE_ARCHITECTURE.md](./docs/STABLE_CORE_ARCHITECTURE.md) 了解架构细节
3. 📖 读 [RESEARCH_WORKSPACE_GUIDE.md](./docs/RESEARCH_WORKSPACE_GUIDE.md) 了解高级功能
4. 🚀 开发你自己的策略和因子
5. 📤 当代码成熟后，参考[上收指南](./docs/RESEARCH_WORKSPACE_GUIDE.md#上收到-stable-core)上收到 Stable Core

---

**提示**：遇到问题？查看 [README.md](./docs/README.md) 获取更多文档。
