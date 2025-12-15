# Strategy Lab HKY 源码详解

本文档详细解析 `quantlab.strategy_lab` 项目的每一段代码，包括架构设计、核心模块、关键类和函数的实现细节。

## 📑 目录

- [项目架构概述](#-项目架构概述)
- [核心模块详解](#-核心模块详解)
  - [1. 数据适配层](#1-数据适配层-coredata_adapterpy)
  - [2. 策略核心](#2-策略核心-strategiestiming_strategypy)
  - [3. 信号组件](#3-信号组件-componentssignalssg_indicatorpy)
  - [4. 止损/止盈组件](#4-止损止盈组件-componentsstoplossst_indicatorpy)
  - [5. 组合信号组件](#5-组合信号组件-componentssignalssg_compositepy)
  - [6. 资金管理组件](#6-资金管理组件-componentsmoney_managersmm_positionpy)
    - [6.1 MultiThresholdMM（多阈值仓位管理）](#61-multithresholdmm-类)
    - [6.2 FixedPositionMM](#62-fixedpositionmm-类)
  - [7. 绩效指标计算](#7-绩效指标计算详解)
  - [8. 环境组件](#8-环境组件-componentsenvironmentsev_indicatorpy)
  - [9. 条件组件](#9-条件组件-componentsconditionscn_indicatorpy)
  - [10. 运行器模块](#10-运行器模块-runners)
  - [11. 机器学习模块](#11-机器学习模块-ml_models-features-ml_pipeline)
  - [12. 模型管理器](#12-模型管理器-ml_modelsmodel_managerpy)
- [代码执行流程](#-代码执行流程)
- [设计模式详解](#-设计模式详解)
- [关键实现细节](#-关键实现细节)
  - [1. 调仓频率控制](#1-调仓频率控制v120-新增)
  - [4. 数据对齐机制](#4-数据对齐机制v120-更新)
- [v2.0.0 新增模块详解](#-v200-新增模块详解)
  - [1. 统一日志系统](#1-统一日志系统-coreloggingpy)
  - [2. 贝叶斯优化器（已归档）](#2-贝叶斯优化器-optimizersbayesian_optpy)
  - [3. 风险管理模块](#3-风险管理模块-componentsriskrisk_managerpy)
  - [4. HMM 市场状态识别（已归档）](#4-hmm-市场状态识别-ensembleregimepy)
  - [5. Web 监控仪表盘（已归档）](#5-web-监控仪表盘-dashboardapppy)
  - [6. 信号通知服务（已归档）](#6-信号通知服务-signal_servicealertpy)
  - [7. 统计显著性检验](#7-统计显著性检验-validationsignificancepy)
- [代码质量特性](#-代码质量特性)
- [总结](#-总结)

---

## 📐 项目架构概述

### 整体设计理念

`quantlab.strategy_lab` 基于 **hikyuu 框架的设计理念**，采用**组件化架构**，将策略拆分为多个独立的组件：

```
┌─────────────────────────────────────────────────────────┐
│                    TimingStrategy                        │
│  (策略协调器，整合所有组件)                                │
└─────────────────────────────────────────────────────────┘
         │
         ├─── EV (Environment) ──── 市场环境判定（月度层）
         ├─── CN (Condition)  ──── 系统有效条件（周度层）
         ├─── SG (Signal)     ──── 买卖信号生成（日度层）
         ├─── ST (Stoploss)   ──── 止损控制
         ├─── TP (TakeProfit) ──── 止盈控制
         └─── MM (MoneyManager) ─── 资金管理
```

### 核心设计模式

1. **策略模式 (Strategy Pattern)**: 每个组件都是独立的策略，可灵活组合
2. **模板方法模式 (Template Method)**: hikyuu 基类定义接口，子类实现具体逻辑
3. **适配器模式 (Adapter Pattern)**: `data_adapter.py` 将 CSV 数据适配为 hikyuu Indicator
4. **工厂模式 (Factory Pattern)**: 通过工厂函数创建组件实例（如 `SG_ERP()`, `EV_ERP()`）

---

## 📦 核心模块详解

### 1. 数据适配层 (`core/data_adapter.py`)

#### 1.1 模块职责

将外部 CSV/Parquet 文件中的指标数据转换为 hikyuu 框架可用的 `Indicator` 对象。

#### 1.2 关键函数解析

##### `_parse_datetime(dt) -> Datetime`

```python
def _parse_datetime(dt) -> 'Datetime':
    """将各种日期格式转换为 hikyuu Datetime"""
    if isinstance(dt, Datetime):
        return dt
    if isinstance(dt, pd.Timestamp):
        return Datetime(dt.strftime('%Y%m%d'))
    if isinstance(dt, str):
        # 支持 '2020-01-01' 或 '20200101' 格式
        dt_clean = dt.replace('-', '').replace('/', '')[:8]
        return Datetime(dt_clean)
    if hasattr(dt, 'strftime'):
        return Datetime(dt.strftime('%Y%m%d'))
    raise ValueError(f"Unsupported datetime format: {type(dt)}")
```

**功能说明**:
- **多格式支持**: 处理 hikyuu `Datetime`、pandas `Timestamp`、字符串等多种日期格式
- **格式统一**: 统一转换为 hikyuu 的 `Datetime` 格式（YYYYMMDD）
- **容错处理**: 自动清理分隔符（`-`、`/`），提取前 8 位数字

**使用场景**: 所有需要日期转换的地方都会调用此函数，确保日期格式统一。

---

##### `df_to_indicator(df, col_name, date_col, fill_method) -> Indicator`

```python
def df_to_indicator(
    df: pd.DataFrame,
    col_name: str,
    date_col: Optional[str] = None,
    fill_method: str = 'ffill'
) -> 'Indicator':
    """将 DataFrame 的指定列转换为 hikyuu Indicator"""
    # 提取数据
    if date_col is not None:
        dates = df[date_col]
        values = df[col_name].values
    else:
        dates = df.index
        values = df[col_name].values
    
    # 处理缺失值
    values = pd.Series(values)
    if fill_method == 'ffill':
        values = values.ffill()  # 前向填充
    elif fill_method == 'bfill':
        values = values.bfill()  # 后向填充
    values = values.values
    
    # 转换日期
    datetime_list = DatetimeList([_parse_datetime(d) for d in dates])
    
    # 创建 Indicator
    return PRICELIST(values, align_dates=datetime_list)
```

**功能说明**:
- **数据提取**: 从 DataFrame 中提取指定列和日期信息
- **缺失值处理**: 支持前向填充（ffill）和后向填充（bfill）
- **日期转换**: 将所有日期转换为 hikyuu `DatetimeList`
- **Indicator 创建**: 使用 `PRICELIST` 创建 hikyuu Indicator 对象

**关键设计**:
- `date_col=None` 时使用 DataFrame 的 index 作为日期
- `fill_method` 参数控制缺失值处理策略
- `PRICELIST` 是 hikyuu 提供的价格序列类型，支持日期对齐

---

##### `load_indicator_from_file(file_path, col_name, **kwargs) -> Indicator`

```python
def load_indicator_from_file(
    file_path: str,
    col_name: str,
    **kwargs
) -> 'Indicator':
    """从文件加载指标（支持 CSV 和 Parquet）"""
    ext = Path(file_path).suffix.lower()
    
    if ext == '.csv':
        df = pd.read_csv(file_path, index_col=0, parse_dates=True)
    elif ext in ('.parquet', '.pq'):
        df = pd.read_parquet(file_path)
        if not isinstance(df.index, pd.DatetimeIndex):
            # 尝试找日期列
            date_cols = [c for c in df.columns if 'date' in c.lower()]
            if date_cols:
                # 显式转换为 DatetimeIndex
                df = df.set_index(pd.to_datetime(df[date_cols[0]]))
            else:
                # 尝试将现有索引转换为 DatetimeIndex
                try:
                    df.index = pd.to_datetime(df.index)
                except (ValueError, TypeError):
                    pass
    else:
        raise ValueError(f"Unsupported file format: {ext}")
    
    return df_to_indicator(df, col_name, **kwargs)
```

**功能说明**:
- **多格式支持**: 支持 CSV 和 Parquet 两种文件格式
- **索引处理**: 确保索引为 `DatetimeIndex`，这是关键修复点
- **自动识别**: 自动识别日期列（包含 'date' 关键字的列）

**关键修复**:
- **Parquet 索引转换**: 显式使用 `pd.to_datetime()` 转换索引，避免后续 `_parse_datetime` 报错
- **容错处理**: 如果转换失败，保持原索引，由 `_parse_datetime` 处理

---

##### `IndicatorLoader` 类

```python
class IndicatorLoader:
    """指标加载器：管理多个指标文件的加载和缓存"""
    
    def __init__(self, base_dir: str = 'data'):
        self.base_dir = Path(base_dir)
        self._cache: Dict[str, 'Indicator'] = {}  # Indicator 缓存
        self._df_cache: Dict[str, pd.DataFrame] = {}  # DataFrame 缓存
    
    def load(self, file_path: str, col_name: str, use_cache: bool = True, **kwargs):
        """加载指标"""
        # 构建缓存键，包含所有影响结果的参数
        fill_method = kwargs.get('fill_method', 'ffill')
        date_col = kwargs.get('date_col', '__index__')
        cache_key = f"{file_path}::{col_name}::fill={fill_method}::date_col={date_col}"
        
        if use_cache and cache_key in self._cache:
            return self._cache[cache_key]
        
        # ... 加载逻辑 ...
        
        if use_cache:
            self._cache[cache_key] = indicator
        
        return indicator
```

**功能说明**:
- **双层缓存**: 
  - `_df_cache`: 缓存原始 DataFrame（避免重复读取文件）
  - `_cache`: 缓存转换后的 Indicator（避免重复转换）
- **智能缓存键**: 包含 `fill_method` 和 `date_col` 参数，确保不同参数组合使用独立缓存

**关键修复**:
- **缓存键优化**: 将 `fill_method` 和 `date_col` 纳入缓存键，避免参数不同时复用错误结果

**使用示例**:
```python
loader = IndicatorLoader('data')
erp = loader.load('monthly/valuation.csv', 'HS300_ERP')  # 第一次：读取文件
erp2 = loader.load('monthly/valuation.csv', 'HS300_ERP')  # 第二次：使用缓存
```

---

### 2. 策略核心 (`strategies/timing_strategy.py`)

#### 2.1 模块职责

整合所有组件（EV/CN/SG/ST/MM），实现完整的择时策略逻辑和回测引擎。

#### 2.2 数据结构

##### `TradeRecord` 数据类

```python
@dataclass
class TradeRecord:
    """交易记录"""
    date: datetime
    action: str  # 'BUY' 或 'SELL'
    price: float
    position: float  # 仓位比例
    trigger: str  # 触发来源：'SG', 'ST', 'TP', 'CN', 'EV'
    indicator_values: Dict[str, float] = field(default_factory=dict)
```

**字段说明**:
- `date`: 交易日期
- `action`: 交易动作（买入/卖出）
- `price`: 交易价格
- `position`: 仓位比例（0.0-1.0）
- `trigger`: 触发来源，用于归因分析
- `indicator_values`: 交易时的指标值快照，便于后续分析

**设计意图**: 记录完整的交易信息，支持归因分析和策略优化。

---

##### `BacktestResult` 数据类

```python
@dataclass
class BacktestResult:
    """回测结果"""
    trades: List[TradeRecord]  # 所有交易记录
    equity_curve: pd.Series  # 权益曲线
    benchmark: pd.Series  # 基准曲线
    
    # 绩效指标
    total_return: float = 0.0  # 总收益率（%）
    annual_return: float = 0.0  # 年化收益率（%）
    volatility: float = 0.0  # 波动率
    sharpe_ratio: float = 0.0  # Sharpe 比率
    max_drawdown: float = 0.0  # 最大回撤（%）
    win_rate: float = 0.0  # 胜率
    total_trades: int = 0  # 总交易次数
    
    # 归因
    trigger_counts: Dict[str, int] = field(default_factory=dict)  # 触发来源统计
```

**字段说明**:
- `trades`: 所有交易记录列表，便于详细分析
- `equity_curve`: 每日权益值，用于绘制权益曲线
- `benchmark`: 基准权益曲线（通常是买入持有）
- `trigger_counts`: 统计各触发来源的交易次数（如 {'SG': 10, 'ST': 2}）

**设计意图**: 提供完整的回测结果，支持绩效分析和归因分析。

---

#### 2.3 核心类：`TimingStrategy`

##### 初始化方法

```python
def __init__(
    self,
    name: str = 'TimingStrategy',
    environment=None,      # EV 组件
    condition=None,        # CN 组件
    signal=None,           # SG 组件
    stoploss=None,         # ST 组件
    take_profit=None,      # TP 组件
    money_manager=None     # MM 组件
):
    self.name = name
    self.environment = environment
    self.condition = condition
    self.signal = signal
    self.stoploss = stoploss
    self.take_profit = take_profit
    self.money_manager = money_manager or MM_Fixed(1.0)  # 默认满仓
    
    # 状态
    self._position = 0.0  # 当前仓位
    self._trades: List[TradeRecord] = []  # 交易记录
```

**设计说明**:
- **组件可选**: 所有组件都是可选的，策略可以只使用部分组件
- **默认资金管理**: 如果没有指定 MM，默认使用满仓（1.0）
- **状态管理**: `_position` 记录当前仓位，`_trades` 记录所有交易

---

##### `should_buy(date) -> Tuple[bool, str]`

```python
def should_buy(self, date) -> Tuple[bool, str]:
    """判断是否应该买入"""
    # 检查环境
    if self.environment is not None:
        if not self.environment.is_valid(date):
            return False, 'EV_BLOCKED'  # 环境不允许交易
    
    # 检查条件
    if self.condition is not None:
        if not self.condition.is_valid(date):
            return False, 'CN_BLOCKED'  # 条件不满足
    
    # 检查信号
    if self.signal is not None:
        if self.signal.should_buy(date):
            return True, 'SG'  # 信号触发买入
    
    return False, ''
```

**逻辑流程**:
1. **环境检查** (EV): 如果环境不允许，直接返回 `False`
2. **条件检查** (CN): 如果条件不满足，直接返回 `False`
3. **信号检查** (SG): 如果信号触发，返回 `True, 'SG'`

**设计特点**:
- **分层过滤**: EV → CN → SG，逐层过滤
- **返回触发来源**: 便于归因分析
- **短路逻辑**: 任何一层阻止，立即返回

---

##### `should_sell(date) -> Tuple[bool, str]`

```python
def should_sell(self, date) -> Tuple[bool, str]:
    """判断是否应该卖出"""
    # 检查止损
    if self.stoploss is not None:
        if self.stoploss.should_stop(date):
            return True, 'ST'  # 止损触发
    
    # 检查止盈
    if self.take_profit is not None:
        if self.take_profit.should_take_profit(date):
            return True, 'TP'  # 止盈触发
    
    # 检查环境（环境变差时卖出）
    if self.environment is not None:
        if not self.environment.is_valid(date):
            return True, 'EV'  # 环境变差，卖出
    
    # 检查条件（条件不满足时卖出）
    if self.condition is not None:
        if not self.condition.is_valid(date):
            return True, 'CN'  # 条件不满足，卖出
    
    # 检查信号
    if self.signal is not None:
        if self.signal.should_sell(date):
            return True, 'SG'  # 信号触发卖出
    
    return False, ''
```

**逻辑流程**:
1. **止损检查** (ST): 最高优先级，保护资金
2. **止盈检查** (TP): 锁定利润
3. **环境检查** (EV): 环境变差时卖出
4. **条件检查** (CN): 条件不满足时卖出
5. **信号检查** (SG): 信号触发卖出

**设计特点**:
- **优先级明确**: ST/TP 优先于 EV/CN/SG
- **出场解耦**: 出场逻辑独立于入场逻辑
- **多重保护**: 多个组件都可以触发卖出

---

##### `run_backtest()` - 核心回测引擎

```python
def run_backtest(
    model: BaseMLModel,
    transformer: Optional[FeatureTransformer],
    feature_data: pd.DataFrame,
    price_data: pd.DataFrame,
    backtest_config: Dict[str, Any],
    model_metadata: Optional[Dict[str, Any]] = None,  # 新增：模型元数据
) -> BacktestResult:
    """运行回测（带特征一致性检查）

    v2.1.0 新增：Transformer 一致性校验
    - 检查模型元数据中是否表明训练时使用了 transformer
    - 如果训练使用了 transformer 但回测时未加载，则报错或警告
    - 防止训练和推理使用不同特征分布
    """
    """运行回测"""
    # 筛选日期范围
    data = price_data.copy()
    data = data[data.index >= start_date]
    if end_date:
        data = data[data.index <= end_date]
    
    # 初始化
    self._position = 0.0
    self._trades = []
    cash = initial_capital
    holdings = 0  # 使用整数持仓
    equity_curve = []
    trigger_counts = {'SG': 0, 'ST': 0, 'TP': 0, 'EV': 0, 'CN': 0}
    
    # 检测是否使用多阈值仓位管理
    use_progressive_positioning = (
        hasattr(self.money_manager, 'thresholds') and 
        hasattr(self.money_manager, 'positions')
    )
    
    # 调仓周期追踪（防止同一周期重复调仓）
    last_rebalance_period = None
    
    # 逐日回测
    for date, row in data.iterrows():
        price = row['close']
        
        # 判断是否需要调仓
        should_rebalance = False
        if rebalance_freq == 'daily':
            should_rebalance = True
        elif rebalance_freq == 'weekly':
            # 周五调仓
            if date.weekday() == 4:  # Friday
                week_key = (date.year, date.isocalendar()[1])
                if week_key != last_rebalance_period:
                    should_rebalance = True
                    last_rebalance_period = week_key
        elif rebalance_freq == 'monthly':
            # 月末调仓
            month_key = (date.year, date.month)
            if month_key != last_rebalance_period:
                # 检查是否是月末最后一个交易日
                next_idx = data.index.get_loc(date) + 1
                if next_idx >= len(data) or data.index[next_idx].month != date.month:
                    should_rebalance = True
                    last_rebalance_period = month_key
        
        # 多阈值渐进式仓位管理逻辑
        if use_progressive_positioning and should_rebalance:
            target_position_ratio = self.get_position_ratio(date)
            
            if target_position_ratio is None or np.isnan(target_position_ratio):
                equity = cash + holdings * price
                equity_curve.append({'date': date, 'equity': equity})
                continue
            
            equity_before = cash + holdings * price
            current_size = holdings
            
            # 计算目标持仓数量（使用整数）
            target_value = equity_before * target_position_ratio
            target_size = int(target_value / price)
            
            size_diff = target_size - current_size
            
            if size_diff > 0:  # 需要买入
                buy_size = size_diff
                buy_value = buy_size * price
                required_cash = buy_value * (1 + commission)
                
                if required_cash <= cash:
                    actual_buy_value = buy_value
                    actual_commission = buy_value * commission
                    holdings += buy_size
                    cash = cash - actual_buy_value - actual_commission
                else:
                    # 现金不足，买入能买的最大数量
                    max_buy_value = cash / (1 + commission)
                    max_buy_size = int(max_buy_value / price)
                    if max_buy_size > 0:
                        actual_buy_value = max_buy_size * price
                        actual_commission = actual_buy_value * commission
                        holdings += max_buy_size
                        cash = cash - actual_buy_value - actual_commission
                
                # 记录交易
                trade = TradeRecord(date=date, action='REBALANCE', ...)
                self._trades.append(trade)
                
            elif size_diff < 0:  # 需要卖出
                sell_size = abs(size_diff)
                actual_sell_size = min(sell_size, holdings)  # 保护：不能卖超过持仓
                sell_value = actual_sell_size * price
                actual_sell_value = sell_value * (1 - commission)
                
                holdings -= actual_sell_size
                cash += actual_sell_value
                
                # 记录交易
                trade = TradeRecord(date=date, action='REBALANCE', ...)
                self._trades.append(trade)
            
            self._position = target_position_ratio
        
        # 二元信号模式（原有逻辑）
        elif not use_progressive_positioning:
            if self._position == 0:
                # 无持仓，检查买入信号
                should_buy, trigger = self.should_buy(date)
                if should_buy:
                    # 计算交易前的权益
                    equity_before = cash + holdings * price
                    
                    # 计算仓位
                    position_ratio = self.get_position_ratio(date)
                    
                    # 计算目标买入金额
                    target_buy_value = equity_before * position_ratio
                    # 总支出 = 买入金额 + 佣金 = buy_value * (1 + commission)
                    # 确保总支出不超过可用现金
                    max_buy_value = cash / (1 + commission)
                    actual_buy_value = min(target_buy_value, max_buy_value)
                    actual_commission = actual_buy_value * commission
                    
                    # 买入（使用整数持仓）
                    holdings = int(actual_buy_value / price)
                    cash = cash - actual_buy_value - actual_commission
                    self._position = position_ratio
                    
                    # 记录交易
                    trade = TradeRecord(...)
                    self._trades.append(trade)
                    trigger_counts[trigger] = trigger_counts.get(trigger, 0) + 1
            else:
                # 有持仓，检查卖出信号
                should_sell, trigger = self.should_sell(date)
                if should_sell:
                    # 卖出
                    sell_value = holdings * price
                    cash = cash + sell_value * (1 - commission)
                    holdings = 0
                    self._position = 0.0
                    
                    # 记录交易
                    trade = TradeRecord(...)
                    self._trades.append(trade)
                    trigger_counts[trigger] = trigger_counts.get(trigger, 0) + 1
        
        # 交易后计算并记录当日权益（确保最后一天交易也被记录）
        equity = cash + holdings * price
        equity_curve.append({'date': date, 'equity': equity})
    
    # 转换为 DataFrame
    equity_df = pd.DataFrame(equity_curve).set_index('date')['equity']
    
    # 计算绩效指标
    total_return = (equity_df.iloc[-1] / initial_capital - 1) * 100
    # ... 其他指标计算 ...
    
    return BacktestResult(...)
```

**关键逻辑解析**:

1. **调仓频率控制**（v1.2.0 新增）:
   ```python
   # 周度调仓：周五执行
   if rebalance_freq == 'weekly':
       if date.weekday() == 4:  # Friday
           week_key = (date.year, date.isocalendar()[1])
           if week_key != last_rebalance_period:
               should_rebalance = True
               last_rebalance_period = week_key
   
   # 月度调仓：月末最后一个交易日执行
   elif rebalance_freq == 'monthly':
       month_key = (date.year, date.month)
       if month_key != last_rebalance_period:
           next_idx = data.index.get_loc(date) + 1
           if next_idx >= len(data) or data.index[next_idx].month != date.month:
               should_rebalance = True
               last_rebalance_period = month_key
   ```
   - **周度调仓**: 使用 `weekday() == 4` 判断周五
   - **月度调仓**: 使用 `last_rebalance_period` 防止同一月份重复调仓
   - **关键修复**: 使用 `(year, week)` 或 `(year, month)` 作为周期标识，避免重复调仓

2. **日期筛选**:
   ```python
   data = data[data.index >= start_date]
   if end_date:
       data = data[data.index <= end_date]
   ```
   - 使用 pandas 的布尔索引筛选日期范围
   - 确保只回测指定时间段的数据

2. **状态初始化**:
   ```python
   cash = initial_capital  # 现金
   holdings = 0.0  # 持仓数量
   equity_curve = []  # 权益曲线
   ```
   - `cash`: 可用现金
   - `holdings`: 持仓数量（股数）
   - `equity_curve`: 每日权益值列表

3. **买入逻辑**（关键修复）:
   ```python
   # 计算目标买入金额
   target_buy_value = equity_before * position_ratio
   # 总支出 = 买入金额 + 佣金 = buy_value * (1 + commission)
   # 确保总支出不超过可用现金
   max_buy_value = cash / (1 + commission)
   actual_buy_value = min(target_buy_value, max_buy_value)
   actual_commission = actual_buy_value * commission
   ```
   - **修复前**: 先计算买入金额，再扣除佣金，导致实际仓位低于目标
   - **修复后**: 先计算目标金额，再考虑佣金限制，确保实际仓位接近目标
   - **公式推导**:
     - 总支出 = 买入金额 + 佣金 = `buy_value * (1 + commission)`
     - 最大买入金额 = `cash / (1 + commission)`
     - 实际买入金额 = `min(目标金额, 最大金额)`

4. **权益记录顺序**（关键修复）:
   ```python
   # 先处理交易
   if should_buy:
       # ... 买入逻辑 ...
   
   # 交易后计算并记录当日权益（确保最后一天交易也被记录）
   equity = cash + holdings * price
   equity_curve.append({'date': date, 'equity': equity})
   ```
   - **修复前**: 先记录权益，再处理交易，导致最后一天交易未反映在权益曲线中
   - **修复后**: 先处理交易，再记录权益，确保所有交易都被记录

5. **绩效指标计算**:
   ```python
   total_return = (equity_df.iloc[-1] / initial_capital - 1) * 100
   years = (equity_df.index[-1] - equity_df.index[0]).days / 365.25
   annual_return = ((equity_df.iloc[-1] / initial_capital) ** (1/years) - 1) * 100
   ```
   - 总收益率: `(最终权益 / 初始资金 - 1) * 100`
   - 年化收益率: `(最终权益 / 初始资金) ^ (1/年数) - 1`

---

### 3. 信号组件 (`components/signals/sg_indicator.py`)

#### 3.1 核心类：`IndicatorSignal`

##### 初始化方法

```python
def __init__(
    self,
    indicator_file: str,
    column: str,
    buy_threshold: float,
    sell_threshold: float,
    signal_type: str = 'contrarian',
    name: str = 'SG_Indicator'
):
    if HAS_HIKYUU:
        super().__init__(name)  # 继承 hikyuu SignalBase
    
    self.indicator_file = indicator_file
    self.column = column
    self.buy_threshold = buy_threshold
    self.sell_threshold = sell_threshold
    self.signal_type = signal_type  # 'contrarian' 或 'momentum'
    self._name = name
    
    # 加载指标数据
    self._indicator_data: Optional[pd.Series] = None
    self._load_indicator()
    
    # 信号缓存
    self._buy_signals: Dict[str, bool] = {}
    self._sell_signals: Dict[str, bool] = {}
```

**设计说明**:
- **继承 hikyuu 基类**: 如果 hikyuu 可用，继承 `SignalBase`
- **信号类型**: 
  - `contrarian`（逆势）: 指标低时买入，高时卖出
  - `momentum`（动量）: 指标高时买入，低时卖出
- **数据预加载**: 初始化时加载指标数据，避免重复读取文件
- **信号缓存**: 缓存已计算的信号，提高性能

---

##### `_load_indicator()`

```python
def _load_indicator(self):
    """加载指标数据"""
    if not Path(self.indicator_file).exists():
        raise FileNotFoundError(f"Indicator file not found: {self.indicator_file}")
    
    df = pd.read_csv(self.indicator_file, index_col=0, parse_dates=True)
    
    if self.column not in df.columns:
        raise ValueError(f"Column '{self.column}' not found. "
                       f"Available: {list(df.columns)}")
    
    self._indicator_data = df[self.column].ffill()  # 前向填充缺失值
```

**功能说明**:
- **文件检查**: 确保文件存在
- **列检查**: 确保指定列存在，提供友好的错误信息
- **缺失值处理**: 使用 `ffill()` 前向填充，确保数据连续性

---

##### `_get_indicator_value(date) -> Optional[float]`

```python
def _get_indicator_value(self, date) -> Optional[float]:
    """获取指定日期的指标值"""
    if self._indicator_data is None:
        return None
    
    # 转换日期格式
    if HAS_HIKYUU and isinstance(date, Datetime):
        dt_str = str(date)[:8]  # YYYYMMDD
        target_date = pd.Timestamp(dt_str)
    else:
        target_date = pd.Timestamp(date)
    
    # 找到最近的可用值（使用 <= 目标日期的最新值）
    valid_dates = self._indicator_data.index[self._indicator_data.index <= target_date]
    if len(valid_dates) == 0:
        return None
    
    return self._indicator_data.loc[valid_dates[-1]]
```

**功能说明**:
- **日期格式转换**: 支持 hikyuu `Datetime` 和普通日期格式
- **最近值查找**: 使用 `<= target_date` 查找最近的可用值
- **前向填充语义**: 如果目标日期没有数据，使用之前的最新值

**设计意图**: 指标数据通常是低频的（如月度、周度），需要对齐到日度价格数据。

---

##### `should_buy(date) -> bool`

```python
def should_buy(self, date) -> bool:
    """判断是否应该买入"""
    value = self._get_indicator_value(date)
    
    if value is None or np.isnan(value):
        return False
    
    if self.signal_type == 'contrarian':
        # 逆势：指标低于阈值时买入
        return value < self.buy_threshold
    else:
        # 动量：指标高于阈值时买入
        return value > self.buy_threshold
```

**逻辑说明**:
- **逆势策略** (`contrarian`): 指标低时买入（如 MA50 占比低时买入）
- **动量策略** (`momentum`): 指标高时买入（如 ERP 高时买入）

**示例**:
```python
# ERP 动量策略：ERP > 3% 时买入
sg = SG_ERP(buy_threshold=0.03, signal_type='momentum')
sg.should_buy('2020-03-20')  # 如果 ERP > 3%，返回 True

# MA50 逆势策略：MA50 占比 < 15% 时买入
sg = SG_MA50(buy_threshold=0.15, signal_type='contrarian')
sg.should_buy('2020-03-20')  # 如果 MA50 < 15%，返回 True
```

---

##### `_calculate(kdata)` - hikyuu 钩子方法

```python
def _calculate(self, kdata):
    """hikyuu 回调：计算信号"""
    if not HAS_HIKYUU or kdata is None:
        return
    
    total = kdata.size()
    
    # 遍历每个 K 线，判断买卖信号
    for i in range(total):
        k = kdata[i]
        if self.should_buy(k.datetime):
            self._addBuySignal(k.datetime)  # hikyuu 方法：添加买入信号
        if self.should_sell(k.datetime):
            self._addSellSignal(k.datetime)  # hikyuu 方法：添加卖出信号
```

**功能说明**:
- **hikyuu 集成**: 这是 hikyuu 框架要求的钩子方法
- **遍历 K 线**: 遍历所有 K 线数据，判断每个日期的信号
- **添加信号**: 使用 hikyuu 的 `_addBuySignal()` 和 `_addSellSignal()` 方法

**调用时机**: 当策略在 hikyuu System 中运行时，hikyuu 框架会调用此方法。

---

##### `_clone()` - hikyuu 钩子方法

```python
def _clone(self):
    """hikyuu 回调：克隆对象"""
    p = IndicatorSignal(
        indicator_file=self.indicator_file,
        column=self.column,
        buy_threshold=self.buy_threshold,
        sell_threshold=self.sell_threshold,
        signal_type=self.signal_type,
        name=self._name
    )
    return p
```

**功能说明**:
- **深拷贝**: 创建新的实例，避免状态共享
- **hikyuu 要求**: hikyuu 框架要求所有组件实现 `_clone()` 方法

**使用场景**: hikyuu 在创建策略副本时会调用此方法。

---

### 4. 止损/止盈组件 (`components/stoploss/st_indicator.py`)

#### 4.1 `IndicatorStoploss` 类

##### `getPrice(datetime, price)` - hikyuu 钩子方法

```python
def getPrice(self, datetime, price):
    """
    hikyuu 回调：获取止损价格
    
    Returns
    -------
    float
        止损价格，如果不需要止损则返回 constant.null_price
    """
    # 如果应该止损，直接返回买入价格（立即止损）
    # 避免遍历 KData，直接使用传入的 price 参数
    if self.should_stop(datetime):
        return price
    
    # 不需要止损，返回 null_price
    if HAS_HIKYUU:
        try:
            from hikyuu import constant
            return constant.null_price
        except ImportError:
            pass
    
    # 降级处理：返回一个很大的负数表示无止损
    return -1e10
```

**功能说明**:
- **性能优化**: 直接使用传入的 `price` 参数，避免遍历 KData
- **立即止损**: 如果应该止损，返回当前价格，触发立即卖出
- **无止损**: 返回 `constant.null_price` 表示不需要止损

**设计意图**: 
- 对于基于指标的止损，不需要计算具体的止损价格
- 只需要判断是否应该止损，如果应该，立即以当前价格卖出

---

#### 4.2 `IndicatorTakeProfit` 类

##### `getGoal(datetime, price)` - hikyuu 钩子方法

```python
def getGoal(self, datetime, price):
    """
    hikyuu 回调：获取止盈目标价格
    
    hikyuu 语义（重要）：
    - 返回 constant.null_price: 未限定目标，继续持有
    - 返回 0.0: 触发止盈信号，需要卖出（这是信号层面的"卖出"指令，不是以 0 价格卖出）
    - 返回其他正数价格: 目标价格（当价格达到此目标时卖出）
    
    注意：返回 0.0 时，hikyuu 框架会以当前市场价格执行卖出，不会以 0 价格成交。
    这是 hikyuu 的设计：0 作为特殊信号值表示"立即卖出"，而非实际成交价格。
    """
    # 如果应该止盈，返回 0.0 表示触发卖出信号
    if self.should_take_profit(datetime):
        return 0.0
    
    # 不需要止盈，返回 null_price 表示未限定目标
    if HAS_HIKYUU:
        try:
            from hikyuu import constant
            return constant.null_price
        except ImportError:
            pass
    
    # 降级处理：返回一个很大的数表示无止盈目标
    return 1e10
```

**关键语义说明**:
- **`0.0` 的含义**: 在 hikyuu 中，`0.0` 表示"触发卖出信号"，不是"以 0 价格卖出"
- **实际执行**: hikyuu 框架会将 `0.0` 解释为"立即卖出"，以当前市场价格执行
- **`null_price`**: 表示"未限定目标"，继续持有

**设计意图**: 
- 对于基于指标的止盈，不需要计算具体的止盈价格
- 只需要判断是否应该止盈，如果应该，返回 `0.0` 触发卖出

---

### 5. 组合信号组件 (`components/signals/sg_composite.py`)

#### 4.1 `CompositeSignal` 类

组合信号组件支持将多个信号组件组合，实现 AND/OR 逻辑。

##### 初始化方法

```python
def __init__(
    self,
    signals: List,
    logic: str = 'AND',
    name: str = 'SG_Composite'
):
    self.signals = signals  # 子信号列表
    self.logic = logic.upper()  # 'AND' 或 'OR'
    self._name = name
```

**功能说明**:
- **信号列表**: 可以包含任意数量的子信号组件
- **组合逻辑**: AND（所有信号满足）或 OR（任一信号满足）

---

##### `should_buy(date) -> bool`

```python
def should_buy(self, date) -> bool:
    """判断是否应该买入"""
    results = [sg.should_buy(date) for sg in self.signals]
    
    if self.logic == 'AND':
        return all(results)  # 所有信号都满足
    else:  # OR
        return any(results)  # 任一信号满足
```

**逻辑说明**:
- **AND 逻辑**: 使用 `all()` 函数，所有子信号都返回 `True` 时才返回 `True`
- **OR 逻辑**: 使用 `any()` 函数，任一子信号返回 `True` 时就返回 `True`
- **列表推导**: 使用列表推导式收集所有子信号的结果

**使用示例**:
```python
# AND 组合：ERP 和 MA50 都满足时才买入
sg = SG_And(
    SG_ERP(buy_threshold=0.03),
    SG_MA50(buy_threshold=0.15)
)
sg.should_buy('2020-03-20')  # 只有两个信号都满足时才返回 True

# OR 组合：ERP 或 MA50 任一满足就买入
sg = SG_Or(
    SG_ERP(buy_threshold=0.03),
    SG_MA50(buy_threshold=0.15)
)
sg.should_buy('2020-03-20')  # 任一信号满足就返回 True
```

---

##### `_calculate(kdata)` - hikyuu 钩子方法

```python
def _calculate(self, kdata):
    """hikyuu 回调：计算组合信号"""
    # 先计算所有子信号
    for sg in self.signals:
        if hasattr(sg, '_calculate'):
            sg._calculate(kdata)  # 递归计算子信号
    
    # 从 KData 获取所有日期
    if not HAS_HIKYUU or kdata is None:
        return
    
    total = kdata.size()
    
    # 遍历每个 K 线，判断组合买卖信号
    for i in range(total):
        k = kdata[i]
        if self.should_buy(k.datetime):
            self._addBuySignal(k.datetime)
        if self.should_sell(k.datetime):
            self._addSellSignal(k.datetime)
```

**功能说明**:
- **递归计算**: 先调用所有子信号的 `_calculate()` 方法
- **组合判断**: 根据 `logic` 参数（AND/OR）组合子信号结果
- **添加信号**: 使用 hikyuu 的 `_addBuySignal()` 和 `_addSellSignal()` 方法

**设计意图**: 
- 支持多指标联合择时
- 实现更复杂的策略逻辑
- 保持与 hikyuu 框架的兼容性

---

##### `_clone()` - hikyuu 钩子方法

```python
def _clone(self):
    """hikyuu 回调：克隆对象"""
    cloned_signals = [sg._clone() for sg in self.signals]  # 递归克隆子信号
    p = CompositeSignal(
        signals=cloned_signals,
        logic=self.logic,
        name=self._name
    )
    return p
```

**功能说明**:
- **递归克隆**: 克隆所有子信号，确保完全独立
- **保持逻辑**: 保持组合逻辑不变

---

### 6. 资金管理组件 (`components/money_managers/mm_position.py`)

#### 5.1 `MultiThresholdMM` 类

这是用于多阈值渐进式仓位管理的核心组件。

##### 初始化方法

```python
class MultiThresholdMM(MoneyManagerBase):
    def __init__(
        self,
        indicator_file: str,
        column: str,
        thresholds: list,
        positions: list,
        signal_type: str = 'momentum',
        name: str = 'MM_MultiThreshold'
    ):
        if HAS_HIKYUU:
            super().__init__(name)
        
        self.indicator_file = indicator_file
        self.column = column
        self.thresholds = sorted(thresholds, reverse=True)  # 确保降序
        self.positions = positions
        self.signal_type = signal_type  # 'momentum' 或 'contrarian'
        self._name = name
        
        # 验证参数
        if len(positions) != len(thresholds) + 1:
            raise ValueError(
                f"positions 长度必须等于 thresholds 长度 + 1. "
                f"Got {len(positions)} positions for {len(thresholds)} thresholds"
            )
        
        # 加载指标数据
        self._indicator_data: Optional[pd.Series] = None
        self._load_indicator()
```

**参数说明**：
- `thresholds`: 阈值列表，会自动排序为降序（如 `[1.0, 0.0, -1.0]`）
- `positions`: 仓位列表，长度必须等于 `len(thresholds) + 1`
- `signal_type`: 
  - `'momentum'`: 指标高→仓位高（如 ERP）
  - `'contrarian'`: 指标高→仓位低（如 PCR）

**阈值与仓位映射示例**：

| thresholds | positions | 指标值 > 1.0 | 0~1.0 | -1~0 | < -1.0 |
|------------|-----------|-------------|-------|------|--------|
| [1.0, 0.0, -1.0] | [0.8, 0.6, 0.4, 0.2] | 0.8 | 0.6 | 0.4 | 0.2 |

---

##### `get_position_ratio(date) -> float`

```python
def get_position_ratio(self, date) -> float:
    """根据指标值获取目标仓位比例"""
    indicator_value = self._get_indicator_value(date)
    
    if indicator_value is None or np.isnan(indicator_value):
        # 无数据时返回中间仓位
        return self.positions[len(self.positions) // 2]
    
    thresholds = list(self.thresholds)
    positions = list(self.positions)
    
    # contrarian 模式：反转仓位列表
    if self.signal_type == 'contrarian':
        positions = positions[::-1]
    
    # 遍历阈值，找到对应仓位
    for i, threshold in enumerate(thresholds):
        if indicator_value > threshold:
            return positions[i]
    
    return positions[-1]
```

**逻辑说明**：
- **momentum 模式**: 指标值越高，仓位越高
- **contrarian 模式**: 指标值越高，仓位越低（通过反转 positions 实现）
- **无数据处理**: 返回中间仓位，保持保守策略

**示例计算**：
```python
# thresholds = [1.0, 0.0, -1.0], positions = [0.8, 0.6, 0.4, 0.2]
# signal_type = 'contrarian' 时，positions 反转为 [0.2, 0.4, 0.6, 0.8]

# 指标值 = 1.5 (> 1.0) → 返回 positions[0] = 0.2
# 指标值 = 0.5 (0~1.0) → 返回 positions[1] = 0.4
# 指标值 = -0.5 (-1~0) → 返回 positions[2] = 0.6
# 指标值 = -1.5 (< -1.0) → 返回 positions[3] = 0.8
```

---

#### 5.2 `FixedPositionMM` 类

##### `_getBuyNumber(datetime, stock, price, risk, part_from)` - hikyuu 钩子方法

```python
def _getBuyNumber(self, datetime, stock, price, risk, part_from):
    """
    hikyuu 回调：获取应该买入的数量
    
    Parameters
    ----------
    datetime : Datetime
        买入日期
    stock : Stock
        买入股票
    price : float
        买入价格
    risk : float
        每股风险金额（当前价格 - 止损价格），由止损策略决定
    part_from : SystemPart
        信号来源
    
    Returns
    -------
    float
        应该买入的数量
    """
    if not HAS_HIKYUU:
        return 0
    
    # 通过 TradeManager 获取可用现金
    if hasattr(self, 'tm') and self.tm is not None:
        cash = self.tm.cash(datetime)
    else:
        # 降级处理：无法获取现金时返回 0
        return 0
    
    # 根据仓位比例计算买入金额
    buy_value = cash * self.position_ratio
    # 计算买入数量
    return buy_value / price if price > 0 else 0
```

**功能说明**:
- **获取现金**: 通过 `self.tm.cash(datetime)` 获取可用现金
- **计算买入金额**: `买入金额 = 可用现金 * 仓位比例`
- **计算买入数量**: `买入数量 = 买入金额 / 买入价格`

**关键修复**:
- **语义澄清**: `risk` 参数不是可用现金，而是每股风险金额
- **正确获取现金**: 使用 `self.tm.cash(datetime)` 获取可用现金

**设计意图**: 
- 固定仓位策略：始终使用固定比例的资金
- 简单直接：适合快速策略验证

---

### 7. 绩效指标计算详解

#### 6.1 总收益率

```python
total_return = (equity_df.iloc[-1] / initial_capital - 1) * 100
```

**公式**: `总收益率 = (最终权益 / 初始资金 - 1) * 100%`

**说明**: 
- `equity_df.iloc[-1]`: 权益曲线的最后一个值（最终权益）
- `initial_capital`: 初始资金
- 结果以百分比表示

---

#### 6.2 年化收益率

```python
years = (equity_df.index[-1] - equity_df.index[0]).days / 365.25
annual_return = ((equity_df.iloc[-1] / initial_capital) ** (1/years) - 1) * 100 if years > 0 else 0
```

**公式**: `年化收益率 = (最终权益 / 初始资金) ^ (1/年数) - 1`

**说明**:
- `years`: 回测年数（使用 365.25 天/年，考虑闰年）
- 复利计算：`(1 + 总收益率) ^ (1/年数) - 1`
- 结果以百分比表示

**示例**:
- 总收益率 50%，回测 2 年：`(1.5 ^ 0.5 - 1) * 100% ≈ 22.47%`
- 总收益率 100%，回测 1 年：`(2.0 ^ 1.0 - 1) * 100% = 100%`

---

#### 6.3 波动率

```python
daily_returns = equity_df.pct_change().dropna()
volatility = daily_returns.std() * np.sqrt(252) * 100
```

**公式**: `波动率 = 日收益率标准差 * √252 * 100%`

**说明**:
- `pct_change()`: 计算日收益率（百分比变化）
- `std()`: 计算标准差
- `√252`: 年化因子（一年约 252 个交易日）
- 结果以百分比表示

**设计意图**: 衡量策略的风险水平，波动率越高，风险越大。

---

#### 6.4 Sharpe 比率

```python
sharpe_ratio = (annual_return / volatility) if volatility > 0 else 0
```

**公式**: `Sharpe 比率 = 年化收益率 / 波动率`

**说明**:
- 衡量风险调整后的收益
- Sharpe 比率越高，策略的性价比越高
- 通常认为 Sharpe > 1 是较好的策略

**简化版本**: 这里使用的是简化版本（未考虑无风险利率），完整公式为：
`Sharpe = (年化收益率 - 无风险利率) / 波动率`

---

#### 6.5 最大回撤

```python
cummax = equity_df.cummax()  # 累计最大值
drawdown = (equity_df - cummax) / cummax  # 回撤
max_drawdown = abs(drawdown.min()) * 100  # 最大回撤
```

**公式**: 
- `累计最大值 = 权益曲线的累计最大值`
- `回撤 = (当前权益 - 累计最大值) / 累计最大值`
- `最大回撤 = |回撤的最小值|`

**说明**:
- `cummax()`: 计算累计最大值（历史最高点）
- `drawdown`: 当前权益相对于历史最高点的回撤比例
- `max_drawdown`: 最大的回撤值（通常是负数，取绝对值）

**示例**:
- 权益从 100 万涨到 150 万，再跌到 120 万
- 累计最大值：150 万
- 回撤：(120 - 150) / 150 = -20%
- 最大回撤：20%

---

#### 6.6 胜率

```python
buy_trades = [t for t in self._trades if t.action == 'BUY']
sell_trades = [t for t in self._trades if t.action == 'SELL']

wins = 0
for i, sell in enumerate(sell_trades):
    if i < len(buy_trades):
        if sell.price > buy_trades[i].price:  # 卖出价 > 买入价
            wins += 1

win_rate = (wins / len(sell_trades) * 100) if sell_trades else 0
```

**公式**: `胜率 = 盈利交易数 / 总交易数 * 100%`

**说明**:
- 分离买入和卖出交易
- 配对比较：卖出价 > 买入价 视为盈利
- 结果以百分比表示

**设计意图**: 衡量策略的准确率，胜率越高，策略越稳定。

---

### 8. 环境组件 (`components/environments/ev_indicator.py`)

#### 7.1 `IndicatorEnvironment` 类

##### `_calculate()` - hikyuu 钩子方法

```python
def _calculate(self):
    """hikyuu 回调：计算环境有效性"""
    # 从交易对象获取 KData
    if not HAS_HIKYUU or not hasattr(self, 'to') or self.to is None:
        return
    
    kdata = self.to.getKData()
    total = kdata.size()
    
    # 遍历每个 K 线，判断环境是否有效
    for i in range(total):
        k = kdata[i]
        if self._is_valid(k.datetime):
            self._addValid(k.datetime)  # hikyuu 方法：添加有效日期
```

**功能说明**:
- **获取 KData**: 从交易对象 `self.to` 获取 K 线数据
- **遍历判断**: 遍历所有 K 线，判断每个日期的环境是否有效
- **添加有效日期**: 使用 hikyuu 的 `_addValid()` 方法标记有效日期

**设计意图**: 
- 环境组件用于月度层面的市场环境判定
- 只有在环境有效时，才允许后续的信号和交易

---

### 9. 条件组件 (`components/conditions/cn_indicator.py`)

#### 8.1 `IndicatorCondition` 类

条件组件的实现逻辑与环境组件类似，但用于周度层面的系统有效条件判定。

**关键区别**:
- **时间尺度**: EV 是月度，CN 是周度
- **判定逻辑**: CN 通常使用范围判定（如 MA50 占比在 15%-85% 范围内有效）

---

### 10. 运行器模块 (`runner/`)

#### 9.1 `run_single.py` - 单策略回测

##### `load_price_data()`

```python
def load_price_data(
    ts_code: str = '000300.SH',
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None,
    data_dir: str = 'data'
) -> pd.DataFrame:
    """加载价格数据"""
    # 优先从数据库加载
    if HAS_DB:
        try:
            with DbKDataLoader() as loader:
                return loader.load_index_daily(ts_code, start_date, end_date)
        except Exception as e:
            print(f"Warning: Failed to load from database: {e}")
    
    # 从 CSV 加载（降级处理）
    csv_path = Path(data_dir) / 'index_price.csv'
    if csv_path.exists():
        df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
        df = df[df.index >= start_date]
        if end_date:
            df = df[df.index <= end_date]
        return df
    
    raise FileNotFoundError(f"No price data found for {ts_code}")
```

**功能说明**:
- **优先级**: 数据库 > CSV 文件
- **降级处理**: 数据库不可用时，自动降级到 CSV
- **日期筛选**: 自动筛选指定日期范围

**设计意图**: 提供灵活的数据加载方式，适应不同环境。

---

##### `run_erp_strategy()`

```python
def run_erp_strategy(
    ts_code: str = '000300.SH',
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None,
    buy_threshold: float = 0.03,
    sell_threshold: float = 0.01,
    data_dir: str = 'data'
) -> BacktestResult:
    """运行 ERP 择时策略"""
    # 确定 ERP 列名
    index_map = {
        '000300.SH': 'HS300',
        '000905.SH': 'ZZ500',
        '399006.SZ': 'CYB',
    }
    index_name = index_map.get(ts_code, 'HS300')
    
    # 创建信号组件
    signal = SG_ERP(
        indicator_file=f'{data_dir}/monthly/valuation.csv',
        column=f'{index_name}_ERP',
        buy_threshold=buy_threshold,
        sell_threshold=sell_threshold
    )
    
    # 创建策略
    strategy = TimingStrategy(
        name=f'ERP_Strategy_{index_name}',
        signal=signal
    )
    
    return run_single_backtest(
        strategy=strategy,
        ts_code=ts_code,
        start_date=start_date,
        end_date=end_date,
        data_dir=data_dir
    )
```

**功能说明**:
- **自动映射**: 根据指数代码自动选择对应的 ERP 列名
- **策略创建**: 创建简单的 ERP 策略（只有信号组件）
- **便捷接口**: 提供友好的高级接口，隐藏实现细节

**使用示例**:
```python
result = run_erp_strategy(
    ts_code='000300.SH',
    start_date='2010-01-01',
    buy_threshold=0.03,
    sell_threshold=0.01
)
```

---

#### 9.2 `run_robustness.py` - 稳健性测试

##### `run_sample_split_test()`

```python
def run_sample_split_test(
    strategy: TimingStrategy,
    price_data: pd.DataFrame,
    split_ratio: float = 0.7,
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None,
    min_samples: int = 2
) -> Tuple[BacktestResult, BacktestResult]:
    """样本切分测试"""
    # 筛选日期范围
    data = price_data.copy()
    data = data[data.index >= start_date]
    if end_date:
        data = data[data.index <= end_date]
    
    n = len(data)
    
    # 检查最小样本量
    if n < min_samples:
        raise ValueError(f"Data length ({n}) is less than minimum required samples ({min_samples})")
    
    # 检查 split_ratio 边界
    if not (0 < split_ratio < 1):
        raise ValueError("split_ratio must be between 0 and 1 (exclusive)")
    
    # 计算切分点
    split_idx = int(n * split_ratio)
    
    # 检查切分点边界（关键修复）
    if split_idx == 0:
        raise ValueError("In-sample data is empty. Adjust split_ratio or data range.")
    if split_idx == n:
        raise ValueError("Out-of-sample data is empty. Adjust split_ratio or data range.")
    
    # 切分数据
    split_date = data.index[split_idx]
    in_sample = data[data.index < split_date]
    out_of_sample = data[data.index >= split_date]
    
    # 运行回测
    in_result = strategy.run_backtest(in_sample, ...)
    out_result = strategy.run_backtest(out_of_sample, ...)
    
    return in_result, out_result
```

**关键修复**:
- **最小样本量检查**: 确保数据量足够
- **split_ratio 边界检查**: 确保在 (0, 1) 范围内
- **切分点边界检查**: 确保样本内外都有数据

**设计意图**: 防止样本切分导致的空数据或 IndexError。

---

## 🔄 代码执行流程

### 完整回测流程

```
1. 初始化策略
   └─> TimingStrategy.__init__()
       ├─> 创建/加载各组件（EV/CN/SG/ST/MM）
       └─> 初始化状态（_position=0, _trades=[]）

2. 运行回测
   └─> TimingStrategy.run_backtest()
       ├─> 筛选日期范围
       ├─> 初始化回测状态（cash, holdings, equity_curve）
       ├─> 检测回测模式（多阈值 vs 二元信号）
       │
       └─> 逐日循环（for date, row in data.iterrows()）
           │
           ├─> 判断是否需要调仓（rebalance_freq 控制）
           │   ├─> daily: 每天调仓
           │   ├─> weekly: 周五调仓（检查 last_rebalance_period）
           │   └─> monthly: 月末调仓（检查 last_rebalance_period）
           │
           ├─> 【多阈值模式】use_progressive_positioning = True
           │   ├─> money_manager.get_position_ratio(date)
           │   │   └─> 根据指标值和阈值确定目标仓位
           │   │
           │   ├─> 计算 size_diff = target_size - current_size
           │   │
           │   ├─> size_diff > 0: 需要买入
           │   │   ├─> 计算买入数量（整数）
           │   │   ├─> 执行买入（更新 cash, holdings）
           │   │   └─> 记录交易（action='REBALANCE'）
           │   │
           │   └─> size_diff < 0: 需要卖出
           │       ├─> 计算卖出数量（保护：不超过持仓）
           │       ├─> 执行卖出（更新 cash, holdings）
           │       └─> 记录交易（action='REBALANCE'）
           │
           ├─> 【二元信号模式】use_progressive_positioning = False
           │   ├─> 无持仓时
           │   │   ├─> should_buy(date)
           │   │   │   ├─> environment.is_valid(date)  # EV 检查
           │   │   │   ├─> condition.is_valid(date)    # CN 检查
           │   │   │   └─> signal.should_buy(date)     # SG 检查
           │   │   │
           │   │   └─> 如果 should_buy
           │   │       ├─> 计算买入金额（考虑佣金）
           │   │       ├─> 执行买入（更新 cash, holdings）
           │   │       └─> 记录交易（TradeRecord）
           │   │
           │   └─> 有持仓时
           │       ├─> should_sell(date)
           │       │   ├─> stoploss.should_stop(date)      # ST 检查
           │       │   ├─> take_profit.should_take_profit() # TP 检查
           │       │   ├─> environment.is_valid(date)      # EV 检查
           │       │   ├─> condition.is_valid(date)       # CN 检查
           │       │   └─> signal.should_sell(date)        # SG 检查
           │       │
           │       └─> 如果 should_sell
           │           ├─> 执行卖出（更新 cash, holdings）
           │           └─> 记录交易（TradeRecord）
           │
           └─> 记录当日权益（equity_curve.append()）

3. 计算绩效指标
   └─> 从 equity_curve 计算
       ├─> total_return
       ├─> annual_return
       ├─> sharpe_ratio
       ├─> max_drawdown
       └─> win_rate

4. 返回结果
   └─> BacktestResult(...)
```

---

### 11. 机器学习模块 (`model/`, `data/`, `ml_pipeline/`)

#### 11.1 整体架构

ML 模块采用分层设计，将机器学习功能与传统量化策略解耦：

```
model/              # 模型包装器/训练器
├── base.py         # BaseMLModel 抽象基类
├── autogluon_tabular.py  # AutoGluon 集成
├── lgbm.py         # LightGBM 包装器
├── sklearn_tree.py # sklearn 树模型
├── base_trainer.py # BaseTrainer + TrainResult
├── trainer_factory.py  # TrainerFactory
└── model_manager.py # ModelManager + ModelMetadata

data/               # 特征工程
├── feature_builder.py   # FeatureBuilder + LabelConfig
└── feature_store.py     # FeatureTransformer + specs

ml_pipeline/        # 训练管道
├── trainer.py      # WalkForwardTrainer
└── strategy_wrappers.py  # ML 策略集成
```

#### 11.2 模型抽象基类 (`model/base.py`)

##### `BaseMLModel` 类

```python
class BaseMLModel(ABC):
    """机器学习模型抽象基类"""

    def __init__(self):
        self._is_fitted = False  # 训练状态标志

    def _validate_X_y(self, X, y, require_finite=True):
        """验证输入数据 X 和 y"""
        if X is None:
            raise ValueError("X cannot be None")
        if y is None:
            raise ValueError("y cannot be None")

        # 类型检查
        if not isinstance(X, (pd.DataFrame, np.ndarray)):
            raise TypeError(f"X must be DataFrame or ndarray, got {type(X)}")

        # 维度检查
        if X.shape[0] != len(y):
            raise ValueError(f"X and y must have same samples. X: {X.shape[0]}, y: {len(y)}")

        # NaN/Inf 检查
        if require_finite:
            if not np.isfinite(X.values if isinstance(X, pd.DataFrame) else X).all():
                raise ValueError("X contains NaN or infinite values")

        return X, y

    def _validate_X(self, X, require_finite=True):
        """验证输入数据 X"""
        if X is None:
            raise ValueError("X cannot be None")
        if isinstance(X, pd.DataFrame) and X.empty:
            raise ValueError("X cannot be empty")
        if isinstance(X, np.ndarray) and X.size == 0:
            raise ValueError("X cannot be empty")
        return X

    def _require_fitted(self):
        """检查模型是否已训练"""
        if not self._is_fitted:
            raise RuntimeError(f"{self.__class__.__name__} is not fitted yet. Call fit() first.")

    @abstractmethod
    def fit(self, X, y, eval_set=None, sample_weight=None):
        """训练模型"""
        pass

    @abstractmethod
    def predict(self, X) -> np.ndarray:
        """预测"""
        pass

    def predict_proba(self, X) -> np.ndarray:
        """概率预测（可选）"""
        raise NotImplementedError

    def feature_importance(self) -> Optional[np.ndarray]:
        """特征重要性（可选）"""
        return None

    def save(self, path: str | Path):
        """保存模型"""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path)
        logger.info(f"Model saved to {path}")

    @classmethod
    def load(cls, path: str | Path) -> "BaseMLModel":
        """加载模型"""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Model file not found: {path}")
        model = joblib.load(path)
        logger.info(f"Model loaded from {path}")
        return model
```

**设计意图**:
- 统一的接口，便于在不同验证器中复用
- 基于 joblib 的序列化，保证跨环境兼容
- 可选方法设计，适应不同模型能力
- **输入验证**: `_validate_X_y()` 和 `_validate_X()` 确保数据质量
- **状态检查**: `_require_fitted()` 防止使用未训练的模型
- **日志集成**: 保存/加载操作记录日志

#### 11.3 特征工程 (`data/feature_builder.py`)

##### `FeatureBuilder` 类

```python
class FeatureBuilder:
    """特征和标签构造器"""

    def __init__(
        self,
        feature_cols: List[str],
        label_config: LabelConfig,
        dropna: bool = True,
    ):
        self.feature_cols = feature_cols
        self.label_config = label_config
        self.dropna = dropna

    def build(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series]:
        """构造特征矩阵 X 和标签向量 y"""
        y = self._build_label(df)
        X = df[self.feature_cols]

        if self.dropna:
            mask = X.notna().all(axis=1) & y.notna()
            X = X.loc[mask]
            y = y.loc[mask]

        return X, y

    def _build_label(self, df: pd.DataFrame) -> pd.Series:
        """构造标签"""
        cfg = self.label_config
        if cfg.label_fn is not None:
            return cfg.label_fn(df)
        if cfg.label_col is not None:
            if cfg.horizon == 0:
                return df[cfg.label_col]
            return df[cfg.label_col].shift(-cfg.horizon)
        raise ValueError("Either label_fn or label_col must be provided")
```

##### `LabelConfig` 类

```python
@dataclass
class LabelConfig:
    """标签构造配置"""
    label_col: Optional[str] = None
    horizon: int = 1  # 预测 horizon
    label_fn: Optional[Callable] = None
```

**设计意图**:
- 灵活的标签构造，支持自定义函数
- 自动处理缺失值
- 时间序列预测支持（horizon 参数）

#### 11.4 Sklearn 树模型 (`model/sklearn_tree.py`)

提供轻量级的 sklearn 树模型包装器，适合快速基线测试。

##### 类型概览

| 类名 | sklearn 原型 | 任务类型 |
|------|-------------|---------|
| `SklearnRFModel` | RandomForestClassifier | 分类 |
| `SklearnDTModel` | DecisionTreeClassifier | 分类 |
| `SklearnRFRegressorModel` | RandomForestRegressor | 回归 |
| `SklearnDTRegressorModel` | DecisionTreeRegressor | 回归 |

##### 基类：`_SklearnTree`

```python
class _SklearnTree(BaseMLModel):
    """sklearn 树模型共享基类"""

    def __init__(self, model_cls, **params):
        super().__init__()  # 初始化 _is_fitted
        if not HAS_SKLEARN or model_cls is None:
            raise ImportError("scikit-learn is required")
        self.model = model_cls(**params)

    def fit(self, X, y, eval_set=None, sample_weight=None):
        X, y = self._validate_X_y(X, y)  # 输入验证
        try:
            result = self.model.fit(X, y, sample_weight=sample_weight)
            self._is_fitted = True
            return result
        except Exception as e:
            logger.error(f"Failed to fit sklearn tree model: {e}")
            raise RuntimeError(f"Sklearn tree training failed: {e}") from e

    def predict(self, X):
        self._require_fitted()  # 状态检查
        X = self._validate_X(X)
        return self.model.predict(X)

    def predict_proba(self, X):
        self._require_fitted()
        if not hasattr(self.model, "predict_proba"):
            raise NotImplementedError("Regression models don't have predict_proba")
        X = self._validate_X(X)
        return self.model.predict_proba(X)

    def feature_importance(self):
        if hasattr(self.model, "feature_importances_"):
            return self.model.feature_importances_
        return None
```

##### 回归模型特殊处理

```python
class SklearnRFRegressorModel(_SklearnTree):
    """RandomForestRegressor 包装器"""

    def __init__(self, **params):
        super().__init__(RandomForestRegressor, **params)

    def predict_proba(self, X):
        # 显式抛出异常，而非依赖父类的 hasattr 检查
        raise NotImplementedError("predict_proba is not available for regression models.")
```

**设计意图**:
- **显式 NotImplementedError**: 回归模型明确声明不支持 `predict_proba`，避免混淆
- **可选依赖**: sklearn 不存在时抛出明确的 ImportError
- **完整的错误处理**: fit/predict 操作都有 try-except 和日志
- **BaseMLModel 集成**: 继承输入验证和状态检查功能

##### 使用示例

```python
# 分类模型
clf = SklearnRFModel(n_estimators=100, max_depth=10, random_state=42)
clf.fit(X_train, y_train)
predictions = clf.predict(X_test)
proba = clf.predict_proba(X_test)  # 返回类别概率

# 回归模型
reg = SklearnRFRegressorModel(n_estimators=100, max_depth=10)
reg.fit(X_train, y_train)
predictions = reg.predict(X_test)  # 返回连续值
# reg.predict_proba(X_test)  # NotImplementedError

# 特征重要性
importance = clf.feature_importance()  # numpy array
```

#### 11.5 Walk-Forward 训练器 (`ml_pipeline/trainer.py`)

##### `WalkForwardTrainer` 类

```python
class WalkForwardTrainer:
    """Walk-forward 训练器"""

    def __init__(
        self,
        model_factory: Callable[[], BaseMLModel],
        feature_builder: FeatureBuilder,
        validator: Optional[ValidatorBase] = None,
    ):
        self.model_factory = model_factory
        self.feature_builder = feature_builder
        self.validator = validator

    def train(
        self,
        data: pd.DataFrame,
        train_span: int,
        test_span: int,
        step: int = 1,
    ) -> WalkForwardResult:
        """执行 walk-forward 训练"""
        folds = []

        for i in range(train_span, len(data) - test_span, step):
            train_end = i
            test_end = min(i + test_span, len(data))

            # 训练数据
            train_data = data.iloc[:train_end]
            X_train, y_train = self.feature_builder.build(train_data)

            # 测试数据
            test_data = data.iloc[train_end:test_end]
            X_test, y_test = self.feature_builder.build(test_data)

            # 训练模型
            model = self.model_factory()
            model.fit(X_train, y_train)

            # 评估（支持 AUC 概率预测）
            if self.metric_fn:
                # 对于 AUC 指标，优先使用 predict_proba 获取概率预测
                if hasattr(self.metric_fn, '__name__') and self.metric_fn.__name__ == 'auc_fn':
                    try:
                        # 尝试使用增强的 AUC 函数，传递模型对象
                        if hasattr(self.metric_fn, '__code__') and 'model' in self.metric_fn.__code__.co_varnames:
                            # 新的 AUC 函数支持模型参数
                            preds = X_test  # 传递特征矩阵，让 AUC 函数内部调用 predict_proba
                            metric = self.metric_fn(y_test, preds, model)
                        else:
                            # 旧的 AUC 函数，只传递预测结果
                            if hasattr(model, 'predict_proba'):
                                preds_proba = model.predict_proba(X_test)
                                # 对于二分类，取正类概率
                                if preds_proba.ndim == 2 and preds_proba.shape[1] > 1:
                                    preds = preds_proba[:, 1]
                                else:
                                    preds = preds_proba
                                preds = pd.Series(preds, index=y_test.index)
                            else:
                                preds = pd.Series(model.predict(X_test), index=y_test.index)
                            metric = self.metric_fn(y_test, preds)
                    except Exception:
                        # 如果增强 AUC 失败，回退到传统方法
                        preds = pd.Series(model.predict(X_test), index=y_test.index)
                        metric = self.metric_fn(y_test, preds)
                else:
                    preds = pd.Series(model.predict(X_test), index=y_test.index)
                    metric = self.metric_fn(y_test, preds)
            else:
                # 默认准确率
                pred = model.predict(X_test)
                metric = (pred == y_test).mean()

            folds.append(FoldResult(
                train_start=0,
                train_end=train_end,
                test_start=train_end,
                test_end=test_end,
                train_size=len(X_train),
                test_size=len(X_test),
                metric=metric
            ))

        return WalkForwardResult(folds=folds, last_model=model)
```

**设计意图**:
- 避免前瞻性偏差的数据泄露
- 支持自定义验证器
- 详细的训练过程记录

#### 11.6 AutoGluon 集成 (`model/autogluon_tabular.py`)

##### `AutoGluonTabularModel` 类

```python
class AutoGluonTabularModel(BaseMLModel):
    """AutoGluon Tabular 包装器"""

    def __init__(
        self,
        problem_type: Optional[str] = None,
        eval_metric: Optional[str] = None,
        presets: Optional[str] = "medium_quality",
        time_limit: Optional[int] = None,
        hyperparameters: Optional[dict] = None,
        verbosity: int = 2,
    ):
        if TabularPredictor is None:
            raise ImportError(
                "autogluon.tabular is required for AutoGluonTabularModel; "
                "please install autogluon.tabular"
            )
        self.problem_type = problem_type
        self.eval_metric = eval_metric
        self.presets = presets
        self.time_limit = time_limit
        self.hyperparameters = hyperparameters
        self.verbosity = verbosity
        self.predictor: Optional[TabularPredictor] = None

    def fit(self, X, y, eval_set=None, sample_weight=None):
        """训练 AutoGluon 模型"""
        train_data = X.copy()
        train_data['target'] = y

        self.predictor = TabularPredictor(
            label='target',
            problem_type=self.problem_type,
            eval_metric=self.eval_metric,
            verbosity=self.verbosity,
        )

        self.predictor.fit(
            train_data=train_data,
            presets=self.presets,
            time_limit=self.time_limit,
            hyperparameters=self.hyperparameters,
        )

    def predict(self, X) -> np.ndarray:
        """预测"""
        if self.predictor is None:
            raise ValueError("Model not fitted")
        return self.predictor.predict(X).values

    def feature_importance(self) -> Optional[np.ndarray]:
        """特征重要性"""
        if self.predictor is None:
            return None
        importance_df = self.predictor.feature_importance()
        return importance_df['importance'].values
```

**设计意图**:
- 优雅的可选依赖处理
- 完整的 AutoGluon API 暴露
- 统一的特征重要性接口

#### 11.7 配置示例 (`configs/strategy/ml.yaml`)

```yaml
# ML 层配置示例
weekly:
  model: lgbm_classifier
  train_span: 156  # rows (weeks)
  test_span: 26
  step: 4
  label: future_4w_return_positive
  features:
    - valuation.erp
    - breadth.above_ma50_ratio
    - vol.realized_20d
    - macro.term_spread
  lgbm_params:
    num_leaves: 64
    max_depth: -1
    learning_rate: 0.05
    n_estimators: 500
    subsample: 0.8
    colsample_bytree: 0.8

autogluon_research:
  model: autogluon_tabular
  presets: medium_quality
  time_limit: 600   # seconds
  eval_metric: accuracy
  hyperparameters: {}
```

**设计意图**:
- 不同频率的独立配置
- 算法无关的特征定义
- 便于实验管理

#### 11.8 使用示例

```python
# 1. 准备数据
registry = get_default_registry()
price_data = registry.load_indicator('price', 'daily/price.csv', 'close')
erp_data = registry.load_indicator('erp', 'monthly/valuation.csv', 'HS300_ERP')

combined_data = pd.concat([price_data, erp_data], axis=1).dropna()

# 2. 特征工程
feature_builder = FeatureBuilder(
    feature_cols=['ERP', 'MA50_Ratio'],
    label_config=LabelConfig(
        label_fn=lambda df: (df['close'].shift(-5) > df['close']).astype(int),
        horizon=5
    )
)

# 3. 训练模型
trainer = WalkForwardTrainer(
    model_factory=lambda: LGBMClassifier(num_leaves=64),
    feature_builder=feature_builder,
)

results = trainer.train(
    data=combined_data,
    train_span=500,  # ~2年
    test_span=60,    # ~3个月
    step=20          # 每月滚动
)

print(f"平均准确率: {results.avg_metric:.3f}")
```

---

### 12. 模型管理器 (`model/model_manager.py`)

#### 12.1 设计目标

提供 ML 模型的持久化、版本控制和生命周期管理功能：

- **模型版本控制**: 自动生成带时间戳的模型 ID
- **元数据管理**: 保存模型参数、指标、特征列等信息
- **大模型压缩**: 自动压缩超过阈值的模型文件
- **存储配额管理**: 支持按时间和空间清理旧模型
- **完整性校验**: 使用 MD5 校验和验证模型文件

#### 12.2 核心类：`ModelMetadata`

```python
@dataclass
class ModelMetadata:
    """模型元数据"""
    model_name: str                              # 模型名称
    model_type: str                              # 模型类型（如 LGBMClassifierModel）
    created_at: str                              # 创建时间 (ISO 格式)
    version: str = "1.0.0"                       # 版本号
    framework: str = ""                          # 框架名称
    parameters: Dict[str, Any] = field(...)     # 模型参数
    metrics: Dict[str, float] = field(...)      # 评估指标
    feature_columns: List[str] = field(...)     # 特征列名
    target_column: Optional[str] = None         # 目标列名
    training_data_info: Dict[str, Any] = field(...) # 训练数据信息
    file_size_bytes: int = 0                    # 文件大小
    checksum: str = ""                          # MD5 校验和

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典，用于 JSON 序列化"""
        return {...}

    @classmethod
    def from_dict(cls, data: Dict) -> 'ModelMetadata':
        """从字典创建"""
        return cls(**data)
```

#### 12.3 核心类：`ModelManager`

```python
class ModelManager:
    """ML 模型持久化和版本管理"""

    def __init__(
        self,
        base_path: str = "models",
        compress_large_models: bool = True,
        max_model_age_days: int = 30,
        max_total_size_gb: float = 10.0,
    ):
        self.base_path = Path(base_path)
        self.compress_large_models = compress_large_models
        self.max_model_age_days = max_model_age_days
        self.max_total_size_gb = max_total_size_gb
        self.compression_threshold_bytes = 50 * 1024 * 1024  # 50MB

        # 目录结构
        self.models_dir = self.base_path / "models"      # 模型文件
        self.metadata_dir = self.base_path / "metadata"  # 元数据文件
        self.backup_dir = self.base_path / "backups"     # 备份目录
```

##### 保存模型

```python
def save_model(
    self,
    model: BaseMLModel,
    model_name: str,
    metadata: Optional[ModelMetadata] = None,
    **metadata_kwargs
) -> str:
    """保存模型并返回模型 ID"""
    # 1. 检查模型是否已训练
    if not model._is_fitted:
        raise ValueError("Cannot save unfitted model")

    # 2. 生成唯一模型 ID
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    model_id = f"{model_name}_{timestamp}"

    # 3. 保存模型文件
    model_path = self.models_dir / f"{model_id}.pkl"
    model.save(model_path)

    # 4. 计算校验和
    with open(model_path, 'rb') as f:
        metadata.checksum = hashlib.md5(f.read()).hexdigest()

    # 5. 压缩大模型
    if self.compress_large_models and file_size > self.compression_threshold_bytes:
        self._compress_model(model_path)

    # 6. 保存元数据
    metadata_path = self.metadata_dir / f"{model_id}.json"
    with open(metadata_path, 'w') as f:
        json.dump(metadata.to_dict(), f, indent=2)

    return model_id
```

##### 加载模型

```python
def load_model(self, model_id: str) -> BaseMLModel:
    """加载模型并验证完整性"""
    model_path = self.models_dir / f"{model_id}.pkl"

    # 检查压缩版本
    compressed_path = model_path.with_suffix('.pkl.gz')
    if compressed_path.exists():
        model_path = compressed_path

    # 验证校验和
    if metadata_path.exists():
        metadata = self.get_model_metadata(model_id)
        with open(model_path, 'rb') as f:
            actual_checksum = hashlib.md5(f.read()).hexdigest()
        if actual_checksum != metadata.checksum:
            logger.warning(f"Checksum mismatch for {model_id}")

    return BaseMLModel.load(model_path)
```

##### 列出模型

```python
def list_models(
    self,
    model_name: Optional[str] = None,
    model_type: Optional[str] = None
) -> List[Dict[str, Any]]:
    """列出模型，支持过滤"""
    models = []
    for metadata_file in self.metadata_dir.glob("*.json"):
        metadata = ModelMetadata.from_dict(json.load(...))

        # 应用过滤
        if model_name and metadata.model_name != model_name:
            continue
        if model_type and metadata.model_type != model_type:
            continue

        models.append({
            'model_id': metadata_file.stem,
            'exists': model_path.exists(),
            **metadata.to_dict()
        })

    # 按创建时间排序（最新优先）
    # v2.1.0: 按创建时间降序排序，确保最新模型排在前面
    models.sort(key=lambda x: x['created_at'], reverse=True)
    return models
```

##### 清理旧模型

```python
def cleanup_old_models(self, dry_run: bool = False) -> Dict[str, int]:
    """清理旧模型（按时间和空间）"""
    stats = {'checked': 0, 'deleted_age': 0, 'deleted_size': 0}

    # 1. 按时间清理
    cutoff_date = datetime.now() - timedelta(days=self.max_model_age_days)
    for model_info in self.list_models():
        if datetime.fromisoformat(model_info['created_at']) < cutoff_date:
            if not dry_run:
                self.delete_model(model_info['model_id'])
            stats['deleted_age'] += 1

    # 2. 按空间清理（超过配额时删除最旧的）
    total_size = sum(m['file_size_bytes'] for m in self.list_models())
    max_size_bytes = self.max_total_size_gb * 1024**3

    if total_size > max_size_bytes:
        # 从最旧的开始删除
        for model_info in reversed(self.list_models()):
            if total_size <= max_size_bytes:
                break
            if not dry_run:
                self.delete_model(model_info['model_id'])
            stats['deleted_size'] += 1

    return stats
```

#### 12.4 使用示例

```python
from quantlab.strategy_lab.model import (
    ModelManager, ModelMetadata, LGBMClassifierModel
)

# 1. 创建模型管理器
manager = ModelManager(
    base_path="models",
    compress_large_models=True,
    max_model_age_days=30,
    max_total_size_gb=5.0
)

# 2. 训练模型
model = LGBMClassifierModel(num_leaves=64, n_estimators=100)
model.fit(X_train, y_train)

# 3. 创建元数据
metadata = ModelMetadata(
    model_name="regime_classifier",
    model_type="LGBMClassifierModel",
    framework="lightgbm",
    parameters={"num_leaves": 64, "n_estimators": 100},
    metrics={"accuracy": 0.85, "auc": 0.92},
    feature_columns=list(X_train.columns),
    target_column="regime"
)

# 4. 保存模型
model_id = manager.save_model(model, "regime_classifier", metadata=metadata)
print(f"Model saved: {model_id}")
# Output: Model saved: regime_classifier_20251127_143052

# 5. 列出所有模型
for m in manager.list_models():
    print(f"{m['model_id']}: {m['model_type']} ({m['created_at'][:10]})")

# 6. 加载模型
loaded_model = manager.load_model(model_id)
predictions = loaded_model.predict(X_test)

# 7. 获取元数据
meta = manager.get_model_metadata(model_id)
print(f"Features: {meta.feature_columns}")
print(f"Accuracy: {meta.metrics['accuracy']}")

# 8. 存储统计
stats = manager.get_storage_stats()
print(f"Total models: {stats['model_count']}")
print(f"Total size: {stats['total_size_mb']:.2f} MB")

# 9. 清理旧模型（先 dry_run 检查）
cleanup_result = manager.cleanup_old_models(dry_run=True)
print(f"Would delete: {cleanup_result}")
```

#### 12.5 目录结构

```
models/
├── models/                    # 模型文件
│   ├── regime_classifier_20251127_143052.pkl
│   ├── price_predictor_20251126_091530.pkl.gz  # 压缩的大模型
│   └── ...
├── metadata/                  # 元数据文件
│   ├── regime_classifier_20251127_143052.json
│   ├── price_predictor_20251126_091530.json
│   └── ...
└── backups/                   # 备份目录（预留）
```

#### 12.6 错误处理

```python
# 保存未训练的模型
try:
    manager.save_model(unfitted_model, "test")
except ValueError as e:
    print(e)  # "Cannot save unfitted model"

# 加载不存在的模型
try:
    manager.load_model("nonexistent_model")
except FileNotFoundError as e:
    print(e)  # "Model not found: nonexistent_model"

# 加载损坏的模型
try:
    manager.load_model("corrupted_model")
except RuntimeError as e:
    print(e)  # "Model load failed: pickle exhausted before end of frame"
```

---

## 🎨 设计模式详解

### 1. 策略模式 (Strategy Pattern)

**应用场景**: 每个组件（EV/CN/SG/ST/MM）都是独立的策略

**实现方式**:
```python
# 不同的信号策略
sg1 = SG_ERP(buy_threshold=0.03)  # ERP 策略
sg2 = SG_MA50(buy_threshold=0.15)  # MA50 策略

# 可以灵活替换
strategy = TimingStrategy(signal=sg1)  # 使用 ERP
strategy = TimingStrategy(signal=sg2)  # 使用 MA50
```

**优势**: 
- 策略可替换
- 易于扩展新策略
- 代码解耦

---

### 2. 模板方法模式 (Template Method Pattern)

**应用场景**: hikyuu 基类定义接口，子类实现具体逻辑

**实现方式**:
```python
# hikyuu 基类定义接口
class SignalBase:
    def _calculate(self, kdata):
        # 模板方法，由子类实现
        pass
    
    def _clone(self):
        # 模板方法，由子类实现
        pass

# 子类实现具体逻辑
class IndicatorSignal(SignalBase):
    def _calculate(self, kdata):
        # 具体实现
        for k in kdata:
            if self.should_buy(k.datetime):
                self._addBuySignal(k.datetime)
```

**优势**:
- 统一接口
- 强制实现必要方法
- 便于框架集成

---

### 3. 适配器模式 (Adapter Pattern)

**应用场景**: `data_adapter.py` 将 CSV 数据适配为 hikyuu Indicator

**实现方式**:
```python
# CSV 数据 → hikyuu Indicator
def df_to_indicator(df, col_name):
    # 适配逻辑
    datetime_list = DatetimeList([_parse_datetime(d) for d in dates])
    return PRICELIST(values, align_dates=datetime_list)
```

**优势**:
- 数据格式转换
- 统一接口
- 便于集成

---

### 4. 工厂模式 (Factory Pattern)

**应用场景**: 通过工厂函数创建组件实例

**实现方式**:
```python
def SG_ERP(
    indicator_file: str = 'data/feature_store/monthly/valuation.csv',
    column: str = 'HS300_ERP',
    buy_threshold: float = 0.03,
    sell_threshold: float = 0.01
) -> IndicatorSignal:
    """创建 ERP 信号组件"""
    return SG_Indicator(
        indicator_file=indicator_file,
        column=column,
        buy_threshold=buy_threshold,
        sell_threshold=sell_threshold,
        signal_type='momentum',  # 预设信号类型
        name='SG_ERP'
    )
```

**优势**:
- 简化创建过程
- 预设常用参数
- 提供友好的 API

---

## 🔑 关键实现细节

### 1. 日期对齐机制

**问题**: 指标数据是低频的（月度/周度），价格数据是日度的，需要对齐。

**解决方案**:
```python
def _get_indicator_value(self, date):
    # 找到最近的可用值（使用 <= 目标日期的最新值）
    valid_dates = self._indicator_data.index[self._indicator_data.index <= target_date]
    if len(valid_dates) == 0:
        return None
    return self._indicator_data.loc[valid_dates[-1]]
```

**逻辑**: 使用 `<= target_date` 查找最近的可用值，实现前向填充。

---

### 2. 佣金计算优化

**问题**: 买入时佣金计算导致实际仓位低于目标。

**解决方案**:
```python
# 计算目标买入金额
target_buy_value = equity_before * position_ratio
# 总支出 = 买入金额 + 佣金 = buy_value * (1 + commission)
# 确保总支出不超过可用现金
max_buy_value = cash / (1 + commission)
actual_buy_value = min(target_buy_value, max_buy_value)
actual_commission = actual_buy_value * commission
```

**逻辑**: 
- 先计算目标金额
- 再考虑佣金限制
- 确保实际仓位接近目标

---

### 3. 权益记录顺序

**问题**: 最后一天交易未反映在权益曲线中。

**解决方案**:
```python
# 先处理交易
if should_buy:
    # ... 买入逻辑 ...
elif should_sell:
    # ... 卖出逻辑 ...

# 交易后计算并记录当日权益（确保最后一天交易也被记录）
equity = cash + holdings * price
equity_curve.append({'date': date, 'equity': equity})
```

**逻辑**: 先执行交易，再记录权益，确保所有交易都被记录。

---

### 4. 数据对齐机制（v1.2.0 更新）

**数据对齐策略**:

采用标准的数据对齐方式：
```python
# inner join + dropna: 只在价格和指标都有数据的日期回测
merged_data = price_data.join(indicator_df[[config.column]], how='inner')
merged_data = merged_data.dropna(subset=[config.column])
price_data_aligned = merged_data.drop(columns=[config.column])
```

**关键区别**:

| 处理方式 | 数据点数量 | 适用场景 |
|---------|-----------|---------|
| `ffill` (前向填充) | 保留所有价格数据点 | 实时交易、信号需要连续 |
| `inner join + dropna` | 只保留有指标值的日期 | 回测验证 |

**设计意图**: 在对比测试中使用 `inner join + dropna`，确保两个平台使用完全相同的数据点。

---

### 5. 缓存机制

**问题**: 重复加载相同文件浪费资源。

**解决方案**:
```python
class IndicatorLoader:
    def __init__(self):
        self._cache: Dict[str, 'Indicator'] = {}  # Indicator 缓存
        self._df_cache: Dict[str, pd.DataFrame] = {}  # DataFrame 缓存
    
    def load(self, file_path, col_name, **kwargs):
        # 构建缓存键，包含所有影响结果的参数
        cache_key = f"{file_path}::{col_name}::fill={fill_method}::date_col={date_col}"
        
        if cache_key in self._cache:
            return self._cache[cache_key]  # 使用缓存
        
        # ... 加载逻辑 ...
        self._cache[cache_key] = indicator  # 存入缓存
```

**逻辑**: 
- 双层缓存：DataFrame 缓存 + Indicator 缓存
- 智能缓存键：包含所有影响结果的参数

---

### 6. hikyuu 钩子方法

**问题**: 如何与 hikyuu System 集成？

**解决方案**: 实现 hikyuu 要求的钩子方法

```python
class IndicatorSignal(SignalBase):
    def _calculate(self, kdata):
        """hikyuu 回调：计算信号"""
        for k in kdata:
            if self.should_buy(k.datetime):
                self._addBuySignal(k.datetime)
    
    def _clone(self):
        """hikyuu 回调：克隆对象"""
        return IndicatorSignal(...)
```

**逻辑**: 
- `_calculate()`: hikyuu 框架调用，计算信号
- `_clone()`: hikyuu 框架调用，创建副本
- `_addBuySignal()`: hikyuu 基类方法，添加买入信号

---

## 📝 代码质量特性

### 1. 类型提示

```python
def should_buy(self, date) -> bool:
    """返回类型明确"""
    pass

def run_backtest(...) -> BacktestResult:
    """返回类型明确"""
    pass
```

**优势**: 
- IDE 自动补全
- 类型检查
- 代码可读性

---

### 2. 文档字符串

```python
def should_buy(self, date) -> bool:
    """
    判断是否应该买入
    
    Parameters
    ----------
    date : Datetime or str
        日期
    
    Returns
    -------
    bool
        True 表示应该买入
    """
```

**优势**: 
- 清晰的 API 文档
- 参数说明
- 返回值说明

---

### 3. 错误处理

```python
def _load_indicator(self):
    if not Path(self.indicator_file).exists():
        raise FileNotFoundError(f"Indicator file not found: {self.indicator_file}")
    
    if self.column not in df.columns:
        raise ValueError(f"Column '{self.column}' not found. "
                       f"Available: {list(df.columns)}")
```

**优势**: 
- 友好的错误信息
- 快速定位问题
- 提供可用选项

---

### 4. 降级处理

```python
try:
    from hikyuu import SignalBase
    HAS_HIKYUU = True
except ImportError:
    HAS_HIKYUU = False
    class SignalBase:
        pass  # 占位类
```

**优势**: 
- 兼容无 hikyuu 环境
- 优雅降级
- 保持功能可用

---

## 🎯 总结

### 核心设计原则

1. **组件化**: 每个组件独立，可灵活组合
2. **可扩展**: 易于添加新组件和新策略
3. **兼容性**: 支持 pandas 回测和 hikyuu System 集成
4. **性能**: 缓存机制、避免不必要的遍历
5. **可维护**: 清晰的代码结构、完善的文档
6. **可验证**: 完整的回归测试套件，确保回测功能正确性

### 关键实现亮点

1. **多阈值渐进式仓位管理**: 灵活的仓位管理策略
2. **灵活调仓频率**: 支持 daily/weekly/monthly 三种模式
3. **数据对齐统一**: inner join + dropna，确保平台对比准确
4. **佣金计算优化**: 确保实际仓位接近目标
5. **权益记录顺序**: 确保所有交易都被记录
6. **日期对齐机制**: 低频指标对齐到日度价格
7. **缓存机制**: 提高性能，减少重复加载
8. **hikyuu 集成**: 完整的钩子方法实现

---

## 📦 v2.0.0 新增模块详解

### 1. 统一日志系统 (`core/logging.py`)

#### 设计目标
提供统一的日志管理，支持彩色控制台输出、文件轮转、JSON 结构化等特性。

#### 核心类：`StructuredLogger`

```python
class StructuredLogger:
    """结构化日志器"""
    
    def __init__(
        self,
        name: str,
        level: int = logging.INFO,
        log_dir: Optional[str] = None,
        max_bytes: int = 10 * 1024 * 1024,  # 10MB
        backup_count: int = 5,
        enable_json: bool = False
    ):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(level)
        
        # 添加控制台处理器（彩色输出）
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(ColoredFormatter())
        self.logger.addHandler(console_handler)
        
        # 添加文件处理器（轮转）
        if log_dir:
            file_handler = RotatingFileHandler(
                Path(log_dir) / f"{name}.log",
                maxBytes=max_bytes,
                backupCount=backup_count
            )
            self.logger.addHandler(file_handler)
```

#### 颜色映射

| 日志级别 | 颜色 |
|---------|------|
| DEBUG | 青色 |
| INFO | 绿色 |
| WARNING | 黄色 |
| ERROR | 红色 |
| CRITICAL | 紫色背景 |

#### 计时装饰器

```python
@timed
def my_function():
    """自动记录函数执行时间"""
    pass

# 输出: [INFO] my_function completed in 1.234s
```

---

### 2. 贝叶斯优化器 (`optimizers/bayesian_opt.py`)

> 已归档：该模块已从主包中移除，代码保留在 `archive/strategy_lab_optional/optimizers/bayesian_opt.py` 供参考。

#### 设计目标
提供高效的参数优化方法，支持 Optuna TPE 算法和简化版高斯过程。

#### 核心类对比

| 类 | 依赖 | 算法 | 适用场景 |
|---|------|------|---------|
| `OptunaBayesianOptimizer` | optuna | TPE (Tree-structured Parzen Estimator) | 生产环境，大规模优化 |
| `SimpleBayesianOptimizer` | 无额外依赖 | 简化 GP + UCB | 轻量级环境，快速验证 |

#### Optuna 版本实现

```python
class OptunaBayesianOptimizer(BaseOptimizer):
    def _create_trial_params(self, trial, param_space):
        """从 Optuna trial 创建参数"""
        params = {}
        for name, space in param_space.items():
            if space['type'] == 'float':
                params[name] = trial.suggest_float(
                    name, space['low'], space['high'],
                    log=space.get('log', False)
                )
            elif space['type'] == 'int':
                params[name] = trial.suggest_int(name, space['low'], space['high'])
            elif space['type'] == 'categorical':
                params[name] = trial.suggest_categorical(name, space['choices'])
        return params
```

#### 简化版 GP 实现

```python
class SimpleBayesianOptimizer(BaseOptimizer):
    def _gp_predict(self, X_train, y_train, X_test, length_scale=1.0, noise=1e-5):
        """简化的高斯过程预测"""
        # RBF 核函数
        K = self._rbf_kernel(X_train, X_train, length_scale)
        K += noise * np.eye(len(X_train))
        
        # 预测
        K_star = self._rbf_kernel(X_test, X_train, length_scale)
        K_inv = np.linalg.inv(K)
        
        mean = K_star @ K_inv @ y_train
        var = np.diag(self._rbf_kernel(X_test, X_test, length_scale) - K_star @ K_inv @ K_star.T)
        
        return mean, np.sqrt(np.maximum(var, 0))
```

---

### 3. 风险管理模块 (`components/risk/risk_manager.py`)

#### 设计目标
提供全面的风险控制工具，包括回撤控制、波动率缩放、动态止损等。

#### 组件一览

| 组件 | 功能 | 核心参数 |
|-----|------|---------|
| `DrawdownController` | 回撤控制 | max_drawdown, reduction_factor |
| `VolatilityScaler` | 波动率缩放 | target_vol, lookback |
| `PositionLimiter` | 仓位限制 | max_position, min_position |
| `LossStreakProtector` | 连亏保护 | max_streak, cooldown_days |
| `DynamicStopLoss` | 动态止损 | atr_multiplier, max_loss |
| `RiskBudget` | 风险预算 | daily_var, max_leverage |

#### 组合使用

```python
# 创建组合风控管理器
risk_mgr = CompositeRiskManager([
    DrawdownController(max_drawdown=0.15, reduction_factor=0.5),
    VolatilityScaler(target_vol=0.15, lookback=20),
    DynamicStopLoss(atr_multiplier=2.0, max_loss=0.05)
])

# 检查风险
allowed, reasons = risk_mgr.check_risk(
    current_equity=950000,
    peak_equity=1000000,
    current_position=0.8,
    returns_history=returns_series,
    entry_price=100,
    current_price=95
)
```

#### 便捷工厂函数

```python
# 使用默认配置快速创建
risk_mgr = CompositeRiskManager.default(
    max_drawdown=0.15,
    target_vol=0.15,
    daily_var=0.02,
    max_position=1.0
)
```

---

### 4. HMM 市场状态识别 (`ensemble/regime.py`)

> 已归档：该模块已从主包中移除，代码保留在 `archive/strategy_lab_optional/ensemble/` 供参考。

#### 设计目标
使用隐马尔可夫模型识别市场状态（牛市/震荡/熊市）。

#### 核心类：`HMMRegimeDetector`

```python
class HMMRegimeDetector(RegimeDetector):
    def __init__(
        self,
        n_regimes: int = 3,
        features: List[str] = ['returns', 'volatility'],
        lookback: int = 252,
        covariance_type: str = 'full'
    ):
        self.n_regimes = n_regimes
        self.features = features
        self.lookback = lookback
        
        # 尝试使用 hmmlearn
        if HAS_HMMLEARN:
            self.model = GaussianHMM(
                n_components=n_regimes,
                covariance_type=covariance_type,
                n_iter=100
            )
        else:
            # 降级为 K-Means
            self.model = KMeans(n_clusters=n_regimes)
```

#### 特征工程

```python
def _extract_features(self, returns: pd.Series) -> np.ndarray:
    """提取 HMM 特征"""
    features = []
    
    if 'returns' in self.features:
        features.append(returns.values)
    
    if 'volatility' in self.features:
        vol = returns.rolling(20).std().fillna(returns.std())
        features.append(vol.values)
    
    if 'momentum' in self.features:
        mom = returns.rolling(60).mean().fillna(0)
        features.append(mom.values)
    
    return np.column_stack(features)
```

#### 状态映射

```python
def _label_regimes(self, features: np.ndarray, labels: np.ndarray):
    """根据收益率均值标注状态"""
    regime_returns = {}
    for i in range(self.n_regimes):
        mask = labels == i
        regime_returns[i] = features[mask, 0].mean()  # 使用收益率特征
    
    # 按收益率排序：最高=bull，最低=bear
    sorted_regimes = sorted(regime_returns.items(), key=lambda x: x[1], reverse=True)
    
    self.regime_names = {}
    self.regime_names[sorted_regimes[0][0]] = 'bull'
    self.regime_names[sorted_regimes[-1][0]] = 'bear'
    for i, (idx, _) in enumerate(sorted_regimes[1:-1]):
        self.regime_names[idx] = 'neutral'
```

---

### 5. Web 监控仪表盘 (`dashboard/app.py`)

> 已归档：该模块已从主包中移除，代码保留在 `archive/strategy_lab_optional/dashboard/` 供参考。

#### 设计目标
提供可视化的策略监控界面，支持实时信号、风险指标等展示。

#### 页面结构

| 页面 | 功能 | 主要组件 |
|-----|------|---------|
| 概览 | 策略状态总览 | 指标卡片、资产曲线、信号列表 |
| 策略详情 | 单策略分析 | 收益曲线、交易记录、指标分析 |
| 信号管理 | 信号查询 | 信号表格、过滤器、统计图表 |
| 风险监控 | 风险分析 | 回撤图表、VaR 分析、风险指标 |
| 系统设置 | 配置管理 | 通知配置、策略参数、系统状态 |

#### 核心实现

```python
class StrategyDashboard:
    def __init__(self, config_path: str = 'path/to/dashboard.yaml'):
        self.config = self._load_config(config_path)
        self.strategies = {}
        self.signals_history = []
    
    def render_overview(self):
        """渲染概览页面"""
        st.title("📊 策略监控仪表盘")
        
        # 指标卡片
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("总资产", f"¥{total_equity:,.0f}", delta=f"{daily_return:.2%}")
        
        # 资产曲线
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=equity_curve.index, y=equity_curve.values))
        st.plotly_chart(fig)
```

#### 启动方式

```bash
# 命令行启动
streamlit run archive/strategy_lab_optional/dashboard/app.py --server.port 8501
```

---

### 6. 信号通知服务 (`signal_service/alert.py`)

> 已归档：该模块已从主包中移除，代码保留在 `archive/strategy_lab_optional/signal_service/` 供参考。

#### 设计目标
提供多渠道的信号通知能力，支持微信、邮件、钉钉等平台。

#### 支持渠道

| 渠道 | 配置参数 | 特点 |
|-----|---------|------|
| PushPlus | `pushplus_token` | 微信推送，免费额度 |
| Server酱 | `serverchan_key` | 微信推送，支持 Markdown |
| 邮件 | `email_config` | 通用，支持 HTML |
| 钉钉 | `dingtalk_webhook` | 企业群通知 |
| 企业微信 | `wechat_work_webhook` | 企业协作 |

#### 核心实现

```python
class SignalAlertService:
    def send_signal(
        self,
        signal_type: str,
        symbol: str,
        price: float,
        details: Optional[Dict] = None,
        channels: Optional[List[str]] = None
    ):
        """发送信号通知"""
        message = self._format_message(signal_type, symbol, price, details)
        
        channels = channels or self.enabled_channels
        
        for channel in channels:
            try:
                if channel == 'pushplus':
                    self._send_pushplus(message)
                elif channel == 'serverchan':
                    self._send_serverchan(message)
                elif channel == 'email':
                    self._send_email(message)
                elif channel == 'dingtalk':
                    self._send_dingtalk(message)
                elif channel == 'wechat_work':
                    self._send_wechat_work(message)
            except Exception as e:
                self.logger.error(f"Failed to send to {channel}: {e}")
```

#### 消息格式

```
📈 交易信号提醒

信号类型: BUY
标的: 000300.SH
价格: 4500.00
时间: 2024-01-15 15:00:00

详细信息:
- 指标: PE_HIST
- 阈值: 0.2
- 当前值: 0.18
```

---

### 7. 统计显著性检验 (`validation/significance.py`)

#### 设计目标
提供策略绩效的统计显著性检验，避免过拟合。

#### 检验方法

| 方法 | 用途 | 原假设 |
|-----|------|--------|
| Bootstrap | 置信区间估计 | - |
| Sharpe 差异检验 | 策略 vs 基准 | 两者 Sharpe 相等 |
| 排列检验 | 策略是否优于随机 | 策略收益来自随机 |
| t 检验 | 均值检验 | 均值为 0 |

#### Bootstrap 实现

```python
def bootstrap_test(
    self,
    returns: pd.Series,
    n_bootstrap: int = 1000,
    confidence_level: float = 0.95,
    statistic: str = 'sharpe'
) -> Dict:
    """Bootstrap 检验"""
    stats = []
    n = len(returns)
    
    for _ in range(n_bootstrap):
        # 有放回抽样
        sample = returns.sample(n=n, replace=True)
        
        if statistic == 'sharpe':
            stat = sample.mean() / sample.std() * np.sqrt(252)
        elif statistic == 'mean':
            stat = sample.mean() * 252
        
        stats.append(stat)
    
    stats = np.array(stats)
    alpha = 1 - confidence_level
    
    return {
        'mean': np.mean(stats),
        'std': np.std(stats),
        'ci_low': np.percentile(stats, alpha/2 * 100),
        'ci_high': np.percentile(stats, (1 - alpha/2) * 100)
    }
```

#### 多重检验校正

```python
def multiple_testing_correction(
    self,
    p_values: List[float],
    method: str = 'bonferroni'
) -> np.ndarray:
    """多重检验校正"""
    p_values = np.array(p_values)
    n = len(p_values)
    
    if method == 'bonferroni':
        # Bonferroni 校正：最保守
        return np.minimum(p_values * n, 1.0)
    
    elif method == 'fdr':
        # Benjamini-Hochberg FDR 校正
        sorted_idx = np.argsort(p_values)
        sorted_p = p_values[sorted_idx]
        
        adjusted = np.zeros(n)
        for i, p in enumerate(sorted_p):
            adjusted[sorted_idx[i]] = min(p * n / (i + 1), 1.0)
        
        return adjusted
```

---

## 📊 平台对比测试结果 (v1.2.0)

| 指标 | 数量 | 比例 |
|------|------|------|
| 差异 < 5% | 14 | 48% |
| 差异 5-10% | 8 | 28% |
| 差异 10-15% | 5 | 17% |
| 差异 > 15% | 2 | 7% |

- ✅ **76% 指标差异 < 10%**
- ✅ **最大回撤差异 < 2%**

### 代码质量

- ✅ 类型提示完整
- ✅ 文档字符串详细
- ✅ 错误处理友好
- ✅ 降级处理优雅
- ✅ 设计模式应用得当
- ✅ 平台对比验证通过

---

### 8. 模型管理器（v2.0.0 新增）

模型管理器的详细说明请参见 [12. 模型管理器](#12-模型管理器-ml_modelsmodel_managerpy)。

主要功能：
- **版本控制**: 自动生成带时间戳的模型 ID
- **元数据管理**: JSON 格式存储模型参数、指标、特征列
- **大模型压缩**: 超过 50MB 自动使用 gzip 压缩
- **存储配额**: 支持按时间（天）和空间（GB）清理
- **完整性校验**: MD5 校验和验证

---

## 📊 平台对比测试结果 (v1.2.0)

| 指标 | 数量 | 比例 |
|------|------|------|
| 差异 < 5% | 14 | 48% |
| 差异 5-10% | 8 | 28% |
| 差异 10-15% | 5 | 17% |
| 差异 > 15% | 2 | 7% |

- ✅ **76% 指标差异 < 10%**
- ✅ **最大回撤差异 < 2%**

### 代码质量

- ✅ 类型提示完整
- ✅ 文档字符串详细
- ✅ 错误处理友好
- ✅ 降级处理优雅
- ✅ 设计模式应用得当
- ✅ 平台对比验证通过
- ✅ ML 模块单元测试覆盖（42 个测试用例）

---

## 🔧 基础设施工具 (v2.1.0 新增)

### 1. 全局种子与配置 (`configs/strategy/global.yaml`)

集中管理随机种子与路径，确保实验可复现：

```yaml
# configs/strategy/global.yaml
random_seed:
  global: 2025
  numpy: 2025
  torch: 2025
data_root: data
results_dir: validation_results
```

在任意入口脚本中，只需调用 `bootstrap_runtime()` 即可一次性加载配置并应用种子：

```python
from quantlab.strategy_lab.core.bootstrap import bootstrap_runtime

config = bootstrap_runtime()  # 加载 global.yaml，设置 np/random/torch 种子
print(config.get("data_root"))  # -> "data"
```

### 2. 数据校验脚本 (`scripts/validate_data.py`)

基于 `data/schema.yaml` 对下载数据进行完整性校验（缺失率、范围、重复、排序）：

```bash
# 运行校验，输出 JSON 报告
python scripts/validate_data.py --schema data/schema.yaml --report validation_results/data_check.json

# CI 严格模式：有警告即返回非零退出码
python scripts/validate_data.py --fail-on-warn
```

`schema.yaml` 示例：

```yaml
datasets:
  - name: weekly_market_breadth
    path: weekly/market_breadth.csv
    required_columns: [Above_MA50_Ratio, limit_up_down_ratio]
    checks:
      max_missing_ratio: 0.15
      enforce_monotonic_index: true
    ranges:
      Above_MA50_Ratio: [0, 1]
      limit_up_down_ratio: [0, 500]
```

### 3. 特征构建与重放 (`data/feature_store.py`)

`FeatureTransformer` 提供 `fit/transform/save/load` 接口，训练时保存参数，推理时复用：

```python
from quantlab.strategy_lab.data import FeatureTransformer
import pandas as pd

df = pd.read_csv("data/feature_store/weekly/market_breadth.csv", index_col=0, parse_dates=True)

specs = [
    {"column": "Above_MA50_Ratio", "method": "rolling_zscore", "window": 52},
    {"column": "limit_up_down_ratio", "method": "zscore"},
]

transformer = FeatureTransformer(specs)
df_transformed = transformer.fit_transform(df)

# 保存参数供推理复用
transformer.save("models/feature_params.json")

# 推理时加载
transformer2 = FeatureTransformer.load("models/feature_params.json")
df_new = transformer2.transform(new_data)
```

### 4. 冒烟测试 (`tests/test_backtest_smoke.py`)

使用固定小型 fixtures 快速验证信号/仓位/PnL 管道：

```bash
# 仅运行 smoke 标记测试
pytest -k smoke -v

# 跳过慢速测试
pytest -m "not slow"
```

---

*文档更新时间: 2025-12-02*  
*项目版本: v2.1.0*
