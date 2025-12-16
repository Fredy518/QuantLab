# HikyuuProvider

<cite>
**本文引用的文件**
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py)
- [interface.py](file://src/quantlab/data/providers/interface.py)
- [postgres.py](file://src/quantlab/data/providers/postgres.py)
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py)
- [test_hikyuu_provider.py](file://tests/test_core/test_hikyuu_provider.py)
- [hikyuu_provider_demo.ipynb](file://examples/hikyuu_provider_demo.ipynb)
- [README_HIKYUU_DEMO.md](file://examples/README_HIKYUU_DEMO.md)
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
HikyuuProvider 是 QuantLab 回测侧的数据提供者，专为回测环境设计，以只读模式安全访问 hikyuu store 中的分钟级与日级 K 线数据，并提供交易日历、K 线与技术指标的高效获取能力。其目标是在保证回测环境纯净与稳定的前提下，最大化回测性能与灵活性，支持高频策略研究与多周期分析。

## 项目结构
围绕 HikyuuProvider 的相关代码分布在以下模块：
- 数据提供者接口层：定义研究侧与回测侧抽象接口
- HikyuuProvider 实现：回测侧专用数据提供者
- PostgreSQL 提供者：研究侧数据提供者（与 HikyuuProvider 形成环境隔离）
- 回测引擎适配器：与 hikyuu 引擎对接，统一回测结果输出
- 测试与示例：覆盖初始化、只读保护、数据访问、错误处理与演示

```mermaid
graph TB
subgraph "数据提供者接口"
I1["BacktestDataProvider<br/>接口"]
I2["ResearchDataProvider<br/>接口"]
end
subgraph "回测侧实现"
P1["HikyuuProvider<br/>回测侧只读访问"]
end
subgraph "研究侧实现"
P2["PostgresRawProvider<br/>研究侧读取"]
end
subgraph "回测引擎"
E1["HikyuuBacktestEngine<br/>适配器"]
end
I1 --> P1
I2 --> P2
P1 --> E1
```

图表来源
- [interface.py](file://src/quantlab/data/providers/interface.py#L98-L133)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L119-L187)
- [postgres.py](file://src/quantlab/data/providers/postgres.py#L21-L77)
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L32-L121)

章节来源
- [interface.py](file://src/quantlab/data/providers/interface.py#L98-L133)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L119-L187)
- [postgres.py](file://src/quantlab/data/providers/postgres.py#L21-L77)
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L32-L121)

## 核心组件
- HikyuuProvider（回测侧只读数据提供者）
  - 提供 get_kdata、get_indicator、get_calendar 等方法
  - 严格只读，防止对 hikyuu store 的意外修改
  - 支持分钟级（>=5 分钟）与日线级 K 线
  - 提供 DataFrame 转换方法（研究侧使用）

- BacktestDataProvider（回测侧接口）
  - 定义回测侧抽象接口，鼓励子类返回引擎原生对象以获得最佳性能

- PostgresRawProvider（研究侧接口）
  - 定义研究侧接口，返回标准化 pandas DataFrame，便于研究与特征工程

- HikyuuBacktestEngine（回测引擎适配器）
  - 将策略回测结果统一为 BacktestResult，支持 price_data 直接回测或从 DB/CSV 加载

章节来源
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L119-L187)
- [interface.py](file://src/quantlab/data/providers/interface.py#L98-L133)
- [postgres.py](file://src/quantlab/data/providers/postgres.py#L21-L77)
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L32-L121)

## 架构总览
HikyuuProvider 作为回测侧数据提供者，遵循“研究侧/回测侧分离”的环境隔离原则：
- 研究侧使用 PostgresRawProvider，直接连接数据库，返回 DataFrame，便于特征工程与分析
- 回测侧使用 HikyuuProvider，只读访问 hikyuu store，返回 hikyuu 原生对象（KData/Indicator），提升回测性能
- 回测引擎适配器 HikyuuBacktestEngine 将策略回测结果统一为 BacktestResult，便于评估与可视化

```mermaid
sequenceDiagram
participant Strat as "策略"
participant Engine as "HikyuuBacktestEngine"
participant Prov as "HikyuuProvider"
participant HKU as "hikyuu store"
participant Cal as "交易日历"
Strat->>Engine : "run_backtest(...)"
Engine->>Prov : "get_calendar(start,end)"
Prov->>HKU : "查询交易日历"
HKU-->>Prov : "返回日历列表"
Prov-->>Engine : "日历列表"
Engine->>Prov : "get_kdata(symbol,start,end,ktype)"
Prov->>HKU : "读取 KData"
HKU-->>Prov : "返回 KData"
Prov-->>Engine : "KData"
Engine-->>Strat : "BacktestResult"
```

图表来源
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L54-L121)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L414-L487)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L211-L307)

## 详细组件分析

### HikyuuProvider 类设计与职责
- 角色定位
  - 回测侧只读数据提供者，优先返回 hikyuu 原生对象（KData/Indicator），兼顾研究侧 DataFrame 转换
- 关键方法
  - get_kdata：获取 hikyuu 原生 KData 对象，支持分钟级（>=5 分钟）与日线级
  - get_indicator：获取 hikyuu 原生 Indicator 对象，便于指标计算
  - get_calendar：获取指定日期范围内的交易日历
  - get_bars_as_dataframe：将 KData 转换为 DataFrame，便于研究侧分析
- 初始化与只读保护
  - 显式要求传入 store_path 或设置环境变量 HIKYUU_DATA_DIR，避免隐式默认路径
  - 检查路径存在性与可读性
  - 初始化 hikyuu（load_hikyuu 或 init_hikyuu），失败直接抛错
  - 检测 store_path 是否可写，若可写发出警告，提示只读风险

```mermaid
classDiagram
class BacktestDataProvider {
+get_calendar(start,end) datetime[]
}
class HikyuuProvider {
-store_path Path
+__init__(store_path)
+get_kdata(symbol,start,end,ktype) KData
+get_indicator(symbol,name,*args,**kwargs) Indicator
+get_calendar(start,end) datetime[]
+get_bars_as_dataframe(symbols,start,end,freq) DataFrame
-_ensure_readonly()
}
BacktestDataProvider <|-- HikyuuProvider
```

图表来源
- [interface.py](file://src/quantlab/data/providers/interface.py#L98-L133)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L119-L187)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L211-L307)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L308-L413)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L414-L487)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L488-L621)

章节来源
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L119-L187)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L211-L307)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L308-L413)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L414-L487)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L488-L621)

