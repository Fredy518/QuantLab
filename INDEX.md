# QuantLab 研究工作区 - 文档索引

## 📚 文档导航

### 🎯 快速入门（从这里开始）

| 文档 | 描述 | 用途 |
|------|------|------|
| **[QUICK_START.md](QUICK_START.md)** | 快速开始指南 | 5 分钟了解项目 |
| **[PROJECT_STATUS.md](PROJECT_STATUS.md)** | 项目完成状态 | 了解项目成果 |
| **[CLEANUP_SUMMARY.md](CLEANUP_SUMMARY.md)** | 清理总结 | 了解清理内容 |

### 📖 核心规范文档

| 文档 | 位置 | 描述 |
|------|------|------|
| **需求规范** | `.kiro/specs/quantlab-research-workspace/requirements.md` | 系统需求和功能定义 |
| **设计文档** | `.kiro/specs/quantlab-research-workspace/design.md` | 架构设计和实现方案 |
| **任务列表** | `.kiro/specs/quantlab-research-workspace/tasks.md` | 实现计划和任务分解 |

### 🔬 研究工作区文档

| 文档 | 位置 | 描述 |
|------|------|------|
| **研究工作区说明** | `research/ideas/README.md` | 研究工作区使用指南 |
| **迁移总结** | `research/ideas/MIGRATION_SUMMARY.md` | 实验迁移详情 |

### 🛠️ 工具和脚本

| 工具 | 位置 | 描述 |
|------|------|------|
| **迁移脚本** | `scripts/migrate_experiments.ps1` | 自动化迁移脚本 |

---

## 🗂️ 项目结构

```
QuantLab/
│
├── 📋 规范文档
│   └── .kiro/specs/quantlab-research-workspace/
│       ├── requirements.md      # 需求规范
│       ├── design.md           # 设计文档
│       └── tasks.md            # 任务列表
│
├── 📚 项目文档（根目录）
│   ├── INDEX.md                # 本文件
│   ├── QUICK_START.md          # 快速开始
│   ├── PROJECT_STATUS.md       # 项目状态
│   ├── CLEANUP_SUMMARY.md      # 清理总结
│   └── README.md               # 项目说明
│
├── 🔬 研究工作区
│   ├── research/papers/        # 论文复现
│   ├── research/ideas/         # 想法验证
│   │   ├── batch/              # 批量实验 (8)
│   │   ├── factor_combination/ # 因子研究 (5)
│   │   ├── multi_index_timing/ # 择时策略 (5)
│   │   ├── robustness/         # 稳健性验证 (6)
│   │   ├── single/             # 单策略测试 (8)
│   │   ├── README.md
│   │   └── MIGRATION_SUMMARY.md
│   ├── research/playground/    # 快速实验
│   └── research/_template/     # 项目模板
│
├── 💾 稳定内核
│   ├── src/quantlab/           # 核心模块
│   │   ├── core/               # 基础设施
│   │   ├── data/               # Feature Store
│   │   ├── alphas/             # 因子库
│   │   ├── engines/            # 回测引擎
│   │   ├── eval/               # 评估工具
│   │   └── portfolio/           # 组合构建
│   └── src/data_infra/         # 数据基础设施
│
├── 📊 数据目录
│   └── data/                   # 研究侧数据产品库
│       ├── _meta/              # 元数据
│       ├── base/               # 基础数据
│       ├── feature_store/      # 特征仓库
│       ├── derived/            # 派生数据
│       └── snapshots/          # 快照
│
└── 🛠️ 工具和脚本
    └── scripts/
        └── migrate_experiments.ps1  # 迁移脚本
```

---

## 📖 阅读指南

### 初级用户（了解基础）

**推荐阅读顺序**：
1. 本文件（INDEX.md）- 了解文档结构
2. [QUICK_START.md](QUICK_START.md) - 快速了解项目
3. [PROJECT_STATUS.md](PROJECT_STATUS.md) - 了解项目成果
4. `research/ideas/README.md` - 了解研究工作区

**预计时间**：30 分钟

### 中级用户（理解架构）

**推荐阅读顺序**：
1. [QUICK_START.md](QUICK_START.md) - 快速了解
2. `.kiro/specs/quantlab-research-workspace/requirements.md` - 需求规范
3. `.kiro/specs/quantlab-research-workspace/design.md` - 设计文档
4. `research/ideas/MIGRATION_SUMMARY.md` - 迁移详情

**预计时间**：2-3 小时

### 高级用户（深入开发）

**推荐阅读顺序**：
1. `.kiro/specs/quantlab-research-workspace/requirements.md` - 需求规范
2. `.kiro/specs/quantlab-research-workspace/design.md` - 设计文档
3. `.kiro/specs/quantlab-research-workspace/tasks.md` - 任务列表
4. `src/quantlab/` - 查看具体实现

**预计时间**：4-6 小时

---

## 🎯 常见问题快速查找

### 项目相关

| 问题 | 查看文档 |
|------|---------|
| 项目是什么？ | [QUICK_START.md](QUICK_START.md) |
| 项目完成了什么？ | [PROJECT_STATUS.md](PROJECT_STATUS.md) |
| 项目清理了什么？ | [CLEANUP_SUMMARY.md](CLEANUP_SUMMARY.md) |
| 项目的需求是什么？ | `.kiro/specs/quantlab-research-workspace/requirements.md` |
| 项目的架构是什么？ | `.kiro/specs/quantlab-research-workspace/design.md` |

### 使用相关

