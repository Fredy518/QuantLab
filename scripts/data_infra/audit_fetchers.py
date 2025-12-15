"""全面审查所有 fetcher 数据质量"""
import pandas as pd
import os

files = sorted([f for f in os.listdir('data/daily') if f.endswith('.csv')])

print('=== 全面数据质量审查 ===\n')

issues = []

for f in files:
    df = pd.read_csv(f'data/feature_store/daily/{f}')
    name = f.replace('.csv', '')
    
    rows = len(df)
    cols = len(df.columns)
    
    # 检查缺失值
    missing_ratio = df.isnull().sum().sum() / (rows * cols) if rows * cols > 0 else 0
    
    # 检查极端值
    numeric_cols = df.select_dtypes(include=['float64', 'int64']).columns
    extreme_cols = []
    for col in numeric_cols:
        if col == 'trade_date':
            continue
        col_data = df[col].dropna()
        if len(col_data) > 0 and col_data.min() != 0:
            ratio = abs(col_data.max() / col_data.min()) if col_data.min() != 0 else float('inf')
            if ratio > 1e6:
                extreme_cols.append(col)
    
    # 检查样本量相关列
    sample_cols = [c for c in df.columns if any(x in c.lower() for x in ['count', 'num', 'total'])]
    low_sample_issue = False
    for col in sample_cols[:3]:
        if col in df.columns and df[col].dtype in ['int64', 'float64']:
            pct_low = (df[col] < 10).mean()
            if pct_low > 0.2:
                low_sample_issue = True
                break
    
    # 汇总问题
    issue_flags = []
    if missing_ratio > 0.3:
        issue_flags.append(f'高缺失率({missing_ratio:.1%})')
    if len(extreme_cols) > 0:
        issue_flags.append(f'极端值({len(extreme_cols)}列)')
    if low_sample_issue:
        issue_flags.append('低样本量')
    if rows < 1000:
        issue_flags.append(f'数据量少({rows}行)')
    
    status = '[!!]' if len(issue_flags) >= 2 else ('[!]' if len(issue_flags) == 1 else '[OK]')
    
    print(f'{status} {name}: {rows}行, {cols}列, 缺失{missing_ratio:.1%}', end='')
    if issue_flags:
        print(f' | {" | ".join(issue_flags)}')
        issues.append((name, issue_flags))
    else:
        print()

print(f'\n=== 问题汇总: {len(issues)} 个数据集有潜在问题 ===')
for name, flags in issues:
    print(f'  - {name}: {", ".join(flags)}')
