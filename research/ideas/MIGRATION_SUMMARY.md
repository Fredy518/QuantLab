# 实验迁移总结

## 迁移日期
2025-12-14

## 迁移范围
从 `archive/results/` 迁移所有历史实验到 `research/ideas/`

## 迁移统计

| 实验类型 | 数量 | 目标目录 |
|---------|------|---------|
| batch | 8 | `research/ideas/batch/` |
| factor_combination | 5 | `research/ideas/factor_combination/` |
| multi_index_timing | 5 | `research/ideas/multi_index_timing/` |
| robustness | 6 | `research/ideas/robustness/` |
| single | 8 | `research/ideas/single/` |
| **总计** | **32** | - |

## 迁移方式

使用 PowerShell 脚本 `scripts/migrate_experiments.ps1` 执行迁移：

```powershell
& "scripts/migrate_experiments.ps1" -DryRun:$false
```

### 迁移特点

1. **按类型分类**：实验按其前缀类型分组到对应子目录
2. **保留原始结构**：每个实验的目录名和内部文件结构保持不变
3. **时间戳保留**：实验目录名中的时间戳（如 `20251210_115841`）保留用于追溯
4. **无数据丢失**：所有实验文件（equity_curve.csv、metrics.json 等）完整迁移

## 迁移后的目录结构

```
research/ideas/
├── batch/                          # 批量回测实验
│   ├── batch_20251210_115841/
│   ├── batch_20251210_115855/
│   └── ...
├── factor_combination/             # 因子组合研究
│   ├── factor_combination_20251210_115841/
│   └── ...
├── multi_index_timing/             # 多指数择时策略
│   ├── multi_index_timing_20251210_115841/
│   └── ...
├── robustness/                     # 稳健性验证
│   ├── robustness_20251210_115824/
│   └── ...
├── single/                         # 单策略测试
│   ├── single_20251210_115955/
│   └── ...
└── MIGRATION_SUMMARY.md            # 本文件
```

## 后续步骤

### 1. 整理和文档化
- [ ] 为每个实验类型目录添加 README.md，说明该类型实验的目的
- [ ] 为重要实验添加元数据文件（如 experiment_info.json）
- [ ] 记录每个实验的关键发现和结论

### 2. 代码整理
- [ ] 检查是否有对应的源代码需要迁移到 `research/<project>/src/`
- [ ] 为成熟的实验创建独立项目目录（如 `research/papers/<project_name>/`）

### 3. 清理
- [ ] 确认所有实验已成功迁移后，可删除 `archive/results/` 目录
- [ ] 更新项目文档，指向新的实验位置

## 迁移脚本使用说明

### 脚本位置
`scripts/migrate_experiments.ps1`

### 使用方式

**干运行（预览迁移计划）**：
```powershell
& "scripts/migrate_experiments.ps1" -DryRun
```

**执行迁移**：
```powershell
& "scripts/migrate_experiments.ps1" -DryRun:$false
```

### 参数说明

- `-SourceDir`：源目录（默认：`archive/results`）
- `-TargetDir`：目标目录（默认：`research/ideas`）
- `-DryRun`：干运行模式（默认：`$true`）

### 脚本特性

- 自动按实验类型分组
- 跳过已存在的目标目录
- 提供详细的迁移日志
- 支持自定义源和目标目录

## 注意事项

1. **原始数据保留**：`archive/results/` 中的原始数据已移动到 `research/ideas/`，不再在 archive 中
2. **时间戳含义**：目录名中的时间戳（如 `20251210_115841`）表示实验运行时间
3. **文件完整性**：所有实验文件（CSV、JSON 等）已完整迁移，无数据丢失
4. **后续维护**：建议为重要实验添加 README 和元数据，便于后续查阅

## 相关文档

- 需求文档：`.kiro/specs/quantlab-research-workspace/requirements.md` (Requirement 9)
- 任务列表：`.kiro/specs/quantlab-research-workspace/tasks.md` (Task 21.2)
- 迁移脚本：`scripts/migrate_experiments.ps1`
