# Strategy Lab 快速入门

本文档帮助你在 5 分钟内运行第一个 strategy_lab 策略。

---

## 前提条件

1. ✅ 已完成 QuantLab 的 editable 安装：`pip install -e .`
2. ✅ Python 环境：Python 3.10+
3. ✅ 已准备数据文件（或能访问数据库）

> 如果还没准备数据，请先阅读 [`DATA_REQUIREMENTS.md`](./DATA_REQUIREMENTS.md)

---

## 快速开始 (3 步走)

### Step 1: 准备最小数据集

至少需要一个价格文件和一个指标文件：

```bash
# 创建数据目录
mkdir -p data/daily data/monthly

# 下载示例数据（或使用你自己的数据）
# data/daily/index_price.csv - 沪深300价格数据
# data/monthly/valuation.csv - ERP估值数据
```

**示例数据格式** (`data/monthly/valuation.csv`):
```csv
date,HS300_ERP
2020-01-31,0.0342
2020-02-29,0.0298
2020-03-31,0.0256
2020-04-30,0.0289
```

### Step 2: 运行第一个策略

使用 CLI 快速运行：

```bash
# 运行简单的 ERP 策略
quantlab --task single

# 或者指定配置
quantlab --task single --output-dir outputs/my_first_run
```

### Step 3: 查看结果

```bash
# 结果保存在 outputs/ 目录
ls outputs/research/single_<timestamp>/

# 查看指标
cat outputs/research/single_<timestamp>/metrics.json
```

恭喜！你已经成功运行了第一个策略 🎉

---

## 进阶使用 (编程方式)

### 场景 1: 运行预定义策略

```python
from quantlab.strategy_lab.runner import SingleRunner

# 配置策略
config = {
    'strategy_type': 'erp',       # 策略类型：erp, ma50, combined
    'ts_code': '000300.SH',       # 沪深300
    'start_date': '2020-01-01',   # 回测起始日期
    'end_date': '2023-12-31',     # 回测结束日期
    'data_dir': 'data',           # 数据目录
    'output_dir': 'outputs/my_test'
}

# 创建并运行
runner = SingleRunner(config)
result = runner.run()

# 查看结果
print(f"策略状态: {result.status}")
print(f"总收益: {result.metrics['total_return']:.2%}")
print(f"年化收益: {result.metrics['annual_return']:.2%}")
print(f"夏普比率: {result.metrics['sharpe_ratio']:.2f}")
print(f"最大回撤: {result.metrics['max_drawdown']:.2%}")
print(f"胜率: {result.metrics['win_rate']:.2%}")
```

### 场景 2: 自定义策略组件

```python
from quantlab.strategy_lab.strategies import TimingStrategy
from quantlab.strategy_lab.components.signals import SG_ERP
from quantlab.strategy_lab.components.money_managers import MM_Fixed

# 1. 创建信号组件
signal = SG_ERP(
    indicator_file='data/monthly/valuation.csv',
    column='HS300_ERP',
    buy_threshold=0.03,   # ERP > 3% 买入
    sell_threshold=0.01   # ERP < 1% 卖出
)

# 2. 创建资金管理
money_manager = MM_Fixed(1.0)  # 全仓

# 3. 组装策略
strategy = TimingStrategy(
    name='My_ERP_Strategy',
    signal=signal,
    money_manager=money_manager
)

# 4. 加载价格数据
import pandas as pd
price_data = pd.read_csv('data/daily/index_price.csv', index_col=0, parse_dates=True)

# 5. 运行回测
result = strategy.run_backtest(
    price_data=price_data,
    start_date='2020-01-01',
    end_date='2023-12-31',
    initial_capital=1000000.0,
    commission=0.001
)

# 6. 查看结果
print(f"总收益: {result.total_return:.2%}")
print(f"夏普比率: {result.sharpe_ratio:.2f}")
```

### 场景 3: 多层组件策略

