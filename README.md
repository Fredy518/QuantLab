# QuantLab - 量化研究工作区

一个研究型 monorepo，支持策略研究、因子开发、回测分析和模型训练。采用"稳定内核 + 研究工作区"的架构，提供轻量级基础设施和灵活的研究环境。

> 📖 **文档中心**：请访问 [`docs/`](docs/) 目录查看完整文档
> 
> 🔄 **迁移指南**：[`docs/MIGRATION_GUIDE.md`](docs/MIGRATION_GUIDE.md) - 从旧架构迁移到新架构

---

## 🏗️ 架构概览

QuantLab 采用"两大区域"设计：

### Stable Core（稳定内核）
轻量级、跨项目复用、可测试的核心能力：
- **`src/quantlab/core/`**：项目根定位、路径管理、日志、配置、运行元数据
- **`src/quantlab/data/`**：Feature Store 访问、特征加载/构建/转换、多频率对齐
- **`src/quantlab/alphas/`**：可复用因子库（纯函数/轻量级类）
- **`src/quantlab/engines/`**：回测引擎（hikyuu/qlib）、ML 工具箱
- **`src/quantlab/eval/`**：因子/策略评估、稳健性检验
- **`src/data_infra/`**：数据产品生产者（只读 alphadb → 物化 data/）

### Research Workspace（研究工作区）
按论文/想法/临时探索组织，允许快速试错：
- **`research/papers/`**：论文复现（含元数据）
- **`research/ideas/`**：想法验证（最小结构）
- **`research/playground/`**：快速实验（任意结构）
- **`research/_template/`**：项目模板

---

## 📁 完整目录结构

```
QuantLab/
├── src/                                 # 源代码目录（src layout）
│   ├── data_infra/                      # 数据产品生产者
│   │   ├── connection.py                # 数据库连接管理
│   │   ├── fetchers/                    # 数据获取器
│   │   ├── cleaners/                    # 数据清洗
│   │   ├── materialization.py           # 物化流程
│   │   └── pipeline.py                  # 数据管道
│   └── quantlab/                        # 稳定内核
│       ├── core/                        # 基础设施
│       │   ├── project_root.py          # 项目根定位
│       │   ├── paths.py                 # 统一路径管理
│       │   ├── logging.py               # 日志工具
│       │   ├── config.py                # 配置加载
│       │   ├── bootstrap.py             # 导入路径设置
│       │   └── run_metadata.py          # 运行元数据
│       ├── data/                        # Feature Store 访问层
│       │   ├── providers/               # 数据源适配器
│       │   │   ├── interface.py         # 提供者接口
│       │   │   ├── postgres.py          # alphadb 提供者
│       │   │   └── hikyuu.py            # hikyuu 提供者
│       │   ├── loader.py                # 特征加载器
│       │   ├── builder.py               # X/y 组装器
│       │   └── transformer.py           # 特征转换器
│       ├── alphas/                      # 因子库
│       │   ├── momentum.py              # 动量因子
│       │   ├── value.py                 # 价值因子
│       │   └── metadata.py              # 因子元数据
│       ├── engines/                     # 回测引擎
│       │   ├── backtest/                # 回测引擎
│       │   │   ├── interface.py         # 统一接口
│       │   │   ├── hikyuu_adapter.py    # hikyuu 适配器
│       │   │   └── qlib_adapter/        # qlib 适配器
│       │   │       ├── postgres_provider.py  # 快速模式
│       │   │       └── store_builder.py      # 冻结模式
│       │   └── ml/                      # ML 工具箱（占位）
│       ├── portfolio/                   # 组合构建（占位）
│       ├── eval/                        # 评估工具集
│       │   ├── factor.py                # 因子评估
│       │   ├── strategy.py              # 策略评估
│       │   └── robustness.py            # 稳健性检验
│       └── strategy_lab/                # 现有框架（可选工具箱）
│
├── data/                                # 研究侧数据产品库/快照库
│   ├── _meta/                           # 元数据
│   │   ├── catalog.yaml                 # 数据集目录
│   │   └── current.json                 # 当前快照指针
│   ├── base/                            # 基础层
│   │   ├── calendar.csv                 # 交易日历
│   │   ├── universe.csv                 # 股票池
│   │   └── benchmarks.csv               # 基准指数
│   ├── feature_store/                   # Feature Store
│   │   ├── daily/                       # 日度特征
│   │   ├── weekly/                      # 周度特征
│   │   ├── monthly/                     # 月度特征
│   │   └── standardized/                # 标准化特征
│   ├── derived/                         # 派生存储
│   │   └── qlib_store/                  # qlib 冻结模式数据
│   └── snapshots/                       # 不可变快照
│       └── <snapshot_id>/               # 快照副本
│
├── research/                            # 研究工作区
│   ├── papers/                          # 论文复现
│   │   └── <paper_name>/
│   │       ├── README.md                # 论文信息
│   │       ├── notebooks/
│   │       ├── src/
│   │       ├── configs/
│   │       └── outputs/
│   ├── ideas/                           # 想法验证
│   │   └── <idea_name>/
│   ├── playground/                      # 快速实验
│   │   └── <experiment_name>/
│   └── _template/                       # 项目模板
│       ├── README.md
│       ├── notebooks/
│       ├── src/
│       ├── configs/
│       └── requirements.txt
│
├── outputs/                             # 运行产物
│   ├── research/                        # 研究项目输出
│   │   └── <project>/<run_id>/
│   ├── experiments/                     # 共享实验结果
│   └── models/                          # 模型存储
│
├── configs/                             # 配置文件
│   ├── strategy/                        # 策略配置
│   └── data/                            # 数据 schema
│
├── docs/                                # 文档
│   ├── README.md                        # 文档索引
│   ├── MIGRATION_GUIDE.md               # 迁移指南
│   ├── data_infra/                      # 数据基础设施文档
│   ├── strategy_lab/                    # 策略框架文档
│   ├── indicators/                      # 指标文档
│   ├── validation/                      # 验证报告
│   └── audits/                          # 代码审计
│
├── scripts/                             # 工具脚本
│   ├── data_infra/                      # 数据脚本
│   └── strategy_lab/                    # 策略脚本
│
├── tests/                               # 项目级测试
├── examples/                            # 使用示例
├── archive/                             # 历史归档
└── .gitignore                           # Git 忽略规则
```

