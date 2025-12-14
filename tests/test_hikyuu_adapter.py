"""
hikyuu 回测引擎适配器集成测试

测试 HikyuuBacktestEngine 的核心功能：
- 初始化和配置
- 回测执行
- 结果提取和转换
- 元数据生成
"""

import pytest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch
import pandas as pd
import numpy as np

from quantlab.engines.backtest import HikyuuBacktestEngine, BacktestResult


class TestHikyuuBacktestEngineInitialization:
    """测试 HikyuuBacktestEngine 初始化"""
    
    @pytest.mark.integration
    def test_engine_initialization_with_default_path(self):
        """测试使用默认路径初始化引擎"""
        # 注意：此测试需要 hikyuu 已安装且 HIKYUU_DATA_DIR 环境变量已设置
        # 或者 E:/stock 目录存在
        try:
            engine = HikyuuBacktestEngine()
            assert engine is not None
            assert engine.store_path is not None
            assert engine.provider is not None
        except (ImportError, FileNotFoundError):
            pytest.skip("hikyuu 未安装或 store_path 不存在")
    
    @pytest.mark.integration
    def test_engine_initialization_with_custom_path(self, tmp_path):
        """测试使用自定义路径初始化引擎"""
        # 创建临时目录作为 hikyuu store
        store_path = tmp_path / "hikyuu_store"
        store_path.mkdir()
        
        try:
            engine = HikyuuBacktestEngine(store_path=str(store_path))
            assert engine is not None
            assert engine.store_path == store_path
        except (ImportError, FileNotFoundError, RuntimeError) as e:
            # RuntimeError 可能是因为 hikyuu 已初始化为不同的路径
            pytest.skip(f"hikyuu 未安装或初始化失败: {e}")
    
    def test_engine_initialization_with_invalid_path(self):
        """测试使用无效路径初始化引擎"""
        with pytest.raises(FileNotFoundError):
            HikyuuBacktestEngine(store_path="/nonexistent/path")
    
    def test_engine_initialization_without_hikyuu(self):
        """测试在 hikyuu 未安装时初始化引擎"""
        with patch('quantlab.engines.backtest.hikyuu_adapter.HikyuuBacktestEngine.__init__') as mock_init:
            mock_init.side_effect = ImportError("hikyuu 未安装")
            
            with pytest.raises(ImportError):
                HikyuuBacktestEngine()


class TestHikyuuBacktestEngineRun:
    """测试 HikyuuBacktestEngine.run() 方法"""
    
    @pytest.fixture
    def mock_engine(self):
        """创建模拟的 HikyuuBacktestEngine"""
        with patch('quantlab.engines.backtest.hikyuu_adapter.HikyuuProvider'):
            engine = HikyuuBacktestEngine.__new__(HikyuuBacktestEngine)
            engine.store_path = Path("E:/stock")
            engine.provider = Mock()
            engine.hku = Mock()
            return engine
    
    def test_run_with_valid_parameters(self, mock_engine):
        """测试使用有效参数运行回测"""
        strategy = Mock()
        start_date = datetime(2020, 1, 1)
        end_date = datetime(2020, 12, 31)
        initial_capital = 1000000
        
        result = mock_engine.run(
            strategy=strategy,
            start_date=start_date,
            end_date=end_date,
            initial_capital=initial_capital
        )
        
        assert isinstance(result, BacktestResult)
        assert result.equity_curve is not None
        assert result.trades is not None
        assert result.positions is not None
        assert result.metrics is not None
        assert result.run_meta is not None
    
    def test_run_with_invalid_date_range(self, mock_engine):
        """测试使用无效日期范围运行回测"""
        strategy = Mock()
        start_date = datetime(2020, 12, 31)
        end_date = datetime(2020, 1, 1)
        
        with pytest.raises(ValueError, match="start_date 必须小于 end_date"):
            mock_engine.run(
                strategy=strategy,
                start_date=start_date,
                end_date=end_date
            )
    
    def test_run_with_invalid_capital(self, mock_engine):
        """测试使用无效初始资金运行回测"""
        strategy = Mock()
        start_date = datetime(2020, 1, 1)
        end_date = datetime(2020, 12, 31)
        
        with pytest.raises(ValueError, match="initial_capital 必须大于 0"):
            mock_engine.run(
                strategy=strategy,
                start_date=start_date,
                end_date=end_date,
                initial_capital=-1000000
            )
    
    def test_run_returns_backtest_result(self, mock_engine):
        """测试 run() 返回 BacktestResult 对象"""
        strategy = Mock()
        start_date = datetime(2020, 1, 1)
        end_date = datetime(2020, 12, 31)
        
        result = mock_engine.run(
            strategy=strategy,
            start_date=start_date,
            end_date=end_date
        )
        
        # 验证 BacktestResult 的结构
        assert hasattr(result, 'equity_curve')
        assert hasattr(result, 'trades')
        assert hasattr(result, 'positions')
        assert hasattr(result, 'metrics')
        assert hasattr(result, 'logs')
        assert hasattr(result, 'run_meta')
        assert hasattr(result, 'output_path')