### get_kdata 方法流程
- 输入校验：symbol 非空、start_date < end_date、ktype 支持
- 规范化 ktype：字符串映射到 hikyuu Query 常量
- 符号归一化：兼容 “000001.SZ” 与 “SZ000001” 等格式
- 获取 StockManager 与 Stock 对象
- 构造 Query（含日期与周期），调用 stock.get_kdata
- 返回 KData，空数据时记录告警

```mermaid
flowchart TD
Start(["进入 get_kdata"]) --> CheckSymbol["校验 symbol 非空"]
CheckSymbol --> CheckDate["校验 start < end"]
CheckDate --> NormalizeKType["规范化 ktype"]
NormalizeKType --> NormalizeSymbol["归一化 symbol 格式"]
NormalizeSymbol --> GetStockMgr["获取 StockManager/Stock"]
GetStockMgr --> BuildQuery["构建 Query(日期+周期)"]
BuildQuery --> FetchKData["调用 stock.get_kdata"]
FetchKData --> EmptyCheck{"KData 为空?"}
EmptyCheck --> |是| WarnEmpty["记录告警"]
EmptyCheck --> |否| LogSuccess["记录成功日志"]
WarnEmpty --> ReturnKData["返回 KData"]
LogSuccess --> ReturnKData
ReturnKData --> End(["退出"])
```

图表来源
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L211-L307)

章节来源
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L211-L307)

### get_indicator 方法流程
- 输入校验：symbol 与 indicator_name 非空
- 归一化 symbol
- 获取 StockManager 与 Stock
- 优先通过 hikyuu 指标函数（如 MA、MACD）获取 Indicator
- 若未找到对应函数，尝试通用构造
- 返回 Indicator，异常时记录错误并抛出

```mermaid
flowchart TD
Start(["进入 get_indicator"]) --> CheckInputs["校验 symbol 与 indicator_name"]
CheckInputs --> NormalizeSymbol["归一化 symbol"]
NormalizeSymbol --> GetStockMgr["获取 StockManager/Stock"]
GetStockMgr --> TryFunc["尝试 hikyuu 指标函数"]
TryFunc --> Found{"找到函数?"}
Found --> |是| BuildInd["构造 Indicator"]
Found --> |否| Fallback["尝试通用构造"]
BuildInd --> ReturnInd["返回 Indicator"]
Fallback --> ReturnInd
ReturnInd --> End(["退出"])
```