---

## 🎯 核心功能

### 支持的指标

#### 月度层指标（战略仓位）

| 指标 | 文件 | 使用场景 |
|------|------|----------|
| **股权风险溢价 (ERP)** | `valuation.csv` | 核心指标，决定仓位上限 |
| **PE/PB历史分位数** | `valuation.csv` | 估值冷热判断 |
| **指数加权PE/PB** | `index_fundamental.csv` | 加权估值指标 |
| **融资余额/流通市值** | `margin.csv` | 杠杆情绪与风险偏好 |
| **期权PCR分位数** | `pcr_monthly.csv` | 中长期期权情绪 |
| **指数ROE** | `index_roe.csv` | 盈利质量评估 |
| **指数PEG** | `index_peg.csv` | 成长相对估值 |

#### 周度层指标（战术节奏）

| 指标 | 文件 | 使用场景 |
|------|------|----------|
| **MA50/60/90占比** | `market_breadth.csv` | 市场宽度恐慌/亢奋 |
| **涨跌停比** | `market_breadth.csv` | 短期情绪极端 |
| **主力资金净流入** | `money_flow.csv` | 趋势强化/弱化（含大单/特大单） |
| **股指期货基差** | `futures_basis.csv` | 避险/风险偏好 |
| **52周新高新低比** | `new_high_new_low_diff.csv` | 趋势健康度 |
| **布林带突破** | `index_boll_signals.csv` | 短期超买/超卖 |
| **MA120偏离度** | `index_ma120_distance.csv` | 中期过热/超跌 |
| **两融交易占比** | `margin_turnover_ratio.csv` | 杠杆情绪爆点 |
| **期货会员持仓** | `member_position_*.csv` | 聪明钱多空布局 |
| **指数波动率** | `index_volatility.csv` | 风险度量 |
| **风格指数收益** | `style_index_return.csv` | 风格轮动信号 |
| **行业指数收益** | `industry_return.csv` | 行业轮动分析 |
| **ETF资金流** | `etf_flow.csv` | 机构资金动向 |
| **分析师预期修正** | `analyst_revision.csv` | 盈利预期变化 |
| **期权隐含波动率** | `option_iv.csv` | 市场恐慌情绪 |
| **期货持仓深化** | `futures_position_advanced.csv` | 席位集中度、主力散户分歧 |
| **横截面技术特征** | `market_technical.csv` | 动量、波动、价量背离 |
| **加速度特征** | `*_acceleration.csv` | 趋势拐点识别 |

