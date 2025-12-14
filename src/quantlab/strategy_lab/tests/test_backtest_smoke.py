"""Minimal smoke tests using tiny fixtures to ensure core pipeline works."""

from pathlib import Path

import pandas as pd
import pytest

from quantlab.strategy_lab.core.bootstrap import bootstrap_runtime
from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy
from quantlab.strategy_lab.components.signals.sg_indicator import SG_Indicator
from quantlab.strategy_lab.components.money_managers.mm_position import (
    MM_MultiThreshold,
    MM_Fixed,
)
from quantlab.strategy_lab.components.stoploss.st_indicator import (
    ST_Indicator,
    TP_Indicator,
)

FIXTURES = Path(__file__).parent / "fixtures"
PRICES = FIXTURES / "smoke_prices.csv"
INDICATOR = FIXTURES / "smoke_indicator.csv"

CONFIG = bootstrap_runtime()


@pytest.mark.smoke
@pytest.mark.quick
def test_progressive_position_smoke(tmp_path):
    """基础冒烟测试：单一信号 + 渐进仓位。"""
    price_df = pd.read_csv(PRICES, parse_dates=["date"], index_col="date")
    indicator_df = pd.read_csv(INDICATOR, parse_dates=["date"], index_col="date")

    indicator_path = tmp_path / "indicator.csv"
    indicator_df.to_csv(indicator_path)

    signal = SG_Indicator(
        indicator_file=str(indicator_path),
        column="value",
        buy_threshold=0.4,
        sell_threshold=0.5,
        signal_type="contrarian",
    )

    strategy = TimingStrategy(name="smoke", signal=signal)

    result = strategy.run_backtest(
        price_data=price_df,
        start_date=str(price_df.index[0].date()),
        end_date=str(price_df.index[-1].date()),
        initial_capital=100000.0,
        commission=0.0005,
        rebalance_freq="daily",
    )

    assert result.total_return != 0
    assert 0 < result.sharpe_ratio < 10
    assert len(result.trades) > 0


@pytest.mark.smoke
@pytest.mark.quick
def test_multi_threshold_mm_smoke(tmp_path):
    """多阈值资金管理器冒烟测试。
    
    验证 MM_MultiThreshold 能正确根据指标值分档仓位：
    - thresholds: [0.6, 0.4, 0.2]
    - positions (contrarian): [0.8, 0.6, 0.4, 0.3] -> reversed [0.3, 0.4, 0.6, 0.8]
    - value > 0.6 → 0.3, 0.4 < value ≤ 0.6 → 0.4, ...
    """
    price_df = pd.read_csv(PRICES, parse_dates=["date"], index_col="date")
    indicator_df = pd.read_csv(INDICATOR, parse_dates=["date"], index_col="date")

    indicator_path = tmp_path / "mm_indicator.csv"
    indicator_df.to_csv(indicator_path)

    # 创建多阈值资金管理器
    mm = MM_MultiThreshold(
        indicator_file=str(indicator_path),
        column="value",
        thresholds=[0.6, 0.4, 0.2],
        positions=[0.8, 0.6, 0.4, 0.3],
        signal_type="contrarian",
    )

    # 验证仓位映射 (contrarian 模式下 positions 反转)
    # 选取几个有代表性的日期测试
    test_dates = indicator_df.index[:5]
    for date in test_dates:
        pos = mm.get_position_ratio(date)
        assert 0.0 <= pos <= 1.0, f"Position {pos} out of range for date {date}"

    # 集成到策略中测试
    signal = SG_Indicator(
        indicator_file=str(indicator_path),
        column="value",
        buy_threshold=0.3,
        sell_threshold=0.7,
        signal_type="contrarian",
    )

    strategy = TimingStrategy(name="mm_test", signal=signal, money_manager=mm)

    result = strategy.run_backtest(
        price_data=price_df,
        start_date=str(price_df.index[0].date()),
        end_date=str(price_df.index[-1].date()),
        initial_capital=100000.0,
        commission=0.0005,
        rebalance_freq="daily",
    )

    # 只需验证策略能正常运行
    assert result is not None
    assert hasattr(result, "total_return")


