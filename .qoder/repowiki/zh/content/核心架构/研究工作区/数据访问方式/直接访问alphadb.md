# 直接访问alphadb

<cite>
**本文引用的文件**
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py)
- [src/data_infra/connection.py](file://src/data_infra/connection.py)
- [.env.example](file://.env.example)
- [tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py)
- [tests/test_connection.py](file://tests/test_connection.py)
- [tests/test_core/test_connection.py](file://tests/test_core/test_connection.py)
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
本文围绕通过 PostgresRawProvider 直接访问 alphadb 的技术实现展开，系统说明其初始化流程、get_bars 方法的参数配置与返回值结构（MultiIndex DataFrame），并结合测试与示例文件展示在研究项目中加载行情数据的方法。同时，本文分析该方式的适用场景（如探索性分析、新指标计算）与局限性（性能开销、数据库连接依赖），并提供连接失败、数据缺失等常见问题的排查方法与性能优化建议。

## 项目结构
与“直接访问 alphadb”相关的关键文件与职责如下：
- src/quantlab/data/providers/postgres.py：定义 PostgresRawProvider，提供从 alphadb 读取基础行情、交易日历与复权因子的能力。
- src/data_infra/connection.py：提供数据库连接管理与配置加载（含 ALPHADB_URL 等环境变量解析）。
- .env.example：示例环境变量配置，指导如何设置数据库连接。
- tests/test_core/test_postgres_provider.py：对 PostgresRawProvider 的集成测试，覆盖 get_bars、get_calendar、get_adjust_factors 的行为与约束。
- tests/test_connection.py、tests/test_core/test_connection.py：对数据库连接配置与 URL 解析的测试。

```mermaid
graph TB
subgraph "数据提供层"
PRP["PostgresRawProvider<br/>src/quantlab/data/providers/postgres.py"]
end
subgraph "基础设施层"
CM["ConnectionManager<br/>src/data_infra/connection.py"]
end
subgraph "环境配置"
ENV[".env.example<br/>.env"]
end
subgraph "测试与验证"
T1["tests/test_core/test_postgres_provider.py"]
T2["tests/test_connection.py"]
T3["tests/test_core/test_connection.py"]
end
PRP --> CM
ENV -. 配置注入 .-> CM
T1 -. 行为验证 .-> PRP
T2 -. URL/环境变量 .-> CM
T3 -. URL/环境变量 .-> CM
```

图表来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L42-L51)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L73-L125)
- [.env.example](file://.env.example#L9-L24)
- [tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py#L41-L117)
- [tests/test_connection.py](file://tests/test_connection.py#L262-L316)
- [tests/test_core/test_connection.py](file://tests/test_core/test_connection.py#L163-L214)

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L42-L51)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L73-L125)
- [.env.example](file://.env.example#L9-L24)

## 核心组件
- PostgresRawProvider：研究侧直连 alphadb 的数据提供者，负责：
  - 初始化：通过 get_connection_manager(db_config) 获取连接管理器实例。
  - get_bars：按资产类型分组查询 stock_daily、fund_daily、index_factor_pro、index_global，合并后返回 MultiIndex DataFrame（trade_date, ts_code）。
  - get_calendar：从 others_calendar 读取交易日历。
  - get_adjust_factors：从 stock_adjfactor、fund_adjfactor 读取复权因子。
- ConnectionManager：封装数据库连接池、URL 解析、环境变量加载与查询执行。

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L42-L51)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L52-L175)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L584-L651)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L652-L738)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L269-L442)

## 架构总览
PostgresRawProvider 通过 ConnectionManager 统一管理数据库连接与查询，遵循“配置优先级”原则加载连接信息，支持 ALPHADB_URL 或分离的 ALPHADB_* 环境变量。get_bars 在查询前进行资产类型分类与数据可用性验证，按表拆分查询并合并，最终构造 MultiIndex DataFrame。

```mermaid
sequenceDiagram
participant User as "研究脚本"
participant PRP as "PostgresRawProvider"
participant CM as "ConnectionManager"
participant DB as "alphadb"
User->>PRP : 调用 get_bars(symbols, start_date, end_date, frequency)
PRP->>PRP : 参数校验与日期归一化
PRP->>PRP : _classify_symbols(symbols)
PRP->>PRP : _verify_data_availability(groups, start/end)
PRP->>CM : query_to_dataframe(stock_daily/fund_daily/index_factor_pro/index_global)
CM->>DB : 执行 SQL
DB-->>CM : 结果集
CM-->>PRP : DataFrame
PRP->>PRP : 合并/重排索引/类型转换
PRP-->>User : MultiIndex DataFrame
```

