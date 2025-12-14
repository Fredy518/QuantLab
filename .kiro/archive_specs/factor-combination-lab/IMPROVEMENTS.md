# Factor Combination Lab - 代码质量改进

## 已实施的改进

### 1. ConfigLoader - 增强 warning 信息
**文件**: `strategy_lab_hky/factor_combination/config_loader.py`

改进 `validate_columns()` 方法的 warning 消息，现在包含：
- 原始因子数量
- 缺失因子数量
- 剩余有效因子数量

这样便于快速扫一眼判断组合是否被砍得太狠。

**示例**:
```
Combination 'momentum_combo': 10 factors requested, 2 missing ({'factor_x', 'factor_y'}), 8 valid factors remaining
```

### 2. ExtendedModelTrainer - 改用 inspect.Parameter.kind 判断 **kwargs
**文件**: `strategy_lab_hky/factor_combination/extended_trainer.py`

改进 `_filter_hyperparams()` 方法：
- 使用 `inspect.Parameter.kind == VAR_KEYWORD` 判断是否存在 **kwargs
- 取代之前的字符串检测 `'**params' in str(sig)`
- 更健壮，不依赖签名字符串格式

### 3. ExtendedModelTrainer - 明确说明仅支持回归任务
**文件**: `strategy_lab_hky/factor_combination/extended_trainer.py`

在类 docstring 中明确说明：
- 当前版本仅支持回归任务（task_type='regression'）
- 分类任务支持将在未来需求稳定后扩展
- 列出所有支持的模型类型

### 4. LayeredBacktester - 添加配置合理性检查
**文件**: `strategy_lab_hky/factor_combination/layered_backtest.py`

在 `__init__` 中添加 warning：
- 当 `min_samples_per_date < n_groups` 时发出警告
- 提醒用户可能出现空层（NaN 值）
- 建议保持 `min_samples_per_date >= n_groups`

## 测试验证

所有 69 个测试通过，包括：
- 9 个配置加载测试
- 17 个扩展训练器测试
- 18 个 IC 评估测试
- 7 个分层回测测试
- 18 个集成构建器测试

改进后的代码保持向后兼容性，无需修改任何测试。
