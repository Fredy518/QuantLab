"""
hikyuu 回测引擎适配器

将 hikyuu 回测框架适配到统一的 BacktestEngine 接口。
此适配器将策略的 `run_backtest(...)` 输出转换为统一的 BacktestResult 对象。

需求: 4.2, 4.4

设计说明：
- 复用现有回测能力，不重写撮合逻辑
- 支持通过传入 price_data 直接回测（最适合研究/单元测试）
- 支持在未提供 price_data 时尝试从 DB/CSV 加载（自用工作区便利功能）
- 将回测结果（equity_curve/trades 等）转换为统一的 BacktestResult 格式
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from .interface import BacktestEngine, BacktestResult

logger = logging.getLogger(__name__)

__all__ = ["HikyuuBacktestEngine"]


class HikyuuBacktestEngine(BacktestEngine):
    """
    hikyuu 回测引擎适配器（自用研究工作区实现）

    说明：
    - 在本项目中，“hikyuu 适配器”用于统一回测入口，并将结果规范化为 quantlab.engines.backtest.BacktestResult。
    - 默认要求调用者传入 `price_data`（DataFrame），以便在没有外部数据源/数据库的情况下也能稳定运行与测试。
    - 若未提供 `price_data`，会尝试按 ts_code 从 DB/CSV 加载（便利功能，可能依赖本地环境配置）。

    需求: R2-AC1, R2-AC2, R2-AC3, R2-AC4, R2-AC5, R2-AC6, R2-AC7
    """

    def __init__(self, store_path: Optional[str] = None):
        """初始化回测引擎。

        Parameters
        ----------
        store_path : str, optional
            预留：hikyuu store 路径（当前实现不强依赖 store）。
        """
        self.store_path = store_path

    def run(
        self,
        strategy: Any,
        start_date: datetime,
        end_date: datetime,
        initial_capital: float = 1000000,
        **kwargs,
    ) -> BacktestResult:
        """运行回测并返回统一结果。

        Parameters
        ----------
        strategy : Any
            策略对象。需要提供 `run_backtest(price_data=..., start_date=..., end_date=..., ...)` 方法，
            例如任意自定义策略对象（本适配器不强依赖特定框架）。
        start_date : datetime
            回测开始日期。
        end_date : datetime
            回测结束日期。
        initial_capital : float
            初始资金。
        **kwargs
            - price_data: pd.DataFrame（推荐）。需包含 'close' 列，index 为日期。
            - ts_code: str（可选）。未提供 price_data 时用于从 DB/CSV 加载。
            - data_dir: str（可选）。CSV fallback 目录（默认 'data'）。
            - commission: float（可选，默认 0.001）
            - rebalance_freq: str（可选，默认 'daily'）

        Returns
        -------
        BacktestResult
            统一回测结果对象。
        """
        price_data: Optional[pd.DataFrame] = kwargs.get("price_data")
        if price_data is None:
            ts_code = kwargs.get("ts_code")
            if not ts_code:
                raise ValueError("Missing `price_data` (recommended) or `ts_code` for data loading")
            data_dir = kwargs.get("data_dir", "data")
            price_data = self._load_price_data(ts_code=ts_code, start_date=start_date, end_date=end_date, data_dir=data_dir)

        if not hasattr(strategy, "run_backtest"):
            raise TypeError("strategy must provide a `run_backtest(...)` method")

        commission = kwargs.get("commission", 0.001)
        rebalance_freq = kwargs.get("rebalance_freq", "daily")

        start_str = start_date.strftime("%Y-%m-%d")
        end_str = end_date.strftime("%Y-%m-%d")

        raw_result = strategy.run_backtest(
            price_data=price_data,
            start_date=start_str,
            end_date=end_str,
            initial_capital=initial_capital,
            commission=commission,
            rebalance_freq=rebalance_freq,
        )

        return self._convert_result(
            raw_result=raw_result,
            start_date=start_date,
            end_date=end_date,
            initial_capital=initial_capital,
            commission=commission,
            rebalance_freq=rebalance_freq,
        )

    @staticmethod
    def _load_price_data(ts_code: str, start_date: datetime, end_date: datetime, data_dir: str) -> pd.DataFrame:
        start_str = start_date.strftime("%Y-%m-%d")
        end_str = end_date.strftime("%Y-%m-%d")

        try:
            from quantlab.data.providers.postgres import PostgresRawProvider

            provider = PostgresRawProvider()
            bars = provider.get_bars(
                symbols=[ts_code],
                start_date=start_date,
                end_date=end_date,
                frequency="1d",
            )

            if bars is not None and not bars.empty:
                df = bars
                if isinstance(df.index, pd.MultiIndex) and "ts_code" in df.index.names:
                    df = df.xs(ts_code, level="ts_code")
                return df.sort_index()
        except Exception as e:
            logger.debug("DB price load failed (%s), falling back to CSV", e)

        csv_path = Path(data_dir) / "index_price.csv"
        if csv_path.exists():
            df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
            df = df[(df.index >= start_str) & (df.index <= end_str)]
            return df

        raise ValueError(f"No price data found for {ts_code}. Provide `price_data` or configure DB/CSV source.")

    def _convert_result(
        self,
        raw_result: Any,
        start_date: datetime,
        end_date: datetime,
        initial_capital: float,
        commission: float,
        rebalance_freq: str,
    ) -> BacktestResult:
        equity_curve = getattr(raw_result, "equity_curve", None)
        if equity_curve is None:
            raise ValueError("raw_result missing `equity_curve`")

        trades_list = getattr(raw_result, "trades", []) or []
        trades_df = pd.DataFrame(
            [
                {
                    "date": getattr(t, "date", None),
                    "action": getattr(t, "action", None),
                    "price": getattr(t, "price", None),
                    "position": getattr(t, "position", None),
                    "trigger": getattr(t, "trigger", None),
                    "indicator_values": getattr(t, "indicator_values", None),
                }
                for t in trades_list
            ]
        )
        if not trades_df.empty and "date" in trades_df.columns:
            trades_df["date"] = pd.to_datetime(trades_df["date"])

        positions_df = self._build_positions(equity_curve=equity_curve, trades_df=trades_df)

        metrics = self._extract_metrics(raw_result)
        run_meta = {
            "engine": "hikyuu_adapter",
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "initial_capital": initial_capital,
            "commission": commission,
            "rebalance_freq": rebalance_freq,
            "store_path": self.store_path,
            "strategy": f"{type(getattr(raw_result, 'strategy', None)).__name__}" if hasattr(raw_result, "strategy") else type(raw_result).__name__,
        }

        return BacktestResult(
            equity_curve=equity_curve,
            trades=trades_df,
            positions=positions_df,
            metrics=metrics,
            logs=[],
            output_path=None,
            run_meta=run_meta,
        )

    @staticmethod
    def _extract_metrics(raw_result: Any) -> dict[str, Any]:
        def _get(name: str, default: Any = None) -> Any:
            return getattr(raw_result, name, default)

        total_return_pct = _get("total_return")
        annual_return_pct = _get("annual_return")
        volatility_pct = _get("volatility")
        max_drawdown_pct = _get("max_drawdown")
        win_rate_pct = _get("win_rate")

        metrics: dict[str, Any] = {
            "total_return": (total_return_pct / 100.0) if isinstance(total_return_pct, (int, float)) else total_return_pct,
            "annual_return": (annual_return_pct / 100.0) if isinstance(annual_return_pct, (int, float)) else annual_return_pct,
            "volatility": (volatility_pct / 100.0) if isinstance(volatility_pct, (int, float)) else volatility_pct,
            "sharpe_ratio": _get("sharpe_ratio"),
            "max_drawdown": (max_drawdown_pct / 100.0) if isinstance(max_drawdown_pct, (int, float)) else max_drawdown_pct,
            "win_rate": (win_rate_pct / 100.0) if isinstance(win_rate_pct, (int, float)) else win_rate_pct,
            "total_trades": _get("total_trades"),
            "trigger_counts": _get("trigger_counts"),
        }

        return {k: v for k, v in metrics.items() if v is not None}

    @staticmethod
    def _build_positions(equity_curve: pd.Series, trades_df: pd.DataFrame) -> pd.DataFrame:
        if equity_curve is None or equity_curve.empty:
            return pd.DataFrame(columns=["date", "position", "position_value"])

        position_series = pd.Series(0.0, index=equity_curve.index)
        if trades_df is not None and not trades_df.empty:
            for _, row in trades_df.sort_values("date").iterrows():
                date = pd.Timestamp(row["date"])
                if date in position_series.index:
                    action = str(row.get("action", "")).upper()
                    if action == "BUY":
                        position_series.loc[date:] = float(row.get("position") or 0.0)
                    elif action == "SELL":
                        position_series.loc[date:] = 0.0

        positions = pd.DataFrame(
            {
                "date": equity_curve.index,
                "position": position_series.values,
                "position_value": (equity_curve.values * position_series.values),
            }
        )
        return positions
