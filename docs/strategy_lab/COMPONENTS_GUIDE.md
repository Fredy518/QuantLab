# Strategy Lab 组件系统指南

本文档详细说明 `quantlab.strategy_lab.components` 的分层组件体系，这是构建择时策略的核心模块。

## 组件架构概览

Strategy Lab 采用类似 Hikyuu 的 5 层组件架构（EV/CN/SG/ST/MM），每层负责策略的不同方面：

```
┌─────────────────────────────────────────────────────┐
│              策略决策流程                            │
└─────────────────────────────────────────────────────┘
                        │
        ┌───────────────┴───────────────┐
        ▼                               ▼
┌──────────────┐              ┌──────────────┐
│ 市场环境判断  │              │  系统条件     │
│ Environment  │              │  Condition   │
│    (EV)      │              │    (CN)      │
└──────┬───────┘              └──────┬───────┘
       │                              │
       └───────────┬──────────────────┘
                   ▼
           ┌──────────────┐
           │  交易信号     │
           │   Signal     │
           │    (SG)      │
           └──────┬───────┘
                  │
       ┌──────────┴──────────┐
       ▼                     ▼
┌──────────────┐    ┌──────────────┐
│   止损       │    │   资金管理    │
│  Stoploss    │    │    Money     │
│    (ST)      │    │   Manager    │
│              │    │    (MM)      │
└──────────────┘    └──────────────┘
```

---

## 1. Environment Layer (EV) - 市场环境

**目录**: `components/environments/`

**职责**: 判断当前市场环境是否适合交易，作为策略的"总开关"。

### 核心类

#### `IndicatorEnvironment` (基类)
```python
from quantlab.strategy_lab.components.environments import IndicatorEnvironment

class IndicatorEnvironment:
    """环境判断基类"""
    def is_valid(self, date: datetime) -> bool:
        """判断指定日期市场环境是否有效"""
        pass
```

### 具体实现

#### `EV_ERP` - 股权风险溢价环境
判断股权风险溢价（ERP）是否处于合理区间，用于识别市场估值环境。

```python
from quantlab.strategy_lab.components.environments import EV_ERP

# 创建 ERP 环境
env = EV_ERP(
    indicator_file='data/monthly/valuation.csv',
    column='HS300_ERP',
    threshold=0.02  # ERP > 2% 视为有效环境
)

# 使用
if env.is_valid(current_date):
    # 市场环境良好，允许交易
    pass
```

**参数说明**:
- `indicator_file`: 指标数据文件路径（CSV格式，日期索引）
- `column`: 指标列名
- `threshold`: 阈值，ERP 高于此值视为有效

#### `EV_Margin` - 两融环境
根据融资融券余额占比判断市场情绪。

```python
from quantlab.strategy_lab.components.environments import EV_Margin

env = EV_Margin(
    indicator_file='data/daily/margin.csv',
    column='Margin_Ratio',
    min_threshold=0.02,  # 最低阈值
    max_threshold=0.05   # 最高阈值
)
```

### 组合环境

可以使用 `&` (AND) 和 `|` (OR) 运算符组合多个环境条件：

```python
env_erp = EV_ERP(...)
env_margin = EV_Margin(...)

# 两个条件都满足
env_combined = env_erp & env_margin

# 任一条件满足
env_either = env_erp | env_margin
```

---

## 2. Condition Layer (CN) - 系统条件

**目录**: `components/conditions/`

**职责**: 判断策略系统是否有效，作为信号的"前置条件"。

### 核心类

#### `IndicatorCondition` (基类)
```python
from quantlab.strategy_lab.components.conditions import IndicatorCondition

class IndicatorCondition:
    """条件判断基类"""
    def is_valid(self, date: datetime) -> bool:
        """判断指定日期系统条件是否有效"""
        pass
```

### 具体实现

#### `CN_MA50` - 市场宽度条件
判断破50日均线股票占比，识别市场趋势状态。