### 支持的指数

#### 主要宽基指数
- 沪深300 (000300.SH)
- 中证500 (000905.SH)
- 中证1000 (000852.SH)
- 上证50 (000016.SH)
- 创业板指 (399006.SZ)

#### 风格指数
- 中证红利 (000922.CSI)
- 红利低波 (H30269.CSI)
- 300价值 (000919.CSI)
- 300成长 (000918.CSI)
- 中证质量 (931151.CSI)
- 中证1000低波 (931052.CSI)

#### 行业指数
- 申万一级行业指数 (31个)
- 主要ETF跟踪指数

---

## 🚀 快速开始

### 环境要求

- **Python 3.10+** (3.11, 3.12 也支持)
- PostgreSQL 12+ 数据库（alphadb）
- 核心依赖：pandas, numpy, scipy, PyYAML, python-dotenv

### 安装与配置

#### 1. 克隆项目

```bash
git clone https://github.com/your-repo/QuantLab.git
cd QuantLab
```

#### 2. 创建虚拟环境

```bash
# 使用 venv
python -m venv venv
source venv/bin/activate  # Linux/macOS
# 或
venv\Scripts\activate  # Windows

# 或使用 conda
conda create -n quantlab python=3.10
conda activate quantlab
```

#### 3. 安装依赖

本仓库主要定位为**自用研究工作区**，推荐在仓库目录使用 **editable 安装**（便于开发与脚本运行）。

**最小安装（推荐）**：
```bash
pip install -e .
```

**可选功能（按需）**：
```bash
# 数据基础设施（PostgreSQL/Arrow 等）
pip install -e ".[data]"

# 策略实验室/机器学习相关依赖（sklearn/lightgbm/autogluon/tabular 等）
pip install -e ".[strategy]"

# 开发工具（pytest/ruff/black 等）
pip install -e ".[dev]"

# 安装所有可选功能
pip install -e ".[full]"
```

#### 4. 配置数据库连接

**方式 A：使用环境变量（推荐）**

```bash
# 设置 PostgreSQL 连接字符串
export ALPHADB_URL=postgresql://postgres:your_password@localhost:5432/alphadb

# 或在 Windows 中
set ALPHADB_URL=postgresql://postgres:your_password@localhost:5432/alphadb
```

**方式 B：使用 .env 文件**

```bash
# 复制示例文件
cp .env.example .env

# 编辑 .env 文件，添加数据库连接信息
# ALPHADB_URL=postgresql://postgres:your_password@localhost:5432/alphadb
```

**方式 C：开发模式（本地开发，不安全）**

```bash
# 允许空密码（仅限本地开发）
export QUANTLAB_DEV_MODE=true
```

#### 5. 验证安装

```bash
# 验证 Python 版本
python --version  # 应该是 3.10+

# 验证导入
python -c "import quantlab; print('✅ QuantLab 安装成功')"

# 验证 CLI 可用（两种方式）
python -m quantlab.cli --help
python quantlab_cli.py --help
```

### 依赖说明

#### 核心依赖（必需）

| 包名 | 版本 | 用途 |
|------|------|------|
| pandas | >=1.5.0 | 数据处理 |
| numpy | >=1.21.0 | 数值计算 |
| scipy | >=1.9.0 | 科学计算 |
| PyYAML | >=6.0 | 配置管理 |
| python-dotenv | >=1.0.0 | 环境变量管理 |

