# QuantLab 研究工作区 - 快速开始指南

## 📋 项目概览

QuantLab 研究工作区是一个为量化研究设计的 monorepo 架构，包含：
- **稳定内核**（Stable Core）：数据、回测、评估等基础设施
- **研究工作区**（Research Workspace）：论文复现、想法验证、快速实验

**项目状态**：✅ 已完成，可投入使用

---

## 🚀 快速导航

### 📖 核心文档

| 文档 | 位置 | 用途 |
|------|------|------|
| **需求规范** | `.kiro/specs/quantlab-research-workspace/requirements.md` | 了解系统需求和功能 |
| **设计文档** | `.kiro/specs/quantlab-research-workspace/design.md` | 了解架构和设计方案 |
| **任务列表** | `.kiro/specs/quantlab-research-workspace/tasks.md` | 查看实现计划和任务 |
| **项目状态** | `PROJECT_STATUS.md` | 了解项目完成情况 |
| **清理总结** | `CLEANUP_SUMMARY.md` | 了解项目清理内容 |

### 🔬 研究工作区

| 目录 | 位置 | 用途 |
|------|------|------|
| **论文复现** | `research/papers/` | 存放论文复现项目 |
| **想法验证** | `research/ideas/` | 存放实验和想法验证 |
| **快速实验** | `research/playground/` | 快速原型和探索 |
| **项目模板** | `research/_template/` | 新项目的模板 |

### 🛠️ 工具和脚本

| 工具 | 位置 | 用途 |
|------|------|------|
| **迁移脚本** | `scripts/migrate_experiments.ps1` | 迁移历史实验 |

---

## 📁 项目结构

```
QuantLab/
├── .kiro/specs/quantlab-research-workspace/
│   ├── requirements.md          # 需求规范
│   ├── design.md               # 设计文档
│   └── tasks.md                # 任务列表
│
├── src/
│   ├── quantlab/               # 稳定内核
│   │   ├── core/               # 基础设施
│   │   ├── data/               # Feature Store
│   │   ├── alphas/             # 因子库
│   │   ├── engines/            # 回测引擎
│   │   ├── eval/               # 评估工具
│   │   └── portfolio/           # 组合构建
│   └── data_infra/             # 数据基础设施
│
├── research/
│   ├── papers/                 # 论文复现
│   ├── ideas/                  # 想法验证
│   │   ├── batch/              # 批量实验 (8)
│   │   ├── factor_combination/ # 因子研究 (5)
│   │   ├── multi_index_timing/ # 择时策略 (5)
│   │   ├── robustness/         # 稳健性验证 (6)
│   │   ├── single/             # 单策略测试 (8)
│   │   ├── README.md
│   │   └── MIGRATION_SUMMARY.md
│   ├── playground/             # 快速实验
│   └── _template/              # 项目模板
│
├── data/                       # 研究侧数据产品库
│   ├── _meta/                  # 元数据
│   ├── base/                   # 基础数据
│   ├── feature_store/          # 特征仓库
│   ├── derived/                # 派生数据
│   └── snapshots/              # 快照
│
├── scripts/
│   └── migrate_experiments.ps1 # 迁移脚本
│
├── QUICK_START.md              # 本文件
├── PROJECT_STATUS.md           # 项目状态
├── CLEANUP_SUMMARY.md          # 清理总结
└── README.md                   # 项目说明
```

---

## 🎯 常见任务

### 1. 查看项目规范

```bash
# 查看需求
cat .kiro/specs/quantlab-research-workspace/requirements.md

# 查看设计
cat .kiro/specs/quantlab-research-workspace/design.md

# 查看任务
cat .kiro/specs/quantlab-research-workspace/tasks.md
```

### 2. 浏览历史实验

```bash
# 查看所有实验类型
ls research/ideas/

# 查看批量实验
ls research/ideas/batch/

# 查看特定实验
cd research/ideas/single/single_20251210_115955/
cat metrics.json
```

### 3. 创建新研究项目

```bash
# 方式 1：复制模板
cp -r research/_template/ research/ideas/my_project/
cd research/ideas/my_project/

# 方式 2：创建论文复现项目
mkdir research/papers/my_paper/
cd research/papers/my_paper/
```

### 4. 分析实验结果

```python
import pandas as pd
import json

# 读取权益曲线
df = pd.read_csv('research/ideas/single/single_20251210_115955/equity_curve.csv')
print(df.describe())

# 读取绩效指标
with open('research/ideas/single/single_20251210_115955/metrics.json') as f:
    metrics = json.load(f)
    print(f"Sharpe Ratio: {metrics['sharpe_ratio']}")
```

### 5. 迁移实验（如需要）

```powershell
# 干运行（预览）
& "scripts/migrate_experiments.ps1" -DryRun

# 执行迁移
& "scripts/migrate_experiments.ps1" -DryRun:$false
```

---

