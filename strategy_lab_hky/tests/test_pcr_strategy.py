"""
PCR 策略测试脚本

支持两种模式：
1. 使用 ZScore 列（如果存在）：推荐使用，阈值更稳定
2. 使用原始值列：需要根据历史数据调整阈值
"""

import pandas as pd
from pathlib import Path
from strategy_lab_hky.strategies.timing_strategy import TimingStrategy
from strategy_lab_hky.components.signals.sg_indicator import SG_Indicator
from strategy_lab_hky.runners.run_single import run_single_backtest, print_result

# 检查数据文件
data_file = Path('data/weekly/pcr_weekly.csv')
if not data_file.exists():
    raise FileNotFoundError(f"数据文件不存在: {data_file}")

# 检查可用列
df = pd.read_csv(data_file, index_col=0, nrows=1)
available_columns = list(df.columns)
print(f"可用列: {available_columns}")

# 自动选择列和阈值
if 'PCR_OI_ZScore' in available_columns:
    # 使用 ZScore 版本（推荐）
    column = 'PCR_OI_ZScore'
    buy_threshold = -0.5   # ZScore < -0.5 时买入（PCR低，市场乐观时买入，反向策略）
    sell_threshold = 1.5   # ZScore > 1.5 时卖出（PCR高，市场悲观时卖出）
    print(f"使用 ZScore 列: {column}")
elif 'PCR_OI' in available_columns:
    # 使用原始值
    column = 'PCR_OI'
    buy_threshold = 1.2   # PCR > 1.2 时买入（市场悲观时买入，反向策略）
    sell_threshold = 0.8  # PCR < 0.8 时卖出（市场乐观时卖出）
    print(f"使用原始值列: {column}")
    print("提示：如需使用 ZScore，请先运行 scripts/standardize_indicators.py 生成标准化列")
else:
    raise ValueError(f"未找到 PCR_OI 相关列。可用列: {available_columns}")

# 创建 PCR 策略
signal = SG_Indicator(
    indicator_file=str(data_file),
    column=column,
    buy_threshold=buy_threshold,
    sell_threshold=sell_threshold,
    signal_type='contrarian',  # 反向策略
    name='SG_PCR'
)

strategy = TimingStrategy(name='PCR_Strategy', signal=signal)

# 运行回测
print(f"\n开始回测 PCR 策略...")
print(f"列: {column}, 买入阈值: {buy_threshold}, 卖出阈值: {sell_threshold}")
result = run_single_backtest(
    strategy=strategy,
    ts_code='000300.SH',
    start_date='2015-03-01',  # PCR 数据从 2015-03-01 开始（ETF期权起始日期）
    data_dir='data'
)

# 打印结果
print_result(result, 'PCR Strategy')