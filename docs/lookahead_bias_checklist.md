# Lookahead Bias 检查清单

用于审查/提交因子到 `src/quantlab/alphas/` 时的最小检查列表。

## 计算逻辑

- 不使用 `shift(-n)`、`bfill()` 等会把未来信息带到当前的操作
- `rolling()` 相关计算使用 `min_periods=window`（若希望前 `window-1` 为 NaN）
- 所有平滑/统计量只基于历史窗口（例如 `shift(1)` 后再 rolling）

## 输入输出

- 因子只依赖输入数据中的当期与历史列（OHLCV/基本面等）
- 标签（forward return）不在因子函数内部生成

## 测试建议

- 用小样本构造可手算的序列，验证某个 t 的因子值不受 t+1 影响
- 对关键因子增加“修改未来数据不影响过去因子值”的单元测试