```python
from quantlab.strategy_lab.components.conditions import CN_MA50

condition = CN_MA50(
    indicator_file='data/weekly/market_breadth.csv',
    column='Above_MA50_Ratio',
    low_threshold=0.15,   # 低于15%为超卖
    high_threshold=0.85   # 高于85%为超买
)
```

**逻辑**: 当指标在 [low, high] 区间外时，系统有效（识别极端状态）。

#### `CN_PCR` - PCR 条件
基于 Put/Call Ratio 判断市场情绪。

```python
from quantlab.strategy_lab.components.conditions import CN_PCR

condition = CN_PCR(
    indicator_file='data/daily/option_data.csv',
    column='PCR',
    low_threshold=0.6,
    high_threshold=1.2
)
```

#### `CN_Basis` - 期现基差条件
判断指数期货基差，识别套利机会。

```python
from quantlab.strategy_lab.components.conditions import CN_Basis

condition = CN_Basis(
    indicator_file='data/daily/basis.csv',
    column='IF_Basis',
    low_threshold=-0.02,  # 贴水2%
    high_threshold=0.02   # 升水2%
)
```

### 条件组合

#### `CN_And` - 逻辑与
```python
from quantlab.strategy_lab.components.conditions import CN_And, CN_MA50, CN_PCR

cn1 = CN_MA50(...)
cn2 = CN_PCR(...)

# 两个条件都满足
combined = CN_And(cn1, cn2)
# 或使用运算符
combined = cn1 & cn2
```

#### `CN_Or` - 逻辑或
```python
from quantlab.strategy_lab.components.conditions import CN_Or

# 任一条件满足
combined = CN_Or(cn1, cn2)
# 或使用运算符
combined = cn1 | cn2
```

---

## 3. Signal Layer (SG) - 交易信号

**目录**: `components/signals/`

**职责**: 产生买卖信号，是策略的核心决策层。

### 核心类

#### `IndicatorSignal` (基类)
```python
from quantlab.strategy_lab.components.signals import IndicatorSignal

class IndicatorSignal:
    """信号基类"""
    def get_signal(self, date: datetime) -> int:
        """
        获取信号
        
        Returns
        -------
        int
            1: 买入信号
            -1: 卖出信号
            0: 无信号
        """
        pass
```

### 单指标信号

#### `SG_ERP` - ERP 信号
基于股权风险溢价的反转信号。

```python
from quantlab.strategy_lab.components.signals import SG_ERP

signal = SG_ERP(
    indicator_file='data/monthly/valuation.csv',
    column='HS300_ERP',
    buy_threshold=0.03,   # ERP > 3% 买入
    sell_threshold=0.01   # ERP < 1% 卖出
)
```

**逻辑**: 
- ERP 高（低估）→ 买入
- ERP 低（高估）→ 卖出

#### `SG_MA50` - MA50 信号
基于市场宽度的趋势信号。

```python
from quantlab.strategy_lab.components.signals import SG_MA50

signal = SG_MA50(
    indicator_file='data/weekly/market_breadth.csv',
    column='Above_MA50_Ratio',
    buy_threshold=0.20,   # 超卖区 < 20%
    sell_threshold=0.80   # 超买区 > 80%
)
```

#### `SG_Basis` - 基差信号
基于期现基差的套利信号。

```python
from quantlab.strategy_lab.components.signals import SG_Basis

signal = SG_Basis(
    indicator_file='data/daily/basis.csv',
    column='IF_Basis',
    buy_threshold=-0.02,  # 深度贴水
    sell_threshold=0.02   # 深度升水
)
```

#### `SG_Extreme` - 极值信号
基于指标极值的反转信号。

```python
from quantlab.strategy_lab.components.signals import SG_Extreme

signal = SG_Extreme(
    indicator_file='data/daily/sentiment.csv',
    column='Fear_Greed_Index',
    buy_percentile=10,    # 低于10分位买入（恐慌）
    sell_percentile=90,   # 高于90分位卖出（贪婪）
    lookback_window=252   # 回溯1年
)
```