```python
from quantlab.strategy_lab.strategies import TimingStrategy
from quantlab.strategy_lab.components.environments import EV_ERP
from quantlab.strategy_lab.components.conditions import CN_MA50
from quantlab.strategy_lab.components.signals import SG_ERP, SG_MA50, SG_And
from quantlab.strategy_lab.components.stoploss import ST_MA50
from quantlab.strategy_lab.components.money_managers import MM_Indicator

# 组装完整的多层策略
strategy = TimingStrategy(
    name='Advanced_Strategy',
    
    # Layer 1: 环境 - 只在估值合理时交易
    environment=EV_ERP(
        indicator_file='data/monthly/valuation.csv',
        column='HS300_ERP',
        threshold=0.02
    ),
    
    # Layer 2: 条件 - 市场处于极端状态
    condition=CN_MA50(
        indicator_file='data/weekly/market_breadth.csv',
        column='Above_MA50_Ratio',
        low_threshold=0.15,
        high_threshold=0.85
    ),
    
    # Layer 3: 信号 - 双信号确认
    signal=SG_And(
        SG_ERP(
            indicator_file='data/monthly/valuation.csv',
            column='HS300_ERP',
            buy_threshold=0.03,
            sell_threshold=0.01
        ),
        SG_MA50(
            indicator_file='data/weekly/market_breadth.csv',
            column='Above_MA50_Ratio',
            buy_threshold=0.20,
            sell_threshold=0.80
        )
    ),
    
    # Layer 4: 止损 - 超买强制出场
    stoploss=ST_MA50(
        indicator_file='data/weekly/market_breadth.csv',
        column='Above_MA50_Ratio',
        threshold=0.90
    ),
    
    # Layer 5: 仓位管理 - 根据ERP动态调仓
    money_manager=MM_Indicator(
        indicator_file='data/monthly/valuation.csv',
        column='HS300_ERP',
        min_position=0.3,
        max_position=1.0,
        min_value=0.01,
        max_value=0.05
    )
)

# 运行回测
# ... (同场景2)
```

---

## 常用配置参数

### Runner 配置

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `strategy_type` | str | 'erp' | 策略类型：'erp', 'ma50', 'combined', 'custom' |
| `ts_code` | str | '000300.SH' | 指数代码 |
| `start_date` | str | '2007-01-01' | 回测起始日期 |
| `end_date` | str | None | 回测结束日期（None=最新） |
| `data_dir` | str | 'data' | 数据目录路径 |
| `output_dir` | str | None | 输出目录（None=自动生成） |
| `initial_capital` | float | 1000000.0 | 初始资金 |
| `commission` | float | 0.001 | 手续费率 |
| `rebalance_freq` | str | 'daily' | 调仓频率：'daily', 'weekly', 'monthly' |

### 预定义策略类型

#### 1. ERP 策略 (`strategy_type='erp'`)
基于股权风险溢价的估值策略。

**额外参数**:
```python
config = {
    'strategy_type': 'erp',
    'buy_threshold': 0.03,   # ERP买入阈值
    'sell_threshold': 0.01,  # ERP卖出阈值
}
```

#### 2. MA50 策略 (`strategy_type='ma50'`)
基于市场宽度的趋势策略。

**额外参数**:
```python
config = {
    'strategy_type': 'ma50',
    'buy_threshold': 0.15,   # 超卖阈值
    'sell_threshold': 0.85,  # 超买阈值
}
```

#### 3. 组合策略 (`strategy_type='combined'`)
ERP + MA50 双信号组合，包含环境、条件、止损等完整组件。

**说明**: 无需额外参数，使用预设的最佳组合。

---

## 常见问题

### Q1: 运行时提示文件不存在？

**错误**: `FileNotFoundError: data/monthly/valuation.csv`

**解决**:
```bash
# 方案1: 运行数据管道
quantlab --task data-pipeline

# 方案2: 手动准备数据
# 参考 DATA_REQUIREMENTS.md 创建所需文件
```

### Q2: 如何查看详细的交易记录？

```python
result = runner.run()

# 查看所有交易
for trade in result.artifacts.get('trades', []):
    print(f"{trade['date']}: {trade['action']} @ {trade['price']}")
```

### Q3: 如何修改策略参数？

