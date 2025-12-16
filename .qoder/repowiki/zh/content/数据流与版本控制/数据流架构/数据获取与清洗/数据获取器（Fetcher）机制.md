# 数据获取器（Fetcher）机制

<cite>
**本文引用的文件**
- [src/data_infra/fetchers/base.py](file://src/data_infra/fetchers/base.py)
- [src/data_infra/fetchers/__init__.py](file://src/data_infra/fetchers/__init__.py)
- [src/data_infra/fetchers/valuation.py](file://src/data_infra/fetchers/valuation.py)
- [src/data_infra/fetchers/margin.py](file://src/data_infra/fetchers/margin.py)
- [src/data_infra/fetchers/market_technical.py](file://src/data_infra/fetchers/market_technical.py)
- [src/data_infra/pipeline.py](file://src/data_infra/pipeline.py)
- [src/data_infra/registry.py](file://src/data_infra/registry.py)
- [src/data_infra/connection.py](file://src/data_infra/connection.py)
- [src/data_infra/database_reader.py](file://src/data_infra/database_reader.py)
- [src/data_infra/cleaners/validators.py](file://src/data_infra/cleaners/validators.py)
- [src/data_infra/fetchers/meta.py](file://src/data_infra/fetchers/meta.py)
- [src/data_infra/fetchers/metadata_registry.py](file://src/data_infra/fetchers/metadata_registry.py)
- [configs/strategy/data_pipeline.yaml](file://configs/strategy/data_pipeline.yaml)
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
本文件系统性梳理 QuantLab 数据基础设施中“数据获取器（Fetcher）”的设计与实现机制，围绕以下目标展开：
- 统一接口：BaseFetcher 的 fetch()、clean()、run() 规范与职责边界
- 注册与调度：FetcherRegistry 的集中注册、动态发现与批量调度
- 数据管道：DataPipeline 如何协调 FetcherRegistry 与各获取器完成高效数据提取
- 安全查询：query() 的参数化查询与 ConnectionManager 的连接管理
- 并行执行：PipelineConfig 的 parallel/max_workers 与连接池协调
- 属性作用：name、frequency、output_subdir 在数据管道中的意义
- 自定义开发：基于现有实现的扩展步骤与最佳实践

## 项目结构
数据获取器相关代码主要位于 src/data_infra 下的 fetchers、pipeline、registry、connection、database_reader、cleaners 等子模块；配置文件位于 configs/strategy/data_pipeline.yaml。

```mermaid
graph TB
subgraph "数据获取层"
A["BaseFetcher<br/>fetch()/clean()/run()"]
B["FetcherRegistry<br/>注册/发现/批量调度"]
C["具体Fetcher<br/>valuation/margin/market_technical 等"]
end
subgraph "数据管道层"
D["DataPipeline<br/>编排/并行/验证/保存"]
E["PipelineConfig<br/>时间范围/并行/验证配置"]
end
subgraph "数据访问层"
F["ConnectionManager<br/>连接池/查询"]
G["DatabaseReader(兼容层)"]
end
subgraph "数据注册与校验"
H["DataRegistry<br/>统一加载/缓存/映射"]
I["DataValidator<br/>schema 校验"]
end
A --> B
B --> C
D --> B
D --> F
D --> I
H --> D
G --> F
```

图表来源
- [src/data_infra/fetchers/base.py](file://src/data_infra/fetchers/base.py#L21-L288)
- [src/data_infra/pipeline.py](file://src/data_infra/pipeline.py#L1-L489)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L1-L443)
- [src/data_infra/registry.py](file://src/data_infra/registry.py#L1-L437)
- [src/data_infra/cleaners/validators.py](file://src/data_infra/cleaners/validators.py#L1-L349)
- [src/data_infra/database_reader.py](file://src/data_infra/database_reader.py#L1-L202)

章节来源
- [src/data_infra/fetchers/base.py](file://src/data_infra/fetchers/base.py#L21-L288)
- [src/data_infra/pipeline.py](file://src/data_infra/pipeline.py#L1-L120)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L1-L120)
- [src/data_infra/registry.py](file://src/data_infra/registry.py#L1-L120)
- [src/data_infra/cleaners/validators.py](file://src/data_infra/cleaners/validators.py#L1-L120)
- [src/data_infra/database_reader.py](file://src/data_infra/database_reader.py#L1-L120)

## 核心组件
- BaseFetcher：定义 fetch() 抽象接口、clean() 默认清洗逻辑、run() 完整执行流程，以及 query() 安全查询方法
- FetcherRegistry：集中注册与管理所有获取器类，提供 get/list_all/run_all 等调度能力
- DataPipeline：编排 fetcher 执行、并行控制、数据验证与保存，对接 ConnectionManager
- ConnectionManager：数据库连接池管理，提供 query_to_dataframe 等查询接口
- DataRegistry：统一数据访问层，支持缓存、延迟加载、指标到数据集映射
- DataValidator：基于 schema 的数据质量校验
- DatabaseReader：兼容层，建议直接使用 ConnectionManager

章节来源
- [src/data_infra/fetchers/base.py](file://src/data_infra/fetchers/base.py#L21-L288)
- [src/data_infra/pipeline.py](file://src/data_infra/pipeline.py#L1-L200)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L265-L443)
- [src/data_infra/registry.py](file://src/data_infra/registry.py#L1-L200)
- [src/data_infra/cleaners/validators.py](file://src/data_infra/cleaners/validators.py#L1-L120)
- [src/data_infra/database_reader.py](file://src/data_infra/database_reader.py#L1-L120)

## 架构总览
下图展示了从配置到执行再到保存的整体流程，以及各组件之间的交互关系。

```mermaid
sequenceDiagram
participant CFG as "PipelineConfig"
participant DP as "DataPipeline"
participant FR as "FetcherRegistry"
participant F as "BaseFetcher 子类"
participant CM as "ConnectionManager"
participant DV as "DataValidator"
participant DR as "DataRegistry"
CFG->>DP : 初始化配置
DP->>FR : list_all()/get()
loop 逐个执行
DP->>F : fetch(start,end)
F->>CM : query(sql,params)
CM-->>F : DataFrame
F-->>DP : 原始DataFrame
DP->>F : clean(df)
DP->>DV : validate(df)
DP->>DP : 保存到 output_dir/subdir/name.(csv|parquet)
end
DP-->>DR : 可选：统一加载/缓存
```

图表来源
- [src/data_infra/pipeline.py](file://src/data_infra/pipeline.py#L120-L489)
- [src/data_infra/fetchers/base.py](file://src/data_infra/fetchers/base.py#L123-L206)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L371-L400)
- [src/data_infra/registry.py](file://src/data_infra/registry.py#L186-L229)
- [src/data_infra/cleaners/validators.py](file://src/data_infra/cleaners/validators.py#L104-L144)

## 详细组件分析

### BaseFetcher 与 FetcherRegistry
- 统一接口
  - fetch(start_date, end_date)：抽象方法，返回原始 DataFrame
  - clean(df)：默认清洗逻辑（索引规范化、排序、去重、删除全空行），保证输出满足索引类型、单调性、无重复、非全空
  - run(start_date, end_date, output_dir, save_format)：完整执行流程（fetch→clean→保存），空数据时返回 None
  - query(sql, params)：参数化查询，委托给 ConnectionManager
- 注册表
  - register(class)：将类按 name 注册到内部字典
  - get(name)：按名称构造实例
  - list_all()：列出所有已注册名称
  - run_all(start_date, end_date, output_dir, names)：批量执行，异常捕获并记录

```mermaid
classDiagram
class BaseFetcher {
+name : str
+frequency : str
+output_subdir : str
+__init__(connection)
+fetch(start_date, end_date) pd.DataFrame
+clean(df) pd.DataFrame
+run(start_date, end_date, output_dir, save_format) Path|None
+query(sql, params) pd.DataFrame
}
class FetcherRegistry {
+register(fetcher_class) Type
+get(name) BaseFetcher
+list_all() List[str]
+run_all(start_date, end_date, output_dir, names) Dict[str,Path|None]
}
BaseFetcher <|-- ValuationFetcher
BaseFetcher <|-- MarginFetcher
BaseFetcher <|-- MarketTechnicalFetcher
FetcherRegistry --> BaseFetcher : "管理/实例化"
```

图表来源
- [src/data_infra/fetchers/base.py](file://src/data_infra/fetchers/base.py#L21-L288)

章节来源
- [src/data_infra/fetchers/base.py](file://src/data_infra/fetchers/base.py#L21-L288)

### DataPipeline 与 PipelineConfig
- PipelineConfig
  - start_date/end_date：时间范围
  - output_dir：输出根目录
  - save_format：保存格式（csv/parquet）
  - exclude_fetchers：排除列表
  - parallel/max_workers：并行开关与线程池大小
  - validate/validation_schema_path/max_missing_ratio/allow_nan/fail_on_validation_error/basic_validation_always/continue_on_error/verbose：验证与错误处理配置
- DataPipeline
  - run_all()/run(names)/run_single(name)：顺序或并行执行
  - _run_sequential/_run_parallel：并行执行使用 ThreadPoolExecutor
  - _validate：基础校验（重复索引、单调性、缺失率）+ schema 校验
  - _save：按 fetcher.output_subdir 与 fetcher.name 保存
  - 并行与连接池一致性检查：当 max_workers > ConnectionManager.max_connections 时给出告警

```mermaid
flowchart TD
Start(["开始"]) --> LoadCfg["加载 PipelineConfig"]
LoadCfg --> Mode{"parallel ?"}
Mode --> |否| Seq["顺序执行 run_single()"]
Mode --> |是| Par["并行执行ThreadPoolExecutor"]
Seq --> Validate["基础/Schema 校验"]
Par --> Validate
Validate --> Save["保存到 output_dir/subdir/name.(csv|parquet)"]
Save --> End(["结束"])
```

图表来源
- [src/data_infra/pipeline.py](file://src/data_infra/pipeline.py#L40-L172)
- [src/data_infra/pipeline.py](file://src/data_infra/pipeline.py#L173-L406)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L335-L400)

章节来源
- [src/data_infra/pipeline.py](file://src/data_infra/pipeline.py#L40-L172)
- [src/data_infra/pipeline.py](file://src/data_infra/pipeline.py#L173-L406)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L335-L400)

### ConnectionManager 与安全查询
- ConnectionManager
  - 单例模式，支持从环境变量加载配置（ALPHADB_URL/ALPHADB_HOST/ALPHADB_PORT/ALPHADB_USER/ALPHADB_PASSWORD）
  - ThreadedConnectionPool：线程安全连接池
  - get_connection() 上下文管理器获取/归还连接
  - execute_query/query_to_dataframe：执行 SQL 并返回字典列表或 DataFrame
  - close/reset：关闭/重置连接池
- BaseFetcher.query(sql, params)
  - 通过 ConnectionManager.query_to_dataframe 执行参数化查询，避免 SQL 注入
- DatabaseReader（兼容层）
  - 已弃用，建议直接使用 ConnectionManager

```mermaid
sequenceDiagram
participant F as "Fetcher"
participant CM as "ConnectionManager"
participant Pool as "连接池"
participant DB as "PostgreSQL"
F->>CM : query_to_dataframe(sql, params)
CM->>Pool : getconn()
Pool-->>CM : conn
CM->>DB : execute(sql, params)
DB-->>CM : rows
CM-->>F : DataFrame
CM->>Pool : putconn(conn)
```

图表来源
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L371-L400)
- [src/data_infra/fetchers/base.py](file://src/data_infra/fetchers/base.py#L179-L206)
- [src/data_infra/database_reader.py](file://src/data_infra/database_reader.py#L1-L120)

章节来源
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L1-L200)
- [src/data_infra/fetchers/base.py](file://src/data_infra/fetchers/base.py#L179-L206)
- [src/data_infra/database_reader.py](file://src/data_infra/database_reader.py#L1-L120)

### 具体 Fetcher 示例与属性作用
- 属性作用
  - name：数据集名称，用于注册表索引、文件命名与 DataRegistry 目录映射
  - frequency：数据频率（daily/weekly/monthly），用于理解数据粒度
  - output_subdir：输出子目录（daily/weekly/monthly），决定保存路径层级
- 示例
  - ValuationFetcher：按指数代码聚合 PE/PB、历史分位数与 ERP 指标
  - MarginFetcher：融资余额占比、z-score 标准化
  - MarketTechnicalFetcher：横截面技术特征（动量、波动、成交活跃度、价量背离）

```mermaid
classDiagram
class ValuationFetcher {
+name="valuation"
+frequency="daily"
+output_subdir="monthly"
+fetch(start,end) pd.DataFrame
}
class MarginFetcher {
+name="margin"
+frequency="daily"
+output_subdir="monthly"
+fetch(start,end) pd.DataFrame
}
class MarketTechnicalFetcher {
+name="market_technical"
+frequency="daily"
+output_subdir="daily"
+fetch(start,end) pd.DataFrame
}
```

图表来源
- [src/data_infra/fetchers/valuation.py](file://src/data_infra/fetchers/valuation.py#L1-L128)
- [src/data_infra/fetchers/margin.py](file://src/data_infra/fetchers/margin.py#L1-L245)
- [src/data_infra/fetchers/market_technical.py](file://src/data_infra/fetchers/market_technical.py#L1-L228)

章节来源
- [src/data_infra/fetchers/valuation.py](file://src/data_infra/fetchers/valuation.py#L1-L128)
- [src/data_infra/fetchers/margin.py](file://src/data_infra/fetchers/margin.py#L1-L245)
- [src/data_infra/fetchers/market_technical.py](file://src/data_infra/fetchers/market_technical.py#L1-L228)

### FetcherRegistry 的集中注册与动态发现
- 注册方式
  - 通过 @FetcherRegistry.register 装饰器注册类
  - 或显式调用 register(FetcherClass)
- 发现与调度
  - list_all() 获取全部名称
  - get(name) 构造实例
  - run_all(start_date, end_date, output_dir, names) 批量执行，异常捕获并记录

章节来源
- [src/data_infra/fetchers/base.py](file://src/data_infra/fetchers/base.py#L220-L288)
- [src/data_infra/fetchers/__init__.py](file://src/data_infra/fetchers/__init__.py#L1-L120)

### DataRegistry：统一数据访问层
- 功能
  - 统一数据获取接口，支持内存缓存（可配置 TTL）、CSV/Parquet 文件加载
  - 指标到数据集的反向映射（延迟构建），支持 get_indicator
  - list_datasets/list_indicators、register_loader、clear_cache 等工具方法
- 与 Fetcher 的关系
  - DataPipeline 保存数据后，DataRegistry 可用于统一加载与缓存

章节来源
- [src/data_infra/registry.py](file://src/data_infra/registry.py#L1-L200)
- [src/data_infra/registry.py](file://src/data_infra/registry.py#L200-L437)

### 自定义 Fetcher 开发步骤
- 步骤
  1) 继承 BaseFetcher，定义 name/frequency/output_subdir
  2) 实现 fetch(start_date, end_date)：使用 self.query(...) 安全查询数据库
  3) 可选覆盖 clean(df)：若需要额外清洗逻辑
  4) 通过 @FetcherRegistry.register 注册类
  5) 在 DataPipeline 中通过 run_all()/run([name]) 执行
- 参考实现
  - valuation/margin/market_technical 等

章节来源
- [src/data_infra/fetchers/base.py](file://src/data_infra/fetchers/base.py#L21-L122)
- [src/data_infra/fetchers/valuation.py](file://src/data_infra/fetchers/valuation.py#L1-L128)
- [src/data_infra/fetchers/margin.py](file://src/data_infra/fetchers/margin.py#L1-L245)
- [src/data_infra/fetchers/market_technical.py](file://src/data_infra/fetchers/market_technical.py#L1-L228)

## 依赖关系分析
- 组件耦合
  - BaseFetcher 依赖 ConnectionManager（通过 query_to_dataframe）
  - DataPipeline 依赖 FetcherRegistry、DataValidator、ConnectionManager
  - DataRegistry 与 DataPipeline 解耦，通过文件系统读取数据
- 关键依赖链
  - PipelineConfig → DataPipeline → FetcherRegistry → BaseFetcher → ConnectionManager
  - DataRegistry ↔ DataPipeline（加载/缓存）

```mermaid
graph LR
CFG["PipelineConfig"] --> DP["DataPipeline"]
DP --> FR["FetcherRegistry"]
FR --> BF["BaseFetcher 子类"]
BF --> CM["ConnectionManager"]
DP --> DV["DataValidator"]
DP --> DR["DataRegistry"]
```

图表来源
- [src/data_infra/pipeline.py](file://src/data_infra/pipeline.py#L1-L200)
- [src/data_infra/fetchers/base.py](file://src/data_infra/fetchers/base.py#L1-L122)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L265-L400)
- [src/data_infra/registry.py](file://src/data_infra/registry.py#L1-L200)
- [src/data_infra/cleaners/validators.py](file://src/data_infra/cleaners/validators.py#L1-L120)

章节来源
- [src/data_infra/pipeline.py](file://src/data_infra/pipeline.py#L1-L200)
- [src/data_infra/fetchers/base.py](file://src/data_infra/fetchers/base.py#L1-L122)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L265-L400)
- [src/data_infra/registry.py](file://src/data_infra/registry.py#L1-L200)
- [src/data_infra/cleaners/validators.py](file://src/data_infra/cleaners/validators.py#L1-L120)

## 性能考量
- 并行执行
  - DataPipeline 使用 ThreadPoolExecutor 控制并发，max_workers 与 ConnectionManager.max_connections 需保持一致，避免连接等待
- 连接池
  - ConnectionManager 使用 ThreadedConnectionPool，建议根据数据库负载调整 min/max_connections
- 数据保存
  - 支持 csv/parquet 两种格式，parquet 更适合大数据量场景
- 缓存
  - DataRegistry 支持内存缓存（可配置 TTL），减少重复 IO

章节来源
- [src/data_infra/pipeline.py](file://src/data_infra/pipeline.py#L115-L126)
- [src/data_infra/connection.py](file://src/data_infra/connection.py#L335-L400)
- [src/data_infra/registry.py](file://src/data_infra/registry.py#L134-L171)

## 故障排查指南
- 数据为空
  - fetch 返回空：检查 SQL 条件、表是否存在、时间范围是否正确
  - clean 后为空：查看去重/全空行删除逻辑
- 并行超连接池
  - 告警提示 max_workers > max_connections，建议降低并行度或提升连接池上限
- 验证失败
  - 基础校验：重复索引、非单调索引、高缺失率
  - Schema 校验：列缺失、数值范围异常、无穷值
- 数据加载
  - DataRegistry 未找到文件：确认 output_subdir 与 name 是否匹配，CSV/Parquet 文件是否存在

章节来源
- [src/data_infra/pipeline.py](file://src/data_infra/pipeline.py#L218-L283)
- [src/data_infra/pipeline.py](file://src/data_infra/pipeline.py#L334-L392)
- [src/data_infra/registry.py](file://src/data_infra/registry.py#L350-L404)

## 结论
QuantLab 的数据获取器体系以 BaseFetcher 为核心，通过 FetcherRegistry 实现集中注册与动态调度，DataPipeline 将获取、清洗、验证、保存串联为完整的数据流水线。ConnectionManager 提供安全、稳定的数据库访问能力，配合参数化查询与连接池，确保在并行场景下的资源协调与安全性。通过 name/frequency/output_subdir 等属性，Fetchers 在数据管道中具备清晰的职责边界与输出组织方式。配合 DataRegistry 与 DataValidator，形成从采集到消费的闭环。

## 附录
- 配置参考
  - configs/strategy/data_pipeline.yaml：定义时间范围、输出格式、并行与验证策略、Fetcher 分组与默认组
- 元数据与审计
  - src/data_infra/fetchers/meta.py 与 src/data_infra/fetchers/metadata_registry.py：为 Fetcher 与特征提供元信息，便于审计与文档生成

章节来源
- [configs/strategy/data_pipeline.yaml](file://configs/strategy/data_pipeline.yaml#L1-L139)
- [src/data_infra/fetchers/meta.py](file://src/data_infra/fetchers/meta.py#L1-L67)
- [src/data_infra/fetchers/metadata_registry.py](file://src/data_infra/fetchers/metadata_registry.py#L1-L52)