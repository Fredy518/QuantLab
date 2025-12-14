"""
PCR 策略测试脚本

支持两种模式：
1. 使用 ZScore 列（如果存在）：推荐使用，阈值更稳定
2. 使用原始值列：需要根据历史数据调整阈值
"""

import pandas as pd
from pathlib import Path
from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy
from quantlab.strategy_lab.components.signals.sg_indicator import SG_Indicator
from quantlab.strategy_lab.runner import SingleRunner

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

# Use SingleRunner with custom strategy
config = {
    'strategy_type': 'custom',
    'ts_code': '000300.SH',
    'start_date': '2015-03-01',  # PCR 数据从 2015-03-01 开始（ETF期权起始日期）
    'data_dir': 'data',
    'output_dir': 'outputs/test',
}
runner = SingleRunner(config)
price_data = runner._load_price_data()
result = strategy.run_backtest(
    price_data=price_data,
    start_date='2015-03-01',
)

# 打印结果
print(f"\n{'='*60}")
print(f"策略回测结果: PCR Strategy")
print(f"{'='*60}")
print(f"\n绩效指标:")
print(f"  总收益率:     {result.total_return:>10.2f}%")
print(f"  年化收益率:   {result.annual_return:>10.2f}%")
print(f"  夏普比率:     {result.sharpe_ratio:>10.2f}")
print(f"  最大回撤:     {result.max_drawdown:>10.2f}%")
print(f"  总交易次数:   {result.total_trades:>10d}")