#### 可选依赖

**数据基础设施** (`pip install -e ".[data]"`):
- psycopg2-binary >=2.9.0 - PostgreSQL 连接
- pyarrow >=10.0.0 - 高性能数据存储

**策略实验室/机器学习** (`pip install -e ".[strategy]"`):
- scikit-learn >=1.0.0 - 机器学习算法
- lightgbm >=3.3.0 - 梯度提升
- autogluon.tabular >=0.8.0 - AutoML
- matplotlib/seaborn - 可视化（可选）

**回测相关第三方**（按需自行安装）：
- hikyuu（若使用 hikyuu 数据源/回测生态）
- qlib（若使用 qlib 适配器相关能力）

**开发工具** (`pip install -e ".[dev]"`):
- pytest >=7.0.0 - 测试框架
- hypothesis >=6.0.0 - 属性测试
- black >=23.0.0 - 代码格式化

### 基本使用

#### 1. 导入基础设施

```python
# 在研究脚本或 Notebook 开头调用 bootstrap
from quantlab.core.bootstrap import setup_import_path
setup_import_path()

# 现在可以导入 Stable Core 模块
from quantlab.core.paths import PathManager
from quantlab.data.providers import PostgresRawProvider
from quantlab.data.loader import FeatureLoader
from quantlab.core.run_metadata import RunMetadata

# 策略实验室（可选）
from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy
from quantlab.strategy_lab.components.signals.sg_indicator import SG_ERP
```

#### 2. 加载数据

```python
# 使用 Feature Store 加载特征
from quantlab.data.loader import FeatureLoader

loader = FeatureLoader(frequency="daily")
features = loader.load_multiple(["momentum", "volatility"])

# 或使用数据提供者直接访问 alphadb
from quantlab.data.providers import PostgresRawProvider

provider = PostgresRawProvider()
bars = provider.get_bars(
    symbols=["000001.SZ", "600000.SH"],
    start_date="2023-01-01",
    end_date="2023-12-31"
)
```

#### 3. 运行回测

```python
# 使用 hikyuu 回测引擎（推荐：显式传入 price_data，便于在无外部数据源时稳定运行）
from quantlab.engines.backtest import HikyuuBacktestEngine
from datetime import datetime
import pandas as pd
import numpy as np

engine = HikyuuBacktestEngine()

dates = pd.date_range("2023-01-01", "2023-12-31", freq="B")
price_data = pd.DataFrame({"close": np.linspace(100, 120, len(dates))}, index=dates)

result = engine.run(
    strategy=my_strategy,
    start_date=datetime(2023, 1, 1),
    end_date=datetime(2023, 12, 31),
    initial_capital=1000000,
    price_data=price_data,
)

# 保存结果
from pathlib import Path
output_dir = Path("outputs/research/my_project/run_001")
result.save(output_dir)
```

#### 4. 评估因子/策略

```python
# 评估因子有效性
from quantlab.eval.factor import evaluate_factor

report = evaluate_factor(
    factor=factor_series,
    returns=returns_series,
    periods=5,
    n_quantiles=5
)

print(f"IC: {report.ic_mean:.4f}")
print(f"IR: {report.ir:.4f}")

# 评估策略表现
from quantlab.eval.strategy import evaluate_strategy

strategy_report = evaluate_strategy(backtest_result)
print(f"年化收益: {strategy_report.annual_return:.2%}")
print(f"夏普比率: {strategy_report.sharpe:.2f}")
```

### 创建研究项目

```bash
# 使用模板创建新项目
cp -r research/_template research/papers/my_paper_name

# 或手动创建
mkdir -p research/ideas/my_idea/{notebooks,src,configs}
cd research/ideas/my_idea
```

### 运行元数据与复现