图表来源
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L308-L413)

章节来源
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L308-L413)

### get_calendar 方法流程
- 输入校验：start_date < end_date
- 获取 StockManager
- 构造 Query（日期范围）
- 调用 StockManager.get_trading_calendar 获取日历
- 转换为 Python datetime 列表并返回，异常时记录错误并抛出

```mermaid
flowchart TD
Start(["进入 get_calendar"]) --> CheckDate["校验 start < end"]
CheckDate --> GetSM["获取 StockManager"]
GetSM --> BuildQuery["构建 Query(日期范围)"]
BuildQuery --> FetchCal["调用 get_trading_calendar"]
FetchCal --> EmptyCheck{"日历为空?"}
EmptyCheck --> |是| WarnEmpty["记录告警并返回 []"]
EmptyCheck --> |否| Convert["转换 Datetime 列表"]
Convert --> ReturnCal["返回日历列表"]
WarnEmpty --> End(["退出"])
ReturnCal --> End
```

图表来源
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L414-L487)

章节来源
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L414-L487)

### get_bars_as_dataframe 方法流程
- 输入校验：symbols 非空、start_date < end_date、频率映射合法
- 遍历 symbols，调用 get_kdata 获取 KData
- 遍历 KData 记录，组装 DataFrame 行
- 设置 MultiIndex（date, symbol），转换数值列类型
- 返回 DataFrame，异常时记录错误并抛出

```mermaid
flowchart TD
Start(["进入 get_bars_as_dataframe"]) --> CheckInputs["校验输入与频率映射"]
CheckInputs --> LoopSymbols["遍历 symbols"]
LoopSymbols --> GetKData["调用 get_kdata"]
GetKData --> EmptyCheck{"KData 为空?"}
EmptyCheck --> |是| WarnSkip["记录告警并跳过"]
EmptyCheck --> |否| BuildRows["遍历 KData 记录组装行"]
BuildRows --> AppendDF["追加到数据列表"]
WarnSkip --> NextSymbol["下一个 symbol"]
AppendDF --> NextSymbol
NextSymbol --> Done{"遍历完成?"}
Done --> |否| LoopSymbols
Done --> |是| MakeDF["构造 DataFrame 并设置 MultiIndex"]
MakeDF --> ConvertTypes["转换数值列类型"]
ConvertTypes --> ReturnDF["返回 DataFrame"]
ReturnDF --> End(["退出"])
```

图表来源
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L488-L621)

章节来源
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L488-L621)

### 环境隔离与只读保护
- 研究侧与回测侧分离
  - 研究侧使用 PostgresRawProvider，直接连接数据库返回 DataFrame
  - 回测侧使用 HikyuuProvider，只读访问 hikyuu store，返回 hikyuu 原生对象
- 只读保护
  - 初始化阶段检测 store_path 是否可写，若可写发出警告
  - 通过严格的路径检查与日志记录，降低误操作风险

章节来源
- [postgres.py](file://src/quantlab/data/providers/postgres.py#L21-L77)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L161-L196)

### 与回测引擎的协作
- HikyuuBacktestEngine
  - 接受策略对象，调用策略的 run_backtest(...)，并将结果转换为统一 BacktestResult
  - 当未提供 price_data 时，尝试从 DB/CSV 加载（研究侧可选）
- 与 HikyuuProvider 的配合
  - 回测侧通过 HikyuuProvider 获取 hikyuu 原生 KData/Indicator，保证性能
  - 研究侧通过 PostgresRawProvider 获取 DataFrame，便于特征工程

章节来源
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L54-L121)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L211-L307)

## 依赖关系分析
- HikyuuProvider 依赖
  - hikyuu 库：Stock、KData、Query、Datetime 等原生对象
  - BacktestDataProvider 接口：继承以统一回测侧接口
- 与研究侧 Provider 的关系
  - PostgresRawProvider 返回 DataFrame，与 HikyuuProvider 的原生对象形成互补
- 与回测引擎的关系
  - HikyuuBacktestEngine 通过 HikyuuProvider 获取数据，统一回测结果

