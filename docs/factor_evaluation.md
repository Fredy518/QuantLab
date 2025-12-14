# 因子评估指南（占位）

阶段 4 的仓库仅提供 Alpha 因子库（`src/quantlab/alphas/`）与示例因子实现。
更完整的因子评估（IC/IR、分层回测、显著性检验、报告生成等）将在后续阶段补齐。

## 临时评估（快速 IC）

在没有专用评估模块前，可以用 pandas 先做最小闭环：

- 计算因子 `factor`（date × symbol）
- 计算下一期收益 `returns_fwd`
- 对每个日期做横截面相关：`factor.corrwith(returns_fwd, axis=1)`

