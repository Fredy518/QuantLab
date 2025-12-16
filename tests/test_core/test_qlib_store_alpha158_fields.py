"""Alpha158 冻结 qlib_store 字段保障测试（不依赖真实 DB）"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd

from quantlab.core.qlib_store import DEFAULT_QLIB_STORE_FIELDS, QlibStoreBuilder


class _DummyProvider:
    def __init__(self, bars: pd.DataFrame, factors: pd.DataFrame, calendar: list[datetime]):
        self._bars = bars
        self._factors = factors
        self._calendar = calendar

    def get_bars(self, symbols, start_date, end_date, frequency="1d") -> pd.DataFrame:
        return self._bars

    def get_adjust_factors(self, symbols, start_date, end_date) -> pd.DataFrame:
        return self._factors

    def get_calendar(self, start_date, end_date):
        return self._calendar


def _make_builder(tmp_path: Path, provider: _DummyProvider) -> QlibStoreBuilder:
    # 避免触发真实 PostgresRawProvider/ConnectionManager
    builder = QlibStoreBuilder.__new__(QlibStoreBuilder)
    builder.output_dir = tmp_path
    builder.output_dir.mkdir(parents=True, exist_ok=True)
    builder.pg_provider = provider
    return builder


def test_build_store_includes_vwap_and_factor(tmp_path: Path):
    dates = pd.to_datetime(["2020-01-02", "2020-01-03"])
    symbols = ["000001.SZ", "600000.SH"]

    idx = pd.MultiIndex.from_product([dates, symbols], names=["trade_date", "ts_code"])
    bars = pd.DataFrame(
        {
            "open": [10, 20, 11, 21],
            "high": [11, 21, 12, 22],
            "low": [9, 19, 10, 20],
            "close": [10.5, 20.5, 11.5, 21.5],
            "volume": [100, 200, 100, 0],
            "amount": [1000.0, 4000.0, 1100.0, 0.0],
        },
        index=idx,
    )

    # 复权因子：000001.SZ 只给第一天，第二天缺失 -> 应被 ffill
    f_idx = pd.MultiIndex.from_tuples(
        [
            (dates[0], "000001.SZ"),
            (dates[0], "600000.SH"),
            (dates[1], "600000.SH"),
        ],
        names=["trade_date", "ts_code"],
    )
    factors = pd.DataFrame({"adj_factor": [1.5, 2.0, 2.0]}, index=f_idx)

    provider = _DummyProvider(bars=bars, factors=factors, calendar=[d.to_pydatetime() for d in dates])
    builder = _make_builder(tmp_path, provider)

    meta_path = builder.build(
        instruments=symbols,
        start_date=datetime(2020, 1, 1),
        end_date=datetime(2020, 1, 4),
        fields=DEFAULT_QLIB_STORE_FIELDS,
        store_name="store_test",
    )

    assert meta_path.exists()
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert "vwap" in meta["alphadb_snapshot"]["fields"]
    assert "factor" in meta["alphadb_snapshot"]["fields"]

    store_dir = meta_path.parent

    # day1: SZ000001
    f1 = store_dir / "features" / "20200102" / "SZ000001.csv"
    df1 = pd.read_csv(f1, index_col=0)
    assert "vwap" in df1.columns
    assert "factor" in df1.columns
    assert float(df1["vwap"].iloc[0]) == 10.0  # 1000/100
    assert float(df1["factor"].iloc[0]) == 1.5

    # day2: SZ000001 -> factor 应 ffill 为 1.5
    f2 = store_dir / "features" / "20200103" / "SZ000001.csv"
    df2 = pd.read_csv(f2, index_col=0)
    assert float(df2["factor"].iloc[0]) == 1.5

    # day2: SH600000 volume=0 -> vwap 应为 NaN
    f3 = store_dir / "features" / "20200103" / "SH600000.csv"
    df3 = pd.read_csv(f3, index_col=0)
    assert pd.isna(df3["vwap"].iloc[0])
