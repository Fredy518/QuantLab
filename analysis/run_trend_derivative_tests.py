"""
Step 2 extension for Trend / Basis / Derivative indicators

Targets:
- Trend: MA120 distance (and z-score)
- Basis: IF/IC/IM futures basis (and z-score)
- Derivatives: member positions (net long / ratio) and new high/low breadth

Outputs:
- validation_results/trend_derivative_bucket_results.csv
- validation_results/trend_derivative_regression_results.csv
"""

from pathlib import Path
from typing import List, Tuple

import numpy as np
import pandas as pd
import statsmodels.api as sm

BASE_DIR = Path(__file__).resolve().parents[1]
STANDARDIZED_WEEKLY = BASE_DIR / "standardized" / "weekly"
RESULT_DIR = BASE_DIR / "validation_results"
RESULT_DIR.mkdir(exist_ok=True)

INDEX_MAPPING = {
    "HS300": "000300.SH",
    "ZZ500": "000905.SH",
    "CYB": "399006.SZ",
}

PRICE_FILE = BASE_DIR / "analysis" / "weekly_index_prices.csv"

INDICATOR_CONFIG = [
    {
        "file": STANDARDIZED_WEEKLY / "index_ma120_distance.csv",
        "columns": [
            "HS300_MA120_Distance",
            "HS300_MA120_Distance_ZScore",
            "ZZ500_MA120_Distance",
            "ZZ500_MA120_Distance_ZScore",
            "CYB_MA120_Distance",
            "CYB_MA120_Distance_ZScore",
        ],
    },
    {
        "file": STANDARDIZED_WEEKLY / "futures_basis.csv",
        "columns": [
            "IF_Basis",
            "IF_Basis_ZScore",
            "IC_Basis",
            "IC_Basis_ZScore",
            "IM_Basis",
            "IM_Basis_ZScore",
        ],
    },
    {
        "file": STANDARDIZED_WEEKLY / "member_position_net_long.csv",
        "columns": [
            "IF_MEMBER_POSITION_NET_LONG",
            "IF_MEMBER_POSITION_NET_LONG_ZScore",
            "IC_MEMBER_POSITION_NET_LONG",
            "IC_MEMBER_POSITION_NET_LONG_ZScore",
            "IH_MEMBER_POSITION_NET_LONG",
            "IH_MEMBER_POSITION_NET_LONG_ZScore",
            "IM_MEMBER_POSITION_NET_LONG",
            "IM_MEMBER_POSITION_NET_LONG_ZScore",
        ],
    },
    {
        "file": STANDARDIZED_WEEKLY / "member_position_ratio.csv",
        "columns": [
            "IF_MEMBER_POSITION_RATIO",
            "IF_MEMBER_POSITION_RATIO_ZScore",
            "IC_MEMBER_POSITION_RATIO",
            "IC_MEMBER_POSITION_RATIO_ZScore",
            "IH_MEMBER_POSITION_RATIO",
            "IH_MEMBER_POSITION_RATIO_ZScore",
            "IM_MEMBER_POSITION_RATIO",
            "IM_MEMBER_POSITION_RATIO_ZScore",
        ],
    },
    {
        "file": STANDARDIZED_WEEKLY / "new_high_new_low_diff.csv",
        "columns": [
            "new_high_new_low_diff",
            "new_high_new_low_diff_ZScore",
            "new_high_new_low_ratio",
            "new_high_new_low_ratio_ZScore",
        ],
    },
]

HORIZONS = {
    "1W": 1,
    "4W": 4,
}


def load_weekly_prices() -> pd.DataFrame:
    if PRICE_FILE.exists():
        return pd.read_csv(PRICE_FILE, index_col=0, parse_dates=True)

    from database_reader import DatabaseReader

    reader = DatabaseReader()
    try:
        query = f"""
        SELECT trade_date, ts_code, close
        FROM tushare.index_factor_pro
        WHERE ts_code IN ({','.join([f"'{code}'" for code in INDEX_MAPPING.values()])})
          AND trade_date >= '2007-01-01'
        ORDER BY trade_date
        """
        data = reader.execute_query(query)
    finally:
        reader.close()

    df = pd.DataFrame(data)
    df["trade_date"] = pd.to_datetime(df["trade_date"])
    pivot = df.pivot(index="trade_date", columns="ts_code", values="close").sort_index()
    weekly = pivot.resample("W-FRI").last()
    weekly.to_csv(PRICE_FILE)
    return weekly


