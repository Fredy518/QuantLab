# PostgresRawProvider

<cite>
**本文引用的文件**
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py)
- [src/quantlab/data/providers/interface.py](file://src/quantlab/data/providers/interface.py)
- [src/data_infra/connection.py](file://src/data_infra/connection.py)
- [tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py)
- [docs/data_infra/DB_EXPLORATION_SUMMARY.md](file://docs/data_infra/DB_EXPLORATION_SUMMARY.md)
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
PostgresRawProvider 是研究侧的 PostgreSQL 数据提供者，专为从 alphadb（tushare schema）安全读取原始行情数据、交易日历和复权因子而设计。它面向研究侧“临时直连”场景，提供最小化的 OHLCV 原语能力，不返回预计算指标或复权价格，确保与 data_infra 层职责分离。其核心职责包括：
- 按资产类型智能分类与分组查询（股票、基金、国内指数、国际指数）
- 数据可用性验证的安全检查流程
- 统一返回标准化 pandas DataFrame（MultiIndex: trade_date, ts_code）

## 项目结构
PostgresRawProvider 位于研究侧数据管线中，与接口抽象、数据库连接管理、测试与文档协同工作。

```mermaid
graph TB
subgraph "研究侧数据提供者"
PRP["PostgresRawProvider<br/>src/quantlab/data/providers/postgres.py"]
RPI["ResearchDataProvider 接口<br/>src/quantlab/data/providers/interface.py"]
end
subgraph "数据库层"
CM["ConnectionManager<br/>src/data_infra/connection.py"]
DB["alphadb(tushare schema)<br/>stock_daily/fund_daily/index_factor_pro/index_global/others_calendar/stock_adjfactor/fund_adjfactor"]
end
subgraph "测试与文档"
TST["集成测试<br/>tests/test_core/test_postgres_provider.py"]
DOC["数据库探索文档<br/>docs/data_infra/DB_EXPLORATION_SUMMARY.md"]
end
PRP --> RPI
PRP --> CM
CM --> DB
TST --> PRP
DOC --> DB
```

图表来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L1-L120)
- [src/quantlab/data/providers/interface.py](file://src/quantlab/data/providers/interface.py#L1-L133)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L265-L443)
- [tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py#L1-L120)
- [docs/data_infra/DB_EXPLORATION_SUMMARY.md](file://docs/data_infra/DB_EXPLORATION_SUMMARY.md#L1-L80)

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L1-L120)
- [src/quantlab/data/providers/interface.py](file://src/quantlab/data/providers/interface.py#L1-L133)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L265-L443)
- [tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py#L1-L120)
- [docs/data_infra/DB_EXPLORATION_SUMMARY.md](file://docs/data_infra/DB_EXPLORATION_SUMMARY.md#L1-L80)

## 核心组件
- PostgresRawProvider：实现研究侧 OHLCV 原语读取、交易日历与复权因子读取，提供标准化 DataFrame 输出。
- ResearchDataProvider：研究侧接口抽象，约束返回类型与行为。
- ConnectionManager：数据库连接池与查询封装，提供 query_to_dataframe 能力。

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L21-L120)
- [src/quantlab/data/providers/interface.py](file://src/quantlab/data/providers/interface.py#L13-L96)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L385-L400)

## 架构总览
PostgresRawProvider 通过 ConnectionManager 与 alphadb 的 tushare schema 交互，按资产类型分组查询基础 OHLCV、交易日历与复权因子，并在返回前进行数据类型与索引规范化。

```mermaid
sequenceDiagram
participant Caller as "调用方"
participant Provider as "PostgresRawProvider"
participant ConnMgr as "ConnectionManager"
participant DB as "alphadb(tushare)"
Caller->>Provider : get_bars(symbols, start_date, end_date, frequency)
Provider->>Provider : 参数校验/日期归一化
Provider->>Provider : _classify_symbols(symbols)
Provider->>Provider : _verify_data_availability(groups, start/end)
alt 股票
Provider->>ConnMgr : query_to_dataframe(stock_daily)
ConnMgr->>DB : SELECT ... FROM stock_daily
DB-->>ConnMgr : rows
ConnMgr-->>Provider : DataFrame
else 基金
Provider->>ConnMgr : query_to_dataframe(fund_daily)
ConnMgr->>DB : SELECT ... FROM fund_daily
DB-->>ConnMgr : rows
ConnMgr-->>Provider : DataFrame
else 国内指数
Provider->>ConnMgr : query_to_dataframe(index_factor_pro)
ConnMgr->>DB : SELECT ... FROM index_factor_pro
DB-->>ConnMgr : rows
ConnMgr-->>Provider : DataFrame
else 国际指数
Provider->>ConnMgr : query_to_dataframe(index_global)
ConnMgr->>DB : SELECT ... FROM index_global
DB-->>ConnMgr : rows
ConnMgr-->>Provider : DataFrame
end
Provider->>Provider : 合并/设置MultiIndex/数值列规范化
Provider-->>Caller : DataFrame(MultiIndex)
```

图表来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L98-L169)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L385-L400)

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L98-L169)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L385-L400)

## 详细组件分析

### PostgresRawProvider 类图
```mermaid
classDiagram
class ResearchDataProvider {
+get_bars(symbols, start_date, end_date, frequency) pd.DataFrame
+get_calendar(start_date, end_date) List[datetime]
+get_adjust_factors(symbols, start_date, end_date) pd.DataFrame
}
class PostgresRawProvider {
-conn_manager : ConnectionManager
+__init__(db_config)
+get_bars(symbols, start_date, end_date, frequency) pd.DataFrame
+get_calendar(start_date, end_date) List[datetime]
+get_adjust_factors(symbols, start_date, end_date) pd.DataFrame
-_classify_symbols(symbols) Dict
-_classify_from_basic_tables(symbols) Dict
-_verify_data_availability(asset_groups, start_d, end_d) Dict
-_check_data_availability(symbols, table_name, start_d, end_d) List
-_verify_adjfactor_availability(asset_groups, start_d, end_d) Dict
-_get_known_codes(symbols) Dict
-_query_stock_daily(symbols, start_d, end_d) pd.DataFrame
-_query_fund_daily(symbols, start_d, end_d) pd.DataFrame
-_query_index_factor_pro(symbols, start_d, end_d) pd.DataFrame
-_query_index_global(symbols, start_d, end_d) pd.DataFrame
-_query_stock_adjfactor(symbols, start_d, end_d) pd.DataFrame
-_query_fund_adjfactor(symbols, start_d, end_d) pd.DataFrame
}
class ConnectionManager {
+query_to_dataframe(query, params) pd.DataFrame
+execute_query(query, params) List[Dict]
}
PostgresRawProvider --|> ResearchDataProvider
PostgresRawProvider --> ConnectionManager : "使用"
```

图表来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L21-L770)
- [src/quantlab/data/providers/interface.py](file://src/quantlab/data/providers/interface.py#L13-L96)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L265-L443)

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L21-L770)
- [src/quantlab/data/providers/interface.py](file://src/quantlab/data/providers/interface.py#L13-L96)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L265-L443)

### get_bars 方法：智能分类与分组查询
- 输入参数校验：symbols 非空、频率仅支持 '1d'、起止日期合法。
- 日期归一化：将 datetime 转为 date，避免类型不一致。
- 资产类型分类：
  - 国际指数：硬编码集合，优先识别，避免额外查询。
  - 其余代码：一次性查询 basic 表（stock_basic、hk_basic、fund_basic、index_basic）获取准确分类；对未分类代码采用启发式规则。
- 数据可用性验证：在最终查询前，按表检查 ts_code 在时间范围内的存在性，减少无效查询。
- 分组查询与合并：
  - 股票：stock_daily
  - 基金：fund_daily
  - 国内指数：index_factor_pro（仅 OHLCV 字段）
  - 国际指数：index_global
- 输出规范化：统一 trade_date 类型、设置 MultiIndex、数值列类型转换。

```mermaid
flowchart TD
Start(["进入 get_bars"]) --> Validate["参数校验<br/>symbols非空/频率1d/日期有效"]
Validate --> Normalize["日期归一化为 date"]
Normalize --> Classify["按资产类型分类<br/>国际指数硬编码 + basic表查询 + 启发式"]
Classify --> VerifyAvail["可用性验证<br/>按表检查 ts_code 存在性"]
VerifyAvail --> GroupByType{"按类型分组"}
GroupByType --> Stock["股票: stock_daily"]
GroupByType --> Fund["基金: fund_daily"]
GroupByType --> IndexCN["国内指数: index_factor_pro(OHLCV)"]
GroupByType --> IndexGL["国际指数: index_global"]
Stock --> Merge["合并 DataFrame"]
Fund --> Merge
IndexCN --> Merge
IndexGL --> Merge
Merge --> NormalizeOut["规范化输出<br/>trade_date->datetime/MultiIndex/数值列"]
NormalizeOut --> End(["返回 DataFrame"])
```

图表来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L98-L169)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L177-L353)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L354-L459)

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L98-L169)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L177-L353)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L354-L459)

