"""
分析 PCR 策略回测结果，诊断问题
"""

import pandas as pd
import numpy as np
from pathlib import Path

# 读取数据
data_file = Path('data/feature_store/weekly/pcr_weekly.csv')
df = pd.read_csv(data_file, index_col=0, parse_dates=True)
pcr = df['PCR_OI'].dropna()

print("=" * 70)
print("PCR_OI 数据分布分析")
print("=" * 70)
print(f"\n基本统计:")
print(f"  数据点数量: {len(pcr)}")
print(f"  均值: {pcr.mean():.3f}")
print(f"  中位数: {pcr.median():.3f}")
print(f"  标准差: {pcr.std():.3f}")
print(f"  最小值: {pcr.min():.3f}")
print(f"  最大值: {pcr.max():.3f}")

print(f"\n分位数分布:")
for q in [0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95]:
    print(f"  {q*100:2.0f}%: {pcr.quantile(q):.3f}")

print(f"\n当前阈值分析 (buy_threshold=1.2, sell_threshold=0.8):")
buy_count = (pcr > 1.2).sum()
sell_count = (pcr < 0.8).sum()
hold_count = ((pcr >= 0.8) & (pcr <= 1.2)).sum()
total = len(pcr)

print(f"  PCR > 1.2 (买入信号): {buy_count} 次 ({buy_count/total*100:.1f}%)")
print(f"  PCR < 0.8 (卖出信号): {sell_count} 次 ({sell_count/total*100:.1f}%)")
print(f"  0.8 <= PCR <= 1.2 (持有): {hold_count} 次 ({hold_count/total*100:.1f}%)")

print(f"\n问题诊断:")
print(f"  1. 交易频率: 如果每天检查，预计交易次数约为 {buy_count + sell_count} 次")
print(f"  2. 阈值合理性: 当前阈值覆盖了 {((pcr < 0.8) | (pcr > 1.2)).sum()/total*100:.1f}% 的数据点")
print(f"  3. 阈值建议: 使用更极端的阈值可以减少交易频率")

print(f"\n历史回测对比 (使用 ZScore):")
print(f"  PCR_OI_Weekly (ZScore): 总收益率 -25.03%, 交易次数 85 次")
print(f"  当前测试 (原始值): 总收益率 -82.99%, 交易次数 1414 次")
print(f"  差异: 交易次数过多，收益率大幅下降")

print(f"\n建议:")
print(f"  1. 使用 ZScore 列而不是原始值（运行 scripts/standardize_indicators.py）")
print(f"  2. 如果必须使用原始值，建议使用更极端的阈值:")
print(f"     - 买入阈值: {pcr.quantile(0.9):.2f} (90%分位数)")
print(f"     - 卖出阈值: {pcr.quantile(0.1):.2f} (10%分位数)")
print(f"  3. 或者使用分位数阈值:")
print(f"     - 买入阈值: {pcr.quantile(0.75):.2f} (75%分位数)")
print(f"     - 卖出阈值: {pcr.quantile(0.25):.2f} (25%分位数)")