图表来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L52-L175)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L520-L582)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L396-L400)

## 详细组件分析

### PostgresRawProvider 初始化与连接配置
- 初始化：构造函数接收可选 db_config，内部调用 get_connection_manager(db_config) 获取 ConnectionManager 单例。
- 连接配置来源与优先级：
  - ALPHADB_URL（推荐）：完整 PostgreSQL 连接字符串，包含 host/port/user/password/database 等。
  - 分离环境变量：ALPHADB_HOST、ALPHADB_PORT、ALPHADB_USER、ALPHADB_PASSWORD、ALPHADB_DATABASE。
  - .env 文件：项目根目录下的 .env（若安装 python-dotenv）。
  - 显式传入 config：覆盖默认配置。
  - 安全默认值：host、port、user、database 有默认值，password 必须显式提供。
- URL 解析：支持 postgresql:// 与 postgres:// 两种形式，内部优先使用 parse_dsn，失败则回退到 urlparse。

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L42-L51)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L73-L125)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L127-L200)
- [.env.example](file://.env.example#L9-L24)
- [tests/test_connection.py](file://tests/test_connection.py#L262-L316)
- [tests/test_core/test_connection.py](file://tests/test_core/test_connection.py#L163-L214)

### get_bars 方法：参数、流程与返回值
- 参数
  - symbols：证券代码列表（支持股票、基金、国内指数、国际指数；港股因缺少复权因子表暂不支持）。
  - start_date、end_date：起止日期（均为 datetime），要求 start_date < end_date。
  - frequency：当前仅支持 "1d"（日度）。
- 数据源路由（按优先级）
  - 股票：stock_daily
  - 基金：fund_daily
  - 国内指数：index_factor_pro（仅 OHLCV 字段）
  - 国际指数：index_global
- 处理流程
  - 参数校验与日期归一化（date 类型）。
  - 资产类型分类：先硬编码识别国际指数，再一次性查询 basic 表（stock_basic、hk_basic、fund_basic、index_basic）进行分类，剩余未分类代码采用启发式规则。
  - 数据可用性验证：针对每类表检查 ts_code 在时间范围内是否存在，避免无效查询。
  - 分类后按表拆分查询，合并结果。
  - 后处理：统一 trade_date 类型为 datetime，设置 MultiIndex（trade_date, ts_code），数值列转为数值类型。
- 返回值
  - MultiIndex DataFrame，索引为 (trade_date, ts_code)，列包含 open、high、low、close、volume、amount。
  - 若无数据，返回空 DataFrame（列名仍包含上述六列）。

```mermaid
flowchart TD
Start(["进入 get_bars"]) --> Validate["校验 symbols/frequency/date"]
Validate --> Normalize["归一化日期为 date"]
Normalize --> Classify["按资产类型分类<br/>国际指数+basic表+启发式"]
Classify --> Verify["按表验证数据可用性"]
Verify --> QueryStock["查询 stock_daily"]
Verify --> QueryFund["查询 fund_daily"]
Verify --> QueryIndex["查询 index_factor_pro"]
Verify --> QueryGlobal["查询 index_global"]
QueryStock --> Merge["合并结果"]
QueryFund --> Merge
QueryIndex --> Merge
QueryGlobal --> Merge
Merge --> PostProc["统一日期类型/设置 MultiIndex/数值列转换"]
PostProc --> Return["返回 MultiIndex DataFrame"]
```

图表来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L52-L175)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L176-L228)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L230-L351)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L353-L428)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L520-L582)

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L52-L175)
- [tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py#L41-L117)

### get_calendar 与 get_adjust_factors
- get_calendar
  - 从 tushare.others_calendar 读取 SSE 交易所的交易日历（is_open=1），返回 datetime 列表（升序）。
  - 参数校验：start_date < end_date。
- get_adjust_factors
  - 从 stock_adjfactor、fund_adjfactor 读取复权因子，返回 MultiIndex DataFrame（trade_date, ts_code），列包含 adj_factor。
  - 支持数据可用性验证与资产类型分类，港股不支持。

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L584-L651)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L652-L738)

### 在研究项目中的使用示例
- 基本用法（参考测试与示例文件）
  - 创建 Provider 实例并调用 get_bars 获取 OHLCV 数据。
  - 使用 get_calendar 获取交易日历。
  - 使用 get_adjust_factors 获取复权因子。
