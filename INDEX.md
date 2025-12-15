# QuantLab 文档索引

> 本仓库定位为“自用研究工作区”。推荐从 `docs/README.md` 开始阅读。

## 🚀 快速入口

- 项目概览：[`README.md`](README.md)
- 5 分钟上手：[`QUICK_START.md`](QUICK_START.md)
- 文档中心（推荐）：[`docs/README.md`](docs/README.md)
- 后续改进与技术债：[`ROADMAP.md`](ROADMAP.md)

## 🧱 Stable Core（核心主线）

- 架构总览：[`docs/STABLE_CORE_ARCHITECTURE.md`](docs/STABLE_CORE_ARCHITECTURE.md)
- 研究工作流：[`docs/RESEARCH_WORKSPACE_GUIDE.md`](docs/RESEARCH_WORKSPACE_GUIDE.md)
- 数据版本与复现：[`docs/DATA_VERSION_TRACKING.md`](docs/DATA_VERSION_TRACKING.md)
- 数据基础设施：[`docs/data_infra/README.md`](docs/data_infra/README.md)
- data/ 目录约定：[`data/README.md`](data/README.md)

## 🔬 Research Workspace（研究侧）

- research/ 目录说明：[`research/ideas/README.md`](research/ideas/README.md)
- 实验迁移记录：[`research/ideas/MIGRATION_SUMMARY.md`](research/ideas/MIGRATION_SUMMARY.md)
- 研究项目模板：[`research/_template/README.md`](research/_template/README.md)

## 🧰 strategy_lab（可选工具箱）

> `strategy_lab` 不属于核心主线；核心模块不依赖它。建议新项目优先走 Stable Core。

- 总览与入口：[`docs/strategy_lab/README.md`](docs/strategy_lab/README.md)
- 源码导读：[`docs/strategy_lab/SOURCE_CODE_GUIDE.md`](docs/strategy_lab/SOURCE_CODE_GUIDE.md)
- 实验文档（可选）：[`docs/experiments/README.md`](docs/experiments/README.md)
- 已归档的可选实现代码：[`archive/strategy_lab_optional/`](archive/strategy_lab_optional/)

## 🛠️ 常用命令

```bash
# 运行测试（默认跳过 integration）
python -m pytest -q
```

---

**最后更新**: 2025-12-15
