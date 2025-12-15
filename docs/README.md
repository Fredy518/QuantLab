# QuantLab 文档中心

> 本目录包含 QuantLab 项目的文档与参考资料。请从下方的快速导航开始。

---

## 🚀 快速导航

| 我想... | 推荐文档 |
|--------|--------|
| **快速了解新架构** | [STABLE_CORE_ARCHITECTURE.md](./STABLE_CORE_ARCHITECTURE.md) |
| **启动研究项目** | [RESEARCH_WORKSPACE_GUIDE.md](./RESEARCH_WORKSPACE_GUIDE.md) |
| **迁移旧代码** | [MIGRATION_GUIDE.md](./MIGRATION_GUIDE.md) |
| **理解数据基础设施** | [data_infra/README.md](./data_infra/README.md) |
| **使用 strategy_lab（可选）** | [strategy_lab/README.md](./strategy_lab/README.md) |
| **查看实验模块文档（可选）** | [experiments/README.md](./experiments/README.md) |

---

## 📂 文档结构

### 🏗️ 核心架构文档（新）

- **[STABLE_CORE_ARCHITECTURE.md](./STABLE_CORE_ARCHITECTURE.md)** ⭐ 必读
  - Stable Core 的完整设计说明
  - 各模块职责与接口
  - 常见工作流

- **[RESEARCH_WORKSPACE_GUIDE.md](./RESEARCH_WORKSPACE_GUIDE.md)** ⭐ 必读
  - 如何创建和管理研究项目
  - 从开发到上收的完整流程
  - 常见研究模式和示例

### 🔄 迁移与参考

- **[MIGRATION_GUIDE.md](./MIGRATION_GUIDE.md)**
  - 从旧架构迁移到新架构的指南
  - 导入路径映射表

- **[DATA_VERSION_TRACKING.md](./DATA_VERSION_TRACKING.md)**
  - 数据版本管理与复现
  - 快照机制说明

### 🗄️ 数据基础设施

- **[data_infra/](./data_infra/)**
  - `README.md` - Data Infra 整体架构
  - `DB_EXPLORATION_SUMMARY.md` - 数据库表结构
  - `FEATURE_SAFETY_GUIDE.md` - 特征安全规范

### 🎯 可选工具箱

- **[strategy_lab/](./strategy_lab/)** - 旧 7 层框架（保留为可选）
  - 仍然可用，但不再是必经主路
  - 详见 [strategy_lab/README.md](./strategy_lab/README.md)
  - 实验模块文档见 [experiments/README.md](./experiments/README.md)

### 📊 参考与报告

- **audits/** - 代码审计与检查记录（参考）
- **indicators/** - 指标研究与分析材料（参考）

---

## 🎓 学习路径

### 🌱 入门（1-2 天）

1. 读 [STABLE_CORE_ARCHITECTURE.md](./STABLE_CORE_ARCHITECTURE.md) 的"概述"章节
2. 读 [RESEARCH_WORKSPACE_GUIDE.md](./RESEARCH_WORKSPACE_GUIDE.md) 的"快速开始"
3. 复制 `research/_template/` 创建第一个项目
4. 运行项目中的示例代码

### 🌿 进阶（1-2 周）

5. 详读 [STABLE_CORE_ARCHITECTURE.md](./STABLE_CORE_ARCHITECTURE.md) 的"核心组件"
6. 尝试因子评估、策略回测等工作流
7. 探索 `data/feature_store/` 中可用的数据
8. 了解数据快照和运行元数据机制

### 🌳 高级（进行中）

9. 验证研究项目的有效性
10. 准备上收通用组件到 Stable Core
11. 参考 [RESEARCH_WORKSPACE_GUIDE.md](./RESEARCH_WORKSPACE_GUIDE.md) 的"上收"章节
12. 参与项目建设

---

## 📋 完整文档清单

### 核心架构（新）
- ✅ `STABLE_CORE_ARCHITECTURE.md`（新建）
- ✅ `RESEARCH_WORKSPACE_GUIDE.md`（新建）
- ✅ `MIGRATION_GUIDE.md`（保留）

### 数据相关
- ✅ `data_infra/README.md`
- ✅ `data_infra/DB_EXPLORATION_SUMMARY.md`
- ✅ `data_infra/FEATURE_SAFETY_GUIDE.md`
- ✅ `DATA_VERSION_TRACKING.md`

### 可选工具
- ✅ `strategy_lab/` - 旧框架（保留）

### 参考资料
- 📂 `audits/` - 代码审计（历史参考）
- 📂 `indicators/` - 指标研究（历史参考）
- 📂 `experiments/` - 实验模块说明（可选）

### 已归档（不再推荐）
- ❌ `alphas_design.md` - 阶段性设计文档
- ❌ `factor_evaluation.md` - 阶段性占位文档
- ❌ `lookahead_bias_checklist.md` - 内容已整合到新文档
（如需归档历史实验/报告，建议移动到仓库根目录 `archive/`。）

---

## 📌 重要提示

### 新的项目组织方式

```
QuantLab/
├── src/quantlab/           # Stable Core（稳定、跨项目复用）
│   ├── core/
│   ├── data/
│   ├── alphas/
│   ├── engines/
│   ├── eval/
│   └── strategy_lab/       # 可选
├── research/               # Research Workspace（一等公民、灵活）
│   ├── papers/
│   ├── ideas/
│   ├── playground/
│   └── _template/
└── docs/                   # 你在这里
```

### 关键特性

| 特性 | Stable Core | Research | 
|------|-----------|----------|
| 接口稳定 | ✅ | ✨ 灵活 |
| 跨项目复用 | ✅ | ✨ 各自独立 |
| 测试覆盖 | ✅ | ✨ 可选 |
| 代码规范 | ✅ 严格 | ✨ 宽松 |
| 上收支持 | N/A | ✅ 主动支持 |

---

## 🔗 外部参考

**完整设计文档** 位于项目规划目录：
- `.kiro/specs/quantlab-research-workspace/design.md` - 完整设计与实现细节
- `.kiro/specs/quantlab-research-workspace/requirements.md` - 需求文档
- `.kiro/specs/quantlab-research-workspace/tasks.md` - 实施任务清单

---

## 📞 常见问题

**Q: 我应该从哪里开始？**  
A: 从 [STABLE_CORE_ARCHITECTURE.md](./STABLE_CORE_ARCHITECTURE.md) 开始，然后根据你的需求选择 [RESEARCH_WORKSPACE_GUIDE.md](./RESEARCH_WORKSPACE_GUIDE.md) 或 [MIGRATION_GUIDE.md](./MIGRATION_GUIDE.md)。

**Q: strategy_lab 还能用吗？**  
A: 是的，strategy_lab 仍然可用，但在新架构中标记为"可选工具箱"。建议新项目优先使用 Stable Core。

**Q: 我的旧项目怎么办？**  
A: 请参考 [MIGRATION_GUIDE.md](./MIGRATION_GUIDE.md)。大多数旧项目可以无缝迁移。

**Q: 什么时候上收我的代码？**  
A: 详见 [RESEARCH_WORKSPACE_GUIDE.md](./RESEARCH_WORKSPACE_GUIDE.md) 的"上收到 Stable Core"部分。

---

**最后更新**: 2025-12-15  
**架构版本**: v2.x（自用研究工作区）
