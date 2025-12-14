"""
标准化与元数据生成脚本 (Validation Step 1)

功能：
1. 为重点指标生成 Z-Score / Percentile 等标准化列
2. 将结果写入 standardized/<frequency>/<filename>
3. 生成指标元数据表，记录可用时间范围、缺失率等
"""

import os
import sys
from pathlib import Path
from typing import Dict, Any

import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[2]  # Go up 2 levels: strategy_lab/ -> scripts/ -> QuantLab/
sys.path.insert(0, str(BASE_DIR))

from quantlab.strategy_lab.data.transforms import (
    rolling_percentile,
    rolling_sum,
    rolling_zscore,
)

DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "standardized"
OUTPUT_DIR.mkdir(exist_ok=True)


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


CONFIG = [
    {
        "file": DATA_DIR / "monthly" / "valuation.csv",
        "frequency": "monthly",
        "columns": {
            "HS300_ERP": {"zscore": 120},
            "ZZ500_ERP": {"zscore": 120},
            "CYB_ERP": {"zscore": 120},
        },
    },
    {
        "file": DATA_DIR / "monthly" / "pcr_monthly.csv",
        "frequency": "monthly",
        "columns": {
            "PCR_Turnover": {"zscore": 12, "percentile": 12},
            "PCR_OI": {"zscore": 12, "percentile": 12},
        },
    },
    {
        "file": DATA_DIR / "weekly" / "pcr_weekly.csv",
        "frequency": "weekly",
        "columns": {
            "PCR_Turnover": {"zscore": 52, "percentile": 52},
            "PCR_OI": {"zscore": 52, "percentile": 52},
        },
    },
    {
        "file": DATA_DIR / "weekly" / "market_breadth.csv",
        "frequency": "weekly",
        "columns": {
            "Above_MA50_Ratio": {"zscore": 52, "percentile": 52},
            "Above_MA60_Ratio": {"zscore": 52, "percentile": 52},
            "Above_MA90_Ratio": {"zscore": 52, "percentile": 52},
            "limit_up_down_ratio": {"zscore": 52, "percentile": 52},
        },
    },
    {
        "file": DATA_DIR / "weekly" / "money_flow.csv",
        "frequency": "weekly",
        "columns": {
            "Net_MF_Rate_Weekly": {"zscore": 52},
            "total_net_mf_amount": {"zscore": 52},
        },
    },
    {
        "file": DATA_DIR / "weekly" / "futures_basis.csv",
        "frequency": "weekly",
        "columns": {
            "IF_Basis": {"zscore": 52},
            "IC_Basis": {"zscore": 52},
            "IM_Basis": {"zscore": 52},
        },
    },
    {
        "file": DATA_DIR / "weekly" / "index_ma120_distance.csv",
        "frequency": "weekly",
        "columns": {
            "HS300_MA120_Distance": {"zscore": 52},
            "ZZ500_MA120_Distance": {"zscore": 52},
            "CYB_MA120_Distance": {"zscore": 52},
        },
    },
    {
        "file": DATA_DIR / "weekly" / "margin_turnover_ratio.csv",
        "frequency": "weekly",
        "columns": {
            "Margin_Turnover_Ratio": {"zscore": 52, "percentile": 52},
        },
    },
    {
        "file": DATA_DIR / "weekly" / "member_position_net_long.csv",
        "frequency": "weekly",
        "columns": {
            "IF_MEMBER_POSITION_NET_LONG": {"zscore": 52},
            "IC_MEMBER_POSITION_NET_LONG": {"zscore": 52},
            "IH_MEMBER_POSITION_NET_LONG": {"zscore": 52},
            "IM_MEMBER_POSITION_NET_LONG": {"zscore": 52},
        },
    },
    {
        "file": DATA_DIR / "weekly" / "member_position_net_chg.csv",
        "frequency": "weekly",
        "columns": {
            "IF_MEMBER_POSITION_NET_CHG": {"zscore": 52},
            "IC_MEMBER_POSITION_NET_CHG": {"zscore": 52},
            "IH_MEMBER_POSITION_NET_CHG": {"zscore": 52},
            "IM_MEMBER_POSITION_NET_CHG": {"zscore": 52},
        },
    },
    {
        "file": DATA_DIR / "weekly" / "member_position_ratio.csv",
        "frequency": "weekly",
        "columns": {
            "IF_MEMBER_POSITION_RATIO": {"zscore": 52},
            "IC_MEMBER_POSITION_RATIO": {"zscore": 52},
            "IH_MEMBER_POSITION_RATIO": {"zscore": 52},
            "IM_MEMBER_POSITION_RATIO": {"zscore": 52},
        },
    },
    {
        "file": DATA_DIR / "weekly" / "new_high_new_low_diff.csv",
        "frequency": "weekly",
        "columns": {
            "new_high_new_low_diff": {"zscore": 52},
            "new_high_new_low_ratio": {"zscore": 52},
        },
    },
    # 布林带突破信号 - 使用滚动求和（过去N日突破次数）
    {
        "file": DATA_DIR / "weekly" / "index_boll_signals.csv",
        "frequency": "weekly",
        "columns": {
            "HS300_UpperBollBreak": {"rolling_sum": 20},
            "HS300_LowerBollBreak": {"rolling_sum": 20},
            "ZZ500_UpperBollBreak": {"rolling_sum": 20},
            "ZZ500_LowerBollBreak": {"rolling_sum": 20},
            "CYB_UpperBollBreak": {"rolling_sum": 20},
            "CYB_LowerBollBreak": {"rolling_sum": 20},
        },
    },
    # 月度融资余额指标
    {
        "file": DATA_DIR / "monthly" / "margin.csv",
        "frequency": "monthly",
        "columns": {
            "Margin_CircMV_Ratio": {"zscore": 252, "percentile": 252},
        },
    },
]