| 问题 | 查看文档 |
|------|---------|
| 如何快速开始？ | [QUICK_START.md](QUICK_START.md) |
| 如何创建新项目？ | [QUICK_START.md](QUICK_START.md) - 常见任务 |
| 如何查看历史实验？ | [QUICK_START.md](QUICK_START.md) - 常见任务 |
| 如何分析实验结果？ | [QUICK_START.md](QUICK_START.md) - 常见任务 |
| 如何使用迁移脚本？ | [QUICK_START.md](QUICK_START.md) - 常见任务 |

### 架构相关

| 问题 | 查看文档 |
|------|---------|
| 什么是稳定内核？ | `.kiro/specs/quantlab-research-workspace/design.md` |
| 什么是研究工作区？ | `.kiro/specs/quantlab-research-workspace/design.md` |
| 数据流是什么？ | `.kiro/specs/quantlab-research-workspace/design.md` |
| 如何理解三层数据观？ | `.kiro/specs/quantlab-research-workspace/requirements.md` |
| 什么是 Upstreaming？ | `.kiro/specs/quantlab-research-workspace/requirements.md` |

---

## 📊 项目统计

### 文档统计
- **规范文档**：3 个（需求、设计、任务）
- **项目文档**：4 个（快速开始、项目状态、清理总结、本文件）
- **研究文档**：2 个（研究工作区说明、迁移总结）
- **总计**：9 个核心文档

### 实验统计
- **总实验数**：32 个
- **批量实验**：8 个
- **因子研究**：5 个
- **择时策略**：5 个
- **稳健性验证**：6 个
- **单策略测试**：8 个

### 目录统计
- **研究工作区**：4 个主目录
- **实验分类**：5 个类型
- **稳定内核**：6 个模块
- **总计**：15 个主要目录

---

## ✅ 项目完成清单

### 架构设计
- [x] 需求规范完成
- [x] 设计文档完成
- [x] 任务列表完成

### 实验迁移
- [x] 32 个实验迁移
- [x] 按类型分类
- [x] 数据完整性验证

### 项目清理
- [x] 删除中间文档
- [x] 删除冗余文档
- [x] 删除空目录

### 文档编写
- [x] 快速开始指南
- [x] 项目状态报告
- [x] 清理总结
- [x] 文档索引

---

## 🚀 下一步建议

### 立即可做
1. ✅ 阅读 [QUICK_START.md](QUICK_START.md)
2. ✅ 查看 [PROJECT_STATUS.md](PROJECT_STATUS.md)
3. ✅ 浏览 `research/ideas/` 中的实验

### 短期（1-2 周）
1. 审查规范文档
2. 熟悉项目结构
3. 测试迁移脚本
4. 整理实验元数据

### 中期（1-2 月）
1. 为重要实验添加文档
2. 提取可复用组件
3. 实现 Stable Core 模块
4. 建立 Upstreaming 流程

### 长期（3-6 月）
1. 完善评估工具集
2. 优化数据管理
3. 扩展引擎支持
4. 建立最佳实践库

---

## 📞 文档快速链接

### 核心文档
- [需求规范](.kiro/specs/quantlab-research-workspace/requirements.md)
- [设计文档](.kiro/specs/quantlab-research-workspace/design.md)
- [任务列表](.kiro/specs/quantlab-research-workspace/tasks.md)

### 项目文档
- [快速开始](QUICK_START.md)
- [项目状态](PROJECT_STATUS.md)
- [清理总结](CLEANUP_SUMMARY.md)
- [文档索引](INDEX.md)（本文件）

### 研究工作区
- [研究工作区说明](research/ideas/README.md)
- [迁移总结](research/ideas/MIGRATION_SUMMARY.md)

### 工具脚本
- [迁移脚本](scripts/migrate_experiments.ps1)

---

## 🎓 学习资源

### 了解项目
- 快速了解：[QUICK_START.md](QUICK_START.md)
- 详细了解：[PROJECT_STATUS.md](PROJECT_STATUS.md)
- 深入学习：`.kiro/specs/quantlab-research-workspace/requirements.md`

### 了解架构
- 架构概览：`.kiro/specs/quantlab-research-workspace/design.md`
- 组件详情：`src/quantlab/` 中的各模块
- 数据流：设计文档中的数据流图

### 了解实验
- 迁移总结：`research/ideas/MIGRATION_SUMMARY.md`
- 实验分类：`research/ideas/` 中的各子目录
- 具体实验：各实验目录中的 `metrics.json`

### 了解工具
- 迁移脚本：`scripts/migrate_experiments.ps1`
- 项目模板：`research/_template/`
- 示例代码：`examples/` 目录

---

## 📝 文档维护

### 更新频率
- **规范文档**：低频（架构变更时）
- **项目文档**：中频（项目进展时）
- **研究文档**：高频（实验进行时）

### 维护责任
- **规范文档**：架构师
- **项目文档**：项目经理
- **研究文档**：研究人员

### 版本控制
- 所有文档都在 Git 版本控制中
- 重要变更需要提交记录
- 定期审查和更新

---

## 🎉 总结

✅ **项目已完成，文档齐全，可投入使用**

**核心特性**：
- ✅ 完整的规范文档
- ✅ 详细的设计方案
- ✅ 清晰的任务计划
- ✅ 32 个历史实验
- ✅ 完善的项目文档
- ✅ 实用的工具脚本

**建议**：
1. 从 [QUICK_START.md](QUICK_START.md) 开始
2. 根据需要查阅相应文档
3. 按照建议的学习路径深入学习
4. 开始使用项目进行研究

---

**文档索引版本**：1.0  
**最后更新**：2025-12-14  
**状态**：✅ 完成