```python
# 创建运行元数据（自动记录 git 信息、数据版本等）
meta = RunMetadata.create(
    project_name="momentum_factor",
    config={"lookback": 20, "rebalance": "monthly"},
    price_source="alphadb",  # 或 "hikyuu" 或 "mixed"
    random_seed=42
)

# 保存元数据
output_dir = Path(meta.output_dir)
meta.save(output_dir)

# 后续可通过 run_meta.json 复现实验
```

---

## 📂 数据与输出管理

### 数据目录结构

**`data/` 目录** - 研究侧数据产品库（默认仅 data_infra 写入）：

```
data/
├── _meta/                   # 元数据
│   ├── catalog.yaml         # 数据集目录
│   └── current.json         # 当前快照指针
├── base/                    # 基础层
│   ├── calendar.csv         # 交易日历
│   └── universe.csv         # 股票池
├── feature_store/           # Feature Store
│   ├── daily/               # 日度特征
│   ├── weekly/              # 周度特征
│   └── monthly/             # 月度特征
├── derived/                 # 派生存储
│   └── qlib_store/          # qlib 冻结模式数据
└── snapshots/               # 不可变快照
    └── <snapshot_id>/       # 快照副本
```

### 输出目录结构

**`outputs/` 目录** - 运行产物（已加入 .gitignore）：

```
outputs/
├── research/                # 研究项目输出
│   └── <project>/<run_id>/
│       ├── run_meta.json    # 运行元数据
│       ├── equity_curve.csv # 权益曲线
│       ├── trades.csv       # 交易记录
│       └── metrics.json     # 绩效指标
├── experiments/             # 共享实验结果
└── models/                  # 模型存储
```

### 路径管理工具

使用 `PathManager` 工具类生成标准化路径：

```python
from quantlab.core.paths import PathManager

# 获取核心目录
data_dir = PathManager.DATA_DIR
outputs_dir = PathManager.OUTPUTS_DIR

# 获取 Feature Store 路径
daily_path = PathManager.FEATURE_STORE_DAILY
weekly_path = PathManager.FEATURE_STORE_WEEKLY

# 获取研究项目路径
project_path = PathManager.get_research_project_path("my_project")
run_output = PathManager.get_run_output_path("my_project", "run_001")

# 确保目录存在
PathManager.ensure_dir(run_output)
```

---

## 🔄 迁移指南

### 从旧版本迁移

如果你正在使用旧的 `strategy_lab_hky` 包名或旧架构，请参阅 [`docs/MIGRATION_GUIDE.md`](docs/MIGRATION_GUIDE.md) 了解：

- **包名迁移**：`strategy_lab_hky` → `quantlab.strategy_lab`
- **导入路径映射**：旧路径 → 新路径
- **API 变更**：如何更新代码以使用新接口
- **数据库配置**：从硬编码密码迁移到环境变量
- **自动化迁移工具**：PowerShell 脚本支持

### 关键变更

| 旧包名/路径 | 新包名/路径 | 说明 |
|-----------|-----------|------|
| `strategy_lab_hky` | `quantlab.strategy_lab` | 主包名更新 |
| `src/quantlab/strategy_lab/runner/` | `src/quantlab/engines/backtest/` | 回测引擎 |
| `src/quantlab/strategy_lab/analysis/` | `src/quantlab/eval/` | 评估工具 |
| `data/feature_store/daily/` | `data/feature_store/daily/` | Feature Store |
| `results/` | `outputs/research/` | 研究输出 |
| 硬编码密码 | 环境变量 `ALPHADB_URL` | 数据库配置 |

### 快速迁移示例

**旧代码**：
```python
from strategy_lab_hky.strategies.timing_strategy import TimingStrategy
from strategy_lab_hky.components.signals.sg_indicator import SG_ERP

strategy = TimingStrategy(signal=SG_ERP())
```

**新代码**：
```python
from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy
from quantlab.strategy_lab.components.signals.sg_indicator import SG_ERP

strategy = TimingStrategy(signal=SG_ERP())
```

---

## 📊 指标计算说明

### 股权风险溢价 (ERP)

```
ERP = 1/PE - 10年国债收益率
```

