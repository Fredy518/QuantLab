"""
Step 2: 布林带突破信号 & 融资余额指标 统计验证
- Bucket Test
- OLS 回归
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

# 添加项目根目录到路径
sys.path.append(str(Path(__file__).resolve().parents[1]))
from database_reader import DatabaseReader

BASE_DIR = Path(__file__).resolve().parents[1]
STANDARDIZED_DIR = BASE_DIR / "standardized"
RESULT_DIR = BASE_DIR / "validation_results"
RESULT_DIR.mkdir(exist_ok=True)


def fetch_index_prices(index_code: str, start_date: str, end_date: str) -> pd.DataFrame:
    """从数据库获取指数价格"""
    reader = DatabaseReader()
    try:
        query = f"""
        SELECT trade_date, close
        FROM tushare.index_factor_pro
        WHERE ts_code = '{index_code}'
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY trade_date
        """
        df = pd.DataFrame(reader.execute_query(query))
        if df.empty:
            return pd.DataFrame()
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        df = df.set_index('trade_date')
        df['close'] = df['close'].astype(float)
        return df
    finally:
        reader.close()


def bucket_test(
    indicator_df: pd.DataFrame,
    indicator_col: str,
    price_df: pd.DataFrame,
    horizons: list = [5, 10, 20],  # 交易日
    n_buckets: int = 5
) -> pd.DataFrame:
    """
    分桶测试：按指标值分桶，计算各桶未来收益
    """
    results = []
    
    # 合并数据
    merged = indicator_df[[indicator_col]].join(price_df[['close']], how='inner')
    merged = merged.dropna(subset=[indicator_col])
    
    if len(merged) < 100:
        print(f"  [WARN] Not enough data for {indicator_col}: {len(merged)} rows")
        return pd.DataFrame()
    
    for horizon in horizons:
        # 计算未来收益
        merged[f'future_return_{horizon}d'] = merged['close'].shift(-horizon) / merged['close'] - 1
        
        # 分桶
        try:
            merged['bucket'] = pd.qcut(merged[indicator_col], q=n_buckets, labels=False, duplicates='drop')
        except ValueError:
            # 如果数据分布不均匀，使用cut
            merged['bucket'] = pd.cut(merged[indicator_col], bins=n_buckets, labels=False)
        
        # 按桶计算平均收益
        bucket_returns = merged.groupby('bucket')[f'future_return_{horizon}d'].agg(['mean', 'std', 'count'])
        
        for bucket_id, row in bucket_returns.iterrows():
            results.append({
                'indicator': indicator_col,
                'horizon_days': horizon,
                'bucket': bucket_id,
                'mean_return': row['mean'],
                'std_return': row['std'],
                'count': row['count']
            })
    
    return pd.DataFrame(results)


def regression_test(
    indicator_df: pd.DataFrame,
    indicator_col: str,
    price_df: pd.DataFrame,
    horizons: list = [5, 10, 20]
) -> pd.DataFrame:
    """
    回归测试：指标对未来收益的预测能力
    """
    results = []
    
    merged = indicator_df[[indicator_col]].join(price_df[['close']], how='inner')
    merged = merged.dropna(subset=[indicator_col])
    
    if len(merged) < 100:
        return pd.DataFrame()
    
    for horizon in horizons:
        merged[f'future_return_{horizon}d'] = merged['close'].shift(-horizon) / merged['close'] - 1
        
        # 准备回归数据
        reg_data = merged[[indicator_col, f'future_return_{horizon}d']].dropna()
        if len(reg_data) < 50:
            continue
        
        X = sm.add_constant(reg_data[indicator_col].astype(float))
        y = reg_data[f'future_return_{horizon}d'].astype(float)
        
        try:
            model = sm.OLS(y, X).fit()
            results.append({
                'indicator': indicator_col,
                'horizon_days': horizon,
                'coef': model.params.iloc[1],
                't_stat': model.tvalues.iloc[1],
                'p_value': model.pvalues.iloc[1],
                'r_squared': model.rsquared,
                'n_obs': len(reg_data)
            })
        except Exception as e:
            print(f"  [ERROR] Regression failed for {indicator_col}: {e}")
    
    return pd.DataFrame(results)


def main():
    print("=" * 60)
    print("Step 2: 布林带突破信号 & 融资余额指标 统计验证")
    print("=" * 60)
    
    # 获取指数价格
    print("\n[1] 获取指数价格数据...")
    hs300_prices = fetch_index_prices('000300.SH', '2007-01-01', '2025-12-31')
    zz500_prices = fetch_index_prices('000905.SH', '2007-01-01', '2025-12-31')
    cyb_prices = fetch_index_prices('399006.SZ', '2010-06-01', '2025-12-31')
    
    print(f"  HS300: {len(hs300_prices)} rows")
    print(f"  ZZ500: {len(zz500_prices)} rows")
    print(f"  CYB: {len(cyb_prices)} rows")
    
    all_bucket_results = []
    all_regression_results = []
    
    # ========== 布林带突破信号 ==========
    print("\n[2] 布林带突破信号验证...")
    boll_path = STANDARDIZED_DIR / "weekly" / "index_boll_signals.csv"
    if boll_path.exists():
        boll_df = pd.read_csv(boll_path, index_col=0, parse_dates=True)
        
        # 布林带指标列表
        boll_indicators = [
            ('HS300_UpperBollBreak_Sum20D', hs300_prices),
            ('HS300_LowerBollBreak_Sum20D', hs300_prices),
            ('ZZ500_UpperBollBreak_Sum20D', zz500_prices),
            ('ZZ500_LowerBollBreak_Sum20D', zz500_prices),
            ('CYB_UpperBollBreak_Sum20D', cyb_prices),
            ('CYB_LowerBollBreak_Sum20D', cyb_prices),
        ]
        
        for col, prices in boll_indicators:
            if col in boll_df.columns:
                print(f"  Testing {col}...")
                bucket_res = bucket_test(boll_df, col, prices, horizons=[5, 10, 20])
                reg_res = regression_test(boll_df, col, prices, horizons=[5, 10, 20])
                all_bucket_results.append(bucket_res)
                all_regression_results.append(reg_res)
    else:
        print(f"  [WARN] File not found: {boll_path}")
    
    # ========== 融资余额指标（月度） ==========
    print("\n[3] 融资余额指标验证...")
    margin_path = STANDARDIZED_DIR / "monthly" / "margin.csv"
    if margin_path.exists():
        margin_df = pd.read_csv(margin_path, index_col=0, parse_dates=True)
        
        margin_indicators = [
            'Margin_CircMV_Ratio_ZScore',
            'Margin_CircMV_Ratio_Percentile',
        ]
        
        for col in margin_indicators:
            if col in margin_df.columns:
                print(f"  Testing {col}...")
                # 融资余额是全市场指标，用沪深300作为基准
                bucket_res = bucket_test(margin_df, col, hs300_prices, horizons=[20, 60, 120])
                reg_res = regression_test(margin_df, col, hs300_prices, horizons=[20, 60, 120])
                all_bucket_results.append(bucket_res)
                all_regression_results.append(reg_res)
    else:
        print(f"  [WARN] File not found: {margin_path}")
    
    # ========== 保存结果 ==========
    print("\n[4] 保存结果...")
    
    if all_bucket_results:
        bucket_df = pd.concat([r for r in all_bucket_results if not r.empty], ignore_index=True)
        bucket_path = RESULT_DIR / "boll_margin_bucket_results.csv"
        bucket_df.to_csv(bucket_path, index=False)
        print(f"  Bucket results: {bucket_path}")
    
    if all_regression_results:
        reg_df = pd.concat([r for r in all_regression_results if not r.empty], ignore_index=True)
        reg_path = RESULT_DIR / "boll_margin_regression_results.csv"
        reg_df.to_csv(reg_path, index=False)
        print(f"  Regression results: {reg_path}")
    
    print("\n" + "=" * 60)
    print("布林带 & 融资余额指标 Step 2 验证完成!")
    print("=" * 60)


if __name__ == '__main__':
    main()

