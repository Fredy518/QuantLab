# strategy_lab（可选工具箱）

`quantlab.strategy_lab` 是一个保留的“7 层分层”策略/实验工具箱，设计理念接近 hikyuu 的分层信号系统（EV/CN/SG/ST/MM）。在当前 QuantLab 架构中，strategy_lab **不是 Stable Core 的必经路径**，更适合作为可选实验框架或历史参考。

## 你应该从哪里开始

- **新手入门**：先读 [`QUICK_START.md`](./QUICK_START.md) ⭐ **推荐**
  - 5分钟运行第一个策略
  - 常用场景示例
  - 常见问题解答
- **Stable Core 工作流**（推荐）：读 [`docs/STABLE_CORE_ARCHITECTURE.md`](../STABLE_CORE_ARCHITECTURE.md)
  - 以 `quantlab.data.FeatureLoader` + `quantlab.eval.*` 为主
  - 适合大多数研究场景
- **strategy_lab 深入使用**：从本目录文档开始
  - 需要使用多层组件架构（EV/CN/SG/ST/MM）
  - 运行专项实验（multi_index_timing/factor_combination）

## 文档导航

### 核心文档
- 架构总览：[`ARCHITECTURE.md`](./ARCHITECTURE.md) - 7层架构设计与依赖关系
- 分层目录速查：[`LAYERS.md`](./LAYERS.md) - 快速查找各层模块
- 公共 API 入口：[`API_REFERENCE.md`](./API_REFERENCE.md) - API 导入与使用

### 使用指南
- **组件系统指南**：[`COMPONENTS_GUIDE.md`](./COMPONENTS_GUIDE.md) ⭐ NEW
  - EV/CN/SG/ST/MM 五层组件详解
  - 完整策略构建示例
  - 自定义组件开发
- **数据要求与准备**：[`DATA_REQUIREMENTS.md`](./DATA_REQUIREMENTS.md) ⭐ NEW
  - 数据文件格式规范
  - 数据准备流程
  - 质量检查与更新策略

### 进阶文档
- 源码导读（偏实现）：[`SOURCE_CODE_GUIDE.md`](./SOURCE_CODE_GUIDE.md)
- 实验文档：
  - [`docs/experiments/multi_index_timing.md`](../experiments/multi_index_timing.md)
  - [`docs/experiments/factor_combination.md`](../experiments/factor_combination.md)

## 统一 CLI（仓库入口）

strategy_lab 的 runner/pipeline 模块本身不提供 `python -m ...` 入口；统一通过 QuantLab CLI 调用：

```bash
python -m quantlab.cli --task single
python -m quantlab.cli --task multi-index
python -m quantlab.cli --task factor-combo
python -m quantlab.cli --task data-pipeline
```

说明：
- CLI 入口定义见 `src/quantlab/cli.py`（以及根目录兼容入口 `quantlab_cli.py`）。
- 如需传入更多参数（日期范围/策略选项/训练超参等），请用编程方式构造 `config` 字典或直接传入配置文件路径来实例化 Runner/Pipeline。

## 目录结构（当前）

```
src/quantlab/strategy_lab/
├── core/         # 配置/日志/异常/追踪等
├── data/         # 特征构建/转换/对齐/指标加载
├── model/        # 模型包装器/训练器/模型管理
├── validation/   # 指标/验证/交叉验证/统计检验
├── analysis/     # 绩效/经济指标/IC 等分析
├── experiment/   # 专项实验（multi_index_timing / factor_combination）
└── runner/       # Runner（编排各层组件）
```

迁移说明：旧目录名（`features/`、`ml_models/`、`analyzers/`、`runners/`）已不再作为包内路径兼容入口，请以当前目录结构为准（参考 `docs/MIGRATION_GUIDE.md`）。

## 可选归档模块

部分“可选/历史”功能已迁移到 `archive/strategy_lab_optional/`（例如 dashboard、ensemble、signal_service 等），不再作为主包运行路径的一部分。

## 一个最小的编程入口示例

```python
from quantlab.strategy_lab.runner import SingleRunner

runner = SingleRunner(
    {
        "strategy_type": "erp",
        "ts_code": "000300.SH",
        "start_date": "2015-01-01",
        # "data_dir": "...",  # 可按需要指定数据目录
        # "output_dir": "...",
    }
)
result = runner.run()
print(result.status, result.metrics)
```

> 备注：具体数据依赖（例如价格数据来源、特征文件位置）与策略实现相关；当本地不具备数据库/数据文件时，请先完成数据物化流程（见 `docs/data_infra/README.md` 与 `docs/DATA_VERSION_TRACKING.md`）。