```python
# 方法1: 直接修改config
config['buy_threshold'] = 0.04

# 方法2: 自定义组件
signal = SG_ERP(
    indicator_file='data/monthly/valuation.csv',
    column='HS300_ERP',
    buy_threshold=0.04,  # 自定义阈值
    sell_threshold=0.005
)
```

### Q4: 如何保存策略结果？

Runner 会自动保存结果到 `outputs/` 目录：
- `metrics.json` - 指标汇总
- `equity_curve.csv` - 净值曲线
- `trades.json` - 交易记录

你也可以手动保存：
```python
import json

result = runner.run()

# 保存到自定义位置
with open('my_results.json', 'w') as f:
    json.dump(result.metrics, f, indent=2)
```

---

## 下一步

现在你已经掌握了基础用法，可以继续学习：

1. **深入组件系统**: 阅读 [`COMPONENTS_GUIDE.md`](./COMPONENTS_GUIDE.md)
   - 理解 EV/CN/SG/ST/MM 五层架构
   - 学习如何组合多个组件
   - 开发自定义组件

2. **准备完整数据**: 阅读 [`DATA_REQUIREMENTS.md`](./DATA_REQUIREMENTS.md)
   - 了解各类数据文件格式
   - 运行 data_infra 管道
   - 设置数据自动更新

3. **探索实验模块**: 查看实验文档
   - [多指数择时实验](../experiments/multi_index_timing.md)
   - [因子组合实验](../experiments/factor_combination.md)

4. **理解架构设计**: 阅读 [`ARCHITECTURE.md`](./ARCHITECTURE.md)
   - 7层架构设计原则
   - 各层的职责与依赖
   - 扩展性设计

---

## 获取帮助

- 查看完整 API 文档: [`API_REFERENCE.md`](./API_REFERENCE.md)
- 浏览示例代码: `src/quantlab/strategy_lab/examples/`
- 运行测试: `pytest tests/test_strategy_lab/`
- 查看源码: `src/quantlab/strategy_lab/`

Happy Trading! 📈
# Strategy Lab 快速入门

本文档帮助你在 5 分钟内运行第一个 strategy_lab 策略。

---

## 前提条件

1. ✅ 已完成 QuantLab 的 editable 安装：`pip install -e .`
2. ✅ Python 环境：Python 3.10+
3. ✅ 已准备数据文件（或能访问数据库）

> 如果还没准备数据，请先阅读 [`DATA_REQUIREMENTS.md`](./DATA_REQUIREMENTS.md)

---

## 快速开始 (3 步走)

### Step 1: 准备最小数据集

至少需要一个价格文件和一个指标文件：

```bash
# 创建数据目录
mkdir -p data/daily data/monthly

# 下载示例数据（或使用你自己的数据）
# data/daily/index_price.csv - 沪深300价格数据
# data/monthly/valuation.csv - ERP估值数据
```

**示例数据格式** (`data/monthly/valuation.csv`):
```csv
date,HS300_ERP
2020-01-31,0.0342
2020-02-29,0.0298
2020-03-31,0.0256
2020-04-30,0.0289
```

### Step 2: 运行第一个策略

使用 CLI 快速运行：

```bash
# 运行简单的 ERP 策略
quantlab --task single

# 或者指定配置
quantlab --task single --output-dir outputs/my_first_run
```

### Step 3: 查看结果

```bash
# 结果保存在 outputs/ 目录
ls outputs/research/single_<timestamp>/

# 查看指标
cat outputs/research/single_<timestamp>/metrics.json
```

恭喜！你已经成功运行了第一个策略 🎉

---

## 进阶使用 (编程方式)

### 场景 1: 运行预定义策略