### get_calendar 方法：交易日历读取
- 从 tushare.others_calendar 读取 SSE 交易所的交易日历（is_open=1）。
- 返回升序排列的 datetime 列表；若无数据则返回空列表。
- 查询利用索引（exchange, cal_date）避免全表扫描。

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L585-L652)

### get_adjust_factors 方法：复权因子读取
- 从 tushare.stock_adjfactor 与 tushare.fund_adjfactor 读取复权因子。
- 资产类型分类与可用性验证同 get_bars，港股因缺少复权因子表暂不支持。
- 输出 MultiIndex DataFrame，包含 adj_factor 列。

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L653-L770)

### 数据可用性验证流程
- _verify_data_availability：对每类资产分别检查表中 ts_code 在时间范围内的存在性，返回确认有数据的代码集合。
- _verify_adjfactor_availability：对复权因子表进行同样的可用性检查。
- _check_data_availability：通用检查函数，捕获真实数据库错误并上抛，其余异常仅告警并返回空集，保证健壮性。

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L354-L459)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L400-L429)

### 设计边界与职责分离
- 仅提供 OHLCV 原语，不返回预计算指标或复权价格，确保与 data_infra 层职责分离。
- 对“研究常用的数据产品”，建议由 data_infra 物化到 data/ 中消费，避免研究侧直接依赖复杂物化产物。

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L61-L70)

