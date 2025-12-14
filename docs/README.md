# QuantLab 文档中心

本目录包含 QuantLab 项目的所有文档。

## 📂 目录结构

### 📊 [indicators/](./indicators/) - 指标相关文档
- **候选指标与验证框架.md** - 指标候选列表与验证方法
- **指标加工改进思路.md** - 指标计算优化方案
- **指标可用性检查报告.md** - 指标质量检查结果
- **data_infra_indicators.md** - Data Infra 指标说明
- **data_dimension_reduction_grouping.md** - 指标降维分组方案

### 🗄️ [data_infra/](./data_infra/) - 数据基础设施
- **README.md** - Data Infra 架构说明
- **DB_EXPLORATION_SUMMARY.md** - 数据库表结构探索总结
- **FEATURE_SAFETY_GUIDE.md** - 特征安全规范说明

### 🎯 [strategy_lab/](./strategy_lab/) - 策略框架（可选工具箱）
> ⚠️ **注意**：strategy_lab 在新架构中为可选工具箱，不再是必经主路。这些文档描述的是旧的 7 层架构框架。
- **README.md** - Strategy Lab 框架说明
- **ARCHITECTURE.md** - 7 层架构设计
- **LAYERS.md** - 各层详解
- **API_REFERENCE.md** - API 参考
- **SOURCE_CODE_GUIDE.md** - 源码导读

### ✅ [validation/](./validation/) - 验证报告
- **FULL_VALIDATION_REPORT.md** - 完整验证报告
- **PROJECT_SUMMARY.md** - 项目总结
- **extreme_signal_report.md** - 极值信号分析
- **robustness_report.md** - 鲁棒性测试
- 其他回测与分析报告

### 🔍 [audits/](./audits/) - 代码审计
- **fetcher_audit_report.md** - Fetcher 字段使用审计报告

### 📖 根目录文档
- **DATA_VERSION_TRACKING.md** - 数据版本追踪与复现说明

---

## 📌 快速导航

| 任务 | 推荐文档 |
|------|---------|
| **了解新架构设计** | [.kiro/specs/quantlab-research-workspace/design.md](../.kiro/specs/quantlab-research-workspace/design.md) |
| **查看需求文档** | [.kiro/specs/quantlab-research-workspace/requirements.md](../.kiro/specs/quantlab-research-workspace/requirements.md) |
| 理解指标体系 | [indicators/候选指标与验证框架.md](./indicators/候选指标与验证框架.md) |
| 数据库表结构 | [data_infra/DB_EXPLORATION_SUMMARY.md](./data_infra/DB_EXPLORATION_SUMMARY.md) |
| 数据版本追踪 | [DATA_VERSION_TRACKING.md](./DATA_VERSION_TRACKING.md) |
| 策略框架使用（可选） | [strategy_lab/README.md](./strategy_lab/README.md) |
| 验证结果查看 | [validation/FULL_VALIDATION_REPORT.md](./validation/FULL_VALIDATION_REPORT.md) |
| 代码质量审计 | [audits/fetcher_audit_report.md](./audits/fetcher_audit_report.md) |

---

## 📚 架构文档

**最新架构设计文档**位于：
- `.kiro/specs/quantlab-research-workspace/design.md` - 完整的设计文档
- `.kiro/specs/quantlab-research-workspace/requirements.md` - 需求文档
- `.kiro/specs/quantlab-research-workspace/tasks.md` - 任务列表

**最后更新**: 2025-12-12