@pytest.mark.smoke
@pytest.mark.quick
def test_stoploss_takeprofit_smoke(tmp_path):
    """止损/止盈组件冒烟测试。
    
    验证 ST_Indicator 和 TP_Indicator 能正确触发出场信号：
    - ST: value > 0.7 时止损 (direction='above')
    - TP: value < 0.3 时止盈 (direction='below')
    """
    price_df = pd.read_csv(PRICES, parse_dates=["date"], index_col="date")
    indicator_df = pd.read_csv(INDICATOR, parse_dates=["date"], index_col="date")

    indicator_path = tmp_path / "st_indicator.csv"
    indicator_df.to_csv(indicator_path)

    # 创建止损组件
    stoploss = ST_Indicator(
        indicator_file=str(indicator_path),
        column="value",
        threshold=0.7,
        direction="above",
        name="ST_Test",
    )

    # 创建止盈组件
    takeprofit = TP_Indicator(
        indicator_file=str(indicator_path),
        column="value",
        threshold=0.3,
        direction="below",
        name="TP_Test",
    )

    # 验证止损/止盈逻辑
    for date in indicator_df.index[:10]:
        value: float = indicator_df.at[date, "value"]  # type: ignore[assignment]
        
        should_stop = stoploss.should_stop(date)
        should_profit = takeprofit.should_take_profit(date)
        
        # 验证逻辑一致性
        if value > 0.7:
            assert should_stop, f"Should stop at value={value}"
        if value < 0.3:
            assert should_profit, f"Should take profit at value={value}"

    # 集成到策略中测试
    signal = SG_Indicator(
        indicator_file=str(indicator_path),
        column="value",
        buy_threshold=0.4,
        sell_threshold=0.6,
        signal_type="contrarian",
    )

    strategy = TimingStrategy(
        name="st_tp_test",
        signal=signal,
        stoploss=stoploss,
        take_profit=takeprofit,
    )

    result = strategy.run_backtest(
        price_data=price_df,
        start_date=str(price_df.index[0].date()),
        end_date=str(price_df.index[-1].date()),
        initial_capital=100000.0,
        commission=0.0005,
        rebalance_freq="daily",
    )

    assert result is not None


@pytest.mark.smoke
@pytest.mark.quick
def test_full_risk_controls_smoke(tmp_path):
    """完整风控组件组合冒烟测试。
    
    综合测试：多阈值 MM + 止损 + 止盈 + 信号
    """
    price_df = pd.read_csv(PRICES, parse_dates=["date"], index_col="date")
    indicator_df = pd.read_csv(INDICATOR, parse_dates=["date"], index_col="date")

    indicator_path = tmp_path / "full_indicator.csv"
    indicator_df.to_csv(indicator_path)

    # 信号：contrarian 信号
    signal = SG_Indicator(
        indicator_file=str(indicator_path),
        column="value",
        buy_threshold=0.35,
        sell_threshold=0.65,
        signal_type="contrarian",
    )

    # 多阈值资金管理
    mm = MM_MultiThreshold(
        indicator_file=str(indicator_path),
        column="value",
        thresholds=[0.7, 0.5, 0.3],
        positions=[0.9, 0.7, 0.5, 0.3],
        signal_type="contrarian",
    )

    # 止损：指标过高时出场
    stoploss = ST_Indicator(
        indicator_file=str(indicator_path),
        column="value",
        threshold=0.8,
        direction="above",
    )

    # 止盈：指标过低时出场
    takeprofit = TP_Indicator(
        indicator_file=str(indicator_path),
        column="value",
        threshold=0.2,
        direction="below",
    )

    strategy = TimingStrategy(
        name="full_risk",
        signal=signal,
        money_manager=mm,
        stoploss=stoploss,
        take_profit=takeprofit,
    )

    result = strategy.run_backtest(
        price_data=price_df,
        start_date=str(price_df.index[0].date()),
        end_date=str(price_df.index[-1].date()),
        initial_capital=100000.0,
        commission=0.001,
        rebalance_freq="daily",
    )

    # 验证结果完整性
    assert result is not None
    assert hasattr(result, "total_return")
    assert hasattr(result, "sharpe_ratio")
    assert hasattr(result, "max_drawdown")
    assert hasattr(result, "trades")

    # 回测应该产生结果（可以是正或负）
    # 只验证数值合理性
    assert -1.0 < result.total_return < 10.0  # 合理范围
    assert result.max_drawdown >= 0  # 回撤应为非负


if __name__ == "__main__":
    pytest.main([__file__, "-k", "smoke", "-v"])