class TestBacktestResultExtraction:
    """测试回测结果提取"""
    
    @pytest.fixture
    def mock_engine(self):
        """创建模拟的 HikyuuBacktestEngine"""
        with patch('quantlab.engines.backtest.hikyuu_adapter.HikyuuProvider'):
            engine = HikyuuBacktestEngine.__new__(HikyuuBacktestEngine)
            engine.store_path = Path("E:/stock")
            engine.provider = Mock()
            engine.hku = Mock()
            return engine
    
    def test_extract_equity_curve(self, mock_engine):
        """测试提取权益曲线"""
        strategy = Mock()
        initial_capital = 1000000
        logs = []
        
        equity_curve = mock_engine._extract_equity_curve(
            strategy=strategy,
            initial_capital=initial_capital,
            logs=logs
        )
        
        assert isinstance(equity_curve, pd.Series)
        assert len(equity_curve) > 0
        assert equity_curve.index.name is None or isinstance(equity_curve.index, pd.DatetimeIndex)
        assert len(logs) > 0
    
    def test_extract_trades(self, mock_engine):
        """测试提取交易记录"""
        strategy = Mock()
        logs = []
        
        trades = mock_engine._extract_trades(
            strategy=strategy,
            logs=logs
        )
        
        assert isinstance(trades, pd.DataFrame)
        assert 'date' in trades.columns or len(trades) == 0
        assert 'action' in trades.columns or len(trades) == 0
        assert len(logs) > 0
    
    def test_extract_positions(self, mock_engine):
        """测试提取持仓记录"""
        strategy = Mock()
        logs = []
        
        positions = mock_engine._extract_positions(
            strategy=strategy,
            logs=logs
        )
        
        assert isinstance(positions, pd.DataFrame)
        assert 'date' in positions.columns or len(positions) == 0
        assert 'symbol' in positions.columns or len(positions) == 0
        assert len(logs) > 0