### 初始化与核心方法调用示例（路径指引）
- 初始化提供者：参考构造函数与连接管理器获取方式
  - [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L43-L52)
  - [src/data_infra/connection.py](file://src/data_infra/connection.py#L416-L443)
- 调用 get_bars：参考方法签名与参数校验
  - [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L53-L169)
- 调用 get_calendar：参考方法签名与查询逻辑
  - [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L585-L652)
- 调用 get_adjust_factors：参考方法签名与复权因子查询
  - [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L653-L770)

## 依赖关系分析
- PostgresRawProvider 依赖 ResearchDataProvider 接口，确保研究侧统一行为。
- 通过 ConnectionManager 封装数据库访问，提供 query_to_dataframe 与 execute_query，屏蔽底层连接细节。
- alphadb 的 tushare schema 提供 OHLCV、交易日历与复权因子数据源。

```mermaid
graph LR
PRP["PostgresRawProvider"] --> RPI["ResearchDataProvider"]
PRP --> CM["ConnectionManager"]
CM --> DB["alphadb(tushare.*)"]
```

图表来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L21-L120)
- [src/quantlab/data/providers/interface.py](file://src/quantlab/data/providers/interface.py#L13-L96)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L265-L443)

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L21-L120)
- [src/quantlab/data/providers/interface.py](file://src/quantlab/data/providers/interface.py#L13-L96)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L265-L443)

## 性能考量
- 分组查询策略：按资产类型分组查询，避免复杂的联合查询，降低单次查询复杂度。
- 数据可用性前置验证：在查询前检查 ts_code 存在性，减少无效查询与空结果带来的开销。
- 索引利用：get_calendar 查询使用 (exchange, cal_date) 索引，避免全表扫描。
- DataFrame 规范化：统一日期类型与数值列类型，减少后续处理成本。

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L111-L169)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L585-L652)

## 故障排查指南
- 参数错误
  - symbols 为空、频率不为 '1d'、起止日期非法：抛出 ValueError。
  - 参考路径：[src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L98-L106)
- 数据库查询失败
  - DatabaseQueryError：由 ConnectionManager 抛出，记录详细错误并上抛。
  - 参考路径：[src/data_infra/connection.py](file://src/data_infra/connection.py#L385-L395)
- 日志记录
  - 成功与失败均记录日志，便于定位问题。
  - 参考路径：[src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L163-L176)
- 集成测试验证
  - 测试覆盖返回类型、列名、索引、数值类型、参数校验与边界情况。
  - 参考路径：[tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py#L1-L289)

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L98-L176)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L385-L395)
- [tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py#L1-L289)

## 结论
PostgresRawProvider 通过清晰的资产类型分类、前置数据可用性验证与标准化输出，为研究侧提供了稳定可靠的 OHLCV 原语读取能力。其设计边界明确，不返回预计算指标或复权价格，确保与 data_infra 层职责分离。配合 ConnectionManager 的连接池与查询封装，以及完善的日志与测试保障，使其在研究场景中具备良好的可用性与可维护性。

## 附录
- 数据库探索摘要（tushare schema 主要表）
  - 参考路径：[docs/data_infra/DB_EXPLORATION_SUMMARY.md](file://docs/data_infra/DB_EXPLORATION_SUMMARY.md#L1-L80)