def compute_future_returns(prices: pd.Series, weeks: int) -> pd.Series:
    return prices.shift(-weeks) / prices - 1


def bucket_test(indicator: pd.Series, future_returns: pd.Series, buckets: int = 5) -> pd.DataFrame:
    indicator = pd.to_numeric(indicator, errors="coerce")
    future_returns = pd.to_numeric(future_returns, errors="coerce")
    df = pd.DataFrame({"indicator": indicator, "future_return": future_returns}).dropna()
    if df.empty:
        return pd.DataFrame()

    labels = [f"Q{i+1}" for i in range(buckets)]
    try:
        df["bucket"] = pd.qcut(df["indicator"], q=buckets, labels=labels, duplicates="drop")
    except ValueError:
        return pd.DataFrame()

    grouped = df.groupby("bucket", observed=False)["future_return"].agg(["mean", "std", "count"])
    grouped["annualized_sharpe"] = (
        grouped["mean"] / grouped["std"] * np.sqrt(52)
    ).replace({np.inf: np.nan, -np.inf: np.nan})
    grouped["monotonic_rank"] = grouped["mean"].rank(method="first")
    grouped.reset_index(inplace=True)
    return grouped


def regression_test(indicator: pd.Series, future_returns: pd.Series) -> Tuple[float, float, float]:
    indicator = pd.to_numeric(indicator, errors="coerce")
    future_returns = pd.to_numeric(future_returns, errors="coerce")
    df = pd.DataFrame({"indicator": indicator, "future_return": future_returns}).dropna()
    if len(df) < 52:
        return (np.nan, np.nan, np.nan)

    X = sm.add_constant(df["indicator"])
    model = sm.OLS(df["future_return"], X).fit()
    beta = model.params.get("indicator", np.nan)
    tvalue = model.tvalues.get("indicator", np.nan)
    r_squared = model.rsquared
    return beta, tvalue, r_squared


def load_indicator_series(file_path: Path, columns: List[str]) -> pd.DataFrame:
    if not file_path.exists():
        raise FileNotFoundError(f"Indicator file not found: {file_path}")
    df = pd.read_csv(file_path, index_col=0, parse_dates=True).sort_index()
    available = [c for c in columns if c in df.columns]
    return df[available]


def main():
    price_df = load_weekly_prices()

    bucket_records = []
    regression_records = []

    for alias, ts_code in INDEX_MAPPING.items():
        prices = price_df[ts_code]
        for horizon_name, weeks in HORIZONS.items():
            future_ret = compute_future_returns(prices, weeks)

            for cfg in INDICATOR_CONFIG:
                indicator_df = load_indicator_series(cfg["file"], cfg["columns"])
                aligned_indicator = indicator_df.reindex(future_ret.index)

                for col in aligned_indicator.columns:
                    series = aligned_indicator[col]

                    bucket_df = bucket_test(series, future_ret)
                    if not bucket_df.empty:
                        bucket_df["index"] = alias
                        bucket_df["indicator"] = col
                        bucket_df["horizon"] = horizon_name
                        bucket_records.append(bucket_df)

                    beta, tvalue, r_sq = regression_test(series, future_ret)
                    regression_records.append({
                        "index": alias,
                        "indicator": col,
                        "horizon": horizon_name,
                        "beta": beta,
                        "t_value": tvalue,
                        "r_squared": r_sq,
                    })

    if bucket_records:
        bucket_result = pd.concat(bucket_records, ignore_index=True)
        bucket_path = RESULT_DIR / "trend_derivative_bucket_results.csv"
        bucket_result.to_csv(bucket_path, index=False)
        print(f"[OK] bucket results -> {bucket_path}")
    else:
        print("[WARN] No bucket results generated for trend/derivatives.")

    regression_df = pd.DataFrame(regression_records)
    regression_path = RESULT_DIR / "trend_derivative_regression_results.csv"
    regression_df.to_csv(regression_path, index=False)
    print(f"[OK] regression results -> {regression_path}")


if __name__ == "__main__":
    main()