### 复合信号

#### `SG_And` - 信号与
所有信号一致时才产生信号。

```python
from quantlab.strategy_lab.components.signals import SG_And

sg1 = SG_ERP(...)
sg2 = SG_MA50(...)

# 两个信号都为买入时才买入，都为卖出时才卖出
combined = SG_And(sg1, sg2)
```

#### `SG_Or` - 信号或
任一信号触发即产生信号。

```python
from quantlab.strategy_lab.components.signals import SG_Or

# 任一信号为买入/卖出即触发
combined = SG_Or(sg1, sg2)
```

#### `SG_Weighted` - 加权信号
根据权重综合多个信号。

```python
from quantlab.strategy_lab.components.signals import SG_Weighted

combined = SG_Weighted(
    signals=[sg1, sg2, sg3],
    weights=[0.5, 0.3, 0.2]
)
```

---

## 4. Stoploss/TakeProfit Layer (ST/TP) - 止损止盈

**目录**: `components/stoploss/`

**职责**: 风险控制，在不利情况下强制出场或锁定利润。

### 止损 (Stoploss)

#### `IndicatorStoploss` (基类)
```python
from quantlab.strategy_lab.components.stoploss import IndicatorStoploss

class IndicatorStoploss:
    """止损基类"""
    def should_stop(self, date: datetime, current_position: float) -> bool:
        """判断是否应该止损"""
        pass
```

#### `ST_MA50` - 市场宽度止损
```python
from quantlab.strategy_lab.components.stoploss import ST_MA50

stoploss = ST_MA50(
    indicator_file='data/weekly/market_breadth.csv',
    column='Above_MA50_Ratio',
    threshold=0.90  # 超买区强制止损
)
```

#### `ST_Basis` - 基差止损
```python
from quantlab.strategy_lab.components.stoploss import ST_Basis

stoploss = ST_Basis(
    indicator_file='data/daily/basis.csv',
    column='IF_Basis',
    threshold=0.03  # 基差过大止损
)
```

#### `ST_Volatility` - 波动率止损
```python
from quantlab.strategy_lab.components.stoploss import ST_Volatility

stoploss = ST_Volatility(
    price_file='data/daily/index_price.csv',
    threshold=0.30,  # 年化波动率 > 30% 止损
    window=20
)
```

### 止盈 (TakeProfit)

#### `IndicatorTakeProfit` (基类)
```python
from quantlab.strategy_lab.components.stoploss import IndicatorTakeProfit

class IndicatorTakeProfit:
    """止盈基类"""
    def should_take_profit(self, date: datetime, current_position: float) -> bool:
        """判断是否应该止盈"""
        pass
```

#### `TP_ERP` - ERP 止盈
```python
from quantlab.strategy_lab.components.stoploss import TP_ERP

take_profit = TP_ERP(
    indicator_file='data/monthly/valuation.csv',
    column='HS300_ERP',
    threshold=0.005  # ERP < 0.5% 止盈
)
```

---

## 5. Money Manager Layer (MM) - 资金管理

**目录**: `components/money_managers/`

**职责**: 根据市场状态动态调整仓位。

### 核心类

#### `MoneyManagerBase` (基类)
```python
from quantlab.strategy_lab.components.money_managers import MoneyManagerBase

class MoneyManagerBase:
    """资金管理基类"""
    def get_position(self, date: datetime, signal: int) -> float:
        """
        获取目标仓位
        
        Parameters
        ----------
        date : datetime
            当前日期
        signal : int
            当前信号 (1: 买入, -1: 卖出, 0: 无信号)
        
        Returns
        -------
        float
            目标仓位比例 [0.0, 1.0]
        """
        pass
```

### 具体实现

#### `MM_Fixed` - 固定仓位
```python
from quantlab.strategy_lab.components.money_managers import MM_Fixed

mm = MM_Fixed(position=1.0)  # 全仓
```

#### `MM_Indicator` - 指标仓位
根据指标值动态调整仓位。

