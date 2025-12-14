"""检查数据对齐差异"""

import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

# 检查 PCR 数据
pcr_path = PROJECT_ROOT / 'standardized' / 'weekly' / 'pcr_weekly.csv'
df = pd.read_csv(pcr_path, index_col=0, parse_dates=True)

print("=" * 60)
print("PCR Weekly Data Analysis")
print("=" * 60)

print(f"\nTotal rows: {len(df)}")
print(f"Date range: {df.index.min()} to {df.index.max()}")

# 检查 ZScore 列
zscore = df['PCR_OI_ZScore']
print(f"\nPCR_OI_ZScore column:")
print(f"  Total: {len(zscore)}")
print(f"  Non-null: {zscore.notna().sum()}")
print(f"  Null: {zscore.isna().sum()}")

if zscore.notna().any():
    print(f"  First non-null date: {zscore.dropna().index[0]}")
    print(f"  First non-null value: {zscore.dropna().iloc[0]:.4f}")

# 检查日期间隔
date_diff = df.index.to_series().diff().dropna()
print(f"\nDate interval stats:")
print(f"  Mean: {date_diff.dt.days.mean():.2f} days")
print(f"  Min: {date_diff.dt.days.min()} days")
print(f"  Max: {date_diff.dt.days.max()} days")

# 模拟标准的数据对齐方式
print("\n" + "=" * 60)
print("Simulating standard data alignment")
print("=" * 60)

# 假设价格数据是每日的
# Standard alignment: merged_df = price_df.join(indicator_df[[config.column]], how='inner')
# 然后 dropna(subset=['indicator'])

# 检查如果只保留有 ZScore 值的行
df_with_zscore = df.dropna(subset=['PCR_OI_ZScore'])
print(f"\nRows after dropna on PCR_OI_ZScore: {len(df_with_zscore)}")
print(f"Date range: {df_with_zscore.index.min()} to {df_with_zscore.index.max()}")

# 检查 strategy_lab_hky 的 ffill 行为
print("\n" + "=" * 60)
print("Simulating strategy_lab_hky ffill")
print("=" * 60)

zscore_ffill = df['PCR_OI_ZScore'].ffill()
print(f"\nRows after ffill: {len(zscore_ffill)}")
print(f"Non-null after ffill: {zscore_ffill.notna().sum()}")
print(f"First 5 values after ffill:")
for i, (dt, val) in enumerate(zscore_ffill.head().items()):
    print(f"  {dt}: {val}")

# 关键差异
print("\n" + "=" * 60)
print("KEY DIFFERENCE")
print("=" * 60)
print(f"""
Standard approach:
  - Uses inner join + dropna
  - Only backtests on {len(df_with_zscore)} days (days with ZScore data)
  - First backtest date: {df_with_zscore.index.min() if len(df_with_zscore) > 0 else 'N/A'}

strategy_lab_hky:
  - Uses ffill
  - Backtests on ALL trading days
  - Uses previous ZScore value when current day has no ZScore
  - This means more trading days = more rebalance opportunities
""")

