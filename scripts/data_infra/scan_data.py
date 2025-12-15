"""扫描 data/daily 目录下所有 CSV 文件的数据量"""
import pandas as pd
import os

files = sorted([f for f in os.listdir('data/daily') if f.endswith('.csv')])
results = []

for f in files:
    df = pd.read_csv(f'data/feature_store/daily/{f}')
    date_col = 'trade_date' if 'trade_date' in df.columns else df.columns[0]
    results.append({
        'file': f.replace('.csv', ''),
        'rows': len(df),
        'start': df[date_col].min(),
        'end': df[date_col].max()
    })

# 按行数排序，显示最短的
results.sort(key=lambda x: x['rows'])
print(f"{'File':<40} {'Rows':>6}  {'Start':<12} {'End':<12}")
print('-' * 75)
for r in results:
    flag = '***' if r['rows'] < 1000 else ''
    print(f"{r['file']:<40} {r['rows']:>6}  {r['start']:<12} {r['end']:<12} {flag}")