## 📚 文档导航

### 了解系统

1. **快速了解**：阅读本文件（QUICK_START.md）
2. **详细了解**：阅读 `PROJECT_STATUS.md`
3. **深入学习**：阅读 `.kiro/specs/quantlab-research-workspace/requirements.md`

### 了解架构

1. **架构概览**：阅读 `.kiro/specs/quantlab-research-workspace/design.md`
2. **组件详情**：查看 `src/quantlab/` 中的各模块
3. **数据流**：参考设计文档中的数据流图

### 了解实验

1. **迁移总结**：阅读 `research/ideas/MIGRATION_SUMMARY.md`
2. **实验分类**：查看 `research/ideas/` 中的各子目录
3. **具体实验**：查看各实验目录中的 `metrics.json` 和 `equity_curve.csv`

### 了解工具

1. **迁移脚本**：查看 `scripts/migrate_experiments.ps1`
2. **项目模板**：查看 `research/_template/`
3. **示例代码**：查看 `examples/` 目录

---

## 🔑 关键概念

### 三层数据观

```
alphadb (Postgres)
    ↓ data_infra (read-only)
data/ (Feature Store + Snapshots)
    ↓ consume by snapshot_id
Research Projects
```

### 稳定内核 vs 研究工作区

| 特性 | 稳定内核 | 研究工作区 |
|------|---------|----------|
| 位置 | `src/quantlab/` | `research/` |
| 变更频率 | 低 | 高 |
| 代码质量 | 高 | 灵活 |
| 测试覆盖 | 完整 | 可选 |
| 用途 | 基础设施 | 快速试错 |

### Upstreaming 流程

```
research/ideas/my_project/
    ↓ 验证成熟
research/papers/my_project/
    ↓ 提取可复用组件
src/quantlab/alphas/ 或 src/quantlab/utils/
```

---

## ✅ 检查清单

### 项目设置

- [x] 规范文档完整
- [x] 设计文档完整
- [x] 任务列表完整
- [x] 实验已迁移
- [x] 项目已清理

### 可以开始

- [x] 查看规范文档
- [x] 浏览历史实验
- [x] 创建新项目
- [x] 分析实验结果
- [x] 使用迁移脚本

---

## 🆘 常见问题

### Q1: 如何开始新研究项目？
A: 复制 `research/_template/` 到 `research/ideas/` 或 `research/papers/`，然后开始开发。

### Q2: 如何查看历史实验？
A: 浏览 `research/ideas/` 中的各子目录，查看 `metrics.json` 和 `equity_curve.csv`。

### Q3: 如何将代码上收到稳定内核？
A: 参考 `.kiro/specs/quantlab-research-workspace/requirements.md` 中的 Upstreaming 流程。

### Q4: 如何使用迁移脚本？
A: 运行 `& "scripts/migrate_experiments.ps1" -DryRun:$false`。

### Q5: 如何理解数据流？
A: 参考 `.kiro/specs/quantlab-research-workspace/design.md` 中的数据流图。

---

## 📞 获取帮助

### 文档资源

- **需求规范**：`.kiro/specs/quantlab-research-workspace/requirements.md`
- **设计文档**：`.kiro/specs/quantlab-research-workspace/design.md`
- **任务列表**：`.kiro/specs/quantlab-research-workspace/tasks.md`
- **项目状态**：`PROJECT_STATUS.md`

### 示例资源

- **项目模板**：`research/_template/`
- **历史实验**：`research/ideas/`
- **迁移脚本**：`scripts/migrate_experiments.ps1`

---

## 🎓 学习路径

### 初级（了解基础）
1. 阅读本文件（QUICK_START.md）
2. 阅读 `PROJECT_STATUS.md`
3. 浏览 `research/ideas/` 中的实验

### 中级（理解架构）
1. 阅读 `.kiro/specs/quantlab-research-workspace/requirements.md`
2. 阅读 `.kiro/specs/quantlab-research-workspace/design.md`
3. 查看 `src/quantlab/` 中的模块

### 高级（深入开发）
1. 阅读 `.kiro/specs/quantlab-research-workspace/tasks.md`
2. 研究具体模块的实现
3. 参与 Stable Core 的开发

---

## 📊 项目统计

- **规范文档**：3 个
- **项目文档**：3 个
- **历史实验**：32 个
- **实验类型**：5 种
- **研究目录**：4 个
- **工具脚本**：1 个

---

## 🎉 总结

✅ **项目已完成，可投入使用**

**核心特性**：
- ✅ 完整的架构设计
- ✅ 详细的实现计划
- ✅ 32 个历史实验
- ✅ 完善的文档
- ✅ 实用的工具

**下一步**：
1. 熟悉项目结构
2. 查看历史实验
3. 创建新研究项目
4. 开始使用稳定内核

---

**最后更新**：2025-12-14  
**版本**：1.0  
**状态**：✅ 完成