- **ERP > 3%**：高仓区间（权益相对债券有吸引力）
- **ERP < 1%**：低仓区间（股市被抬得很贵）

### 融资余额 Z-Score

```
Z = (当前值 - 252日均值) / 252日标准差
```

- **Z > 2**：杠杆过热，减仓信号
- **Z < -1**：杠杆去化充分，可考虑加仓

### MA50占比

```
Above_MA50_Ratio = 站上MA50的股票数 / 总股票数
```

- **< 25%**：偏恐慌
- **< 12%**：地狱级恐慌，反弹概率大
- **> 80%**：偏亢奋，短期风险加大

> 📖 更多指标计算详解请参阅 [`docs/strategy_lab/SOURCE_CODE_GUIDE.md`](docs/strategy_lab/SOURCE_CODE_GUIDE.md)

---

## ✨ 新增功能 (v2.2.0)

### 波动率与风险指标

```python
from data_infra import DataRegistry

registry = DataRegistry()
vol_data = registry.get("volatility")

# 沪深300波动率指标
hs300_vol_20d = vol_data["HS300_波动率_20日"]
hs300_vol_60d = vol_data["HS300_波动率_60日"]

# 波动率风险溢价（VRP）
erp = registry.get("valuation")["HS300_ERP"]
vrp = hs300_vol_20d - (1 / hs300_vol_20d)  # 近似计算
```

### 风格指数分析

```python
style_data = registry.get("style")

# 规模风格
large_cap = style_data["HS300_收益"]      # 大盘
small_cap = style_data["ZZ1000_收益"]     # 小盘

# 价值vs成长
value_index = style_data["HS300_价值收益"]
growth_index = style_data["HS300_成长收益"]
value_premium = value_index - growth_index

# 红利与低波
div_index = style_data["中证红利收益"]
low_vol = style_data["红利低波100收益"]
```

### 行业指数分析

```python
industry_data = registry.get("industry_return")

# 核心行业跟踪
banking = industry_data["银行"]
tech = industry_data["计算机"]
medicine = industry_data["医药生物"]

# 行业集中度
industry_concentration = (industry_data.std(axis=1) / industry_data.mean(axis=1))
```

### ETF资金流分析

```python
etf_data = registry.get("etf_flow")

# 宽基ETF资金流
hs300_etf = etf_data["ETF_HS300_资金流"]
zz500_etf = etf_data["ETF_ZZ500_资金流"]

# 行业主题ETF
bank_etf = etf_data["ETF_BANK_资金流"]
tech_etf = etf_data["ETF_TECH_资金流"]
```

### 分析师预期分析

```python
analyst_data = registry.get("analyst_expectation")

# EPS修正方向
eps_upgrade_ratio = analyst_data["EPS_上调下调_比率"]

# 评级变化
rating_upgrades = analyst_data["评级_上调_家数"]
rating_downgrades = analyst_data["评级_下调_家数"]
```

---

## 🧪 策略实验室

`src/quantlab/strategy_lab/` 目录包含基于 hikyuu 设计理念的策略测试平台。

### 推荐导入方式

**新代码应使用 `quantlab.strategy_lab` 导入路径**：

```python
# ✅ 推荐：使用新的导入路径
from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy
from quantlab.strategy_lab.components.signals.sg_indicator import SG_ERP
import pandas as pd
import numpy as np

# 创建策略
strategy = TimingStrategy(signal=SG_ERP(buy_threshold=0.03, sell_threshold=0.01))

# 运行回测（示例：显式传入 price_data）
dates = pd.date_range("2010-01-01", "2012-12-31", freq="B")
price_data = pd.DataFrame({"close": np.linspace(100, 120, len(dates))}, index=dates)
result = strategy.run_backtest(price_data=price_data, start_date="2010-01-01")
```

### 旧包名兼容性

如果你正在使用旧的 `strategy_lab_hky` 包名，请参考 [`docs/MIGRATION_GUIDE.md`](docs/MIGRATION_GUIDE.md) 进行迁移。

详见 [`docs/strategy_lab/README.md`](docs/strategy_lab/README.md)

