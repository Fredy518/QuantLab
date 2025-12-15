"""
经济指标计算模块（稳定内核）

提供统一的经济指标计算接口，包括：
- 年化收益率
- 夏普比率
- 最大回撤
- 卡尔玛比率
- 索提诺比率
- 信息比率
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Union, List

import numpy as np
import pandas as pd

__all__ = [
    "EconomicMetrics",
    "EconomicMetricsCalculator",
    "calculate_annualized_return",
    "calculate_sharpe_ratio",
    "calculate_max_drawdown",
    "calculate_sortino_ratio",
    "calculate_calmar_ratio",
    "calculate_information_ratio",
]


@dataclass
class EconomicMetrics:
    """经济指标结果"""

    annualized_return: float  # 年化收益率
    annualized_volatility: float  # 年化波动率
    sharpe_ratio: float  # 夏普比率
    sortino_ratio: float  # 索提诺比率
    max_drawdown: float  # 最大回撤
    max_drawdown_duration: int  # 最大回撤持续天数
    calmar_ratio: float  # 卡尔玛比率
    total_return: float  # 总收益率
    win_rate: Optional[float] = None  # 胜率（如有交易记录）
    profit_factor: Optional[float] = None  # 盈亏比（如有交易记录）

    def to_dict(self) -> dict:
        """转换为字典（便于展示/序列化）"""
        return {
            "年化收益率 (%)": self.annualized_return * 100,
            "年化波动率 (%)": self.annualized_volatility * 100,
            "夏普比率": self.sharpe_ratio,
            "索提诺比率": self.sortino_ratio,
            "最大回撤 (%)": self.max_drawdown * 100,
            "最大回撤持续天数": self.max_drawdown_duration,
            "卡尔玛比率": self.calmar_ratio,
            "总收益率 (%)": self.total_return * 100,
            "胜率 (%)": self.win_rate * 100 if self.win_rate is not None else None,
            "盈亏比": self.profit_factor,
        }


def calculate_annualized_return(
    returns: Union[pd.Series, np.ndarray],
    periods_per_year: int = 252,
) -> float:
    """计算年化收益率。"""
    if isinstance(returns, np.ndarray):
        returns = pd.Series(returns)

    if returns.empty or len(returns) < 2:
        return 0.0

    cumulative_return = (1 + returns).prod() - 1

    n_periods = len(returns)
    years = n_periods / periods_per_year
    if years <= 0:
        return 0.0

    annualized = (1 + cumulative_return) ** (1 / years) - 1
    return float(annualized)


def calculate_sharpe_ratio(
    returns: Union[pd.Series, np.ndarray],
    risk_free_rate: float = 0.02,
    periods_per_year: int = 252,
) -> float:
    """计算夏普比率。"""
    if isinstance(returns, np.ndarray):
        returns = pd.Series(returns)

    if returns.empty or len(returns) < 2:
        return 0.0

    ann_return = calculate_annualized_return(returns, periods_per_year)
    ann_volatility = returns.std() * np.sqrt(periods_per_year)

    if ann_volatility == 0:
        return 0.0

    sharpe = (ann_return - risk_free_rate) / ann_volatility
    return float(sharpe)


def calculate_max_drawdown(equity_curve: Union[pd.Series, np.ndarray]) -> tuple[float, int]:
    """计算最大回撤及持续时间。"""
    if isinstance(equity_curve, np.ndarray):
        equity_curve = pd.Series(equity_curve)

    if equity_curve.empty or len(equity_curve) < 2:
        return 0.0, 0

    cummax = equity_curve.cummax()
    drawdown = (equity_curve - cummax) / cummax
    max_dd = abs(drawdown.min())

    in_drawdown = drawdown < 0
    max_duration = 0
    if in_drawdown.any():
        current_duration = 0
        for is_dd in in_drawdown:
            if is_dd:
                current_duration += 1
                max_duration = max(max_duration, current_duration)
            else:
                current_duration = 0

    return float(max_dd), int(max_duration)


def calculate_sortino_ratio(
    returns: Union[pd.Series, np.ndarray],
    risk_free_rate: float = 0.02,
    periods_per_year: int = 252,
) -> float:
    """计算索提诺比率（只考虑下行波动）。"""
    if isinstance(returns, np.ndarray):
        returns = pd.Series(returns)

    if returns.empty or len(returns) < 2:
        return 0.0

    ann_return = calculate_annualized_return(returns, periods_per_year)

    downside_returns = returns[returns < 0]
    if len(downside_returns) == 0:
        return float("inf") if ann_return > risk_free_rate else 0.0

    downside_volatility = downside_returns.std() * np.sqrt(periods_per_year)
    if downside_volatility == 0:
        return 0.0

    sortino = (ann_return - risk_free_rate) / downside_volatility
    return float(sortino)


def calculate_calmar_ratio(
    returns: Union[pd.Series, np.ndarray],
    equity_curve: Optional[Union[pd.Series, np.ndarray]] = None,
    periods_per_year: int = 252,
) -> float:
    """计算卡尔玛比率（年化收益 / 最大回撤）。"""
    if isinstance(returns, np.ndarray):
        returns = pd.Series(returns)

    if returns.empty or len(returns) < 2:
        return 0.0

    ann_return = calculate_annualized_return(returns, periods_per_year)

    if equity_curve is None:
        equity_curve = (1 + returns).cumprod()

    max_dd, _ = calculate_max_drawdown(equity_curve)
    if max_dd == 0:
        return 0.0

    calmar = ann_return / max_dd
    return float(calmar)


def calculate_information_ratio(
    returns: Union[pd.Series, np.ndarray],
    benchmark_returns: Union[pd.Series, np.ndarray],
    periods_per_year: int = 252,
) -> float:
    """计算信息比率（超额收益 / 跟踪误差）。"""
    if isinstance(returns, np.ndarray):
        returns = pd.Series(returns)
    if isinstance(benchmark_returns, np.ndarray):
        benchmark_returns = pd.Series(benchmark_returns)

    aligned = pd.DataFrame({"strategy": returns, "benchmark": benchmark_returns}).dropna()
    if aligned.empty or len(aligned) < 2:
        return 0.0

    excess_returns = aligned["strategy"] - aligned["benchmark"]
    ann_excess = calculate_annualized_return(excess_returns, periods_per_year)
    tracking_error = excess_returns.std() * np.sqrt(periods_per_year)

    if tracking_error == 0:
        return 0.0

    ir = ann_excess / tracking_error
    return float(ir)


class EconomicMetricsCalculator:
    """经济指标计算器：给定 returns/equity_curve 计算统一指标集。"""

    def __init__(
        self,
        returns: Optional[Union[pd.Series, np.ndarray]] = None,
        equity_curve: Optional[Union[pd.Series, np.ndarray]] = None,
        risk_free_rate: float = 0.02,
        periods_per_year: int = 252,
    ):
        self.risk_free_rate = risk_free_rate
        self.periods_per_year = periods_per_year

        if returns is not None:
            self.returns = pd.Series(returns) if isinstance(returns, np.ndarray) else returns
        else:
            self.returns = None

        if equity_curve is not None:
            self.equity_curve = (
                pd.Series(equity_curve) if isinstance(equity_curve, np.ndarray) else equity_curve
            )
        else:
            self.equity_curve = None

        if self.returns is None and self.equity_curve is not None:
            self.returns = self.equity_curve.pct_change().dropna()

        if self.equity_curve is None and self.returns is not None:
            self.equity_curve = (1 + self.returns).cumprod()

    def compute_annualized_return(self) -> float:
        if self.returns is None or self.returns.empty:
            return 0.0
        return calculate_annualized_return(self.returns, self.periods_per_year)

    def compute_annualized_volatility(self) -> float:
        if self.returns is None or self.returns.empty:
            return 0.0
        return float(self.returns.std() * np.sqrt(self.periods_per_year))

    def compute_sharpe_ratio(self) -> float:
        if self.returns is None or self.returns.empty:
            return 0.0
        return calculate_sharpe_ratio(self.returns, self.risk_free_rate, self.periods_per_year)

    def compute_sortino_ratio(self) -> float:
        if self.returns is None or self.returns.empty:
            return 0.0
        return calculate_sortino_ratio(self.returns, self.risk_free_rate, self.periods_per_year)

    def compute_max_drawdown(self) -> tuple[float, int]:
        if self.equity_curve is None or self.equity_curve.empty:
            return 0.0, 0
        return calculate_max_drawdown(self.equity_curve)

    def compute_calmar_ratio(self) -> float:
        if self.returns is None or self.returns.empty:
            return 0.0
        return calculate_calmar_ratio(self.returns, self.equity_curve, self.periods_per_year)

    def compute_total_return(self) -> float:
        if self.equity_curve is None or self.equity_curve.empty:
            return 0.0
        return float(self.equity_curve.iloc[-1] / self.equity_curve.iloc[0] - 1)

    def compute_all(self) -> EconomicMetrics:
        max_dd, max_dd_duration = self.compute_max_drawdown()
        return EconomicMetrics(
            annualized_return=self.compute_annualized_return(),
            annualized_volatility=self.compute_annualized_volatility(),
            sharpe_ratio=self.compute_sharpe_ratio(),
            sortino_ratio=self.compute_sortino_ratio(),
            max_drawdown=max_dd,
            max_drawdown_duration=max_dd_duration,
            calmar_ratio=self.compute_calmar_ratio(),
            total_return=self.compute_total_return(),
        )

    @classmethod
    def from_equity_curve(
        cls,
        equity_curve: Union[pd.Series, np.ndarray],
        risk_free_rate: float = 0.02,
        periods_per_year: int = 252,
    ) -> "EconomicMetricsCalculator":
        return cls(equity_curve=equity_curve, risk_free_rate=risk_free_rate, periods_per_year=periods_per_year)

    @classmethod
    def from_returns(
        cls,
        returns: Union[pd.Series, np.ndarray],
        risk_free_rate: float = 0.02,
        periods_per_year: int = 252,
    ) -> "EconomicMetricsCalculator":
        return cls(returns=returns, risk_free_rate=risk_free_rate, periods_per_year=periods_per_year)

    @classmethod
    def compare_strategies(
        cls,
        returns_list: List[Union[pd.Series, np.ndarray]],
        names: Optional[List[str]] = None,
        risk_free_rate: float = 0.02,
        periods_per_year: int = 252,
    ) -> pd.DataFrame:
        if names is None:
            names = [f"strategy_{i}" for i in range(len(returns_list))]

        rows = []
        for name, returns in zip(names, returns_list):
            calculator = cls(returns=returns, risk_free_rate=risk_free_rate, periods_per_year=periods_per_year)
            metrics = calculator.compute_all()
            row = metrics.to_dict()
            row["name"] = name
            rows.append(row)

        return pd.DataFrame(rows).set_index("name")