```python
from quantlab.strategy_lab.runner import SingleRunner

# 配置策略
config = {
    'strategy_type': 'erp',       # 策略类型：erp, ma50, combined
    'ts_code': '000300.SH',       # 沪深300
    'start_date': '2020-01-01',   # 回测起始日期
    'end_date': '2023-12-31',     # 回测结束日期
    'data_dir': 'data',           # 数据目录
    'output_dir': 'outputs/my_test'
}

# 创建并运行
runner = SingleRunner(config)
result = runner.run()

# 查看结果
print(f"策略状态: {result.status}")
print(f"总收益: {result.metrics['total_return']:.2%}")
print(f"年化收益: {result.metrics['annual_return']:.2%}")
print(f"夏普比率: {result.metrics['sharpe_ratio']:.2f}")
print(f"最大回撤: {result.metrics['max_drawdown']:.2%}")
print(f"胜率: {result.metrics['win_rate']:.2%}")
```

### 场景 2: 自定义策略组件

```python
from quantlab.strategy_lab.strategies import TimingStrategy
from quantlab.strategy_lab.components.signals import SG_ERP
from quantlab.strategy_lab.components.money_managers import MM_Fixed

# 1. 创建信号组件
signal = SG_ERP(
    indicator_file='data/monthly/valuation.csv',
    column='HS300_ERP',
    buy_threshold=0.03,   # ERP > 3% 买入
    sell_threshold=0.01   # ERP < 1% 卖出
)

# 2. 创建资金管理
money_manager = MM_Fixed(1.0)  # 全仓

# 3. 组装策略
strategy = TimingStrategy(
    name='My_ERP_Strategy',
    signal=signal,
    money_manager=money_manager
)

# 4. 加载价格数据
import pandas as pd
price_data = pd.read_csv('data/daily/index_price.csv', index_col=0, parse_dates=True)

# 5. 运行回测
result = strategy.run_backtest(
    price_data=price_data,
    start_date='2020-01-01',
    end_date='2023-12-31',
    initial_capital=1000000.0,
    commission=0.001
)

# 6. 查看结果
print(f"总收益: {result.total_return:.2%}")
print(f"夏普比率: {result.sharpe_ratio:.2f}")
```

### 场景 3: 多层组件策略

```python
from quantlab.strategy_lab.strategies import TimingStrategy
from quantlab.strategy_lab.components.environments import EV_ERP
from quantlab.strategy_lab.components.conditions import CN_MA50
from quantlab.strategy_lab.components.signals import SG_ERP, SG_MA50, SG_And
from quantlab.strategy_lab.components.stoploss import ST_MA50
from quantlab.strategy_lab.components.money_managers import MM_Indicator

# 组装完整的多层策略
strategy = TimingStrategy(
    name='Advanced_Strategy',
    
    # Layer 1: 环境 - 只在估值合理时交易
    environment=EV_ERP(
        indicator_file='data/monthly/valuation.csv',
        column='HS300_ERP',
        threshold=0.02
    ),
    
    # Layer 2: 条件 - 市场处于极端状态
    condition=CN_MA50(
        indicator_file='data/weekly/market_breadth.csv',
        column='Above_MA50_Ratio',
        low_threshold=0.15,
        high_threshold=0.85
    ),
    
    # Layer 3: 信号 - 双信号确认
    signal=SG_And(
        SG_ERP(
            indicator_file='data/monthly/valuation.csv',
            column='HS300_ERP',
            buy_threshold=0.03,
            sell_threshold=0.01
        ),
        SG_MA50(
            indicator_file='data/weekly/market_breadth.csv',
            column='Above_MA50_Ratio',
            buy_threshold=0.20,
            sell_threshold=0.80
        )
    ),
    
    # Layer 4: 止损 - 超买强制出场
    stoploss=ST_MA50(
        indicator_file='data/weekly/market_breadth.csv',
        column='Above_MA50_Ratio',
        threshold=0.90
    ),
    
    # Layer 5: 仓位管理 - 根据ERP动态调仓
    money_manager=MM_Indicator(
        indicator_file='data/monthly/valuation.csv',
        column='HS300_ERP',
        min_position=0.3,
        max_position=1.0,
        min_value=0.01,
        max_value=0.05
    )
)

# 运行回测
# ... (同场景2)
```

---

## 常用配置参数