---

## 🔧 数据基础设施 (v2.5.0)

`src/data_infra/` 包提供统一的数据访问层，支持 **58个模块化数据获取器**：

```python
from data_infra import DataRegistry, run_pipeline

# 获取单个数据集
registry = DataRegistry()
valuation_df = registry.get('valuation')
volatility_df = registry.get('volatility')

# 获取特定指标
pe_indicator = registry.get_indicator("HS300_PE_Percentile_10Y")
vol_indicator = registry.get_indicator("HS300_波动率_20日")

# 运行完整数据管道
results = run_pipeline()

# 或运行特定模块
results = run_pipeline(names=['valuation', 'volatility', 'style', 'industry_return'])
```

特性：
- 🔹 **58个模块化Fetcher**：覆盖估值、波动率、风格、行业、ETF、分析师、期货持仓深化、横截面技术、加速度特征、龙虎榜、大宗交易、股东增减持等维度
- 🔹 **统一数据访问**：DataRegistry提供一致的数据获取接口
- 🔹 **连接池管理**：高效的数据库连接复用
- 🔹 **数据验证与清洗**：内置质量检查和标准化处理
- 🔹 **多频率数据对齐**：自动处理月度/周度数据同步
- 🔹 **LRU缓存**：智能数据缓存提升性能
- 🔹 **并行执行**：支持多进程加速数据获取

详见 [`docs/data_infra/README.md`](docs/data_infra/README.md)

---

## 📈 技术特点

### 性能优化

- **矩阵计算优化**：新高新低使用向量化操作
- **SQL 聚合**：MA60/MA90 占比在数据库层聚合
- **分批查询**：大数据表分批获取避免内存溢出
- **连接池复用**：避免频繁创建数据库连接

### 数据质量保证

- **去极值处理**：3σ Winsorize 方法
- **缺失值检测**：自动检测并警告高缺失率
- **无穷值检查**：防止除零等异常
- **数据一致性**：自动处理单位转换

### 扩展性

- **模块化设计**：20个独立Fetcher，支持灵活组合
- **配置化指数**：轻松添加新指数和风格因子
- **插件式架构**：继承 BaseFetcher 快速扩展新指标
- **统一接口**：DataRegistry提供一致的数据访问体验
- **管道编排**：DataPipeline支持自定义执行流程

---

## 📝 配置

### 数据库配置

本项目默认从环境变量/本地 `.env` 读取数据库连接信息（不再建议在代码中写入密码）。

- 方式 A：环境变量 `ALPHADB_URL`（推荐）
- 方式 B：复制 `.env.example` 为 `.env` 并填写 `ALPHADB_URL`

示例（在代码里使用连接管理器）：

```python
from data_infra.connection import get_connection_manager

conn = get_connection_manager()
df = conn.query_to_dataframe("SELECT 1 as ok")
```

### 指数配置

修改 `data_infra/fetchers/` 中相应的 Fetcher 配置：

```python
self.indexes = {
    '000300.SH': 'HS300',
    '000905.SH': 'ZZ500',
    '399006.SZ': 'CYB',
    '000001.SH': 'SHINDEX'  # 添加新指数
}
```

---

## 🐛 故障排除

### 常见问题

1. **数据库连接失败**
   - 检查 PostgreSQL 服务是否运行
   - 验证连接参数
   - 确认防火墙设置

2. **指标计算结果为空**
   - 检查数据库中是否有数据
   - 确认时间范围设置
   - 查看日志中的警告信息

3. **内存不足**
   - 使用 SQL 聚合减少数据量
   - 分批处理大数据集
   - 增加系统交换空间

---

## 📚 相关文档

- [源码解析文档](docs/strategy_lab/SOURCE_CODE_GUIDE.md) - 完整的代码结构和计算逻辑详解
- [策略实验室文档](docs/strategy_lab/) - 策略开发和回测指南
- [数据基础设施](docs/data_infra/README.md) - 数据访问层使用说明

---

## 📄 许可证

本项目仅供学习和研究使用。
