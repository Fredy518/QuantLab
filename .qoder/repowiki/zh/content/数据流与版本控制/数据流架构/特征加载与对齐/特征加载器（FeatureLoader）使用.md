# 特征加载器（FeatureLoader）使用

<cite>
**本文引用的文件**
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py)
- [src.quantlab.core.paths.py](file://src/quantlab/core/paths.py)
- [src.quantlab.core.run_metadata.py](file://src/quantlab/core/run_metadata.py)
- [tests.test_core.test_feature_loader.py](file://tests/test_core/test_feature_loader.py)
- [examples.run_metadata_demo.py](file://examples/run_metadata_demo.py)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构总览](#架构总览)
5. [详细组件分析](#详细组件分析)
6. [依赖分析](#依赖分析)
7. [性能考虑](#性能考虑)
8. [故障排查指南](#故障排查指南)
9. [结论](#结论)
10. [附录](#附录)

## 简介
本文面向使用者与开发者，系统讲解 FeatureLoader 的使用方法与内部机制，重点覆盖：
- 如何通过 PathManager 管理的路径结构从 Feature Store 加载特征数据
- __init__ 方法中 frequency 与 snapshot_id 的作用，以及 base_path 的生成逻辑
- load() 方法如何自动识别 CSV 与 Parquet 并保证索引有序
- load_multiple() 方法如何合并多特征并支持不同 join_method
- list_available_features() 与 get_feature_shape() 等辅助方法
- 结合测试与示例，演示初始化、加载单/多特征、处理文件不存在等异常
- 运行元数据系统如何通过 snapshot_id 保障实验可复现性

## 项目结构
FeatureLoader 所在模块位于量化研究基础设施的“数据层”，与路径管理器 PathManager、运行元数据 RunMetadata 协同工作，形成“可复现”的特征加载闭环。

```mermaid
graph TB
subgraph "数据层"
FL["FeatureLoader<br/>src/quantlab/data/loader.py"]
PM["PathManager<br/>src/quantlab/core/paths.py"]
RM["RunMetadata<br/>src/quantlab/core/run_metadata.py"]
end
subgraph "特征存储"
FS["data/feature_store/<freq>"]
SS["data/snapshots/<snapshot_id>/feature_store/<freq>"]
end
FL --> PM
FL --> FS
FL --> SS
RM --> SS
```

图表来源
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L79-L102)
- [src.quantlab.core.paths.py](file://src/quantlab/core/paths.py#L149-L179)
- [src.quantlab.core.run_metadata.py](file://src/quantlab/core/run_metadata.py#L242-L296)

章节来源
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L19-L102)
- [src.quantlab.core.paths.py](file://src/quantlab/core/paths.py#L12-L179)

## 核心组件
- FeatureLoader：从 Feature Store 加载特征，支持单特征、多特征合并、多频率对齐与快照读取。
- PathManager：统一管理项目路径，提供 FEATURE_STORE_* 与 SNAPSHOTS_DIR 等常量，以及 get_feature_store_path()。
- RunMetadata：记录实验元数据，包含 data_snapshot_id 等字段，便于通过 snapshot_id 回放数据。

章节来源
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L19-L387)
- [src.quantlab.core.paths.py](file://src/quantlab/core/paths.py#L12-L260)
- [src.quantlab.core.run_metadata.py](file://src/quantlab/core/run_metadata.py#L20-L121)

## 架构总览
FeatureLoader 的关键流程：
- 初始化：校验 frequency，确定 base_path（优先快照目录，否则新布局目录）
- 加载：按 feature_name 自动识别 CSV/Parquet，读取并保证索引有序
- 合并：按 join_method 合并多个特征
- 多频率对齐：使用 forward fill 将不同频率特征对齐到目标频率，避免 lookahead 泄漏
- 辅助：列出可用特征、获取特征形状

```mermaid
sequenceDiagram
participant U as "用户"
participant FL as "FeatureLoader"
participant PM as "PathManager"
participant FS as "Feature Store"
participant RM as "RunMetadata"
U->>FL : 初始化(frequency, snapshot_id)
FL->>PM : get_feature_store_path(frequency)
PM-->>FL : FEATURE_STORE_DAILY/WEEKLY/MONTHLY
alt 指定 snapshot_id
FL->>FS : data/snapshots/<snapshot_id>/feature_store/<freq>/
else 未指定
FL->>FS : data/feature_store/<freq>/
end
U->>FL : load(feature_name)
FL->>FS : 读取 feature_name.csv 或 .parquet
FS-->>FL : DataFrame(索引为 DatetimeIndex)
FL-->>U : 返回 DataFrame
U->>FL : load_multiple([f1,f2,...], join_method)
loop 遍历特征
FL->>FL : load(feature)
end
FL-->>U : 合并后的 DataFrame
U->>FL : align_frequencies(...)
FL->>FL : load_multiple(...) + reindex + ffill
FL-->>U : 对齐后的 DataFrame
```

图表来源
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L35-L102)
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L104-L201)
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L204-L344)
- [src.quantlab.core.paths.py](file://src/quantlab/core/paths.py#L149-L179)
- [src.quantlab.core.run_metadata.py](file://src/quantlab/core/run_metadata.py#L242-L296)

## 详细组件分析

### FeatureLoader.__init__ 与 base_path 生成
- frequency：支持 "daily"、"weekly"、"monthly"，非法值将抛出异常
- snapshot_id：可选，若提供则 base_path 指向 data/snapshots/<snapshot_id>/feature_store/<freq>/
- 若未提供 snapshot_id，则 base_path 通过 PathManager.get_feature_store_path(frequency) 计算
- 初始化后会校验 base_path 是否存在，不存在则抛出异常

章节来源
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L35-L78)
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L79-L102)
- [src.quantlab.core.paths.py](file://src/quantlab/core/paths.py#L149-L179)

### load()：自动识别 CSV/Parquet 并保证索引有序
- 自动识别：优先查找 feature_name.csv，其次查找 feature_name.parquet
- CSV：index_col=0 且 parse_dates=True，确保第一列为日期索引
- Parquet：若索引非 DatetimeIndex，则转换为 DatetimeIndex
- 索引有序：若索引非单调递增，则 sort_index() 排序，避免 join/ffill 的隐式差异
- 文件不存在：抛出 FileNotFoundError，包含特征名与 base_path

```mermaid
flowchart TD
Start(["进入 load(feature_name)"]) --> BuildPaths["拼接 CSV/Parquet 路径"]
BuildPaths --> ExistsCSV{"CSV 存在？"}
ExistsCSV --> |是| ReadCSV["pandas 读取 CSV<br/>index_col=0, parse_dates=True"]
ExistsCSV --> |否| ExistsParquet{"Parquet 存在？"}
ExistsParquet --> |是| ReadParquet["pandas 读取 Parquet<br/>必要时 to_datetime 索引"]
ExistsParquet --> |否| RaiseErr["抛出 FileNotFoundError"]
ReadCSV --> SortIdx{"索引单调递增？"}
ReadParquet --> SortIdx
SortIdx --> |否| DoSort["sort_index()"]
SortIdx --> |是| SkipSort["保持不变"]
DoSort --> ReturnDF["返回 DataFrame"]
SkipSort --> ReturnDF
```

图表来源
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L104-L147)

章节来源
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L104-L147)

### load_multiple()：多特征合并与 join_method
- 参数：feature_names（非空）、join_method ∈ {"inner","outer","left","right"}
- 逐个调用 load()，再依次 join(..., how=join_method)
- 单特征直接返回；多特征合并后返回

章节来源
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L149-L201)

### align_frequencies()：多频率对齐与 lookahead 防护
- 输入：daily_features、weekly_features、monthly_features 至少提供一项；target_freq ∈ {"daily","weekly","monthly"}；fill_method 仅支持 "ffill"
- 步骤：
  1) 为每类频率构造 FeatureLoader（继承 snapshot_id），分别 load_multiple 合并
  2) 将各频率合并结果外连接（outer join）得到联合索引
  3) 重新索引到联合索引并排序，再 forward fill，最后仅保留目标频率日期
- 该流程确保只使用当期及之前的值，避免 lookahead 泄漏

```mermaid
flowchart TD
AStart(["进入 align_frequencies"]) --> CheckArgs["校验参数与至少一个特征列表"]
CheckArgs --> LoadFreqs["按频率构造 Loader 并 load_multiple 合并"]
LoadFreqs --> OuterJoin["外连接合并各频率特征"]
OuterJoin --> GetTargetIndex["获取目标频率的第一个特征索引"]
GetTargetIndex --> ReindexSort["reindex(union) + sort_index()"]
ReindexSort --> FFill["ffill()"]
FFill --> FilterTarget["loc 到目标频率日期"]
FilterTarget --> AEnd(["返回对齐后的 DataFrame"])
```

图表来源
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L204-L344)

章节来源
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L204-L344)

### 辅助方法：list_available_features() 与 get_feature_shape()
- list_available_features()：枚举 base_path 下所有 .csv/.parquet，去重取 stem，返回排序后的特征名列表
- get_feature_shape()：先 load(feature_name)，再返回 df.shape

章节来源
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L347-L381)

### 与运行元数据系统的协同：snapshot_id 的作用
- RunMetadata 在创建时会读取 data/_meta/current.json 获取 data_snapshot_id，并将其写入 run_meta.json
- FeatureLoader 在初始化时可接收 snapshot_id，从而从 data/snapshots/<snapshot_id>/feature_store/<freq>/ 读取特征，确保实验可复现
- examples 中的演示展示了如何保存与读取元数据，体现 snapshot_id 在数据溯源中的价值

章节来源
- [src.quantlab.core.run_metadata.py](file://src/quantlab/core/run_metadata.py#L242-L296)
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L79-L102)
- [examples.run_metadata_demo.py](file://examples/run_metadata_demo.py#L1-L171)

## 依赖分析
- FeatureLoader 依赖 PathManager 提供的 FEATURE_STORE_* 与 SNAPSHOTS_DIR 常量，以及 get_feature_store_path()
- FeatureLoader 与 RunMetadata 通过 snapshot_id 形成数据可复现链路
- 测试覆盖了初始化、加载、合并、多频率对齐、lookahead 防护、一致性等关键行为

```mermaid
graph LR
PM["PathManager"] --> FS["Feature Store 目录"]
PM --> SS["Snapshots 目录"]
FL["FeatureLoader"] --> PM
FL --> FS
FL --> SS
RM["RunMetadata"] --> SS
```

图表来源
- [src.quantlab.core.paths.py](file://src/quantlab/core/paths.py#L149-L179)
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L79-L102)
- [src.quantlab.core.run_metadata.py](file://src/quantlab/core/run_metadata.py#L242-L296)

章节来源
- [src.quantlab.core.paths.py](file://src/quantlab/core/paths.py#L12-L179)
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L79-L102)
- [src.quantlab.core.run_metadata.py](file://src/quantlab/core/run_metadata.py#L242-L296)

## 性能考虑
- load() 与 load_multiple() 基于 pandas 读取，I/O 为主；建议：
  - 合理组织特征文件命名与目录，减少 glob 与 IO 开销
  - 使用 Parquet 以获得更好的压缩与读取性能（若数据结构允许）
  - 合并时尽量控制 join_method，避免不必要的 outer join 导致宽表膨胀
- align_frequencies() 会进行 reindex + ffill，时间复杂度与特征数量、日期跨度相关；建议：
  - 控制参与对齐的特征数量与频率范围
  - 仅在必要时进行多频率对齐

## 故障排查指南
- 初始化报错：不支持的频率
  - 现象：ValueError
  - 处理：确认 frequency ∈ {"daily","weekly","monthly"}
  - 参考：[src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L59-L65)
- 初始化报错：路径不存在
  - 现象：FileNotFoundError
  - 处理：确认 data/feature_store/<freq>/ 或 data/snapshots/<snapshot_id>/feature_store/<freq>/ 存在
  - 参考：[src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L73-L78)
- 加载报错：特征文件不存在
  - 现象：FileNotFoundError
  - 处理：确认 feature_name.csv 或 feature_name.parquet 存在；可通过 list_available_features() 校验
  - 参考：[src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L139-L142)
- 合并报错：join_method 不支持
  - 现象：ValueError
  - 处理：join_method ∈ {"inner","outer","left","right"}
  - 参考：[src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L179-L184)
- 多频率对齐报错：未指定特征或目标频率不支持
  - 现象：ValueError
  - 处理：至少提供一个特征列表；target_freq ∈ {"daily","weekly","monthly"}；fill_method 仅支持 "ffill"
  - 参考：[src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L248-L267)

章节来源
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L59-L78)
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L139-L142)
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L179-L184)
- [src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L248-L267)

## 结论
FeatureLoader 通过 PathManager 统一路径管理，结合 snapshot_id 实现可复现的特征加载。其设计兼顾易用性与安全性：自动识别 CSV/Parquet、保证索引有序、提供 join 合并与多频率对齐能力，并通过严格的参数校验与错误提示提升健壮性。配合 RunMetadata 的快照机制，可确保实验数据版本可控、可追溯、可复现。

## 附录

### 使用示例与最佳实践（基于测试与示例）
- 初始化加载器
  - 基础用法：[tests.test_core.test_feature_loader.py](file://tests/test_core/test_feature_loader.py#L26-L36)
  - 指定快照：[src.quantlab.data.loader.py](file://src/quantlab/data/loader.py#L79-L102)
- 加载单个特征
  - 基础加载与索引类型校验：[tests.test_core.test_feature_loader.py](file://tests/test_core/test_feature_loader.py#L70-L86)
  - 文件不存在异常：[tests.test_core.test_feature_loader.py](file://tests/test_core/test_feature_loader.py#L87-L93)
- 加载多个特征
  - 合并与列数校验：[tests.test_core.test_feature_loader.py](file://tests/test_core/test_feature_loader.py#L94-L109)
  - 空列表与无效 join_method：[tests.test_core.test_feature_loader.py](file://tests/test_core/test_feature_loader.py#L110-L125)
- 多频率对齐
  - 参数校验与 lookahead 防护：[tests.test_core.test_feature_loader.py](file://tests/test_core/test_feature_loader.py#L143-L196)
- 辅助方法
  - 列出可用特征：[tests.test_core.test_feature_loader.py](file://tests/test_core/test_feature_loader.py#L52-L64)
  - 获取特征形状：[tests.test_core.test_feature_loader.py](file://tests/test_core/test_feature_loader.py#L126-L141)
- 运行元数据与快照
  - 保存与读取元数据：[examples.run_metadata_demo.py](file://examples/run_metadata_demo.py#L78-L111)
  - 快照信息读取：[src.quantlab.core.run_metadata.py](file://src/quantlab/core/run_metadata.py#L242-L296)