# Alpha 因子库设计（阶段 4）

本文件描述 `src/quantlab/alphas/` 的设计目标与约定，便于后续扩展与审计。

## 目标

- 提供**可复用**、**最小依赖**的 Alpha 因子实现（研究侧优先）
- 每个因子包含可机器读取的元信息（`AlphaMetadata`）
- 明确并可测试地避免 lookahead bias

## 约定

- 代码位置：`src/quantlab/alphas/`
- 因子实现：优先纯函数（`calculate_*`），输入为 `pd.Series` 或 `pd.DataFrame`
- 模块元数据：每个因子模块导出 `METADATA: AlphaMetadata`
- 文件命名：按因子类别命名，如 `momentum.py`、`value.py`

## Lookahead 基线要求

- 只允许使用当期及历史信息（例如 `shift(1)`、`rolling(window, min_periods=window)`）
- 禁止前向引用（例如 `shift(-1)`）用于生成因子值
- 如需要“未来”用于标签（forward return），必须在训练/评估层显式生成