```python
from quantlab.strategy_lab.components.money_managers import MM_Indicator

mm = MM_Indicator(
    indicator_file='data/monthly/valuation.csv',
    column='HS300_ERP',
    min_position=0.3,    # 最低30%仓位
    max_position=1.0,    # 最高100%仓位
    min_value=0.01,      # 指标最小值
    max_value=0.05,      # 指标最大值
    inverse=False        # False: 指标越大仓位越高
)
```

**逻辑**: 指标值在 [min_value, max_value] 区间线性映射到 [min_position, max_position]。

#### `MM_MultiThreshold` - 多档位仓位
根据多个阈值分档调整仓位。

```python
from quantlab.strategy_lab.components.money_managers import MM_MultiThreshold

mm = MM_MultiThreshold(
    indicator_file='data/monthly/valuation.csv',
    column='HS300_ERP',
    thresholds=[0.01, 0.02, 0.03, 0.04],
    positions=[0.2, 0.4, 0.6, 0.8, 1.0]
)
```

**逻辑**:
- ERP < 0.01 → 20%
- 0.01 ≤ ERP < 0.02 → 40%
- 0.02 ≤ ERP < 0.03 → 60%
- 0.03 ≤ ERP < 0.04 → 80%
- ERP ≥ 0.04 → 100%

#### `MM_ERP` - ERP 专用仓位管理
```python
from quantlab.strategy_lab.components.money_managers import MM_ERP

mm = MM_ERP(
    indicator_file='data/monthly/valuation.csv',
    column='HS300_ERP',
    # 预设合理的 ERP 仓位映射
)
```

---

## 完整策略示例

### 示例 1: 简单 ERP 策略

```python
from quantlab.strategy_lab.strategies import TimingStrategy
from quantlab.strategy_lab.components.signals import SG_ERP
from quantlab.strategy_lab.components.money_managers import MM_Fixed

# 创建信号
signal = SG_ERP(
    indicator_file='data/monthly/valuation.csv',
    column='HS300_ERP',
    buy_threshold=0.03,
    sell_threshold=0.01
)

# 创建策略
strategy = TimingStrategy(
    name='Simple_ERP',
    signal=signal,
    money_manager=MM_Fixed(1.0)
)
```

### 示例 2: 多层组件策略

```python
from quantlab.strategy_lab.strategies import TimingStrategy
from quantlab.strategy_lab.components.environments import EV_ERP
from quantlab.strategy_lab.components.conditions import CN_MA50
from quantlab.strategy_lab.components.signals import SG_ERP, SG_MA50, SG_And
from quantlab.strategy_lab.components.stoploss import ST_MA50, TP_ERP
from quantlab.strategy_lab.components.money_managers import MM_Indicator

# 1. 环境: ERP > 2% 才交易
environment = EV_ERP(
    indicator_file='data/monthly/valuation.csv',
    column='HS300_ERP',
    threshold=0.02
)

# 2. 条件: 市场宽度在极端区域
condition = CN_MA50(
    indicator_file='data/weekly/market_breadth.csv',
    column='Above_MA50_Ratio',
    low_threshold=0.15,
    high_threshold=0.85
)

# 3. 信号: ERP + MA50 双信号确认
sg_erp = SG_ERP(
    indicator_file='data/monthly/valuation.csv',
    column='HS300_ERP',
    buy_threshold=0.03,
    sell_threshold=0.01
)
sg_ma50 = SG_MA50(
    indicator_file='data/weekly/market_breadth.csv',
    column='Above_MA50_Ratio',
    buy_threshold=0.20,
    sell_threshold=0.80
)
signal = SG_And(sg_erp, sg_ma50)

# 4. 止损: 超买强制出场
stoploss = ST_MA50(
    indicator_file='data/weekly/market_breadth.csv',
    column='Above_MA50_Ratio',
    threshold=0.90
)

# 5. 止盈: ERP 过低锁定利润
take_profit = TP_ERP(
    indicator_file='data/monthly/valuation.csv',
    column='HS300_ERP',
    threshold=0.005
)

# 6. 仓位管理: 根据 ERP 动态调仓
money_manager = MM_Indicator(
    indicator_file='data/monthly/valuation.csv',
    column='HS300_ERP',
    min_position=0.3,
    max_position=1.0,
    min_value=0.01,
    max_value=0.05
)

# 组装策略
strategy = TimingStrategy(
    name='Advanced_Timing',
    environment=environment,
    condition=condition,
    signal=signal,
    stoploss=stoploss,
    take_profit=take_profit,
    money_manager=money_manager
)
```

