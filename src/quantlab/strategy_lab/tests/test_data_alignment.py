"""测试数据对齐修改"""

import sys
from pathlib import Path

# Go up 4 levels from test file to get to project root
# test_data_alignment.py -> tests -> strategy_lab -> quantlab -> src -> PROJECT_ROOT
PROJECT_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import numpy as np

def test_data_alignment():
    """测试数据对齐逻辑"""
    
    # 模拟配置
    config_file = 'weekly/pcr_weekly.csv'
    config_column = 'PCR_OI_ZScore'
    index_code = '000300.SH'
    data_start = '2015-03-01'
    data_end = '2025-11-25'
    
    print("=" * 60)
    print("Testing Data Alignment Logic")
    print("=" * 60)
    
    # 1. 加载价格数据（模拟）
    print("\n1. Loading price data...")
    try:
        from data_infra.database_reader import DatabaseReader
        reader = DatabaseReader()
        query = f"""
        SELECT trade_date, open, high, low, close, volume
        FROM tushare.index_factor_pro
        WHERE ts_code = '{index_code}'
          AND trade_date >= '{data_start}'
          AND trade_date <= '{data_end}'
        ORDER BY trade_date
        """
        price_df = pd.DataFrame(reader.execute_query(query))
        reader.close()
        
        if not price_df.empty:
            price_df['trade_date'] = pd.to_datetime(price_df['trade_date'])
            price_df = price_df.set_index('trade_date')
            for col in ['open', 'high', 'low', 'close', 'volume']:
                price_df[col] = price_df[col].astype(float)
        
        print(f"   Price data rows: {len(price_df)}")
        print(f"   Date range: {price_df.index.min()} to {price_df.index.max()}")
    except Exception as e:
        print(f"   Error loading price data: {e}")
        return
    
    # 2. 加载指标数据
    print("\n2. Loading indicator data...")
    indicator_file = PROJECT_ROOT / 'standardized' / config_file
    if not indicator_file.exists():
        indicator_file = PROJECT_ROOT / 'data' / config_file
    
    indicator_df = pd.read_csv(indicator_file, index_col=0, parse_dates=True)
    print(f"   Indicator data rows: {len(indicator_df)}")
    print(f"   Column '{config_column}' non-null: {indicator_df[config_column].notna().sum()}")
    
    # 3. Inner join + dropna (standard alignment)
    print("\n3. Inner join + dropna (standard alignment)...")
    merged_df = price_df.join(indicator_df[[config_column]], how='inner')
    merged_df = merged_df.dropna(subset=[config_column])
    print(f"   Merged data rows: {len(merged_df)}")
    print(f"   Date range: {merged_df.index.min()} to {merged_df.index.max()}")
    
    # 4. 比较差异
    print("\n4. Comparison:")
    print(f"   Original price data: {len(price_df)} days")
    print(f"   After alignment: {len(merged_df)} days")
    print(f"   Removed: {len(price_df) - len(merged_df)} days ({(len(price_df) - len(merged_df)) / len(price_df) * 100:.1f}%)")
    
    print("\n" + "=" * 60)
    print("Data alignment test completed!")
    print("=" * 60)

if __name__ == '__main__':
    import sys
    # 重定向输出到文件
    with open('alignment_test_output.txt', 'w', encoding='utf-8') as f:
        sys.stdout = f
        sys.stderr = f
        try:
            test_data_alignment()
        finally:
            sys.stdout = sys.__stdout__
            sys.stderr = sys.__stderr__
    print("Output written to alignment_test_output.txt")

