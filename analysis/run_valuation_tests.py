"""
Step 2 - Valuation Indicator Tests (Bucket & Regression)

Outputs:
- validation_results/valuation_bucket_results.csv
- validation_results/valuation_regression_results.csv
"""

import os
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import statsmodels.api as sm

import sys
sys.path.append(str(Path(__file__).resolve().parents[1]))
from database_reader import DatabaseReader  # noqa: E402


BASE_DIR = Path(__file__).resolve().parents[1]
STANDARDIZED_DIR = BASE_DIR / "standardized" / "monthly"
RESULT_DIR = BASE_DIR / "validation_results"
RESULT_DIR.mkdir(exist_ok=True)

INDEX_MAPPING = {
    "HS300": "000300.SH",
    "ZZ500": "000905.SH",
    "CYB": "399006.SZ",
}

INDICATORS = {
    "HS300": [
        "HS300_PE_Percentile_10Y",
        "HS300_PE_Percentile_12M",
        "HS300_PB_Percentile_10Y",
        "HS300_PB_Percentile_12M",
        "HS300_ERP",
        "HS300_ERP_ZScore",
    ],
    "ZZ500": [
        "ZZ500_PE_Percentile_10Y",
        "ZZ500_PE_Percentile_12M",
        "ZZ500_PB_Percentile_10Y",
        "ZZ500_PB_Percentile_12M",
        "ZZ500_ERP",
        "ZZ500_ERP_ZScore",
    ],
    "CYB": [
        "CYB_PE_Percentile_10Y",
        "CYB_PE_Percentile_12M",
        "CYB_PB_Percentile_10Y",
        "CYB_PB_Percentile_12M",
        "CYB_ERP",
        "CYB_ERP_ZScore",
    ],
}

HORIZONS = {
    "1M": 1,
    "3M": 3,
}


def fetch_index_monthly_prices(reader: DatabaseReader) -> pd.DataFrame:
    query = f"""
    SELECT trade_date, ts_code, close
    FROM tushare.index_factor_pro
    WHERE ts_code IN ({','.join([f"'{code}'" for code in INDEX_MAPPING.values()])})
      AND trade_date >= '2007-01-01'
    ORDER BY trade_date
    """
    data = reader.execute_query(query)
    df = pd.DataFrame(data)
    if df.empty:
        raise ValueError("No index price data fetched.")

    df["trade_date"] = pd.to_datetime(df["trade_date"])
    pivot = df.pivot(index="trade_date", columns="ts_code", values="close").sort_index()
    monthly = pivot.resample("ME").last()
    return monthly


def compute_future_returns(prices: pd.Series, months: int) -> pd.Series:
    return prices.shift(-months) / prices - 1


def bucket_test(indicator: pd.Series, future_returns: pd.Series, buckets: int = 5) -> pd.DataFrame:
    indicator = pd.to_numeric(indicator, errors="coerce")
    future_returns = pd.to_numeric(future_returns, errors="coerce")
    df = pd.DataFrame({
        "indicator": indicator,
        "future_return": future_returns,
    }).dropna()
    if df.empty:
        return pd.DataFrame()

    labels = [f"Q{i+1}" for i in range(buckets)]
    try:
        df["bucket"] = pd.qcut(df["indicator"], q=buckets, labels=labels, duplicates="drop")
    except ValueError:
        return pd.DataFrame()

    grouped = df.groupby("bucket", observed=False)["future_return"].agg(["mean", "std", "count"])
    grouped["annualized_sharpe"] = (
        grouped["mean"] / grouped["std"] * np.sqrt(12)
    ).replace({np.inf: np.nan, -np.inf: np.nan})
    grouped["monotonic_rank"] = grouped["mean"].rank(method="first")
    grouped.reset_index(inplace=True)
    return grouped


def regression_test(indicator: pd.Series, future_returns: pd.Series) -> Tuple[float, float, float]:
    indicator = pd.to_numeric(indicator, errors="coerce")
    future_returns = pd.to_numeric(future_returns, errors="coerce")
    df = pd.DataFrame({
        "indicator": indicator,
        "future_return": future_returns,
    }).dropna()
    if len(df) < 24:
        return (np.nan, np.nan, np.nan)

    X = sm.add_constant(df["indicator"])
    model = sm.OLS(df["future_return"], X).fit()
    beta = model.params["indicator"]
    tvalue = model.tvalues["indicator"]
    r_squared = model.rsquared
    return beta, tvalue, r_squared


def main():
    valuation_path = STANDARDIZED_DIR / "valuation.csv"
    if not valuation_path.exists():
        raise FileNotFoundError(f"Standardized valuation file not found: {valuation_path}")

    valuation_df = pd.read_csv(valuation_path, index_col=0, parse_dates=True).sort_index()
    valuation_monthly = valuation_df.resample("ME").last()

    reader = DatabaseReader()
    try:
        price_df = fetch_index_monthly_prices(reader)
    finally:
        reader.close()

    bucket_records = []
    regression_records = []

    for alias, ts_code in INDEX_MAPPING.items():
        prices = price_df[ts_code]
        for horizon_name, months in HORIZONS.items():
            future_ret = compute_future_returns(prices, months)

            for indicator in INDICATORS[alias]:
                if indicator not in valuation_monthly.columns:
                    continue
                ind_series = valuation_monthly[indicator]

                bucket_df = bucket_test(ind_series, future_ret)
                if not bucket_df.empty:
                    bucket_df["index"] = alias
                    bucket_df["indicator"] = indicator
                    bucket_df["horizon"] = horizon_name
                    bucket_records.append(bucket_df)

                beta, tvalue, r_sq = regression_test(ind_series, future_ret)
                regression_records.append({
                    "index": alias,
                    "indicator": indicator,
                    "horizon": horizon_name,
                    "beta": beta,
                    "t_value": tvalue,
                    "r_squared": r_sq,
                })

    if bucket_records:
        bucket_result = pd.concat(bucket_records, ignore_index=True)
        bucket_path = RESULT_DIR / "valuation_bucket_results.csv"
        bucket_result.to_csv(bucket_path, index=False)
        print(f"[OK] bucket results -> {bucket_path}")
    else:
        print("[WARN] No bucket results generated.")

    regression_df = pd.DataFrame(regression_records)
    regression_path = RESULT_DIR / "valuation_regression_results.csv"
    regression_df.to_csv(regression_path, index=False)
    print(f"[OK] regression results -> {regression_path}")


if __name__ == "__main__":
    main()