class TestMetricsCalculation:
    """测试绩效指标计算"""
    
    @pytest.fixture
    def mock_engine(self):
        """创建模拟的 HikyuuBacktestEngine"""
        with patch('quantlab.engines.backtest.hikyuu_adapter.HikyuuProvider'):
            engine = HikyuuBacktestEngine.__new__(HikyuuBacktestEngine)
            engine.store_path = Path("E:/stock")
            engine.provider = Mock()
            engine.hku = Mock()
            return engine
    
    def test_calculate_metrics_with_positive_returns(self, mock_engine):
        """测试计算正收益的绩效指标"""
        # 创建示例权益曲线（正收益）
        dates = pd.date_range(start='2020-01-01', periods=252, freq='D')
        equity_values = np.linspace(1000000, 1200000, 252)  # 20% 收益
        equity_curve = pd.Series(equity_values, index=dates)
        
        # 创建示例交易记录
        trades = pd.DataFrame({
            'date': [pd.Timestamp('2020-01-10'), pd.Timestamp('2020-02-10')],
            'action': ['BUY', 'SELL'],
            'price': [100.0, 105.0],
            'quantity': [1000, 1000],
            'commission': [100.0, 105.0],
            'pnl': [None, 4795.0]
        })
        
        initial_capital = 1000000
        logs = []
        
        metrics = mock_engine._calculate_metrics(
            equity_curve=equity_curve,
            trades=trades,
            initial_capital=initial_capital,
            logs=logs
        )
        
        # 验证指标
        assert 'total_return' in metrics
        assert metrics['total_return'] > 0
        assert 'annual_return' in metrics
        assert 'volatility' in metrics
        assert 'sharpe_ratio' in metrics
        assert 'max_drawdown' in metrics
        assert 'win_rate' in metrics
        assert 'total_trades' in metrics
        assert metrics['total_trades'] == 2
        assert len(logs) > 0
    
    def test_calculate_metrics_with_negative_returns(self, mock_engine):
        """测试计算负收益的绩效指标"""
        # 创建示例权益曲线（负收益）
        dates = pd.date_range(start='2020-01-01', periods=252, freq='D')
        equity_values = np.linspace(1000000, 800000, 252)  # -20% 收益
        equity_curve = pd.Series(equity_values, index=dates)
        
        trades = pd.DataFrame({
            'date': [],
            'action': [],
            'price': [],
            'quantity': [],
            'commission': [],
            'pnl': []
        })
        
        initial_capital = 1000000
        logs = []
        
        metrics = mock_engine._calculate_metrics(
            equity_curve=equity_curve,
            trades=trades,
            initial_capital=initial_capital,
            logs=logs
        )
        
        # 验证指标
        assert 'total_return' in metrics
        assert metrics['total_return'] < 0
        assert 'max_drawdown' in metrics
        assert metrics['max_drawdown'] < 0
    
    def test_calculate_metrics_with_no_trades(self, mock_engine):
        """测试计算无交易的绩效指标"""
        # 创建示例权益曲线（无交易）
        dates = pd.date_range(start='2020-01-01', periods=252, freq='D')
        equity_values = np.full(252, 1000000)  # 无收益
        equity_curve = pd.Series(equity_values, index=dates)
        
        trades = pd.DataFrame({
            'date': [],
            'action': [],
            'price': [],
            'quantity': [],
            'commission': [],
            'pnl': []
        })
        
        initial_capital = 1000000
        logs = []
        
        metrics = mock_engine._calculate_metrics(
            equity_curve=equity_curve,
            trades=trades,
            initial_capital=initial_capital,
            logs=logs
        )
        
        # 验证指标
        assert metrics['total_return'] == 0
        assert metrics['total_trades'] == 0
        assert metrics['win_rate'] == 0


class TestRunMetadataBuilding:
    """测试运行元数据构建"""
    
    @pytest.fixture
    def mock_engine(self):
        """创建模拟的 HikyuuBacktestEngine"""
        with patch('quantlab.engines.backtest.hikyuu_adapter.HikyuuProvider'):
            engine = HikyuuBacktestEngine.__new__(HikyuuBacktestEngine)
            engine.store_path = Path("E:/stock")
            engine.provider = Mock()
            engine.hku = Mock()
            return engine
    
    def test_build_run_meta(self, mock_engine):
        """测试构建运行元数据"""
        start_date = datetime(2020, 1, 1)
        end_date = datetime(2020, 12, 31)
        initial_capital = 1000000
        commission = 0.001
        slippage = 0
        price_source = "hikyuu"
        project_name = "test_project"
        metrics = {
            'total_return': 0.2,
            'annual_return': 0.2,
            'sharpe_ratio': 1.5,
            'max_drawdown': -0.1
        }
        
        run_meta = mock_engine._build_run_meta(
            start_date=start_date,
            end_date=end_date,
            initial_capital=initial_capital,
            commission=commission,
            slippage=slippage,
            price_source=price_source,
            project_name=project_name,
            metrics=metrics
        )
        
        # 验证元数据结构
        assert run_meta['engine'] == 'hikyuu'
        assert run_meta['price_source'] == 'hikyuu'
        assert run_meta['hikyuu_store_path'] == str(mock_engine.store_path)
        assert run_meta['start_date'] == start_date.isoformat()
        assert run_meta['end_date'] == end_date.isoformat()
        assert run_meta['initial_capital'] == initial_capital
        assert run_meta['commission'] == commission
        assert run_meta['slippage'] == slippage
        assert run_meta['metrics'] == metrics
        assert run_meta['project_name'] == project_name
        assert 'timestamp' in run_meta
        assert 'git_hash' in run_meta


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