### Runner 配置

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `strategy_type` | str | 'erp' | 策略类型：'erp', 'ma50', 'combined', 'custom' |
| `ts_code` | str | '000300.SH' | 指数代码 |
| `start_date` | str | '2007-01-01' | 回测起始日期 |
| `end_date` | str | None | 回测结束日期（None=最新） |
| `data_dir` | str | 'data' | 数据目录路径 |
| `output_dir` | str | None | 输出目录（None=自动生成） |
| `initial_capital` | float | 1000000.0 | 初始资金 |
| `commission` | float | 0.001 | 手续费率 |
| `rebalance_freq` | str | 'daily' | 调仓频率：'daily', 'weekly', 'monthly' |

### 预定义策略类型

#### 1. ERP 策略 (`strategy_type='erp'`)
基于股权风险溢价的估值策略。

**额外参数**:
```python
config = {
    'strategy_type': 'erp',
    'buy_threshold': 0.03,   # ERP买入阈值
    'sell_threshold': 0.01,  # ERP卖出阈值
}
```

#### 2. MA50 策略 (`strategy_type='ma50'`)
基于市场宽度的趋势策略。

**额外参数**:
```python
config = {
    'strategy_type': 'ma50',
    'buy_threshold': 0.15,   # 超卖阈值
    'sell_threshold': 0.85,  # 超买阈值
}
```

#### 3. 组合策略 (`strategy_type='combined'`)
ERP + MA50 双信号组合，包含环境、条件、止损等完整组件。

**说明**: 无需额外参数，使用预设的最佳组合。

---

## 常见问题

### Q1: 运行时提示文件不存在？

**错误**: `FileNotFoundError: data/monthly/valuation.csv`

**解决**:
```bash
# 方案1: 运行数据管道
quantlab --task data-pipeline

# 方案2: 手动准备数据
# 参考 DATA_REQUIREMENTS.md 创建所需文件
```

### Q2: 如何查看详细的交易记录？

```python
result = runner.run()

# 查看所有交易
for trade in result.artifacts.get('trades', []):
    print(f"{trade['date']}: {trade['action']} @ {trade['price']}")
```

### Q3: 如何修改策略参数？

```python
# 方法1: 直接修改config
config['buy_threshold'] = 0.04

# 方法2: 自定义组件
signal = SG_ERP(
    indicator_file='data/monthly/valuation.csv',
    column='HS300_ERP',
    buy_threshold=0.04,  # 自定义阈值
    sell_threshold=0.005
)
```

### Q4: 如何保存策略结果？

Runner 会自动保存结果到 `outputs/` 目录：
- `metrics.json` - 指标汇总
- `equity_curve.csv` - 净值曲线
- `trades.json` - 交易记录

你也可以手动保存：
```python
import json

result = runner.run()

# 保存到自定义位置
with open('my_results.json', 'w') as f:
    json.dump(result.metrics, f, indent=2)
```

---

## 下一步

现在你已经掌握了基础用法，可以继续学习：

1. **深入组件系统**: 阅读 [`COMPONENTS_GUIDE.md`](./COMPONENTS_GUIDE.md)
   - 理解 EV/CN/SG/ST/MM 五层架构
   - 学习如何组合多个组件
   - 开发自定义组件

2. **准备完整数据**: 阅读 [`DATA_REQUIREMENTS.md`](./DATA_REQUIREMENTS.md)
   - 了解各类数据文件格式
   - 运行 data_infra 管道
   - 设置数据自动更新

3. **探索实验模块**: 查看实验文档
   - [多指数择时实验](../experiments/multi_index_timing.md)
   - [因子组合实验](../experiments/factor_combination.md)

4. **理解架构设计**: 阅读 [`ARCHITECTURE.md`](./ARCHITECTURE.md)
   - 7层架构设计原则
   - 各层的职责与依赖
   - 扩展性设计

---

## 获取帮助

- 查看完整 API 文档: [`API_REFERENCE.md`](./API_REFERENCE.md)
- 浏览示例代码: `src/quantlab/strategy_lab/examples/`
- 运行测试: `pytest tests/test_strategy_lab/`
- 查看源码: `src/quantlab/strategy_lab/`

Happy Trading! 📈