```mermaid
graph LR
HKU["hikyuu 库"] --> HP["HikyuuProvider"]
IF["BacktestDataProvider 接口"] --> HP
PR["PostgresRawProvider"] --> ENG["HikyuuBacktestEngine"]
HP --> ENG
```

图表来源
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L119-L187)
- [interface.py](file://src/quantlab/data/providers/interface.py#L98-L133)
- [postgres.py](file://src/quantlab/data/providers/postgres.py#L21-L77)
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L32-L121)

章节来源
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L119-L187)
- [interface.py](file://src/quantlab/data/providers/interface.py#L98-L133)
- [postgres.py](file://src/quantlab/data/providers/postgres.py#L21-L77)
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L32-L121)

## 性能考量
- 回测侧优先使用 hikyuu 原生对象（KData/Indicator），避免 DataFrame 转换开销
- get_bars_as_dataframe 会进行对象到 DataFrame 的转换，适合研究侧分析
- 交易日历与 KData 获取均通过 hikyuu store 直接查询，减少中间层成本
- 只读模式有助于避免因写入引发的额外系统开销与潜在崩溃

[本节为一般性指导，无需引用具体文件]

## 故障排查指南
- 初始化失败
  - 未设置 HIKYUU_DATA_DIR 且未传入 store_path：会显式抛出错误，避免隐式默认路径
  - store_path 不存在或不可读：抛出 FileNotFoundError/PermissionError
  - hikyuu 初始化失败：抛出 RuntimeError，建议使用官方初始化入口
- 数据访问异常
  - get_kdata/get_indicator/get_calendar 参数非法：抛出 ValueError
  - 无法获取数据：记录告警并抛出 RuntimeError
- 只读保护
  - 若 store_path 可写，会发出警告，提示只读风险
- 测试验证
  - 单元测试覆盖初始化参数、只读保护、参数校验与错误处理
  - 集成测试依赖本地 hikyuu store，验证 get_calendar、get_kdata、get_indicator、DataFrame 转换等

章节来源
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L161-L196)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L211-L307)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L308-L413)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L414-L487)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L488-L621)
- [test_hikyuu_provider.py](file://tests/test_core/test_hikyuu_provider.py#L45-L114)
- [test_hikyuu_provider.py](file://tests/test_core/test_hikyuu_provider.py#L115-L173)
- [test_hikyuu_provider.py](file://tests/test_core/test_hikyuu_provider.py#L174-L209)
- [test_hikyuu_provider.py](file://tests/test_core/test_hikyuu_provider.py#L200-L276)
- [test_hikyuu_provider.py](file://tests/test_core/test_hikyuu_provider.py#L278-L307)

## 结论
HikyuuProvider 通过严格的只读保护与高性能的原生对象访问，为回测侧提供了稳定、可靠的分钟级与日级数据服务。其与研究侧 PostgresRawProvider 的环境隔离，确保了回测环境的纯净与可控。结合 HikyuuBacktestEngine，可在统一结果格式下完成策略回测与评估。对于高频策略研究与多周期分析，HikyuuProvider 提供了关键支撑能力。

[本节为总结性内容，无需引用具体文件]

## 附录

### 配置与使用要点
- 初始化
  - 显式传入 store_path 或设置环境变量 HIKYUU_DATA_DIR
  - 确保路径存在且可读
- 获取数据
  - 回测侧优先使用 get_kdata 获取 hikyuu 原生 KData
  - 研究侧可使用 get_bars_as_dataframe 获取 DataFrame
- 交易日历
  - 使用 get_calendar 获取指定日期范围内的交易日列表
- 技术指标
  - 使用 get_indicator 获取 hikyuu 原生 Indicator 对象

章节来源
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L119-L187)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L211-L307)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L308-L413)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L414-L487)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L488-L621)
- [README_HIKYUU_DEMO.md](file://examples/README_HIKYUU_DEMO.md#L41-L85)
- [hikyuu_provider_demo.ipynb](file://examples/hikyuu_provider_demo.ipynb#L107-L119)

### 与 QuantLab 回测引擎的协同
- HikyuuBacktestEngine 接受策略 run_backtest(...) 输出，统一转换为 BacktestResult
- 可直接传入 price_data（DataFrame，包含 close 列，index 为日期）进行回测
- 未提供 price_data 时，尝试从 DB/CSV 加载（研究侧便利功能）

章节来源
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L54-L121)
- [hikyuu_adapter.py](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L122-L153)