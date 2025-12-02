# 回测回归测试

## 概述

本测试套件针对典型策略（ERP、MA50、组合）进行自动化回测测试，用于验证：

1. **功能正确性**：回测功能正常工作
2. **指标合理性**：关键指标在合理范围内
3. **逻辑完整性**：交易逻辑正确，买卖配对
4. **数据完整性**：权益曲线、交易记录完整

## 测试策略

### 1. ERP 策略
- 基于股权风险溢价（ERP）的择时策略
- 月度指标，动量信号类型
- 测试文件：`test_erp_strategy_*`

### 2. MA50 策略
- 基于 MA50 占比的择时策略
- 周度指标，逆势信号类型
- 测试文件：`test_ma50_strategy_*`

### 3. 组合策略
- ERP + MA50 多指标组合
- 包含环境判定（EV）、条件判定（CN）、信号（SG）、止损（ST）
- 测试文件：`test_combined_strategy_*`

## 运行测试

### 使用 pytest

```bash
# 运行所有测试
pytest strategy_lab_hky/tests/test_backtest_regression.py -v

# 运行特定策略测试
pytest strategy_lab_hky/tests/test_backtest_regression.py::TestBacktestRegression::test_erp_strategy_basic -v

# 运行参数化测试
pytest strategy_lab_hky/tests/test_backtest_regression.py::test_strategy_smoke -v

# 显示详细输出
pytest strategy_lab_hky/tests/test_backtest_regression.py -v -s
```

### 直接运行

```bash
python strategy_lab_hky/tests/test_backtest_regression.py
```

## 测试配置

测试配置在 `TEST_CONFIG` 中定义：

```python
TEST_CONFIG = {
    'ts_code': '000300.SH',      # 标的代码
    'start_date': '2010-01-01',  # 开始日期
    'end_date': '2020-12-31',    # 结束日期
    'data_dir': 'data',          # 数据目录
}
```

## 基准值

基准值在 `BASELINE_METRICS` 中定义，用于验证回测结果是否在合理范围内：

- **总收益率**：策略总收益率范围
- **夏普比率**：风险调整后收益范围
- **交易次数**：交易频率范围

如果回测结果超出基准范围，测试会失败，提示需要检查策略或更新基准值。

## 测试覆盖

### 基本功能测试
- ✅ ERP 策略基本功能
- ✅ MA50 策略基本功能
- ✅ 组合策略基本功能

### 指标验证测试
- ✅ 关键指标计算正确性
- ✅ 指标数值合理性
- ✅ 权益曲线一致性

### 数据完整性测试
- ✅ 交易记录完整性
- ✅ 买卖交易配对
- ✅ 基准对比功能

### 边界条件测试
- ✅ 不同日期范围
- ✅ 参数化策略测试

## 更新基准值

如果策略参数或数据发生变化，需要更新基准值：

1. 运行测试获取当前结果
2. 根据实际结果调整 `BASELINE_METRICS` 中的范围
3. 确保新基准值能覆盖正常波动范围

## 故障排查

### 测试失败常见原因

1. **数据文件缺失**：确保 `data/` 目录下有必要的指标文件
2. **日期范围问题**：检查测试日期范围内是否有数据
3. **基准值过严**：如果策略表现正常但测试失败，可能需要放宽基准值
4. **环境问题**：确保所有依赖已安装（pandas, numpy, pytest）

### 调试技巧

```bash
# 显示详细错误信息
pytest strategy_lab_hky/tests/test_backtest_regression.py -v --tb=long

# 只运行失败的测试
pytest strategy_lab_hky/tests/test_backtest_regression.py --lf

# 进入调试模式
pytest strategy_lab_hky/tests/test_backtest_regression.py --pdb
```

