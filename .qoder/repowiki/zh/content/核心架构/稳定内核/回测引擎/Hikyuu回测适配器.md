# Hikyuu回测适配器

<cite>
**本文引用的文件**
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py)
- [interface.py](file://src/quantlab/engines/backtest/interface.py)
- [test_hikyuu_adapter.py](file://tests/test_hikyuu_adapter.py)
- [timing_strategy.py](file://src/quantlab/strategy_lab/strategies/timing_strategy.py)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py)
- [README_HIKYUU_DEMO.md](file://examples/README_HIKYUU_DEMO.md)
- [SOURCE_CODE_GUIDE.md](file://docs/strategy_lab/SOURCE_CODE_GUIDE.md)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构总览](#架构总览)
5. [详细组件分析](#详细组件分析)
6. [依赖关系分析](#依赖关系分析)
7. [性能考量](#性能考量)
8. [故障排查指南](#故障排查指南)
9. [结论](#结论)
10. [附录](#附录)

## 简介
本文件深入解析 HikyuuBacktestEngine 适配器的实现机制，说明其如何实现 BacktestEngineInterface 接口以统一回测流程。文档覆盖以下要点：
- 适配器如何加载策略信号与价格数据
- 如何调用 Hikyuu 框架执行回测
- 如何处理交易指令、模拟订单执行、更新持仓与计算交易成本
- 如何生成统一的 BacktestResult 并产出绩效报告
- 信号格式要求、参数配置方式与核心模块交互流程
- 常见集成问题的排查方法

## 项目结构
围绕回测适配器的关键文件组织如下：
- 引擎接口与结果模型：src/quantlab/engines/backtest/interface.py
- Hikyuu 适配器：src/quantlab/engines/backtest/hikyuu_adapter.py
- 策略示例（具备 run_backtest(...) 能力）：src/quantlab/strategy_lab/strategies/timing_strategy.py
- 数据提供者（HikyuuStore 访问）：src/quantlab/data/providers/hikyuu.py
- 适配器单元测试：tests/test_hikyuu_adapter.py
- Hikyuu Provider 演示文档：examples/README_HIKYUU_DEMO.md
- 策略回测实现细节文档：docs/strategy_lab/SOURCE_CODE_GUIDE.md

```mermaid
graph TB
subgraph "回测引擎层"
IF["BacktestEngine 接口<br/>BacktestResult 数据类"]
AD["HikyuuBacktestEngine 适配器"]
end
subgraph "策略层"
STRAT["策略对象<br/>run_backtest(...)"]
end
subgraph "数据层"
HKY["HikyuuProvider<br/>只读访问 store"]
RAW["PostgresRawProvider<br/>DB/CSV 备用加载"]
end
IF --> AD
AD --> STRAT
AD --> RAW
AD --> HKY
```

图表来源
- [interface.py](file://src/quantlab/engines/backtest/interface.py#L1-L170)
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L1-L256)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L1-L621)

章节来源
- [interface.py](file://src/quantlab/engines/backtest/interface.py#L1-L170)
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L1-L256)

## 核心组件
- BacktestEngine 接口与 BacktestResult 数据类：定义统一的回测入口与结果格式，确保不同引擎返回一致的对象结构，便于后续分析与持久化。
- HikyuuBacktestEngine 适配器：实现 BacktestEngine.run(...)，负责：
  - 参数校验与数据准备（price_data 或 ts_code）
  - 调用策略的 run_backtest(...) 并接收原始回测结果
  - 将原始结果转换为统一 BacktestResult，包含权益曲线、交易记录、持仓、指标与元数据
- 策略示例 TimingStrategy：提供 run_backtest(...)，内部实现订单执行模拟、持仓更新与交易成本计算，输出包含交易清单与权益曲线的原始结果。
- 数据提供者 HikyuuProvider：提供只读访问 hikyuu store 的能力，支持分钟级与日线级数据；适配器在未提供 price_data 时可回退到 DB/CSV 加载。

章节来源
- [interface.py](file://src/quantlab/engines/backtest/interface.py#L1-L170)
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L1-L256)
- [timing_strategy.py](file://src/quantlab/strategy_lab/strategies/timing_strategy.py#L417-L800)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L1-L621)

## 架构总览
下图展示了从调用 HikyuuBacktestEngine.run(...) 到最终产出统一 BacktestResult 的端到端流程。

```mermaid
sequenceDiagram
participant U as "调用方"
participant E as "HikyuuBacktestEngine"
participant S as "策略对象"
participant P as "数据提供者/加载器"
U->>E : 调用 run(strategy, start_date, end_date, initial_capital, **kwargs)
E->>E : 校验 kwargsprice_data/ts_code/commission/rebalance_freq
alt 未提供 price_data
E->>P : 尝试从 DB/CSV 加载ts_code, start_date, end_date, data_dir
P-->>E : 返回 DataFrame包含 close 等列
end
E->>S : 调用 run_backtest(price_data, start_date, end_date, initial_capital, commission, rebalance_freq)
S-->>E : 返回原始回测结果包含 equity_curve/trades 等
E->>E : 转换为 BacktestResult构建 trades/positions/metrics/run_meta
E-->>U : 返回 BacktestResult
```

图表来源
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L54-L206)
- [timing_strategy.py](file://src/quantlab/strategy_lab/strategies/timing_strategy.py#L417-L800)

## 详细组件分析

### HikyuuBacktestEngine 适配器
- 职责与设计
  - 实现 BacktestEngine.run(...)，统一回测入口
  - 支持直接传入 price_data（推荐），或在未提供时尝试从 DB/CSV 加载
  - 将策略 run_backtest(...) 的原始结果转换为统一 BacktestResult
- 关键流程
  - 参数准备：校验 price_data 或 ts_code，读取 commission 与 rebalance_freq
  - 数据加载：优先使用传入 price_data；否则尝试 PostgresRawProvider 与 CSV
  - 调用策略：调用 strategy.run_backtest(...) 并接收原始结果
  - 结果转换：提取 equity_curve、trades、指标，构建 positions，填充 run_meta
- 信号与订单执行
  - 适配器不直接处理订单执行，而是复用策略内部的执行逻辑（如 TimingStrategy）
  - 适配器负责将策略输出标准化为统一 BacktestResult，包括交易清单与权益曲线

```mermaid
flowchart TD
Start(["进入 run()"]) --> CheckPrice["检查是否提供 price_data"]
CheckPrice --> |是| UsePrice["使用传入 price_data"]
CheckPrice --> |否| LoadTS["尝试 ts_code 加载"]
LoadTS --> LoadDB{"DB/CSV 加载成功?"}
LoadDB --> |是| UsePrice
LoadDB --> |否| RaiseErr["抛出 ValueError缺少数据源"]
UsePrice --> CallStrat["调用策略 run_backtest(...)"]
CallStrat --> Convert["转换为 BacktestResult"]
Convert --> BuildPos["构建 positions基于 equity_curve 与 trades"]
BuildPos --> ExtractMetrics["提取指标total_return/annual_return/volatility/sharpe/max_drawdown/win_rate/total_trades/trigger_counts"]
ExtractMetrics --> ReturnRes["返回 BacktestResult"]
```

图表来源
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L54-L206)

章节来源
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L1-L256)
- [test_hikyuu_adapter.py](file://tests/test_hikyuu_adapter.py#L1-L207)

### BacktestEngine 接口与 BacktestResult
- BacktestEngine 抽象接口：定义统一的 run(...) 方法签名，确保所有回测引擎返回 BacktestResult
- BacktestResult 数据类：统一字段包括 equity_curve、trades、positions、metrics、logs、output_path、run_meta，并提供 save() 将结果序列化为 CSV/JSON

```mermaid
classDiagram
class BacktestEngine {
+run(strategy, start_date, end_date, initial_capital, **kwargs) BacktestResult
}
class HikyuuBacktestEngine {
+run(strategy, start_date, end_date, initial_capital, **kwargs) BacktestResult
-_load_price_data(ts_code, start_date, end_date, data_dir) DataFrame
-_convert_result(raw_result, start_date, end_date, initial_capital, commission, rebalance_freq) BacktestResult
-_extract_metrics(raw_result) dict
-_build_positions(equity_curve, trades_df) DataFrame
}
class BacktestResult {
+equity_curve : Series
+trades : DataFrame
+positions : DataFrame
+metrics : Dict
+logs : List
+output_path : Path
+run_meta : Dict
+save(output_dir) Path
}
BacktestEngine <|-- HikyuuBacktestEngine
```

图表来源
- [interface.py](file://src/quantlab/engines/backtest/interface.py#L1-L170)
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L1-L256)

章节来源
- [interface.py](file://src/quantlab/engines/backtest/interface.py#L1-L170)

### 策略信号与订单执行模拟（以 TimingStrategy 为例）
- 信号格式要求
  - 策略需提供 run_backtest(...) 方法，输入 price_data（至少包含 close 列，索引为日期），start_date/end_date、initial_capital、commission、rebalance_freq
  - 策略内部维护交易清单（trades）与权益曲线（equity_curve），并计算指标（total_return/annual_return/volatility/sharpe/max_drawdown/win_rate/total_trades/trigger_counts）
- 订单执行模拟与持仓更新
  - 支持每日、周度、月度调仓频率控制
  - 买入/卖出时考虑手续费（commission），并采用整数持仓
  - 多阈值资金管理模式下，根据指标值动态调整目标仓位，再根据 size_diff 执行买卖
  - 二元信号模式下，依据环境/条件/信号/止损/止盈触发决定是否交易
- 交易成本计算
  - 买入：总支出 = 买入金额 × (1 + commission)
  - 卖出：实收 = 卖出金额 × (1 - commission)
  - 通过“先算目标金额，再考虑佣金上限”的方式，确保实际成交尽可能贴近目标

```mermaid
flowchart TD
Loop["逐日循环"] --> Rebal{"是否需要调仓？"}
Rebal --> |否| RecordEq["记录当日权益"] --> NextDay["下一日"]
Rebal --> |是| Mode{"多阈值模式？"}
Mode --> |是| CalcTarget["计算目标仓位/目标价值/目标手数"]
CalcTarget --> SizeDiff["size_diff = target_size - current_size"]
SizeDiff --> Buy{"size_diff > 0 ?"}
Buy --> |是| BuyExec["买入整数手数，考虑 commission"]
Buy --> |否| Sell{"size_diff < 0 ?"}
Sell --> |是| SellExec["卖出整数手数，考虑 commission"]
Sell --> |否| NoOp["无交易"]
Mode --> |否| SignalMode["二元信号模式"]
SignalMode --> HasPos{"是否有持仓？"}
HasPos --> |否| CheckBuy["should_buy?"]
CheckBuy --> |是| BuyExec2["买入整数手数，考虑 commission"]
CheckBuy --> |否| RecordEq2["记录权益"] --> NextDay
HasPos --> |是| CheckSell["should_sell?"]
CheckSell --> |是| SellExec2["卖出整数手数"]
CheckSell --> |否| RecordEq3["记录权益"] --> NextDay
BuyExec --> RecordEq --> NextDay
SellExec --> RecordEq --> NextDay
NoOp --> RecordEq --> NextDay
BuyExec2 --> RecordEq2 --> NextDay
SellExec2 --> RecordEq3 --> NextDay
```

图表来源
- [timing_strategy.py](file://src/quantlab/strategy_lab/strategies/timing_strategy.py#L417-L800)
- [SOURCE_CODE_GUIDE.md](file://docs/strategy_lab/SOURCE_CODE_GUIDE.md#L612-L1659)

章节来源
- [timing_strategy.py](file://src/quantlab/strategy_lab/strategies/timing_strategy.py#L417-L800)
- [SOURCE_CODE_GUIDE.md](file://docs/strategy_lab/SOURCE_CODE_GUIDE.md#L612-L1659)

### 数据加载与回退机制
- 优先使用传入 price_data（DataFrame，包含 close 列，索引为日期）
- 未提供 price_data 时，适配器尝试：
  - 通过 PostgresRawProvider 从数据库加载
  - 回退到 CSV（data/index_price.csv），按日期区间切片
- 若均失败，抛出 ValueError 提示提供 price_data 或配置数据源

```mermaid
flowchart TD
A["未提供 price_data?"] --> |是| B["尝试 PostgresRawProvider.get_bars(...)"]
B --> C{"DB 加载成功？"}
C --> |是| D["返回 DataFrame"]
C --> |否| E["读取 CSV data/index_price.csv"]
E --> F{"CSV 存在且日期匹配？"}
F --> |是| G["返回 DataFrame"]
F --> |否| H["抛出 ValueError提示提供 price_data 或配置 DB/CSV"]
A --> |否| D
```

图表来源
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L122-L153)

章节来源
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L122-L153)

### 统一结果转换与指标提取
- 适配器从策略原始结果中提取：
  - equity_curve（Series，DatetimeIndex）
  - trades（DataFrame，至少包含 date/action/price/position/trigger 等列）
  - 指标：total_return、annual_return、volatility、sharpe_ratio、max_drawdown、win_rate、total_trades、trigger_counts
- 适配器构建 positions（DataFrame，包含 date、position、position_value），其中 position_value = equity_curve × position
- run_meta 包含 engine、start_date、end_date、initial_capital、commission、rebalance_freq、store_path、strategy 等信息

章节来源
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L154-L206)

## 依赖关系分析
- 适配器依赖
  - BacktestEngine/BacktestResult 接口定义（统一结果格式）
  - 策略对象（需提供 run_backtest(...)）
  - 数据加载器（PostgresRawProvider/CSV）
  - HikyuuProvider（只读访问 store，用于演示与理解）
- 关键耦合点
  - 适配器与策略的耦合：通过 run_backtest(...) 约定接口
  - 适配器与数据加载器的耦合：通过 kwargs 传递 price_data 或 ts_code
  - 适配器与结果模型的耦合：通过 BacktestResult 统一输出

```mermaid
graph LR
AD["HikyuuBacktestEngine"] --> IF["BacktestEngine/BacktestResult"]
AD --> STRAT["策略.run_backtest(...)"]
AD --> RAW["PostgresRawProvider/CSV"]
AD --> HKY["HikyuuProvider演示用途"]
```

图表来源
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L1-L256)
- [interface.py](file://src/quantlab/engines/backtest/interface.py#L1-L170)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L1-L621)

章节来源
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L1-L256)
- [interface.py](file://src/quantlab/engines/backtest/interface.py#L1-L170)

## 性能考量
- 数据访问
  - 回测侧优先使用 Hikyuu 原生 KData 对象，减少 DataFrame 转换开销
  - 适配器支持直接传入 DataFrame，便于研究侧分析与快速验证
- 计算效率
  - 适配器仅做结果标准化与指标提取，不重写撮合逻辑
  - 策略内部的订单执行与成本计算在策略层完成，适配器透明复用
- I/O 与回退
  - 未提供 price_data 时，优先尝试 DB，失败再回退 CSV，避免不必要的网络请求

[本节为通用指导，无需列出章节来源]

## 故障排查指南
- 缺少 price_data 或 ts_code
  - 现象：调用 run(...) 抛出 ValueError
  - 处理：提供 price_data 或在 kwargs 中传入 ts_code 与 data_dir
  - 参考：适配器在未提供 price_data 时的加载逻辑
- DB/CSV 加载失败
  - 现象：DB 加载异常后回退 CSV，仍失败则抛错
  - 处理：确认数据库连接、ts_code 正确；或准备 data/index_price.csv 并确保日期区间匹配
- 策略未实现 run_backtest
  - 现象：TypeError，提示策略需提供 run_backtest(...)
  - 处理：确保策略对象实现 run_backtest(...) 并返回包含 equity_curve/trades 等属性的对象
- 信号格式不匹配
  - 现象：trades 列缺失或字段不完整
  - 处理：确保策略输出的 trades DataFrame 至少包含 date/action/price/position/trigger 等列
- 回测结果保存失败
  - 现象：BacktestResult.save() 写入异常
  - 处理：检查输出目录权限与路径有效性；BacktestResult 内部会将非序列化对象转换为可序列化形式

章节来源
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L87-L121)
- [test_hikyuu_adapter.py](file://tests/test_hikyuu_adapter.py#L95-L135)
- [interface.py](file://src/quantlab/engines/backtest/interface.py#L49-L130)

## 结论
HikyuuBacktestEngine 适配器通过实现 BacktestEngine 接口，将不同策略的回测结果统一为 BacktestResult，屏蔽了底层执行框架差异。其核心价值在于：
- 统一回测入口与结果格式，便于后续分析与报告生成
- 复用策略内部的订单执行与成本计算逻辑，避免重复造轮子
- 提供灵活的数据加载路径（DataFrame/DB/CSV），兼顾研究与工程化场景
- 通过清晰的参数与信号格式约定，降低集成与调试成本

[本节为总结，无需列出章节来源]

## 附录

### 信号格式与参数配置要点
- 策略 run_backtest(...) 输入
  - price_data：DataFrame，至少包含 close 列，索引为日期
  - start_date/end_date：字符串或日期对象
  - initial_capital：初始资金
  - commission：手续费率（默认 0.001）
  - rebalance_freq：调仓频率（'daily'/'weekly'/'monthly'，默认 'daily'）
- 策略输出（原始结果）
  - equity_curve：Series，DatetimeIndex
  - trades：列表或可迭代对象，元素包含 date/action/price/position/trigger 等属性
  - 指标：total_return、annual_return、volatility、sharpe_ratio、max_drawdown、win_rate、total_trades、trigger_counts
- 适配器输出（统一结果）
  - BacktestResult：包含 equity_curve、trades、positions、metrics、logs、output_path、run_meta

章节来源
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L54-L206)
- [timing_strategy.py](file://src/quantlab/strategy_lab/strategies/timing_strategy.py#L417-L800)
- [interface.py](file://src/quantlab/engines/backtest/interface.py#L1-L170)

### 与核心模块交互流程（示例）
- 使用 HikyuuProvider 获取数据（演示用途）
  - 初始化 HikyuuProvider（需设置 HIKYUU_DATA_DIR 或传入 store_path）
  - 获取日线/分钟级 KData 或 DataFrame
- 在适配器中使用 DataFrame
  - 直接传入 price_data（推荐）
  - 未提供时，适配器尝试 DB/CSV 加载

章节来源
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L1-L621)
- [README_HIKYUU_DEMO.md](file://examples/README_HIKYUU_DEMO.md#L1-L246)
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L122-L153)