def collect_metadata(
    df: pd.DataFrame,
    file_name: str,
    frequency: str,
    column: str,
    notes: str = "",
) -> Dict[str, Any]:
    series = df[column]
    total = len(series)
    non_null = series.count()
    return {
        "file": file_name,
        "frequency": frequency,
        "indicator": column,
        "start_date": series.first_valid_index(),
        "end_date": series.last_valid_index(),
        "non_null_ratio": round(non_null / total, 4) if total else np.nan,
        "mean": float(series.mean()) if non_null else np.nan,
        "std": float(series.std()) if non_null else np.nan,
        "notes": notes,
    }


def standardize() -> None:
    metadata_rows = []

    for cfg in CONFIG:
        file_path: Path = cfg["file"]
        if not file_path.exists():
            print(f"[WARN] File not found: {file_path}")
            continue

        df = pd.read_csv(file_path, index_col=0, parse_dates=True).sort_index()
        std_df = df.copy()

        for col, rules in cfg["columns"].items():
            if col not in df.columns:
                print(f"[WARN] Column {col} missing in {file_path.name}")
                continue

            series = pd.to_numeric(df[col], errors="coerce")

            if "zscore" in rules:
                window = rules["zscore"]
                std_col = f"{col}_ZScore"
                std_df[std_col] = rolling_zscore(series, window)
                metadata_rows.append(
                    collect_metadata(std_df, file_path.name, cfg["frequency"], std_col, f"zscore_window={window}")
                )

            if "percentile" in rules:
                window = rules["percentile"]
                pct_col = f"{col}_Percentile"
                std_df[pct_col] = rolling_percentile(series, window)
                metadata_rows.append(
                    collect_metadata(std_df, file_path.name, cfg["frequency"], pct_col, f"percentile_window={window}")
                )

            if "rolling_sum" in rules:
                window = rules["rolling_sum"]
                sum_col = f"{col}_Sum{window}D"
                std_df[sum_col] = rolling_sum(series, window)
                metadata_rows.append(
                    collect_metadata(std_df, file_path.name, cfg["frequency"], sum_col, f"rolling_sum_window={window}")
                )

        out_dir = OUTPUT_DIR / cfg["frequency"]
        ensure_dir(out_dir)
        out_path = out_dir / file_path.name
        std_df.to_csv(out_path)
        # 记录原始列的元数据
        for original_col in cfg["columns"].keys():
            if original_col in std_df.columns:
                metadata_rows.append(
                    collect_metadata(std_df, file_path.name, cfg["frequency"], original_col, "original")
                )

        print(f"[OK] standardized -> {out_path}")

    if metadata_rows:
        metadata_df = pd.DataFrame(metadata_rows)
        metadata_df.sort_values(by=["file", "indicator"], inplace=True)
        metadata_path = OUTPUT_DIR / "INDICATOR_METADATA.csv"
        metadata_df.to_csv(metadata_path, index=False)
        print(f"[OK] metadata -> {metadata_path}")


if __name__ == "__main__":
    standardize()

