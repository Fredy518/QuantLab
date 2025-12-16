# 通过Feature Store加载特征

<cite>
**本文引用的文件**
- [loader.py](file://src/quantlab/data/loader.py)
- [paths.py](file://src/quantlab/core/paths.py)
- [README.md](file://README.md)
- [materialization.py](file://src/data_infra/materialization.py)
- [pipeline.py](file://src/data_infra/pipeline.py)
- [permissions.py](file://src/data_infra/permissions.py)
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
本篇文档系统讲解如何使用 FeatureLoader 从 Feature Store 加载已物化特征数据，重点覆盖以下内容：
- FeatureLoader 的构造参数（frequency、snapshot_id）及其行为
- load 与 load_multiple 的使用方式与合并策略
- data/ 目录作为研究侧数据产品的角色与只读权限原则
- data_infra 模块统一管理写入的设计思想
- 在批量回测与策略验证中的优势与实践建议
- 特征可用性查询方法与潜在延迟问题

## 项目结构
Feature Store 位于 data/feature_store/<频率>/，其中频率支持 daily、weekly、monthly。FeatureLoader 默认从 data/feature_store/<freq>/ 读取，也可通过 snapshot_id 指向 data/snapshots/<snapshot_id>/feature_store/<freq>/ 的快照目录，从而实现多项目复现与版本化消费。

```mermaid
graph TB
subgraph "研究侧(data/)"
FS["feature_store/"]
D["daily/"]
W["weekly/"]
M["monthly/"]
Snap["snapshots/<snapshot_id>/feature_store/"]
Meta["_meta/"]
end
subgraph "稳定内核(quantlab.data)"
FL["FeatureLoader<br/>加载特征"]
PM["PathManager<br/>路径解析"]
end
subgraph "数据基础设施(data_infra)"
DP["DataPipeline<br/>流水线"]
DM["DataMaterializer<br/>物化"]
SM["SnapshotManager<br/>快照"]
end
PM --> FS
FS --> D
FS --> W
FS --> M
Snap --> D
Snap --> W
Snap --> M
DP --> DM
DM --> FS
FL --> FS
```

图表来源
- [paths.py](file://src/quantlab/core/paths.py#L150-L181)
- [loader.py](file://src/quantlab/data/loader.py#L80-L103)
- [materialization.py](file://src/data_infra/materialization.py#L98-L186)
- [pipeline.py](file://src/data_infra/pipeline.py#L132-L172)

章节来源
- [README.md](file://README.md#L466-L486)
- [paths.py](file://src/quantlab/core/paths.py#L150-L181)

## 核心组件
- FeatureLoader：提供从 Feature Store 加载单个或多个特征的能力，支持多频率对齐与快照读取。
- PathManager：统一解析 data/ 下的 feature_store 路径，支持 daily/weekly/monthly 三类频率。
- DataMaterializer/SnapshotManager：由 data_infra 负责将物化数据写入 data/feature_store/<freq>/，并生成快照与元数据。
- DataAccessPermissionManager：限制研究侧代码仅能读取 data/，写入权限仅授予 data_infra。

章节来源
- [loader.py](file://src/quantlab/data/loader.py#L36-L103)
- [paths.py](file://src/quantlab/core/paths.py#L150-L181)
- [materialization.py](file://src/data_infra/materialization.py#L98-L186)
- [permissions.py](file://src/data_infra/permissions.py#L30-L141)

## 架构总览
FeatureLoader 作为研究侧只读消费者，通过 PathManager 解析 data/feature_store/<freq>/ 或 data/snapshots/<snapshot_id>/feature_store/<freq>/，读取 CSV/Parquet 文件并返回标准的 pandas DataFrame。数据由 data_infra 的 DataPipeline/DataMaterializer 从 alphadb 等上游源拉取、清洗、验证并通过物化写入 data/，形成稳定的特征数据产品。

```mermaid
sequenceDiagram
participant Research as "研究代码"
participant Loader as "FeatureLoader"
participant FS as "data/feature_store"
participant Infra as "data_infra(DataPipeline/DataMaterializer)"
Research->>Loader : 构造(频率, 快照ID)
Loader->>FS : 解析基础路径
Research->>Loader : load()/load_multiple()
Loader->>FS : 读取CSV/Parquet
FS-->>Loader : DataFrame(索引=日期)
Loader-->>Research : 返回特征数据
Note over Infra,FS : data_infra负责写入/物化
Infra->>FS : 物化CSV/Parquet
```

图表来源
- [loader.py](file://src/quantlab/data/loader.py#L80-L148)
- [paths.py](file://src/quantlab/core/paths.py#L150-L181)
- [materialization.py](file://src/data_infra/materialization.py#L98-L186)

## 详细组件分析

### FeatureLoader 构造与基础路径
- 构造参数
  - frequency：支持 "daily"、"weekly"、"monthly"
  - snapshot_id：可选，指定快照ID时从 data/snapshots/<snapshot_id>/feature_store/<freq>/ 读取
- 基础路径解析
  - 若提供 snapshot_id：优先使用快照路径
  - 否则使用 PathManager.get_feature_store_path(frequency) 返回 data/feature_store/<freq>/

章节来源
- [loader.py](file://src/quantlab/data/loader.py#L36-L103)
- [paths.py](file://src/quantlab/core/paths.py#L150-L181)

### 单特征加载 load
- 支持 CSV/Parquet 两种格式，自动解析日期索引
- 若索引非单调递增，内部会排序以保证后续 join/对齐稳定性
- 未找到文件时抛出 FileNotFoundError

章节来源
- [loader.py](file://src/quantlab/data/loader.py#L104-L148)

### 多特征合并 load_multiple
- 参数
  - feature_names：特征名列表
  - join_method：支持 "inner"、"outer"、"left"、"right"，默认 "inner"
- 行为
  - 逐个调用 load，再使用 pandas DataFrame.join(how=join_method) 合并
  - 空列表会触发 ValueError
  - join_method 非法会触发 ValueError

章节来源
- [loader.py](file://src/quantlab/data/loader.py#L150-L203)

### 多频率对齐 align_frequencies
- 用途：将不同频率（日/周/月）的特征对齐到目标频率，避免 lookahead 泄漏
- 约束：仅使用当期及之前信息，使用 forward fill
- 流程要点
  - 分别构造 FeatureLoader(frequency=...) 加载对应频率的特征
  - 使用 outer join 合并到统一索引
  - reindex 到目标频率索引并 ffill
  - 过滤到目标频率日期

章节来源
- [loader.py](file://src/quantlab/data/loader.py#L204-L346)

### 查询可用特征 list_available_features
- 通过扫描 base_path 下的 *.csv 与 *.parquet 文件，返回去重排序后的特征名列表

章节来源
- [loader.py](file://src/quantlab/data/loader.py#L347-L363)

### 辅助方法 get_feature_shape
- 读取单个特征并返回 (行数, 列数)，便于快速了解数据规模

章节来源
- [loader.py](file://src/quantlab/data/loader.py#L364-L382)

### 类关系图
```mermaid
classDiagram
class FeatureLoader {
+string frequency
+Path base_path
+string|None snapshot_id
+__init__(frequency, snapshot_id)
+load(feature_name) DataFrame
+load_multiple(feature_names, join_method) DataFrame
+align_frequencies(...) DataFrame
+list_available_features() str[]
+get_feature_shape(feature_name) tuple
-_get_base_path() Path
}
class PathManager {
+get_feature_store_path(frequency) Path
}
FeatureLoader --> PathManager : "解析路径"
```

图表来源
- [loader.py](file://src/quantlab/data/loader.py#L36-L103)
- [paths.py](file://src/quantlab/core/paths.py#L150-L181)

## 依赖关系分析
- FeatureLoader 依赖 PathManager 解析 data/feature_store/<freq>/ 与快照路径
- data_infra 的 DataMaterializer 将物化产物写入 data/feature_store/<freq>/，并生成 _meta/ 目录下的 manifest/current 等元数据
- DataAccessPermissionManager 保障研究侧只读，写入权限仅限 data_infra

```mermaid
graph LR
FL["FeatureLoader"] --> PM["PathManager"]
FL --> FS["data/feature_store/*"]
DP["DataPipeline"] --> DM["DataMaterializer"]
DM --> FS
Perm["DataAccessPermissionManager"] -.限制.-> FS
```

图表来源
- [loader.py](file://src/quantlab/data/loader.py#L80-L103)
- [paths.py](file://src/quantlab/core/paths.py#L150-L181)
- [materialization.py](file://src/data_infra/materialization.py#L98-L186)
- [permissions.py](file://src/data_infra/permissions.py#L30-L141)

章节来源
- [README.md](file://README.md#L466-L486)
- [permissions.py](file://src/data_infra/permissions.py#L30-L141)

## 性能考量
- 读取 CSV/Parquet：FeatureLoader 会自动解析日期索引，Parquet 会兜底确保索引为 DatetimeIndex
- 合并策略：load_multiple 使用 pandas join，建议控制特征数量与列数，避免过度膨胀
- 对齐策略：align_frequencies 使用 reindex + ffill，确保无 lookahead，但会引入前向填充，注意对高频特征的影响
- I/O 优化：尽量批量加载常用特征，减少多次磁盘访问

[本节为通用建议，不直接分析具体文件]

## 故障排查指南
- FileNotFoundError：特征文件不存在（CSV/Parquet 均不存在）
  - 检查特征名是否正确，确认 data/feature_store/<freq>/ 下是否存在对应文件
  - 使用 list_available_features() 查看可用特征
- ValueError：join_method 或频率非法
  - join_method 仅支持 "inner"、"outer"、"left"、"right"
  - frequency 仅支持 "daily"、"weekly"、"monthly"
- 空列表加载：load_multiple 对空列表抛出异常
- 多次加载一致性：测试覆盖显示多次加载同一特征返回相同数据帧
- 数据类型与索引：load 会保证数值类型与索引单调递增；load_multiple 合并后列数等于各特征列数之和（inner join）

章节来源
- [loader.py](file://src/quantlab/data/loader.py#L104-L203)
- [test_feature_loader.py](file://tests/test_core/test_feature_loader.py#L43-L115)
- [test_feature_loader_properties.py](file://tests/test_core/test_feature_loader_properties.py#L41-L133)

## 结论
FeatureLoader 为研究侧提供了稳定、可复现的特征加载能力：
- 通过 snapshot_id 支持多项目复现与版本化消费
- 支持单特征与多特征合并，提供多种 join 策略
- align_frequencies 保障多频率对齐的无 lookahead
- data/ 作为只读数据产品库，由 data_infra 统一物化写入，遵循严格的权限与元数据管理
- 在批量回测与策略验证中，FeatureLoader 能显著简化特征装配与对齐流程，降低数据漂移风险

[本节为总结性内容，不直接分析具体文件]

## 附录

### 如何加载单个或多个特征
- 加载单个特征
  - 使用 FeatureLoader(frequency="daily") 或其他频率
  - 调用 load("特征名") 获取 DataFrame
- 加载多个特征
  - 使用 load_multiple(["特征A","特征B"], join_method="inner"/"outer"/"left"/"right")
- 查询可用特征
  - list_available_features() 返回排序后的特征名列表

章节来源
- [loader.py](file://src/quantlab/data/loader.py#L104-L203)
- [test_feature_loader.py](file://tests/test_core/test_feature_loader.py#L43-L115)

### 在批量回测与策略验证中的优势
- 统一数据来源：data/feature_store/<freq>/ 由 data_infra 物化，避免研究侧直接访问上游数据库
- 可复现性：通过 snapshot_id 读取固定快照，确保不同项目间数据一致
- 对齐与稳定性：align_frequencies 与 join 策略保证多特征对齐与日期对齐，减少数据漂移
- 性能友好：批量加载与合并，减少重复 I/O

章节来源
- [loader.py](file://src/quantlab/data/loader.py#L204-L346)
- [README.md](file://README.md#L466-L486)

### 依赖 data_infra 更新的潜在延迟
- data/feature_store/<freq>/ 的更新由 data_infra 的 DataPipeline/DataMaterializer 负责
- 研究侧通过 FeatureLoader 读取，若最新数据尚未物化，可能出现“特征不存在”或“数据较旧”的情况
- 建议做法
  - 在更新后，先确认 data/feature_store/<freq>/ 下已有对应文件
  - 使用 list_available_features() 校验可用特征列表
  - 需要最新数据时，协调 data_infra 运行流水线并等待物化完成

章节来源
- [materialization.py](file://src/data_infra/materialization.py#L98-L186)
- [pipeline.py](file://src/data_infra/pipeline.py#L132-L172)
- [loader.py](file://src/quantlab/data/loader.py#L347-L363)

### data/ 目录的角色与只读原则
- data/ 是研究侧数据产品库，包含 feature_store、derived、snapshots 等子目录
- 研究侧代码仅能读取 data/，写入权限仅授予 data_infra
- DataAccessPermissionManager 会在调用栈中自动检测调用模块，对非白名单模块发出警告或抛出异常

章节来源
- [README.md](file://README.md#L466-L486)
- [permissions.py](file://src/data_infra/permissions.py#L30-L141)