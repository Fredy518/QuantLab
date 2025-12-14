# Data Directory - 研究侧数据产品库

本目录 (`data/`) 是 QuantLab 研究侧的物化数据产品库和快照库。

## 目录结构

```
data/
├── _meta/                          # 元数据目录
│   ├── catalog.yaml               # 数据集目录（数据集名 -> 路径/格式/schema）
│   ├── current.json               # 当前默认快照指针
│   └── manifest.json              # 最新 manifest（数据版本和哈希）
├── base/                          # 跨项目共享基础层
│   ├── calendar/                  # 交易日历
│   ├── universe/                  # 股票 universe
│   └── benchmarks/                # 基准指数
├── feature_store/                 # Feature Store（研究侧加工层）
│   ├── daily/                     # 日度数据
│   ├── weekly/                    # 周度数据
│   └── monthly/                   # 月度数据
├── derived/                       # 派生二级存储（可由 alphadb 重建）
│   └── qlib_store/               # qlib 冻结模式数据集
└── snapshots/                     # 不可变快照（多项目复现）
    └── <snapshot_id>/
        ├── manifest.json
        ├── snapshot_meta.json
        └── feature_store/...
```

## 数据访问权限规则

### 写入权限

- **默认仅 `data_infra` 可写入 `data/`**
- 研究代码只读消费 `data/`
- 如需更新数据，请通过 `data_infra` pipeline 重建

### 读取权限

- **研究代码可自由读取 `data/`**
- 推荐使用 `FeatureLoader` API 读取特征数据
- 支持按 `snapshot_id` 读取历史快照

## 数据版本管理

### Manifest 机制

每次 `data_infra` 物化数据时，会生成 `manifest.json`：

```json
{
  "snapshot_id": "20240101_120000",
  "created_at": "2024-01-01T12:00:00",
  "alphadb_version": "...",
  "datasets": {
    "dataset_name": {
      "name": "dataset_name",
      "path": "feature_store/daily/dataset_name.csv",
      "format": "csv",
      "rows": 10000,
      "columns": 50,
      "hash": "sha256_hash",
      "date_range": {"start": "2007-01-01", "end": "2024-01-01"}
    }
  },
  "data_hash": "overall_hash"
}
```

### 快照机制

支持创建不可变快照用于多项目复现：

```python
from data_infra.materialization import SnapshotManager

manager = SnapshotManager()
snapshot_path = manager.create_snapshot("20240101_120000")
```

快照包含：
- `manifest.json`：数据版本和哈希
- `feature_store/`：特征数据副本
- `snapshot_meta.json`：快照元数据

## 使用示例

### 研究代码读取数据

```python
from quantlab.data.loader import FeatureLoader

# 使用最新数据
loader = FeatureLoader(frequency="daily")
df = loader.load("momentum")

# 使用特定快照
loader = FeatureLoader(frequency="daily", snapshot_id="20240101_120000")
df = loader.load("momentum")
```

### 记录数据版本

每次实验运行时，在 `run_meta.json` 中记录所用数据版本：

```python
from quantlab.core.run_metadata import RunMetadata

meta = RunMetadata.create(
    project_name="my_project",
    config={...},
    price_source="alphadb",
    data_snapshot_id="20240101_120000",
)
meta.save(output_dir)
```

## 权限检查

系统提供权限检查机制，防止研究代码意外写入 `data/`：

```python
from data_infra.permissions import check_write_permission, assert_write_permission

# 检查权限
if check_write_permission():
    # 有写入权限
    pass

# 断言权限（无权限时抛出异常）
assert_write_permission()
```

## 常见问题

### Q: 我想更新 data/ 中的数据怎么办？

A: 通过 `data_infra` pipeline 重建：

```bash
python -m data_infra.pipeline --start-date 2024-01-01 --end-date 2024-12-31
```

### Q: 如何追踪数据版本变化？

A: 查看 `data/_meta/manifest.json` 中的 `data_hash` 和各数据集的 `hash` 字段。

### Q: 如何在多个项目间共享数据？

A: 使用快照机制：

```python
# 项目 A 创建快照
manager.create_snapshot("project_a_snapshot")

# 项目 B 使用快照
loader = FeatureLoader(snapshot_id="project_a_snapshot")
```

### Q: 为什么我的代码无法写入 data/?

A: 这是设计特性。只有 `data_infra` 模块可以写入 `data/`。
如果你需要修改数据，请：
1. 修改 `data_infra` 中的 fetcher 或 cleaner
2. 重新运行 pipeline
3. 新数据会自动写入 `data/`

## 相关文档

- [Requirements: Requirement 1 - 数据现实与分工](../../.kiro/specs/quantlab-research-workspace/requirements.md#requirement-1)
- [Design: 数据流图](../../.kiro/specs/quantlab-research-workspace/design.md#数据流图)
- [FeatureLoader API](../../src/quantlab/data/loader.py)
- [RunMetadata API](../../src/quantlab/core/run_metadata.py)
