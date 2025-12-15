# 数据版本追踪与复现

## 概述

QuantLab 的运行元数据管理系统提供了完整的数据版本追踪功能，确保每次实验都能被完整复现。

## 核心功能

### 1. 数据快照管理

系统支持从 `data/_meta/current.json` 读取当前数据快照指针，记录：
- **snapshot_id**: 快照唯一标识符
- **manifest_path**: 指向 manifest.json 的路径

这允许多个研究项目共享统一的数据口径，同时支持按快照 ID 回溯历史数据。

### 2. 多数据源版本记录

根据 `price_source` 参数，系统自动记录相应的数据源版本信息：

#### AlphaDB 模式
```python
meta = RunMetadata.create(
    project_name="my_project",
    config=config,
    price_source="alphadb"
)
# 记录 alphadb 快照信息
```

#### Hikyuu 模式
```python
meta = RunMetadata.create(
    project_name="my_project",
    config=config,
    price_source="hikyuu"
)
# 记录 hikyuu store 版本（基于目录修改时间）
```

#### 混合模式
```python
meta = RunMetadata.create(
    project_name="my_project",
    config=config,
    price_source="mixed",
    price_source_note="研究特征来自 alphadb，回测行情来自 hikyuu"
)
# 同时记录两边版本信息，并提示潜在口径差异
```

### 3. Qlib Store 元数据追踪

如果使用了 qlib 冻结模式，系统会自动查找并记录 `qlib_store_meta.json` 的路径。

## 运行元数据结构

保存的 `run_meta.json` 包含以下信息：

```json
{
  "run_id": "20231201_143022",
  "project_name": "momentum_factor",
  "created_at": "2023-12-01T14:30:22.123456",
  
  "git_hash": "abc123def456",
  "git_branch": "main",
  "git_dirty": false,
  
  "price_source": "mixed",
  "data_snapshot_id": "snap_20231201",
  "data_manifest_path": "/path/to/data/snapshots/snap_20231201/manifest.json",
  "alphadb_snapshot": {
    "timestamp": "2023-12-01T10:00:00",
    "database_name": "alphadb",
    "connection_status": "connected"
  },
  "hikyuu_store_version": "mtime_1701417600",
  "qlib_store_meta_path": "/path/to/data/derived/qlib_store/qlib_store_meta.json",
  "price_source_note": "研究特征来自 alphadb，回测行情来自 hikyuu",
  
  "config": {
    "strategy": "momentum",
    "lookback_period": 20
  },
  "random_seed": 42,
  "output_dir": "/path/to/outputs/research/momentum_factor/20231201_143022"
}
```

## 使用示例

### 基本使用

```python
from quantlab.core.run_metadata import RunMetadata

# 创建元数据
config = {
    "strategy": "momentum",
    "lookback_period": 20,
    "rebalance_freq": "monthly"
}

meta = RunMetadata.create(
    project_name="momentum_factor",
    config=config,
    price_source="alphadb",
    random_seed=42
)

# 保存元数据
meta.save()  # 使用默认输出路径
# 或指定自定义路径
from pathlib import Path
meta.save(Path("custom/output/path"))
```

### 获取数据版本信息

```python
# 获取特定价格来源的数据版本
data_version = RunMetadata._get_data_version("mixed")

print(f"快照 ID: {data_version['data_snapshot_id']}")
print(f"Manifest 路径: {data_version['data_manifest_path']}")
print(f"AlphaDB 快照: {data_version['alphadb']}")
print(f"Hikyuu 版本: {data_version['hikyuu']}")
print(f"Qlib Store: {data_version['qlib_store']}")
```

## 数据目录结构

```
data/
├── _meta/
│   ├── current.json          # 当前快照指针
│   ├── manifest.json         # 默认 manifest（可选）
│   └── catalog.yaml          # 数据集目录
├── base/
│   ├── calendar.csv
│   ├── universe.csv
│   └── benchmarks.csv
├── feature_store/
│   ├── daily/
│   ├── weekly/
│   └── monthly/
├── derived/
│   └── qlib_store/
│       └── qlib_store_meta.json
└── snapshots/
    └── snap_20231201/
        ├── manifest.json
        ├── base/
        ├── feature_store/
        └── derived/
```

## 快照指针格式

`data/_meta/current.json` 应包含：

```json
{
  "snapshot_id": "snap_20231201",
  "created_at": "2023-12-01T10:00:00",
  "description": "Daily snapshot for December 1, 2023"
}
```

## 复现工作流

1. **记录元数据**：每次运行时自动记录完整的元数据
2. **保存结果**：结果与 `run_meta.json` 一起保存
3. **查询历史**：通过 `run_meta.json` 查询历史运行的数据版本
4. **重新运行**：使用相同的 `snapshot_id` 和配置重新运行实验

## 最佳实践

### 1. 显式声明价格来源

始终明确指定 `price_source`，避免隐式假设：

```python
# ✓ 好的做法
meta = RunMetadata.create(
    project_name="my_project",
    config=config,
    price_source="alphadb"  # 明确声明
)

# ✗ 避免
meta = RunMetadata.create(
    project_name="my_project",
    config=config
)  # 使用默认值，容易混淆
```

### 2. 混合模式需要说明

使用混合模式时，提供清晰的说明：

```python
meta = RunMetadata.create(
    project_name="my_project",
    config=config,
    price_source="mixed",
    price_source_note="研究特征来自 alphadb（2023-12-01 快照），回测行情来自 hikyuu store（由 HIKYUU_DATA_DIR 指定）"
)
```

### 3. 固定随机种子

为了完全复现，固定随机种子：

```python
meta = RunMetadata.create(
    project_name="my_project",
    config=config,
    random_seed=42  # 固定种子
)
```

### 4. 保存完整配置

在 `config` 中包含所有重要参数：

```python
config = {
    "strategy": "momentum",
    "lookback_period": 20,
    "rebalance_freq": "monthly",
    "initial_capital": 1000000,
    "transaction_cost": 0.001,
    "slippage": 0.0005,
    "data_source": "alphadb",
    "data_snapshot": "snap_20231201"
}
```

## 故障排除

### 快照指针文件不存在

如果 `data/_meta/current.json` 不存在，系统会：
1. 记录调试日志
2. 返回 `None` 作为 `data_snapshot_id`
3. 继续执行（不中断）

### AlphaDB 连接失败

如果无法连接 alphadb，系统会：
1. 记录警告日志
2. 返回 `None` 作为 `alphadb_snapshot`
3. 继续执行

### Hikyuu Store 路径不存在

如果 hikyuu store 路径不存在，系统会：
1. 记录警告日志
2. 返回 `None` 作为 `hikyuu_store_version`
3. 继续执行

## 相关文档

- [运行元数据管理](../src/quantlab/core/run_metadata.py)
- [路径管理](../src/quantlab/core/paths.py)
- [需求文档 - R1 数据现实与分工](../.kiro/specs/quantlab-research-workspace/requirements.md#requirement-1-数据现实与分工---三层数据观)
- [需求文档 - R7 工作流与复现](../.kiro/specs/quantlab-research-workspace/requirements.md#requirement-7-工作流与复现---批跑主路notebook-探索)
