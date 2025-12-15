import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import pandas as pd
from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy
from quantlab.strategy_lab.components.money_managers.mm_position import MM_MultiThreshold
from quantlab.strategy_lab.runner.utils import load_price_data

# 测试 PCR 策略
data_file = 'data/feature_store/weekly/pcr_weekly.csv'
df = pd.read_csv(data_file, index_col=0, nrows=1)

if 'PCR_OI_ZScore' in df.columns:
    column = 'PCR_OI_ZScore'
    thresholds = [1.5, 0.5, -0.5]
else:
    column = 'PCR_OI'
    thresholds = [1.5, 1.0, 0.8]

mm = MM_MultiThreshold(data_file, column, thresholds, [0.8, 0.6, 0.4, 0.3], 'contrarian')
strategy = TimingStrategy('PCR', money_manager=mm)
price_data = load_price_data('000300.SH', '2015-03-01', 'data')

result = strategy.run_backtest(price_data, '2015-03-01', None, 1000000.0, 0.001, 'weekly')

# 保存结果
results = pd.DataFrame([{
    'indicator': 'PCR_OI_Weekly',
    'column': column,
    'total_return': result.total_return,
    'annual_return': result.annual_return,
    'sharpe': result.sharpe_ratio,
    'max_drawdown': result.max_drawdown,
    'total_trades': result.total_trades,
    'bt_total_return': 8.14,
    'bt_sharpe': 0.010,
    'bt_max_drawdown': 30.15,
    'return_diff': result.total_return - 8.14,
    'sharpe_diff': result.sharpe_ratio - 0.010,
    'dd_diff': result.max_drawdown - 30.15
}])

output_file = Path('outputs/validation/pcr_actual_result.csv')
output_file.parent.mkdir(parents=True, exist_ok=True)
results.to_csv(output_file, index=False, encoding='utf-8-sig')
print(f"Results saved to {output_file}")
