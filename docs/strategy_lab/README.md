# Strategy Lab - 量化策略测试平台

基于 hikyuu 设计理念的策略测试平台，支持多指标联合择时、多时间尺度分层、入场/出场解耦。

> 📚 **适合人群**：具备 Python 基础，希望学习量化择时策略开发的投资者和开发者
> 
> 📦 **包名**：`quantlab.strategy_lab`（旧包名 `quantlab.strategy_lab` 已弃用，请参考迁移指南）

---

## 📖 目录

- [核心概念](#-核心概念)
- [安装指南](#-安装指南)
- [5分钟快速体验](#-5分钟快速体验)
- [学习路径](#-学习路径)
- [特性一览](#-特性一览)
- [详细教程](#-详细教程)
- [组件说明](#组件说明)
- [进阶主题](#-进阶主题)
- [常见问题](#常见问题)
- [更新日志](#更新日志)

---

## 🎯 核心概念

在开始之前，先了解本平台的核心设计理念：

### 什么是择时策略？

**择时策略**是一种根据市场指标判断买卖时机的投资方法。与"买入并持有"不同，择时策略试图在市场下跌前卖出、在上涨前买入。

```
举例：当 PE 历史分位数 < 20%（市场便宜）时买入
      当 PE 历史分位数 > 80%（市场贵）时卖出
```

### 分层信号系统

本平台采用**三层过滤**架构，避免在不适合的市场环境中交易：

```
┌─────────────────────────────────────────────────────────────┐
│                     📅 月度层 (EV)                           │
│         市场环境判断：估值是否合理？宏观是否支持？            │
│         ↓ 通过                                               │
├─────────────────────────────────────────────────────────────┤
│                     📆 周度层 (CN)                           │
│         系统条件判断：市场情绪是否适中？不过热也不过冷？      │
│         ↓ 通过                                               │
├─────────────────────────────────────────────────────────────┤
│                     📊 日度层 (SG)                           │
│         具体信号产生：今天该买还是该卖？                      │
└─────────────────────────────────────────────────────────────┘
```

### 五大组件速查

| 组件 | 全称 | 作用 | 类比 |
|------|------|------|------|
| **EV** | Environment | 市场环境判断 | 🚦 红绿灯 |
| **CN** | Condition | 系统有效条件 | 🌡️ 温度计 |
| **SG** | Signal | 买卖信号产生 | 📢 喇叭 |
| **ST** | Stoploss | 止损出场 | 🛡️ 安全网 |
| **MM** | MoneyManager | 仓位管理 | 💰 钱包 |

### 动量 vs 反转信号

```
📈 动量信号 (Momentum)：指标高 → 买入，指标低 → 卖出
   例：MA50 占比高说明市场强势，跟随趋势

📉 反转信号 (Contrarian)：指标高 → 卖出，指标低 → 买入  
   例：PE 分位数高说明市场贵了，逆向操作
```

---

## 📦 安装指南

### 环境要求

- Python 3.10+
- Windows / macOS / Linux

### 方式一：最小安装（推荐）

```bash
# 1. 克隆项目
git clone https://github.com/your-repo/QuantLab.git
cd QuantLab

# 2. 创建虚拟环境（任选其一）
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate

# 3. 安装（本仓库定位为“自用研究工作区”，推荐 editable 安装）
pip install -e .

# 4. 验证导入
python -c "from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy; print('✅ 安装成功')"
```

### 方式二：可选功能（按需）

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

### 方式三：从源代码安装

```bash
# 克隆项目
git clone https://github.com/your-repo/QuantLab.git
cd QuantLab

# 安装开发版本
pip install -e ".[dev]"
```

### 数据准备

平台需要两类数据：

1. **价格数据**：股票/指数的 OHLCV 数据
2. **指标数据**：估值、情绪、技术等指标

```
data/
├── monthly/           # 月度指标
│   └── valuation.csv  # 估值数据（PE、PB、ERP 等）
├── weekly/            # 周度指标
│   └── market_breadth.csv  # 市场宽度（MA50占比等）
└── daily/             # 日度指标
    └── price.csv      # 价格数据
```

**示例 CSV 格式**：
```csv
date,HS300_ERP,HS300_PE_TTM
2020-01-31,0.035,12.5
2020-02-28,0.042,11.8
...
```

---

## ⚡ 5分钟快速体验

### 第一个策略：ERP 择时

**ERP（股权风险溢价）** = 股票预期收益率 - 无风险利率。ERP 高表示股票相对便宜。

```python
# 📁 保存为 my_first_strategy.py

from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy
from quantlab.strategy_lab.components.signals.sg_indicator import SG_ERP

# 步骤1：创建信号组件
# - buy_threshold=0.03：ERP > 3% 时买入（市场便宜）
# - sell_threshold=0.01：ERP < 1% 时卖出（市场不那么便宜了）
signal = SG_ERP(buy_threshold=0.03, sell_threshold=0.01)

# 步骤2：创建策略
strategy = TimingStrategy(
    name='我的第一个ERP策略',
    signal=signal
)

# 步骤3：运行回测（需要价格数据）
# result = strategy.run_backtest(price_data, start_date='2015-01-01')
# print(f"总收益: {result.total_return:.2%}")
# print(f"夏普比: {result.sharpe_ratio:.2f}")

print("✅ 策略创建成功！")
print(f"策略名称: {strategy.name}")
print(f"买入阈值: ERP > {signal.buy_threshold}")
print(f"卖出阈值: ERP < {signal.sell_threshold}")
```

运行：
```bash
python my_first_strategy.py
```

### 理解回测结果

```python
# 回测结果包含以下关键指标
result.total_return      # 总收益率（如 0.85 表示 85%）
result.annual_return     # 年化收益率
result.sharpe_ratio      # 夏普比率（> 1 较好，> 2 优秀）
result.max_drawdown      # 最大回撤（如 0.25 表示从高点下跌 25%）
result.win_rate          # 胜率
result.trades            # 交易记录列表
result.equity_curve      # 权益曲线（每日资产价值）
```

---

## 🗺️ 学习路径

### 🌱 入门级（1-2 天）

1. **理解核心概念** → 阅读上方"核心概念"部分
2. **运行第一个策略** → 完成"5分钟快速体验"
3. **学习单指标策略** → 参考"快速开始"第1节
4. **查看交易记录** → 理解策略的买卖逻辑

### 🌿 进阶级（1 周）

5. **组合多个信号** → 学习 SG_And、SG_Or 组合
6. **添加环境过滤** → 使用 EV 组件过滤市场环境
7. **添加条件过滤** → 使用 CN 组件过滤极端情况
8. **配置止损止盈** → 使用 ST/TP 组件控制风险
9. **调整仓位管理** → 使用 MM 组件优化资金使用

### 🌳 高级（2-4 周）

10. **参数优化** → 使用 GridSearch 寻找最优参数
11. **稳健性测试** → 验证策略在不同市场的表现
12. **机器学习集成** → 使用 ML 模型生成信号
13. **风险管理** → 添加回撤控制、波动率缩放
14. **实盘信号** → 配置信号通知服务

### 📚 推荐学习资源

- 本文档的 [详细教程](#-详细教程) 部分
- `examples/` 目录下的示例代码
- `SOURCE_CODE_GUIDE.md` 源码详解

---

## ✨ 特性一览

<details>
<summary><b>点击展开完整特性列表</b></summary>

- **多指标组合**：支持 AND/OR 逻辑组合多个指标信号
- **分层信号**：EV (月度) + CN (周度) + SG (日度) 多时间尺度分层
- **出场解耦**：ST/TP/PG 组件独立于 SG，可用不同指标控制入场和出场
- **多阈值仓位管理**：支持多档阈值渐进式仓位调整
- **灵活调仓频率**：支持 daily/weekly/monthly 三种调仓频率
- **机器学习集成**：支持 LightGBM、AutoGluon Tabular 等 ML 模型
- **特征工程**：内置特征构建和标签生成工具
- **ML 训练管道**：Walk-forward 训练和超参数优化
- **贝叶斯优化**：支持 Optuna TPE 算法和简化版高斯过程优化
- **风险管理**：回撤控制、波动率缩放、动态止损、VaR 风险预算
- **HMM 市场状态识别**：基于隐马尔可夫模型的市场机制检测
- **Web 监控仪表盘**：基于 Streamlit 的策略监控界面
- **信号通知服务**：支持 PushPlus、Server酱、邮件、钉钉、企业微信
- **统计显著性检验**：Bootstrap、Sharpe 差异检验、排列检验、多重检验校正
- **归因分析**：记录每笔交易的触发来源，便于策略分析
- **稳健性测试**：样本切分、参数扰动、交易成本敏感性分析
- **hikyuu 兼容**：所有组件实现 hikyuu 钩子方法，可与原生 hikyuu System 集成
- **稳健性测试**：完整的回归测试套件，确保回测功能正确性
- **自动化测试**：完整的回归测试套件，确保回测功能正确性

</details>

---

## 📚 详细教程

本节包含完整的代码示例，按难度递进排列。

### 教程1：单指标策略（⭐ 入门）

使用单一指标（ERP）构建择时策略：

```python
from quantlab.strategy_lab.runners.run_single import run_erp_strategy, print_result

# 运行 ERP 择时策略
# - ERP > 3% 买入（市场便宜）
# - ERP < 1% 卖出（市场变贵）
result = run_erp_strategy(
    ts_code='000300.SH',      # 沪深300指数
    start_date='2010-01-01',  # 回测起始日期
    buy_threshold=0.03,       # 买入阈值
    sell_threshold=0.01       # 卖出阈值
)

# 打印结果
print_result(result, 'ERP Strategy')

# 查看交易详情
print("\n📋 前5笔交易:")
for trade in result.trades[:5]:
    print(f"  {trade.date} | {trade.action:4} | 价格: {trade.price:.2f}")
```

**预期输出**：
```
=== ERP Strategy ===
总收益率: 125.3%
年化收益率: 8.5%
夏普比率: 0.72
最大回撤: 28.5%
交易次数: 12

📋 前5笔交易:
  2010-03-15 | BUY  | 价格: 3245.50
  2010-11-20 | SELL | 价格: 3580.20
  ...
```

### 教程2：组合策略（⭐⭐ 进阶）

组合多个指标，构建更稳健的策略：

```python
from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy
from quantlab.strategy_lab.components.environments.ev_indicator import EV_ERP
from quantlab.strategy_lab.components.conditions.cn_indicator import CN_MA50
from quantlab.strategy_lab.components.signals.sg_indicator import SG_ERP, SG_MA50
from quantlab.strategy_lab.components.signals.sg_composite import SG_And
from quantlab.strategy_lab.components.stoploss.st_indicator import ST_MA50
from quantlab.strategy_lab.runners.run_single import run_single_backtest, print_result

# 🏗️ 构建组合策略
strategy = TimingStrategy(
    name='ERP_MA50_Combined',
    
    # 📅 月度环境层：ERP > 2% 才允许交易
    environment=EV_ERP(threshold=0.02),
    
    # 📆 周度条件层：MA50占比在 15%-85% 之间（排除极端行情）
    condition=CN_MA50(low_threshold=0.15, high_threshold=0.85),
    
    # 📊 日度信号层：ERP 和 MA50 同时满足才买入
    signal=SG_And(
        SG_ERP(buy_threshold=0.03, sell_threshold=0.01),
        SG_MA50(buy_threshold=0.20, sell_threshold=0.80)
    ),
    
    # 🛡️ 止盈层：MA50占比 > 90% 时止盈（市场过热）
    stoploss=ST_MA50(threshold=0.90)
)

# 🚀 运行回测
result = run_single_backtest(strategy, ts_code='000300.SH', start_date='2010-01-01')
print_result(result, 'ERP + MA50 Combined')
```

**策略逻辑图解**：
```
买入条件：
  ✓ EV (ERP > 2%)
  ✓ CN (15% < MA50占比 < 85%)  
  ✓ SG_ERP (ERP > 3%)
  ✓ SG_MA50 (MA50占比 < 20%)
  → 全部满足才执行买入 🟢

卖出条件（任一满足即可）：
  ○ SG_ERP (ERP < 1%)
  ○ SG_MA50 (MA50占比 > 80%)
  ○ ST_MA50 (MA50占比 > 90%)
  → 任一满足即执行卖出 🔴
```

### 教程3：批量对比（⭐⭐ 进阶）

同时测试多个指标，找出最优方案：

```python
from quantlab.strategy_lab.runners.run_batch import run_indicator_comparison

# 定义待对比的指标
indicators = [
    {
        'name': 'ERP',                           # 指标名称
        'file_path': 'monthly/valuation.csv',    # 数据文件
        'column': 'HS300_ERP',                   # 列名
        'buy_threshold': 0.03,                   # 买入阈值
        'sell_threshold': 0.01,                  # 卖出阈值
        'signal_type': 'momentum'                # 动量型（指标高买入）
    },
    {
        'name': 'MA50_Ratio',
        'file_path': 'weekly/market_breadth.csv',
        'column': 'Above_MA50_Ratio',
        'buy_threshold': 0.15,                   # MA50占比 < 15% 买入
        'sell_threshold': 0.85,                  # MA50占比 > 85% 卖出
        'signal_type': 'contrarian'              # 反转型（指标低买入）
    },
]

# 运行批量对比
result = run_indicator_comparison(indicators)

# 查看结果表格
print(result.to_dataframe())
```

**预期输出**：
```
      指标名  年化收益  夏普比率  最大回撤  交易次数
0      ERP    8.5%     0.72    28.5%      12
1  MA50_Ratio  12.3%     0.95    22.1%      18
```

### 教程4：仓位管理（⭐⭐⭐ 高级）

多阈值渐进式仓位管理，根据指标值自动调整仓位：

```python
from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy
from quantlab.strategy_lab.components.money_managers.mm_position import MM_MultiThreshold
from quantlab.strategy_lab.runners.run_single import run_single_backtest, print_result

# 📊 创建多阈值仓位管理组件
# PCR（Put-Call Ratio）是期权市场的恐慌指标
mm = MM_MultiThreshold(
    indicator_file='data/feature_store/standardized/weekly/pcr_data.csv',
    column='PCR_OI_ZScore',
    thresholds=[1.0, 0.0, -1.0],   # 阈值列表（必须降序）
    positions=[0.8, 0.6, 0.4, 0.2], # 对应仓位（len = len(thresholds) + 1）
    signal_type='contrarian'       # 反转型：恐慌时加仓
)

# 创建策略
strategy = TimingStrategy(
    name='PCR_MultiThreshold',
    money_manager=mm  # MM 直接控制仓位，无需信号组件
)

# 🚀 运行周度调仓回测
result = run_single_backtest(
    strategy, 
    ts_code='000300.SH', 
    start_date='2016-01-01',
    rebalance_freq='weekly'  # 每周调仓（周五）
)
print_result(result, 'PCR Multi-Threshold Strategy')
```

**仓位对照表**（contrarian 模式）：

| PCR Z分数范围 | 市场情绪 | 仓位 |
|--------------|---------|------|
| > 1.0 | 极度恐慌 | 80% |
| 0 ~ 1.0 | 偏恐慌 | 60% |
| -1.0 ~ 0 | 偏乐观 | 40% |
| < -1.0 | 极度乐观 | 20% |

### 教程5：稳健性测试（⭐⭐⭐ 高级）

验证策略在不同市场条件下的稳定性：

```python
from quantlab.strategy_lab.runners.run_robustness import run_full_robustness_test

# 运行完整的稳健性测试
result = run_full_robustness_test(
    strategy=strategy,
    strategy_factory=lambda p: create_strategy(p),
    base_params={'buy_threshold': 0.03, 'sell_threshold': 0.01},
    ts_code='000300.SH',
    start_date='2010-01-01'
)

# 查看测试报告
print(result.summary())
```

**稳健性测试包含**：
- 📊 **样本切分测试**：样本内 vs 样本外表现对比
- 🔄 **参数扰动测试**：参数微调后策略是否仍然有效
- 💰 **成本敏感性测试**：不同交易成本下的表现

### 教程6：参数优化（⭐⭐⭐ 高级）

使用网格搜索寻找最优参数：

```python
from quantlab.strategy_lab.core import (
    get_default_registry, 
    create_factory_from_indicator
)
from quantlab.strategy_lab.optimizers import GridSearchOptimizer
from quantlab.strategy_lab.validation import create_validator, ValidationReport

# 📋 步骤1：获取指标注册表
registry = get_default_registry()
print(f"可用指标: {registry.list_all()[:5]}...")

# 🏭 步骤2：创建策略工厂
factory = create_factory_from_indicator(
    indicator_name='HS300_ERP',
    registry=registry,
    mm_type='multi_threshold'
)

# ⚙️ 步骤3：配置优化器
optimizer = GridSearchOptimizer(
    strategy_factory=factory.create,
    param_grid={
        'buy_threshold': [0.0, 0.5, 1.0, 1.5],    # 4 个买入阈值
        'sell_threshold': [-1.0, -0.5, 0.0],      # 3 个卖出阈值
    },                                             # 共 4×3=12 种组合
    objective='sharpe_ratio',                      # 优化目标
    validator=create_validator('walk_forward', n_splits=5),
    seed=42,                 # 随机种子，确保可复现
    use_cache=True,          # 缓存已评估的参数
    overfitting_threshold=0.3,  # 过拟合判定阈值
)

# 🚀 步骤4：运行优化
result = optimizer.optimize(
    ts_code='000300.SH',
    start_date='2016-01-01',
    run_robustness=True,  # 同时进行稳健性测试
)

# 📊 步骤5：查看结果
print(result.summary())
print(f"最优参数: {result.best_params}")
print(f"是否过拟合: {result.is_overfitting}")
print(f"参数稳定性: {result.is_stable}")
```

**优化过程输出示例**：
```
=== 参数优化结果 ===
测试组合数: 12
最优参数: {'buy_threshold': 1.0, 'sell_threshold': -0.5}
样本内夏普: 1.25
样本外夏普: 0.98
过拟合检测: 否 ✓
参数稳定性: 是 ✓
```

### 教程7：分层策略配置（⭐⭐⭐ 高级）

使用 YAML 风格配置多层策略：

```python
from quantlab.strategy_lab.components import create_layered_strategy

# 创建分层策略
strategy = create_layered_strategy(
    name='ERP+MA50分层策略',
    layers=[
        # 📅 月度环境层
        {
            'name': 'valuation', 
            'freq': 'monthly', 
            'role': 'env',
            'indicators': ['HS300_ERP'], 
            'params': {'buy_threshold': 0.5, 'sell_threshold': -0.5}
        },
        # 📆 周度条件层
        {
            'name': 'breadth', 
            'freq': 'weekly', 
            'role': 'cond',
            'indicators': ['MA50_Ratio'],
            'params': {'buy_threshold': 0.3, 'sell_threshold': 0.7}
        },
    ],
    mm_config={'type': 'fixed', 'position_ratio': 1.0}
)
```

### 教程8：与 hikyuu 集成（⭐⭐⭐ 高级）

如果你使用 hikyuu 量化框架，可以直接集成本平台的组件：

```python
from hikyuu import System, StockManager, Query
from quantlab.strategy_lab.components.environments.ev_indicator import EV_ERP
from quantlab.strategy_lab.components.signals.sg_indicator import SG_ERP
from quantlab.strategy_lab.components.stoploss.st_indicator import ST_MA50
from quantlab.strategy_lab.components.money_managers.mm_position import MM_Fixed

# 获取股票数据
sm = StockManager.instance()
stk = sm['sh000300']

# 使用自定义组件
ev = EV_ERP(threshold=0.02)
sg = SG_ERP(buy_threshold=0.03, sell_threshold=0.01)
st = ST_MA50(threshold=0.90)
mm = MM_Fixed(position_ratio=1.0)

# 构建 hikyuu System
sys = System(ev=ev, sg=sg, st=st, mm=mm)
sys.setParam('stock', stk)
sys.setParam('query', Query(-100))

# 运行回测
sys.run()
```

---

## 🖥️ 命令行使用

```bash
# 运行 ERP 策略
python -m quantlab.strategy_lab.runners.run_single --strategy erp --code 000300.SH --start 2010-01-01

# 运行组合策略
python -m quantlab.strategy_lab.runners.run_single --strategy combined --code 000300.SH

# 批量回测
python -m quantlab.strategy_lab.runners.run_batch --code 000300.SH --output results.csv

# 稳健性测试
python -m quantlab.strategy_lab.runners.run_robustness --code 000300.SH --split-ratio 0.7

# 运行回归测试
pytest src/quantlab/strategy_lab/tests/test_backtest_regression.py -v
```

---

## 📁 项目结构

<details>
<summary><b>点击展开完整目录结构</b></summary>

```
src/quantlab/strategy_lab/
├── core/                    # 核心模块
│   ├── data_adapter.py      # CSV/Parquet 指标适配 + DataAligner
│   ├── db_kdata_loader.py   # 数据库行情加载
│   ├── indicator_registry.py # 指标注册表（四大类：估值/情绪/技术/资金）
│   ├── composite_indicator.py # 复合指标
│   ├── strategy_factory.py  # 策略工厂（标准化构造）
│   └── logging.py           # 统一日志系统（彩色控制台 + 文件轮转）
├── components/              # hikyuu 系统组件
│   ├── environments/        # EV 组件（月度层）
│   ├── conditions/          # CN 组件（周度层）
│   ├── signals/             # SG 组件（信号）
│   ├── stoploss/            # ST/TP 组件（止损/止盈）
│   ├── money_managers/      # MM 组件（资金管理）
│   ├── risk/                # 风险控制模块（回撤/波动率/VaR）
│   └── layers.py            # Layer 抽象（分层策略配置）
├── ml_models/               # 机器学习模型
│   ├── base.py              # BaseMLModel 抽象基类
│   ├── autogluon_tabular.py # AutoGluon Tabular 包装器
│   ├── lgbm.py              # LightGBM 包装器
│   └── sklearn_tree.py      # sklearn 树模型包装器
├── features/                # 特征工程
│   └── feature_builder.py   # FeatureBuilder + LabelConfig
├── ml_pipeline/             # ML 训练管道
│   ├── trainer.py           # WalkForwardTrainer
│   └── strategy_wrappers.py # ML 策略包装器
├── strategies/              # 策略模块
│   ├── timing_strategy.py   # 单资产择时策略
│   └── config_loader.py     # YAML/JSON 配置加载
├── optimizers/              # 参数优化框架
│   ├── base.py              # OptimizationResult, ParameterSpace
│   ├── grid_search.py       # GridSearchOptimizer
│   └── bayesian_opt.py      # 贝叶斯优化器（Optuna TPE / 简化 GP）
├── validation/              # 验证框架
│   ├── validators.py        # 可插拔验证器（Holdout/WalkForward/KFold）
│   ├── walk_forward.py      # Walk-Forward 验证
│   ├── significance.py      # 统计显著性检验（Bootstrap/Sharpe/排列）
│   └── report.py            # ValidationReport
├── ensemble/                # 组合策略
│   ├── portfolio.py         # StrategyPortfolio（多策略组合）
│   └── regime.py            # RegimeDetector（HMM 市场状态识别）
├── signal_service/          # 实盘信号服务
│   ├── daily_signal.py      # DailySignalService
│   └── alert.py             # 信号通知服务（微信/邮件/钉钉）
├── dashboard/               # Web 监控仪表盘
│   └── app.py               # Streamlit 应用
├── runners/                 # 回测运行器
│   ├── run_single.py        # 单策略回测
│   ├── run_batch.py         # 批量回测
│   └── run_robustness.py    # 稳健性测试
├── analyzers/               # 分析模块
│   ├── performance.py       # 绩效分析
│   └── attribution.py       # 归因分析
├── tests/                   # 测试套件
│   ├── test_optimizer.py    # 优化器测试
│   ├── test_ml_models.py    # ML 模型测试
│   └── run_tests.py         # 快速测试脚本
├── examples/                # 示例代码
│   ├── example_optimizer.py
│   └── example_full_system.py
├── src/quantlab/strategy_lab/configs/                 # 配置文件
│   ├── *.yaml               # 策略配置模板
│   └── ml.yaml              # ML 配置模板
└── AutogluonModels/         # AutoGluon 训练的模型文件（已忽略）
```

</details>

---

## 组件说明

本节详细介绍五大组件的使用方法。

### EV (Environment) - 市场环境判定 🚦

用于**月度层面**的市场环境判定，决定是否允许交易。

**作用**：当市场环境不佳时（如估值过高），禁止所有交易。

```python
from quantlab.strategy_lab.components.environments.ev_indicator import EV_ERP, EV_And

# 单一环境条件：ERP > 2% 时市场环境有效
ev = EV_ERP(threshold=0.02)

# 组合环境：多个条件同时满足
ev = EV_And(
    EV_ERP(threshold=0.02),      # ERP > 2%
    EV_Margin(threshold=0.025)   # 融资余额增速 < 2.5%
)
```

### CN (Condition) - 系统有效条件 🌡️

用于**周度层面**的系统有效条件判定。

**作用**：排除极端市场行情（过热或过冷），避免在不适合的时机交易。

```python
from quantlab.strategy_lab.components.conditions.cn_indicator import CN_MA50, CN_Range

# MA50 占比在 [15%, 85%] 范围内有效
# 低于 15%：市场极度冷清，可能是恐慌底部
# 高于 85%：市场极度火热，可能是狂热顶部
cn = CN_MA50(low_threshold=0.15, high_threshold=0.85)
```

### SG (Signal) - 买卖信号 📢

产生具体的买卖信号。

**作用**：根据指标判断今天应该买入还是卖出。

```python
from quantlab.strategy_lab.components.signals.sg_indicator import SG_ERP, SG_MA50
from quantlab.strategy_lab.components.signals.sg_composite import SG_And, SG_Or

# 单指标信号
sg = SG_ERP(buy_threshold=0.03, sell_threshold=0.01)

# 组合信号（AND - 同时满足）
sg = SG_And(SG_ERP(), SG_MA50())

# 组合信号（OR - 任一满足）
sg = SG_Or(SG_ERP(), SG_MA50())
```

### ST/TP (Stoploss/TakeProfit) - 出场控制 🛡️

控制出场时机，实现入场/出场解耦。

**作用**：当持仓后市场发生变化，及时止损或止盈。

```python
from quantlab.strategy_lab.components.stoploss.st_indicator import ST_MA50, TP_ERP

# MA50 占比 > 90% 时止盈（市场过热）
st = ST_MA50(threshold=0.90)

# ERP < 1% 时止盈（市场不再便宜）
tp = TP_ERP(threshold=0.01)
```

### MM (MoneyManager) - 资金管理 💰

控制仓位大小。

**作用**：决定每次交易投入多少资金。

```python
from quantlab.strategy_lab.components.money_managers.mm_position import (
    MM_Fixed, MM_Indicator, MM_MultiThreshold
)

# 固定仓位
mm = MM_Fixed(position_ratio=1.0)

# 根据指标动态调整仓位（简单模式）
mm = MM_Indicator(
    indicator_file='data/feature_store/monthly/valuation.csv',
    column='HS300_ERP',
    min_position=0.3,
    max_position=1.0
)

# 多阈值渐进式仓位管理
mm = MM_MultiThreshold(
    indicator_file='data/feature_store/standardized/weekly/pcr_data.csv',
    column='PCR_OI_ZScore',
    thresholds=[1.0, 0.0, -1.0],  # 阈值列表（降序）
    positions=[0.8, 0.6, 0.4, 0.2],  # 对应仓位
    signal_type='contrarian'  # 'momentum' 或 'contrarian'
)
```

**多阈值仓位管理说明**：

| 指标值范围 | momentum 仓位 | contrarian 仓位 |
|-----------|---------------|-----------------|
| > 1.0 | 0.8 | 0.2 |
| 0.0 ~ 1.0 | 0.6 | 0.4 |
| -1.0 ~ 0.0 | 0.4 | 0.6 |
| < -1.0 | 0.2 | 0.8 |

---

## 📊 数据格式要求

### 指标文件格式

指标文件支持 CSV 和 Parquet 格式，需满足以下要求：

**CSV 格式**：
```csv
date,HS300_ERP,HS300_PE_TTM
2020-01-31,0.035,12.5
2020-02-28,0.042,11.8
2020-03-31,0.055,10.2
```

- 第一列为日期（自动解析为 DatetimeIndex）
- 其他列为指标值

**Parquet 格式**：
- 索引或日期列会自动转换为 DatetimeIndex
- 支持日期列自动识别

**数据对齐**：
- 指标数据会自动对齐到价格数据的日期序列
- 使用前向填充（ffill）处理缺失值

### 价格数据格式

价格数据需包含 `close` 列，索引为日期：

```python
import pandas as pd

# 示例价格数据格式
price_data = pd.DataFrame({
    'close': [3500, 3520, 3480, 3550],
    'open': [3480, 3510, 3530, 3470],
    'high': [3530, 3540, 3535, 3560],
    'low': [3470, 3500, 3475, 3465],
    'volume': [1e9, 1.2e9, 0.9e9, 1.1e9],
}, index=pd.DatetimeIndex([
    '2020-01-02', '2020-01-03', '2020-01-06', '2020-01-07'
]))
```

---

## 🚀 进阶主题

### 使用模式对比

| 模式 | 适用场景 | 依赖 |
|------|---------|------|
| **独立 pandas 回测** | 快速验证策略逻辑 | pandas, numpy |
| **hikyuu System 集成** | 生产环境、复杂策略 | hikyuu |

**模式1：独立回测（推荐新手）**
```python
from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy
from quantlab.strategy_lab.components.signals.sg_indicator import SG_ERP

strategy = TimingStrategy(signal=SG_ERP())
result = strategy.run_backtest(price_data, start_date='2010-01-01')
```

**模式2：hikyuu 集成（推荐进阶）**
```python
from hikyuu import System
from quantlab.strategy_lab.components.signals.sg_indicator import SG_ERP

sys = System(sg=SG_ERP())
sys.run()
```

### 自定义组件

继承基类创建自定义组件：

```python
from quantlab.strategy_lab.components.signals.sg_indicator import IndicatorSignal

class MyCustomSignal(IndicatorSignal):
    """自定义信号：ERP 的变体"""
    
    def should_buy(self, date):
        value = self.get_value(date)
        # 自定义买入逻辑：比默认更严格
        return value > self.buy_threshold * 1.5
    
    def should_sell(self, date):
        value = self.get_value(date)
        # 自定义卖出逻辑
        return value < self.sell_threshold * 0.8
```

### 调试技巧

```python
# 1. 检查指标数据是否加载正确
from quantlab.strategy_lab.core.data_adapter import IndicatorLoader
loader = IndicatorLoader('data')
df = loader.load_df('monthly/valuation.csv')
print(df.head())
print(f"日期范围: {df.index.min()} ~ {df.index.max()}")

# 2. 检查特定日期的信号
signal = SG_ERP(buy_threshold=0.03, sell_threshold=0.01)
test_dates = ['2015-01-01', '2018-06-01', '2020-03-01']
for date in test_dates:
    value = signal.get_value(date)
    print(f"{date}: ERP={value:.3f}, 买入={signal.should_buy(date)}, 卖出={signal.should_sell(date)}")

# 3. 查看完整交易记录
result = strategy.run_backtest(price_data)
for trade in result.trades:
    print(f"{trade.date} | {trade.action:4} | 价格: {trade.price:.2f} | 触发: {trade.trigger}")
```

---

## 🧪 测试

### 运行回归测试

```bash
# 运行所有测试
pytest src/quantlab/strategy_lab/tests/ -v

# 运行特定测试文件
pytest src/quantlab/strategy_lab/tests/test_ml_models.py -v

# 只运行 ERP 相关测试
pytest src/quantlab/strategy_lab/tests/ -k erp -v
```

### 测试覆盖

- ✅ 单指标策略（ERP、MA50）
- ✅ 组合策略组件完整性
- ✅ 权益曲线一致性
- ✅ 交易记录完整性
- ✅ ML 模型（LightGBM、AutoGluon、sklearn）
- ✅ 模型管理器（保存/加载/版本控制）

---

## ❓ 常见问题

### Q1: 为什么策略没有产生交易？

**可能原因**：

| 问题 | 排查方法 |
|-----|---------|
| 指标文件不存在 | 检查 `data/feature_store/monthly/valuation.csv` 是否存在 |
| 列名不匹配 | 确认 CSV 列名与代码中的 `column` 参数一致 |
| 阈值过严 | 适当放宽 `buy_threshold`/`sell_threshold` |
| 环境过滤 | 临时移除 EV/CN 组件测试 |

### Q2: 如何查看策略在特定日期的决策？

```python
from quantlab.strategy_lab.components.signals.sg_indicator import SG_ERP

signal = SG_ERP(buy_threshold=0.03, sell_threshold=0.01)

# 检查特定日期
test_dates = ['2015-08-25', '2018-12-25', '2020-03-23']  # 历史重要低点
for date in test_dates:
    value = signal.get_value(date)
    buy = signal.should_buy(date)
    sell = signal.should_sell(date)
    print(f"{date}: ERP={value:.3f}, 买入信号={buy}, 卖出信号={sell}")
```

### Q3: 如何评估策略是否过拟合？

```python
from quantlab.strategy_lab.runners.run_robustness import run_full_robustness_test

# 运行稳健性测试
result = run_full_robustness_test(strategy, ...)

# 检查关键指标
print(f"样本内夏普: {result.in_sample_sharpe:.2f}")
print(f"样本外夏普: {result.out_of_sample_sharpe:.2f}")
print(f"差异: {abs(result.in_sample_sharpe - result.out_of_sample_sharpe):.2f}")

# 差异 > 0.5 通常意味着过拟合
```

### Q4: 回测速度慢怎么办？

1. **减少数据量**：使用更短的回测区间进行开发测试
2. **使用缓存**：`GridSearchOptimizer(use_cache=True)`
3. **减少参数组合**：先粗略搜索，再精细优化

### Q5: 如何从其他平台迁移策略？

本平台支持完整的稳健性测试。运行回归测试验证：

```bash
pytest src/quantlab/strategy_lab/tests/ -v
```

---

## 📖 v2.0.0 新增功能详解

<details>
<summary><b>点击展开 v2.0.0 新增功能</b></summary>

### 1. 统一日志系统

```python
from quantlab.strategy_lab.core.logging import get_logger, timed

# 获取带颜色的 logger
logger = get_logger("my_module", log_dir="logs/")

logger.debug("调试信息")
logger.info("正常信息")
logger.warning("警告信息")
logger.error("错误信息")

# 使用计时装饰器
@timed
def my_function():
    pass
```

### 2. 贝叶斯优化器

```python
from quantlab.strategy_lab.optimizers import OptunaBayesianOptimizer, SimpleBayesianOptimizer

# 使用 Optuna 版本（需要安装 optuna）
optimizer = OptunaBayesianOptimizer(n_trials=50)
result = optimizer.optimize(strategy, param_space)

# 使用简化版本（无额外依赖）
optimizer = SimpleBayesianOptimizer(n_iterations=30)
result = optimizer.optimize(strategy, param_space)
```

### 3. 风险管理模块

```python
from quantlab.strategy_lab.components.risk import (
    DrawdownController,
    VolatilityScaler,
    DynamicStopLoss,
    CompositeRiskManager
)

# 组合使用多种风险控制
risk_mgr = CompositeRiskManager([
    DrawdownController(max_drawdown=0.15),
    VolatilityScaler(target_vol=0.15),
    DynamicStopLoss(atr_multiplier=2.0)
])

# 或使用便捷构造函数
risk_mgr = CompositeRiskManager.default(
    max_drawdown=0.15,
    target_vol=0.15,
    daily_var=0.02
)
```

### 4. HMM 市场状态识别

```python
from quantlab.strategy_lab.ensemble import HMMRegimeDetector

# 创建 HMM 检测器
detector = HMMRegimeDetector(
    n_regimes=3,  # 牛市、震荡、熊市
    features=['returns', 'volatility'],
    lookback=252
)

# 训练模型
detector.fit(returns_data)

# 识别当前状态
current_regime = detector.detect(current_data)  # 返回 0/1/2
regime_probs = detector.get_regime_probabilities()

# 获取状态名称
regime_name = detector.get_regime_name(current_regime)  # "bull"/"neutral"/"bear"
```

### 5. Web 监控仪表盘

```bash
# 启动仪表盘
cd quantlab.strategy_lab
streamlit run dashboard/app.py

# 或指定端口
streamlit run dashboard/app.py --server.port 8501
```

仪表盘包含 5 个页面：
- **概览**: 策略状态总览、实时信号、资产曲线
- **策略详情**: 单策略详细分析
- **信号管理**: 历史信号查询、信号统计
- **风险监控**: 回撤图表、VaR 分析、风险指标
- **系统设置**: 通知配置、策略参数

### 6. 信号通知服务

```python
from quantlab.strategy_lab.signal_service import SignalAlertService

# 创建通知服务
alert = SignalAlertService(
    pushplus_token="your_token",     # PushPlus
    serverchan_key="your_key",       # Server酱
    email_config={                    # 邮件
        "smtp_server": "smtp.qq.com",
        "smtp_port": 465,
        "username": "your@qq.com",
        "password": "your_password",
        "to_email": "target@example.com"
    },
    dingtalk_webhook="https://...",   # 钉钉
    wechat_work_webhook="https://..." # 企业微信
)

# 发送信号通知
alert.send_signal(
    signal_type="BUY",
    symbol="000300.SH",
    price=4500.0,
    details={"indicator": "PE_HIST", "threshold": 0.2}
)
```

### 7. 统计显著性检验

```python
from quantlab.strategy_lab.validation import StatisticalSignificance

# 创建检验器
sig = StatisticalSignificance(random_seed=42)

# Bootstrap 检验
result = sig.bootstrap_test(returns, n_bootstrap=1000)
print(f"Sharpe: {result['mean']:.2f} [{result['ci_low']:.2f}, {result['ci_high']:.2f}]")

# Sharpe 差异检验（策略 vs 基准）
result = sig.sharpe_difference_test(strategy_returns, benchmark_returns)
print(f"p值: {result['p_value']:.4f}")

# 排列检验
result = sig.permutation_test(strategy_returns, benchmark_returns)

# 多重检验校正（Bonferroni/FDR）
p_values = [0.01, 0.03, 0.05, 0.15]
corrected = sig.multiple_testing_correction(p_values, method='fdr')
```

### 8. 机器学习集成

#### 8.1 特征工程

```python
from quantlab.strategy_lab.features import FeatureBuilder, LabelConfig
from quantlab.strategy_lab.core import get_default_registry

# 获取指标数据
registry = get_default_registry()
price_data = registry.load_indicator('price', 'daily/price.csv', 'close')
erp_data = registry.load_indicator('erp', 'monthly/valuation.csv', 'HS300_ERP')

# 构建特征和标签
feature_builder = FeatureBuilder(
    feature_cols=['ERP', 'MA50_Ratio', 'RSI_14'],
    label_config=LabelConfig(
        label_col='future_return_5d',
        horizon=5,  # 5日后收益
        label_fn=lambda df: (df['close'].shift(-5) > df['close'] * 1.02).astype(int)  # 2%收益阈值
    )
)

X, y = feature_builder.build(combined_data)
print(f"特征形状: {X.shape}, 标签分布: {y.value_counts()}")
```

#### 8.2 ML 模型训练

```python
from quantlab.strategy_lab.ml_models import LGBMClassifier, AutoGluonTabularModel
from quantlab.strategy_lab.ml_pipeline import WalkForwardTrainer
from quantlab.strategy_lab.validation import WalkForwardValidator

# 准备数据
X_train, y_train = feature_builder.build(train_data)
X_test, y_test = feature_builder.build(test_data)

# LightGBM 分类器
model = LGBMClassifier(
    num_leaves=64,
    max_depth=-1,
    learning_rate=0.05,
    n_estimators=500
)

# 训练模型
model.fit(X_train, y_train, eval_set=[(X_test, y_test)])

# 预测
predictions = model.predict(X_test)
probabilities = model.predict_proba(X_test)

# 保存模型
model.save('models/lgbm_model.pkl')

# 加载模型
loaded_model = LGBMClassifier.load('models/lgbm_model.pkl')
```

#### 8.3 Walk-Forward 训练

```python
from quantlab.strategy_lab.ml_pipeline import WalkForwardTrainer

# 创建训练器
trainer = WalkForwardTrainer(
    model_factory=lambda: LGBMClassifier(num_leaves=64),
    feature_builder=feature_builder,
    validator=WalkForwardValidator(n_splits=5, gap=1)
)

# 执行 Walk-Forward 训练
results = trainer.train(
    data=full_data,
    train_span=520,  # 2年训练
    test_span=60,    # 3个月测试
    step=20          # 每月滚动
)

# 查看结果
print(f"平均准确率: {results.avg_metric:.3f}")
for fold in results.folds:
    print(f"Fold {fold.test_start}-{fold.test_end}: {fold.metric:.3f}")
```

#### 8.4 AutoGluon AutoML

```python
from quantlab.strategy_lab.ml_models import AutoGluonTabularModel

# AutoGluon Tabular 模型（需要先安装 autogluon.tabular）
model = AutoGluonTabularModel(
    problem_type='binary',  # 'binary', 'multiclass', 'regression'
    eval_metric='accuracy',
    presets='medium_quality',
    time_limit=600  # 10分钟训练时间
)

# 训练
model.fit(X_train, y_train)

# 预测
predictions = model.predict(X_test)

# 获取特征重要性
importance = model.feature_importance()
print("特征重要性:", importance)

# 保存模型
model.save('models/autogluon_model')
```

#### 8.5 ML 策略集成

```python
from quantlab.strategy_lab.ml_pipeline import MLSignalStrategy

# 创建 ML 信号策略
ml_strategy = MLSignalStrategy(
    model=model,
    feature_builder=feature_builder,
    signal_threshold=0.6,  # 概率阈值
    retrain_freq='weekly'  # 每周重新训练
)

# 运行回测
result = ml_strategy.run_backtest(
    price_data=price_data,
    start_date='2020-01-01',
    initial_capital=1000000
)
```

</details>

---

## 📦 依赖

### 必需依赖

```bash
pip install pandas>=1.0.0 numpy>=1.18.0 scipy>=1.5.0
```

### 可选依赖

| 依赖 | 用途 | 安装命令 |
|-----|------|---------|
| lightgbm | ML 模型 | `pip install lightgbm` |
| scikit-learn | ML 模型 | `pip install scikit-learn` |
| autogluon.tabular | AutoML | `pip install autogluon.tabular` |
| optuna | 贝叶斯优化 | `pip install optuna` |
| streamlit | Web 仪表盘 | `pip install streamlit plotly` |
| hmmlearn | HMM 市场状态 | `pip install hmmlearn` |
| hikyuu | 原生集成 | `pip install hikyuu` |
| PyYAML | 配置文件 | `pip install PyYAML` |

---

## 📜 更新日志

### v2.1.0 (最新)

- ✅ **AUC 计算改进**: 修复 `create_metric_fn` 和 `WalkForwardTrainer`，优先使用 `predict_proba` 获取概率预测，确保 AUC 计算准确性
- ✅ **特征一致性校验**: 在 `run_backtest` 中添加 transformer 一致性检查，防止训练和推理使用不同特征分布
- ✅ **模型选择优化**: 改进 `load_model_and_transformer` 中最新模型选择逻辑，按时间戳确定性排序
- ✅ **配置健壮性**: 修复 `data_pipeline.yaml` 中 YAML 语法错误
- ✅ **路径管理改进**: 优化项目根目录查找逻辑，支持更灵活的目录结构

### v2.0.0

- ✅ 新增机器学习集成模块：
  - `ml_models/`：LightGBM、AutoGluon Tabular、sklearn 树模型包装器
  - `features/`：特征工程工具 (FeatureBuilder + LabelConfig)
  - `ml_pipeline/`：Walk-forward 训练和 ML 策略包装器
  - `src/quantlab/strategy_lab/configs/ml.yaml`：ML 配置模板
- ✅ 新增统一日志系统 (`core/logging.py`)，支持彩色控制台 + 文件轮转 + JSON 结构化
- ✅ 新增贝叶斯优化器 (`optimizers/bayesian_opt.py`)，支持 Optuna TPE 和简化 GP
- ✅ 新增风险管理模块 (`components/risk/`)，包含回撤控制、波动率缩放、VaR 风险预算
- ✅ 新增 HMM 市场状态识别 (`ensemble/regime.py`)，支持 hmmlearn 和 K-Means 降级
- ✅ 新增 Web 监控仪表盘 (`dashboard/app.py`)，基于 Streamlit + Plotly
- ✅ 新增信号通知服务 (`signal_service/alert.py`)，支持 5 种通知渠道
- ✅ 新增统计显著性检验 (`validation/significance.py`)，支持 Bootstrap、Sharpe、排列检验
- ✅ 新增 ML 模型测试 (`tests/test_ml_models.py`)
- ✅ 新增 `.gitignore` 规则，忽略模型文件和输出目录

### v1.2.0

- ✅ 实现 `MultiThresholdMM` 多阈值渐进式仓位管理
- ✅ 添加 `rebalance_freq` 调仓频率参数（daily/weekly/monthly）
- ✅ 统一数据对齐方式（inner join + dropna）
- ✅ 修复月度调仓重复执行问题
- ✅ 修复持仓类型不一致问题（统一使用整数）
- ✅ 添加卖出数量保护，防止超卖
- ✅ 完成 29 个指标的平台对比测试
- ✅ 76% 指标差异 < 10%，最大回撤差异 < 2%

### v1.1.0

- ✅ 实现所有组件的 hikyuu 钩子方法，支持原生 System 集成
- ✅ 修复稳健性测试样本切分边界问题
- ✅ 优化数据适配器缓存机制
- ✅ 修复佣金计算和权益记录顺序问题
- ✅ 添加完整的回归测试套件
- ✅ 性能优化：移除不必要的 KData 遍历

### v1.0.0

- 初始版本发布
- 支持多指标组合择时
- 支持分层信号系统
- 支持稳健性测试

## 许可证

MIT License

## 使用本项目构建 A 股仓位管理的机器学习工作流

本项目已经提供了从「数据 → 特征 → 模型 → 策略 → 回测 → 评估」的一整套基础设施，只需要少量脚本和配置，就可以跑通一个面向 A 股仓位管理（指数择时）的完整机器学习工作流。

下面以“构建一个基于 HS300 的仓位管理 ML 策略”为例，梳理推荐流程。

### 1. 数据收集与标准化（data_infra）

**目标**：从 PostgreSQL 等数据源中，统一拉取择时相关指标，清洗、对齐并落地为标准化因子表。

- 关键模块：
  - `data_infra/connection.py`：数据库连接与连接池。
  - `data_infra/fetchers/*.py`：按主题划分的 Fetcher（估值、广度、风格、资金流、波动率、期权、分析师等）。
  - `data_infra/pipeline.py`：
    - `DataPipeline`：统一调度各个 Fetcher。
    - `PipelineConfig`：配置时间范围、输出路径、校验参数等。

**典型用法：**

```python
from data_infra.pipeline import DataPipeline, PipelineConfig

config = PipelineConfig(
    start_date="2015-01-01",
    end_date="2025-01-01",
    output_dir="data/standardized",  # 标准化输出目录
)

pipeline = DataPipeline(config=config)
results = pipeline.run()

for name, r in results.items():
    print(name, r.success, r.output_path)
```

推荐在根目录下增加一个轻量脚本（例如 `scripts/run_data_pipeline.py`），用于一键拉取并更新所有需要的因子数据。

### 2. 特征构造与标签生成（features）

**目标**：基于标准化数据构造模型特征，并生成与仓位管理任务对应的标签（例如未来 20 日收益、上涨概率、回撤风险等）。

- 关键模块：
  - `src/quantlab/strategy_lab/features/feature_store.py`：
    - `FeatureTransformer`：对原始因子做标准化、剪裁、滚动统计等，保证特征分布稳定。
  - `src/quantlab/strategy_lab/features/feature_builder.py`：
    - `FeatureBuilder`：从 DataFrame 中抽取特征列并对齐标签。
    - `LabelConfig`：定义标签的计算方式（如未来收益、超额收益、分类阈值等）。

**示例：构造特征 + 未来 20 日收益标签**

```python
import pandas as pd
from quantlab.strategy_lab.features.feature_store import FeatureTransformer
from quantlab.strategy_lab.features.feature_builder import FeatureBuilder, LabelConfig

# 假设这是 data_infra Pipeline 的结果之一（周频因子）
df = pd.read_parquet("data/feature_store/standardized/weekly_features.parquet")

# 1. 特征变换（标准化 / 剪裁等）
transformer = FeatureTransformer([
    {
        "column": "erp_zscore",       # ERP Z-score
        "method": "zscore",
        "window": 252,
        "output": "erp_zscore",
    },
    {
        "column": "ma50_ratio",       # MA50 占比
        "method": "clip",
        "quantiles": [0.01, 0.99],
        "output": "ma50_ratio_clipped",
    },
])
df_feat = transformer.fit_transform(df)

# 2. 标签配置：未来 20 日收益
label_cfg = LabelConfig(
    price_col="close",        # 收盘价列
    horizon=20,               # 20 日
    method="forward_return",  # 前瞻收益
)

builder = FeatureBuilder(
    feature_cols=["erp_zscore", "ma50_ratio_clipped"],
    label_config=label_cfg,
    dropna=True,
)
X, y, meta = builder.build(df_feat)
```

在仓位管理任务中，常见做法是：

- 回归：直接预测未来收益或超额收益。
- 二分类：预测“未来收益是否大于某个阈值”（比如 > 0 或 > 2%），对应高/低仓位决策。

### 3. 模型训练与选择（ml_models + ml_pipeline）

**目标**：在时间序列框架下进行 walk‑forward 训练与验证，选择在实时部署中表现稳健的模型与参数。

- 关键模块：
  - `src/quantlab/strategy_lab/ml_models`：
    - 提供 LightGBM / sklearn / AutoGluon 等模型的统一封装（`fit` / `predict` / `feature_importance` / `save` / `load`）。
  - `src/quantlab/strategy_lab/ml_pipeline/trainer.py`：
    - `WalkForwardTrainer`：按照时间滚动切分训练/验证窗口，进行 walk-forward 验证。
    - `WalkForwardConfig`：配置训练跨度、测试跨度和步长。

**示例：使用 LightGBM 训练仓位管理模型**

```python
from quantlab.strategy_lab.ml_models.lightgbm_model import LightGBMTimingModel
from quantlab.strategy_lab.ml_pipeline.trainer import WalkForwardTrainer, WalkForwardConfig

# 模型工厂：每个 fold 建一个新模型
model_factory = lambda: LightGBMTimingModel(
    num_leaves=31,
    learning_rate=0.05,
    n_estimators=200,
)

config = WalkForwardConfig(
    train_span=520,  # 训练窗口长度（例如 520 个交易日 ~ 2 年）
    test_span=60,    # 测试窗口长度（例如 60 个交易日）
    step=20,         # 每次向前滑动 20 个交易日
)

trainer = WalkForwardTrainer(
    model_factory=model_factory,
    feature_builder=builder,  # 上一步构造好的 FeatureBuilder
    config=config,
)

results = trainer.train(df_feat)  # 直接在原始 DataFrame 上调用

print("平均指标:", results.avg_metric)
for fold in results.folds:
    print(f"{fold.test_start} - {fold.test_end}: {fold.metric}")
```

通过 `results`，可以对比不同超参数、不同特征组合下的 walk‑forward 表现，从而做出模型/特征的选择。

### 4. 策略封装与回测（strategies + ml_pipeline.strategy_wrappers + runners）

**目标**：把模型预测信号转换为“仓位决策”，接入现有 EV/CN/SG/ST/MM 拆分的择时框架中，完成端到端回测。

- 关键模块：
  - `src/quantlab/strategy_lab/ml_pipeline/strategy_wrappers.py`：
    - `WeeklyRegimeModel`：将模型输出转化为“市场状态/仓位等级”（如风险开/关，高/中/低仓）。
    - `DailySignalModel`：将概率/分数映射为买入/卖出信号。
  - `src/quantlab/strategy_lab/strategies/timing_strategy.py`：
    - `TimingStrategy`：EV/CN/SG/ST/MM 五层组合的核心择时策略。
    - 提供如 `from_ml_regime` 等工厂方法，方便将 ML 模型嵌入 SG/MM 部分。
  - `src/quantlab/strategy_lab/runners`：
    - 已有示例脚本（如 `runners/run_single.py`）可作为搭建 ML 策略回测脚本的模板。

**示例：将 ML 模型包装成“仓位管理策略”并回测**

```python
from quantlab.strategy_lab.ml_pipeline.strategy_wrappers import WeeklyRegimeModel
from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy

# 用最后一个 fold 的模型作为示例
regime_model = WeeklyRegimeModel(
    model=results.last_model,
    upper_threshold=0.6,  # 概率 > 0.6 视为“风险开 / 高仓”
    lower_threshold=0.4,  # 概率 < 0.4 视为“风险关 / 低仓”
)

strategy = TimingStrategy.from_ml_regime(
    name="ML 仓位管理示例",
    regime_model=regime_model,
    # 也可以在这里叠加传统的 EV/CN/ST 模块，例如估值下限、止损等
)

backtest_result = strategy.run_backtest(
    price_data=price_df,      # 指数价格数据
    start_date="2018-01-01",
    initial_capital=1_000_000,
)
```

通过这种方式，ML 模型只负责“给出市场状态/仓位偏好”，而仓位层级、止盈止损、再平衡等仍由已有的策略框架负责，兼具可解释性与灵活度。

### 5. 回测绩效评估与显著性检验（analyzers + validation）

**目标**：对回测结果进行统计分析，评估收益/风险/稳定性，并判断策略是否具有统计显著性，避免“拟合噪声”。

- 关键模块：
  - `src/quantlab/strategy_lab/analyzers/performance.py`：
    - 提供收益率曲线分析、回撤、波动率、Sharpe 等常见指标。
  - `src/quantlab/strategy_lab/validation/significance.py`：
    - 提供 bootstrap 等统计检验，评估策略超额收益的显著性。

**示例：对回测结果进行分析和显著性检验**

```python
from quantlab.strategy_lab.analyzers.performance import analyze_performance
from quantlab.strategy_lab.validation.significance import bootstrap_test

perf = analyze_performance(backtest_result.equity_curve)
print(perf.summary)

sig = bootstrap_test(backtest_result.daily_returns)
print("p-value:", sig.p_value)
```

借助这些工具，可以系统性地比较：

- 不同特征组合、不同模型、不同参数配置下的表现；
- ML 策略 vs. 纯规则择时策略 的优劣；
- 策略在不同市场阶段（牛/熊/震荡期）的鲁棒性。

### 6. 从“能跑”到“一键跑通”：推荐的最小脚本与配置

在当前架构下，其实已经具备了端到端跑通的所有核心模块。为了让整个工作流更“顺手”、更易复现，建议增加一层非常薄的脚本和配置（不引入任何重型框架）：

1. `scripts/run_data_pipeline.py`  
   - 作用：读取 `src/quantlab/strategy_lab/configs/data_pipeline.yaml`，调用 `DataPipeline`，统一跑完所有需要的 fetchers。  
   - 典型配置项：起止日期、要执行的指标列表、输出目录、是否开启严格校验等。

2. `scripts/build_features_for_timing.py`  
   - 作用：从 `data/feature_store/standardized/` 中读入标准化数据，按配置构造特征与标签，输出 `X, y` 到 `outputs/features/`。  
   - 典型配置项：
     - 选用哪些因子、窗口长度（如 60/120/252）；
     - 标签定义（如 20 日收益、是否跑赢无风险率等）。

3. `scripts/train_timing_model.py`  
   - 作用：加载特征数据，调用 `WalkForwardTrainer` 完成训练与验证，将模型与评估结果写入 `outputs/models/` 与 `outputs/reports/`。  
   - 典型配置项：模型类型（LightGBM / RF / XGBoost / AutoGluon）、超参数范围、walk‑forward 滑窗参数等。

4. `scripts/backtest_ml_timing.py`  
   - 作用：加载指定的已训练模型，包装成 `WeeklyRegimeModel` 或 `DailySignalModel`，通过 `TimingStrategy` 跑回测。  
   - 典型配置项：使用哪一个模型版本、回测指数/标的、起止日期、初始资金、交易成本等。

5. `src/quantlab/strategy_lab/configs/ml_timing.yaml`  
   - 作用：集中描述某一次 A 股仓位管理实验用到的：
     - 数据源和时间范围；
     - 特征列表与特征变换；
     - 标签定义（回归/分类）；
     - 模型与超参数；
     - 策略封装方式（如 regime 划分阈值）。

6. `tests/test_ml_workflow_smoke.py`  
   - 作用：在极小的数据子集（例如 2 年数据、几百条记录）上跑一次端到端流程，确保：
     - 数据管线、特征工程、模型训练、回测逻辑在最新代码下仍然可用；
     - 重构时一旦打断工作流，可以第一时间发现。

通过上述“薄脚本 + 配置”的补充，在不引入复杂框架的前提下，本项目就可以支持一个 **真正端到端、可复现、可迭代** 的 A 股仓位管理机器学习研究闭环。