### 示例 3: 通过 Runner 运行

```python
from quantlab.strategy_lab.runner import SingleRunner

config = {
    'strategy_type': 'combined',  # 使用组合策略
    'ts_code': '000300.SH',
    'start_date': '2015-01-01',
    'data_dir': 'data',
    'output_dir': 'outputs/my_test'
}

runner = SingleRunner(config)
result = runner.run()

print(f"总收益: {result.metrics['total_return']:.2%}")
print(f"夏普比率: {result.metrics['sharpe_ratio']:.2f}")
print(f"最大回撤: {result.metrics['max_drawdown']:.2%}")
```

---

## 数据文件格式要求

所有指标数据文件应为 CSV 格式，要求：

1. **索引**: 日期（`YYYY-MM-DD`），已排序
2. **列**: 指标名称作为列名
3. **编码**: UTF-8

### 示例文件结构

#### `data/monthly/valuation.csv`
```csv
date,HS300_ERP,ZZ500_ERP,CYB_ERP
2015-01-31,0.0342,0.0389,0.0412
2015-02-28,0.0298,0.0351,0.0376
2015-03-31,0.0256,0.0312,0.0334
...
```

#### `data/weekly/market_breadth.csv`
```csv
date,Above_MA50_Ratio,Above_MA200_Ratio
2015-01-09,0.42,0.38
2015-01-16,0.48,0.41
2015-01-23,0.52,0.45
...
```

---

## 组件开发指南

如果需要自定义组件，可以继承对应的基类：

### 自定义信号示例

```python
from quantlab.strategy_lab.components.signals import IndicatorSignal
from datetime import datetime
import pandas as pd

class SG_MyCustom(IndicatorSignal):
    """自定义信号"""
    
    def __init__(self, indicator_file: str, column: str, threshold: float):
        self.data = pd.read_csv(indicator_file, index_col=0, parse_dates=True)
        self.column = column
        self.threshold = threshold
    
    def get_signal(self, date: datetime) -> int:
        """自定义信号逻辑"""
        if date not in self.data.index:
            return 0
        
        value = self.data.loc[date, self.column]
        
        # 自定义逻辑
        if value > self.threshold:
            return 1  # 买入
        elif value < -self.threshold:
            return -1  # 卖出
        return 0  # 无信号
```

---

## 常见问题

### Q1: 组件数据缺失怎么办？
组件会自动处理数据缺失，返回安全的默认值（环境/条件: False，信号: 0）。

### Q2: 可以不使用某些组件吗？
可以。除了 Signal 必须提供外，其他组件都是可选的：
- 无 Environment → 总是允许交易
- 无 Condition → 总是有效
- 无 Stoploss/TakeProfit → 不止损止盈
- 无 MoneyManager → 默认全仓

### Q3: 如何调试组件？
可以单独测试每个组件：

```python
from datetime import datetime

signal = SG_ERP(...)
test_date = datetime(2020, 1, 15)
result = signal.get_signal(test_date)
print(f"Signal on {test_date}: {result}")
```

### Q4: 组件可以复用吗？
可以。同一个组件实例可以在多个策略中使用。

---

## 参考资料

- [策略架构文档](./ARCHITECTURE.md)
- [API 参考](./API_REFERENCE.md)
- [TimingStrategy 源码](../../src/quantlab/strategy_lab/strategies/timing_strategy.py)
- [组件示例](../../src/quantlab/strategy_lab/examples/)