- 示例路径
  - get_bars 行为验证：[tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py#L41-L117)
  - get_calendar 行为验证：[tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py#L118-L172)
  - get_adjust_factors 行为验证：[tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py#L173-L200)

章节来源
- [tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py#L41-L117)
- [tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py#L118-L172)
- [tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py#L173-L200)

## 依赖关系分析
- 组件耦合
  - PostgresRawProvider 依赖 ConnectionManager 提供的 query_to_dataframe 能力。
  - ConnectionManager 依赖 psycopg2（若不可用则禁用数据库功能）。
- 外部依赖
  - PostgreSQL 数据库（alphadb）与 tushare schema 下的若干表（stock_daily、fund_daily、index_factor_pro、index_global、stock_adjfactor、fund_adjfactor、others_calendar）。
- 配置依赖
  - ALPHADB_URL 或 ALPHADB_* 环境变量，.env 文件（可选）。

```mermaid
graph LR
PRP["PostgresRawProvider"] --> CM["ConnectionManager"]
CM --> PSYC["psycopg2"]
PRP --> DB["alphadb(tushare.*)"]
```

图表来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L15-L15)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L20-L33)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L269-L442)

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L15-L15)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L20-L33)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L269-L442)

## 性能考量
- 查询拆分与可用性验证
  - 按资产类型拆分查询，减少跨表复杂度；先验证数据存在性，避免无效查询。
- 索引与扫描
  - get_calendar 使用 (exchange, cal_date) 索引，避免全表扫描。
- 数据类型与内存
  - 合并后统一日期类型与数值类型，有助于后续计算效率。
- 并发与连接池
  - ConnectionManager 提供连接池管理，建议在批量查询时复用 Provider 实例，避免频繁创建销毁连接。
- 时间范围与频率
  - 建议尽量缩小时间范围，避免一次性请求过长周期；仅使用 "1d" 频率以降低数据体量。

章节来源
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L584-L651)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L269-L442)

## 故障排查指南
- 连接失败
  - 检查 ALPHADB_URL 或 ALPHADB_* 环境变量是否正确设置，端口、主机、用户、密码、数据库名是否匹配。
  - 若使用 .env，请确认已安装 python-dotenv 且文件路径正确。
  - URL 格式需为 postgresql:// 或 postgres://，并包含必要的组件。
- 数据缺失
  - get_bars 返回空 DataFrame：确认 symbols 是否存在于对应表中，或使用 _verify_data_availability 的逻辑进行排查。
  - get_adjust_factors 返回空 DataFrame：确认 stock_adjfactor/fund_adjfactor 是否存在且在时间范围内有数据。
- 参数错误
  - symbols 为空、频率不为 "1d"、start_date 不小于 end_date：将触发 ValueError。
- 日志与异常
  - ConnectionManager 抛出 DatabaseQueryError 时，通常表示底层 SQL 执行失败；请检查 SQL 与表结构。
  - 建议开启 INFO 级别日志以查看查询与警告信息。

章节来源
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L35-L43)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L98-L105)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L584-L651)
- [src/quantlab/data/providers/postgres.py](file://src/quantlab/data/providers/postgres.py#L652-L738)
- [tests/test_connection.py](file://tests/test_connection.py#L262-L316)
- [tests/test_core/test_connection.py](file://tests/test_core/test_connection.py#L163-L214)

## 结论
PostgresRawProvider 为研究侧提供了直接、灵活地从 alphadb 读取基础行情、交易日历与复权因子的能力。其通过资产类型分类与数据可用性验证，降低了无效查询带来的开销；返回的 MultiIndex DataFrame 便于后续特征工程与分析。在实际使用中，建议合理设置时间范围与频率、复用 Provider 实例、正确配置数据库连接，并在遇到问题时依据日志与测试用例进行定位与修复。

## 附录
- 环境变量配置示例
  - ALPHADB_URL：推荐使用完整连接字符串。
  - ALPHADB_HOST/PORT/USER/PASSWORD/DATABASE：作为替代方案。
- 关键测试用例参考
  - get_bars 行为与约束：[tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py#L41-L117)
  - get_calendar 行为与约束：[tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py#L118-L172)
  - get_adjust_factors 行为与约束：[tests/test_core/test_postgres_provider.py](file://tests/test_core/test_postgres_provider.py#L173-L200)
  - URL/环境变量解析与优先级：[tests/test_connection.py](file://tests/test_connection.py#L262-L316)、[tests/test_core/test_connection.py](file://tests/test_core/test_connection.py#L163-L214)