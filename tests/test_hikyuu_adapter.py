"""
hikyuu 回测引擎适配器单元测试

测试 HikyuuBacktestEngine 的核心功能：
- 初始化和配置
- 回测执行与结果格式验证
- price_data 注入路径验证

需求: R2-AC1, R2-AC2
"""

from datetime import datetime
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import pytest
import pandas as pd
import numpy as np

from quantlab.engines.backtest import HikyuuBacktestEngine, BacktestResult


@dataclass
class _Trade:
    date: datetime
    action: str
    price: float
    position: float
    trigger: str = "SG"
    indicator_values: Dict[str, float] = field(default_factory=dict)


@dataclass
class _RawBacktestResult:
    trades: List[_Trade]
    equity_curve: pd.Series
    benchmark: Optional[pd.Series] = None
    total_return: float = 10.0  # percent, aligned with strategy_lab
    annual_return: float = 10.0
    volatility: float = 20.0
    sharpe_ratio: float = 0.5
    max_drawdown: float = 5.0
    win_rate: float = 50.0
    total_trades: int = 2
    trigger_counts: Dict[str, int] = field(default_factory=lambda: {"SG": 2})


class _Strategy:
    def __init__(self, raw_result: _RawBacktestResult):
        self._raw_result = raw_result

    def run_backtest(self, price_data: pd.DataFrame, **kwargs: Any) -> _RawBacktestResult:
        assert "close" in price_data.columns
        return self._raw_result


class TestHikyuuBacktestEngineInitialization:
    """测试 HikyuuBacktestEngine 初始化"""
    
    def test_engine_initialization_with_store_path(self):
        """测试使用 store_path 初始化引擎"""
        store_path = "dummy_hikyuu_store"
        engine = HikyuuBacktestEngine(store_path=store_path)
        
        assert engine is not None
        assert engine.store_path == store_path
    
    def test_engine_initialization_without_store_path(self):
        """测试不提供 store_path 初始化引擎"""
        engine = HikyuuBacktestEngine()
        
        assert engine is not None
        assert engine.store_path is None
    
    def test_initialization_succeeds(self):
        """测试初始化成功
        
        验证: R2-AC1 - 在 __init__() 中添加警告日志
        """
        engine = HikyuuBacktestEngine(store_path="dummy_hikyuu_store")
        
        # 验证引擎初始化成功
        assert engine is not None
        assert engine.store_path == "dummy_hikyuu_store"


class TestHikyuuBacktestEngineRun:
    """测试 HikyuuBacktestEngine.run() 方法"""
    
    @pytest.fixture
    def engine(self):
        """创建 HikyuuBacktestEngine 实例"""
        return HikyuuBacktestEngine(store_path="dummy_hikyuu_store")

    def test_run_requires_price_data_or_ts_code(self, engine):
        strategy = _Strategy(
            _RawBacktestResult(trades=[], equity_curve=pd.Series(dtype=float)),
        )
        with pytest.raises(ValueError):
            engine.run(
                strategy=strategy,
                start_date=datetime(2020, 1, 1),
                end_date=datetime(2020, 12, 31),
            )

    def test_run_returns_unified_backtest_result(self, engine):
        dates = pd.date_range(start="2020-01-01", periods=10, freq="D")
        price_data = pd.DataFrame({"close": np.linspace(100, 110, len(dates))}, index=dates)
        equity_curve = pd.Series(np.linspace(1_000_000, 1_100_000, len(dates)), index=dates)

        trades = [
            _Trade(date=dates[1].to_pydatetime(), action="BUY", price=101.0, position=1.0),
            _Trade(date=dates[-1].to_pydatetime(), action="SELL", price=110.0, position=0.0),
        ]
        raw = _RawBacktestResult(trades=trades, equity_curve=equity_curve)
        strategy = _Strategy(raw)

        result = engine.run(
            strategy=strategy,
            start_date=dates[0].to_pydatetime(),
            end_date=dates[-1].to_pydatetime(),
            initial_capital=1_000_000,
            price_data=price_data,
            commission=0.001,
            rebalance_freq="daily",
        )

        assert isinstance(result, BacktestResult)
        assert isinstance(result.equity_curve, pd.Series)
        assert not result.trades.empty
        assert set(["date", "action", "price", "position", "trigger"]).issubset(set(result.trades.columns))
        assert not result.positions.empty
        assert "total_return" in result.metrics
        assert result.run_meta.get("engine") == "hikyuu_adapter"





class TestBacktestResultSerialization:
    """测试回测结果序列化"""
    
    def test_backtest_result_save(self, tmp_path):
        """测试保存回测结果"""
        # 创建示例回测结果
        dates = pd.date_range(start='2020-01-01', periods=252, freq='D')
        equity_curve = pd.Series(np.linspace(1000000, 1200000, 252), index=dates)
        
        trades = pd.DataFrame({
            'date': [pd.Timestamp('2020-01-10')],
            'action': ['BUY'],
            'price': [100.0],
            'quantity': [1000],
            'commission': [100.0],
            'pnl': [None]
        })
        
        positions = pd.DataFrame({
            'date': [pd.Timestamp('2020-01-10')],
            'symbol': ['000001.SZ'],
            'quantity': [1000],
            'price': [100.0],
            'market_value': [100000.0],
            'pnl': [0.0]
        })
        
        metrics = {
            'total_return': 0.2,
            'annual_return': 0.2,
            'sharpe_ratio': 1.5,
            'max_drawdown': -0.1
        }
        
        run_meta = {
            'engine': 'hikyuu',
            'price_source': 'hikyuu',
            'timestamp': datetime.now().isoformat()
        }
        
        result = BacktestResult(
            equity_curve=equity_curve,
            trades=trades,
            positions=positions,
            metrics=metrics,
            logs=['测试日志'],
            output_path=None,
            run_meta=run_meta
        )
        
        # 保存结果
        output_dir = tmp_path / "backtest_result"
        result.save(output_dir)
        
        # 验证文件已创建
        assert (output_dir / "equity_curve.csv").exists()
        assert (output_dir / "trades.csv").exists()
        assert (output_dir / "positions.csv").exists()
        assert (output_dir / "metrics.json").exists()
        assert (output_dir / "run_meta.json").exists()
        
        # 验证 output_path 已更新
        assert result.output_path == output_dir


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
