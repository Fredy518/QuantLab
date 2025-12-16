# 数据模块API

<cite>
**本文引用的文件**
- [builder.py](file://src/quantlab/data/builder.py)
- [loader.py](file://src/quantlab/data/loader.py)
- [transformer.py](file://src/quantlab/data/transformer.py)
- [transforms.py](file://src/quantlab/data/transforms.py)
- [postgres.py](file://src/quantlab/data/providers/postgres.py)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py)
- [interface.py](file://src/quantlab/data/providers/interface.py)
- [__init__.py](file://src/quantlab/data/__init__.py)
- [data_providers_demo.py](file://examples/data_providers_demo.py)
- [qlib_postgres_provider_demo.py](file://examples/qlib_postgres_provider_demo.py)
- [hikyuu_provider_demo.ipynb](file://examples/hikyuu_provider_demo.ipynb)
- [test_feature_loader.py](file://tests/test_core/test_feature_loader.py)
- [test_feature_loader_properties.py](file://tests/test_core/test_feature_loader_properties.py)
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
本文件为数据模块的完整API参考，覆盖以下核心能力：
- FeatureLoader：从特征存储加载特征、多频率对齐、快照支持、可用特征枚举与形状查询
- FeatureBuilder：从FeatureLoader组装X/y，日期过滤、NaN对齐、标签构建函数工具
- DataTransformer（FeatureTransformer）：可保存/重放的拟合/转换助手，支持多种转换方法与滚动转换
- 数据提供者：PostgresRawProvider（研究侧直连PostgreSQL）、HikyuuProvider（回测侧直连hikyuu store）

文档重点说明各API的参数、返回值、异常处理与典型调用链路，并补充数据对齐、频率处理与缓存机制的实践建议。

## 项目结构
数据模块位于 src/quantlab/data 下，主要文件与职责如下：
- loader.py：FeatureLoader，负责从特征存储加载与对齐
- builder.py：FeatureBuilder，负责组装X/y与标签构建
- transformer.py：FeatureTransformer，负责特征转换与参数持久化
- transforms.py：可重用的转换函数（zscore、minmax、quantile、滚动转换等）
- providers/postgres.py：PostgresRawProvider，研究侧直连alphadb
- providers/hikyuu.py：HikyuuProvider，回测侧直连hikyuu store
- providers/interface.py：研究侧/回测侧抽象接口
- __init__.py：对外导出API

```mermaid
graph TB
subgraph "数据访问层"
Loader["FeatureLoader<br/>加载/对齐/快照"]
Builder["FeatureBuilder<br/>组装X/y/标签"]
Trans["FeatureTransformer<br/>拟合/转换/保存/加载"]
TF["transforms<br/>转换函数"]
end
subgraph "数据提供者"
RP["PostgresRawProvider<br/>研究侧直连PostgreSQL"]
HP["HikyuuProvider<br/>回测侧直连hikyuu store"]
IF["接口抽象<br/>ResearchDataProvider/BacktestDataProvider"]
end
Loader --> Builder
Builder --> Trans
Trans --> TF
IF --> RP
IF --> HP
```

图表来源
- [loader.py](file://src/quantlab/data/loader.py#L1-L387)
- [builder.py](file://src/quantlab/data/builder.py#L1-L429)
- [transformer.py](file://src/quantlab/data/transformer.py#L1-L590)
- [transforms.py](file://src/quantlab/data/transforms.py#L1-L274)
- [postgres.py](file://src/quantlab/data/providers/postgres.py#L1-L770)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L1-L621)
- [interface.py](file://src/quantlab/data/providers/interface.py#L1-L133)

章节来源
- [__init__.py](file://src/quantlab/data/__init__.py#L1-L40)

## 核心组件
- FeatureLoader
  - 功能：从特征存储加载单/多特征，多频率对齐（ffill），快照支持，可用特征枚举与形状查询
  - 关键方法：load、load_multiple、align_frequencies、list_available_features、get_feature_shape
- FeatureBuilder
  - 功能：从FeatureLoader加载特征，应用标签构建函数，日期过滤，NaN对齐，返回(X,y)
  - 关键方法：build_xy、build_label_forward_return、build_label_forward_return_log、build_label_binary_return、get_data_info
- FeatureTransformer
  - 功能：specs驱动的转换器，fit/transform/fit_transform，保存/加载参数，支持滚动转换与边界安全
  - 关键方法：fit、transform、fit_transform、save、load、get_state、copy
- 转换函数（transforms）
  - 功能：滚动zscore、滚动百分位、滚动求和、标准zscore、minmax缩放、分位数分箱
- 数据提供者
  - PostgresRawProvider：研究侧直连alphadb，提供OHLCV、交易日历、复权因子
  - HikyuuProvider：回测侧直连hikyuu store，提供原生KData与DataFrame行情
  - 接口抽象：ResearchDataProvider、BacktestDataProvider

章节来源
- [loader.py](file://src/quantlab/data/loader.py#L1-L387)
- [builder.py](file://src/quantlab/data/builder.py#L1-L429)
- [transformer.py](file://src/quantlab/data/transformer.py#L1-L590)
- [transforms.py](file://src/quantlab/data/transforms.py#L1-L274)
- [postgres.py](file://src/quantlab/data/providers/postgres.py#L1-L770)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L1-L621)
- [interface.py](file://src/quantlab/data/providers/interface.py#L1-L133)

## 架构总览
数据模块遵循“研究侧DataFrame + 回测侧原生对象”的双栈设计：
- 研究侧：通过PostgresRawProvider获取DataFrame，便于特征工程与分析
- 回测侧：通过HikyuuProvider获取hikyuu原生对象，兼顾性能与灵活性
- 数据管线：FeatureLoader → FeatureBuilder → FeatureTransformer → 训练/推理

```mermaid
sequenceDiagram
participant U as "用户"
participant FL as "FeatureLoader"
participant FB as "FeatureBuilder"
participant FT as "FeatureTransformer"
U->>FL : "load_multiple(feature_names)"
FL-->>U : "DataFrame X"
U->>FB : "build_xy(X, label_fn, start_date, end_date, dropna)"
FB-->>U : "DataFrame X, Series y"
U->>FT : "fit_transform(X, data_hash/auto_hash)"
FT-->>U : "DataFrame X_transformed"
U->>FT : "transform(X_new)"
FT-->>U : "DataFrame X_new_transformed"
```

图表来源
- [loader.py](file://src/quantlab/data/loader.py#L150-L203)
- [builder.py](file://src/quantlab/data/builder.py#L57-L179)
- [transformer.py](file://src/quantlab/data/transformer.py#L233-L377)

## 详细组件分析

### FeatureLoader API
- 初始化
  - 参数：frequency（"daily"/"weekly"/"monthly"）、snapshot_id（可选）
  - 异常：频率不支持、路径不存在
- load(feature_name)
  - 返回：DataFrame（索引为日期，CSV/Parquet自动解析）
  - 异常：文件不存在
- load_multiple(feature_names, join_method="inner")
  - 返回：合并后的DataFrame
  - 异常：空列表、join_method不支持、文件不存在
- align_frequencies(daily_features, weekly_features, monthly_features, target_freq, fill_method="ffill")
  - 说明：多频率对齐采用forward fill，确保无lookahead
  - 返回：对齐后的DataFrame，索引为目标频率
  - 异常：未指定特征列表、目标频率不支持、fill_method不支持
- list_available_features()
  - 返回：特征名列表
- get_feature_shape(feature_name)
  - 返回：(行数, 列数)

数据对齐与频率处理要点
- 多频率对齐通过reindex + ffill实现，确保仅使用当期及之前的值
- 目标索引来源于目标频率目录下的某特征索引，再过滤到目标频率日期
- 对齐前后列数保持不变，NaN数量不应增加

章节来源
- [loader.py](file://src/quantlab/data/loader.py#L36-L149)
- [loader.py](file://src/quantlab/data/loader.py#L150-L203)
- [loader.py](file://src/quantlab/data/loader.py#L204-L346)
- [loader.py](file://src/quantlab/data/loader.py#L347-L382)
- [test_feature_loader.py](file://tests/test_core/test_feature_loader.py#L237-L271)
- [test_feature_loader_properties.py](file://tests/test_core/test_feature_loader_properties.py#L163-L270)

### FeatureBuilder API
- 初始化
  - 参数：loader（FeatureLoader实例）
  - 异常：非FeatureLoader实例
- build_xy(feature_names, label_fn, start_date=None, end_date=None, dropna=True, dropna_axis="rows")
  - 返回：(X, y)
  - 异常：feature_names为空、label_fn不可调用、标签构建失败、dropna_axis非法
  - 处理流程：加载特征 → 日期过滤 → 标签构建 → 索引对齐 → NaN对齐
- build_label_forward_return(price_col="close", periods=5, compound=False)
  - 返回：标签构建函数（前向收益率）
- build_label_forward_return_log(price_col="close", periods=5)
  - 返回：标签构建函数（前向对数收益率）
- build_label_binary_return(price_col="close", periods=5, threshold=0.0)
  - 返回：标签构建函数（二分类标签）
- get_data_info(X, y)
  - 返回：样本数、特征数、日期范围、缺失值统计、标签分布（二分类）

章节来源
- [builder.py](file://src/quantlab/data/builder.py#L34-L56)
- [builder.py](file://src/quantlab/data/builder.py#L57-L179)
- [builder.py](file://src/quantlab/data/builder.py#L180-L319)
- [builder.py](file://src/quantlab/data/builder.py#L320-L383)
- [builder.py](file://src/quantlab/data/builder.py#L384-L424)

### FeatureTransformer API
- 初始化
  - 参数：specs（可选），每条spec包含column、method、window（滚动方法）、quantiles（分位数）、output/name（可选）
  - 异常：specs类型错误、方法不支持、窗口不合法、分位数非法、重复输出名
- fit(df, data_hash=None, seed=None, auto_hash=False)
  - 返回：self
  - 异常：列缺失（TransformError）
- transform(df, inplace=False)
  - 返回：DataFrame（新增转换列）
  - 异常：未拟合（RuntimeError）、列缺失（TransformError）
- fit_transform(df, inplace=False, **fit_kwargs)
  - 返回：DataFrame
- save(path)
  - 异常：未拟合（RuntimeError）
- load(path)
  - 返回：FeatureTransformer
  - 异常：文件不存在
- get_state()/copy()

转换方法与安全策略
- 支持方法：zscore、minmax、quantile、rolling_zscore、rolling_percentile、rolling_sum
- 安全处理：零方差/常数序列返回零，滚动窗口过大发出警告
- 参数持久化：schema_version向前兼容，metadata记录拟合时间、数据哈希、种子、行数、specs数

章节来源
- [transformer.py](file://src/quantlab/data/transformer.py#L146-L187)
- [transformer.py](file://src/quantlab/data/transformer.py#L191-L230)
- [transformer.py](file://src/quantlab/data/transformer.py#L233-L377)
- [transformer.py](file://src/quantlab/data/transformer.py#L378-L450)
- [transformer.py](file://src/quantlab/data/transformer.py#L451-L590)

### 转换函数（transforms）
- rolling_zscore(series, window)
- rolling_percentile(series, window)
- rolling_sum(series, window)
- zscore(series, mean, std)
- minmax_scale(series, min_value, max_value)
- quantile_bins(series, boundaries)

章节来源
- [transforms.py](file://src/quantlab/data/transforms.py#L22-L274)

### 数据提供者API

#### PostgresRawProvider（研究侧直连）
- 初始化
  - 参数：db_config（可选，None使用默认）
- get_bars(symbols, start_date, end_date, frequency="1d")
  - 返回：MultiIndex DataFrame（trade_date, ts_code），列：open/high/low/close/volume/amount
  - 异常：symbols为空、频率不支持、start_date>=end_date、数据库查询失败
- get_calendar(start_date, end_date)
  - 返回：交易日期列表（datetime）
  - 异常：start_date>=end_date、数据库查询失败
- get_adjust_factors(symbols, start_date, end_date)
  - 返回：MultiIndex DataFrame（trade_date, ts_code），列：adj_factor
  - 异常：symbols为空、start_date>=end_date、数据库查询失败

数据源路由与口径
- 股票：stock_daily（OHLCV）
- 基金：fund_daily（OHLCV）
- 国内指数：index_factor_pro（仅OHLCV字段）
- 国际指数：index_global（OHLCV）
- 复权因子：stock_adjfactor、fund_adjfactor（港股暂不支持）

章节来源
- [postgres.py](file://src/quantlab/data/providers/postgres.py#L43-L169)
- [postgres.py](file://src/quantlab/data/providers/postgres.py#L585-L652)
- [postgres.py](file://src/quantlab/data/providers/postgres.py#L653-L770)
- [interface.py](file://src/quantlab/data/providers/interface.py#L13-L97)

#### HikyuuProvider（回测侧直连）
- 初始化
  - 参数：store_path（可选，未提供则从环境变量读取）
  - 异常：ImportError（未安装hikyuu）、路径不存在、不可读、初始化失败
- get_kdata(symbol, start_date, end_date, ktype="DAY")
  - 返回：hikyuu KData（原生对象）
  - 异常：参数无效、无法获取数据
- get_indicator(symbol, indicator_name, *args, **kwargs)
  - 返回：hikyuu Indicator（原生对象）
  - 异常：参数无效、无法获取指标
- get_calendar(start_date, end_date)
  - 返回：交易日期列表（datetime）
  - 异常：参数无效、无法获取日历
- get_bars_as_dataframe(symbols, start_date, end_date, frequency="1d")
  - 返回：MultiIndex DataFrame（date, symbol），列：open/high/low/close/volume/amount
  - 异常：参数无效、无法获取数据

K线类型映射
- 分钟级：MIN5、MIN15、MIN30、MIN60（'HOUR'别名）
- 日线级：DAY、WEEK、MONTH、QUARTER、YEAR

章节来源
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L144-L210)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L211-L307)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L308-L413)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L414-L487)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L488-L621)
- [interface.py](file://src/quantlab/data/providers/interface.py#L98-L133)

## 依赖关系分析

```mermaid
classDiagram
class FeatureLoader {
+frequency : str
+snapshot_id : str?
+base_path : Path
+load(feature_name) DataFrame
+load_multiple(feature_names, join_method) DataFrame
+align_frequencies(...) DataFrame
+list_available_features() List[str]
+get_feature_shape(feature_name) (int,int)
}
class FeatureBuilder {
+loader : FeatureLoader
+build_xy(...)
+build_label_forward_return(...)
+build_label_forward_return_log(...)
+build_label_binary_return(...)
+get_data_info(X,y) dict
}
class FeatureTransformer {
+specs : List[Dict]
+state : Dict
+metadata : Dict
+fit(...)
+transform(...)
+fit_transform(...)
+save(path)
+load(path)
+get_state()
+copy()
}
class PostgresRawProvider {
+get_bars(...)
+get_calendar(...)
+get_adjust_factors(...)
}
class HikyuuProvider {
+get_kdata(...)
+get_indicator(...)
+get_calendar(...)
+get_bars_as_dataframe(...)
}
FeatureBuilder --> FeatureLoader : "依赖"
FeatureTransformer --> FeatureLoader : "间接使用特征存储"
PostgresRawProvider ..|> ResearchDataProvider
HikyuuProvider ..|> BacktestDataProvider
```

图表来源
- [builder.py](file://src/quantlab/data/builder.py#L1-L429)
- [loader.py](file://src/quantlab/data/loader.py#L1-L387)
- [transformer.py](file://src/quantlab/data/transformer.py#L1-L590)
- [postgres.py](file://src/quantlab/data/providers/postgres.py#L1-L770)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L1-L621)
- [interface.py](file://src/quantlab/data/providers/interface.py#L1-L133)

## 性能考量
- FeatureLoader
  - load/load_multiple：CSV/Parquet读取，索引排序保障join稳定性
  - align_frequencies：ffill避免lookahead，reindex+ffill+过滤目标索引，复杂度与数据规模线性相关
- FeatureBuilder
  - build_xy：join/intersection/ffill/对齐，dropna策略影响样本数
- FeatureTransformer
  - fit/transform：滚动转换可能产生较多NaN，注意窗口大小与数据长度比例
  - save/load：JSON序列化/反序列化，建议在生产环境提供data_hash以提升可重现性
- 数据提供者
  - PostgresRawProvider：按资产类型分组查询，先验证数据可用性，减少无效查询
  - HikyuuProvider：原生KData性能最优，DataFrame转换有额外开销

[本节为通用指导，不直接分析具体文件]

## 故障排查指南
- FeatureLoader
  - 频率不支持：检查frequency参数
  - 路径不存在：确认快照ID或默认路径
  - 对齐后全NaN：检查目标频率目录是否为空或数据缺失
- FeatureBuilder
  - 标签构建函数返回非Series：修正label_fn签名与返回类型
  - dropna_axis非法：仅支持"rows"/"columns"
- FeatureTransformer
  - 未拟合即transform：先fit/fit_transform
  - 列缺失：确认specs.column与输入列一致
  - 滚动窗口过大：减小window或增加数据长度
- PostgresRawProvider
  - symbols为空/日期无效：检查参数
  - 数据可用性验证失败：检查表是否存在或权限
- HikyuuProvider
  - 未安装hikyuu：pip install hikyuu
  - store_path不存在/不可读：检查路径与权限
  - 初始化失败：确认环境变量或显式传入store_path

章节来源
- [loader.py](file://src/quantlab/data/loader.py#L36-L149)
- [builder.py](file://src/quantlab/data/builder.py#L112-L179)
- [transformer.py](file://src/quantlab/data/transformer.py#L300-L377)
- [postgres.py](file://src/quantlab/data/providers/postgres.py#L98-L169)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L144-L210)

## 结论
数据模块提供了从特征存储到特征工程再到回测/研究侧数据访问的完整链路。FeatureLoader与FeatureBuilder负责研究侧数据准备，FeatureTransformer提供稳健的特征变换与参数持久化，PostgresRawProvider与HikyuuProvider分别满足研究侧DataFrame与回测侧原生对象的需求。通过多频率对齐与严格的lookahead防护，确保回测一致性与可重现性。

[本节为总结性内容，不直接分析具体文件]

## 附录

### 典型调用链示例（文字描述）
- 从数据库加载原始数据
  - 研究侧：使用PostgresRawProvider.get_bars/get_calendar/get_adjust_factors
  - 回测侧：使用HikyuuProvider.get_kdata/get_bars_as_dataframe
- 构建特征与标签
  - 使用FeatureLoader.load/load_multiple加载特征
  - 使用FeatureBuilder.build_xy组装X/y，应用标签构建函数
- 执行特征转换
  - 使用FeatureTransformer.fit/transform/fit_transform进行标准化/分箱/滚动转换
  - 使用save/load持久化参数，确保推理阶段一致
- 多频率对齐
  - 使用FeatureLoader.align_frequencies将日/周/月度特征对齐到目标频率，ffill避免lookahead

章节来源
- [postgres.py](file://src/quantlab/data/providers/postgres.py#L54-L169)
- [hikyuu.py](file://src/quantlab/data/providers/hikyuu.py#L211-L307)
- [loader.py](file://src/quantlab/data/loader.py#L204-L346)
- [builder.py](file://src/quantlab/data/builder.py#L57-L179)
- [transformer.py](file://src/quantlab/data/transformer.py#L233-L377)

### 数据对齐与频率处理流程图

```mermaid
flowchart TD
Start(["开始"]) --> LoadDaily["加载日度特征"]
LoadDaily --> LoadWeekly["加载周度特征"]
LoadWeekly --> LoadMonthly["加载月度特征"]
LoadMonthly --> Merge["外连接合并特征"]
Merge --> Reindex["reindex到目标频率索引"]
Reindex --> FFill["forward fill"]
FFill --> Filter["过滤到目标频率日期"]
Filter --> End(["结束"])
```

图表来源
- [loader.py](file://src/quantlab/data/loader.py#L204-L346)

### 缓存机制与最佳实践
- 特征存储层：FeatureLoader按文件读取，建议在上层业务中对频繁访问的特征进行内存缓存（如dict缓存）
- 转换器参数：FeatureTransformer.save/load提供参数持久化，建议在生产环境设置data_hash以追踪数据版本
- 数据提供者：PostgresRawProvider在查询前进行数据可用性验证，减少无效查询

章节来源
- [transformer.py](file://src/quantlab/data/transformer.py#L378-L450)
- [postgres.py](file://src/quantlab/data/providers/postgres.py#L354-L459)

### 示例参考
- 数据提供者接口演示：[data_providers_demo.py](file://examples/data_providers_demo.py#L1-L157)
- QlibPostgresProvider快速模式演示：[qlib_postgres_provider_demo.py](file://examples/qlib_postgres_provider_demo.py#L1-L236)
- HikyuuProvider演示（Jupyter Notebook）：[hikyuu_provider_demo.ipynb](file://examples/hikyuu_provider_demo.ipynb#L1-L798)