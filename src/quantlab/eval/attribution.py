"""
归因分析模块（稳定内核）

用于分析交易触发来源与交易时机，帮助理解策略行为。
"""

from __future__ import annotations

from collections import defaultdict
from typing import Optional, Dict, Any, List

import numpy as np
import pandas as pd

__all__ = [
    "TriggerAttribution",
    "analyze_triggers",
    "analyze_trade_timing",
    "generate_attribution_report",
]


class TriggerAttribution:
    """触发归因分析（基于交易记录列表）。"""

    def __init__(self, trades: List):
        self.trades = trades
        self._analyze()

    def _analyze(self) -> None:
        self.buy_triggers = defaultdict(int)
        self.sell_triggers = defaultdict(int)
        self.trigger_returns = defaultdict(list)

        buy_trades = [t for t in self.trades if getattr(t, "action", None) == "BUY"]
        sell_trades = [t for t in self.trades if getattr(t, "action", None) == "SELL"]

        for trade in buy_trades:
            self.buy_triggers[getattr(trade, "trigger", None)] += 1

        for trade in sell_trades:
            self.sell_triggers[getattr(trade, "trigger", None)] += 1

        for i, sell in enumerate(sell_trades):
            if i < len(buy_trades):
                buy = buy_trades[i]
                buy_price = float(getattr(buy, "price", np.nan))
                sell_price = float(getattr(sell, "price", np.nan))
                if buy_price and not np.isnan(buy_price) and not np.isnan(sell_price):
                    ret = (sell_price / buy_price - 1) * 100
                    self.trigger_returns[getattr(buy, "trigger", None)].append(ret)

    def get_buy_attribution(self) -> Dict[str, int]:
        return dict(self.buy_triggers)

    def get_sell_attribution(self) -> Dict[str, int]:
        return dict(self.sell_triggers)

    def get_return_attribution(self) -> Dict[str, Dict[str, float]]:
        result: Dict[str, Dict[str, float]] = {}
        for trigger, returns in self.trigger_returns.items():
            if returns:
                result[str(trigger)] = {
                    "count": len(returns),
                    "total_return": float(sum(returns)),
                    "avg_return": float(np.mean(returns)),
                    "win_rate": float(len([r for r in returns if r > 0]) / len(returns) * 100),
                }
        return result

    def summary(self) -> str:
        lines = [
            "触发归因分析",
            "=" * 40,
            "",
            "买入触发统计:",
        ]

        for trigger, count in sorted(self.buy_triggers.items(), key=lambda x: -x[1]):
            lines.append(f"  {trigger}: {count}")

        lines.extend(["", "卖出触发统计:"])
        for trigger, count in sorted(self.sell_triggers.items(), key=lambda x: -x[1]):
            lines.append(f"  {trigger}: {count}")

        lines.extend(["", "收益归因:"])
        for trigger, stats in self.get_return_attribution().items():
            lines.append(
                f"  {trigger}: 交易{stats['count']}次, "
                f"总收益{stats['total_return']:.2f}%, "
                f"平均{stats['avg_return']:.2f}%, "
                f"胜率{stats['win_rate']:.1f}%"
            )

        return "\n".join(lines)


def analyze_triggers(trades: List) -> TriggerAttribution:
    """分析交易触发来源。"""
    return TriggerAttribution(trades)


def analyze_trade_timing(trades: List, price_data: pd.DataFrame) -> pd.DataFrame:
    """分析交易时机：计算交易后 1w/1m/3m 的收益。"""
    results: list[dict] = []

    for trade in trades:
        date = getattr(trade, "date", None)
        price = getattr(trade, "price", None)
        if date is None or price is None:
            continue

        future_prices = price_data[price_data.index > pd.Timestamp(date)]["close"]

        if len(future_prices) > 0:
            week_later = future_prices.iloc[:5] if len(future_prices) >= 5 else future_prices
            ret_1w = (week_later.iloc[-1] / price - 1) * 100 if len(week_later) > 0 else np.nan

            month_later = future_prices.iloc[:22] if len(future_prices) >= 22 else future_prices
            ret_1m = (month_later.iloc[-1] / price - 1) * 100 if len(month_later) > 0 else np.nan

            quarter_later = future_prices.iloc[:66] if len(future_prices) >= 66 else future_prices
            ret_3m = (quarter_later.iloc[-1] / price - 1) * 100 if len(quarter_later) > 0 else np.nan
        else:
            ret_1w = ret_1m = ret_3m = np.nan

        results.append(
            {
                "date": date,
                "action": getattr(trade, "action", None),
                "price": price,
                "trigger": getattr(trade, "trigger", None),
                "return_1w": ret_1w,
                "return_1m": ret_1m,
                "return_3m": ret_3m,
            }
        )

    return pd.DataFrame(results)


def generate_attribution_report(
    result: Any,
    price_data: pd.DataFrame | None = None,
    output_path: Optional[str] = None,
) -> str:
    """生成归因分析报告文本。"""
    trades = getattr(result, "trades", None)
    if trades is None:
        return "No trades found in result."

    attribution = analyze_triggers(trades)
    lines = [attribution.summary()]

    if price_data is not None:
        try:
            timing_df = analyze_trade_timing(trades, price_data)
            if not timing_df.empty:
                lines.append("")
                lines.append("交易时机分析（前 10 行）:")
                lines.append(timing_df.head(10).to_string(index=False))
        except Exception:
            pass

    report = "\n".join(lines)

    if output_path:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(report)

    return report

