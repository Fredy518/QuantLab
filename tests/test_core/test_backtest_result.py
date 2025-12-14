"""
回测结果对象单元测试

测试 BacktestResult 的序列化和保存功能。
"""

import pytest
import pandas as pd
import numpy as np
import json
from pathlib import Path
from datetime import datetime, timedelta
from quantlab.engines.backtest import BacktestResult


@pytest.fixture
def sample_backtest_result(tmp_path):
    """
    创建示例回测结果
    
    包含权益曲线、交易记录、持仓记录、指标和元数据。
    """
    # 创建权益曲线
    dates = pd.date_range(start="2023-01-01", periods=100, freq="D")
    equity_values = np.linspace(1000000, 1200000, 100)
    equity_curve = pd.Series(equity_values, index=dates, name="equity")
    
    # 创建交易记录
    trades = pd.DataFrame({
        "date": dates[::10],
        "symbol": ["000001.SZ"] * 10,
        "side": ["BUY", "SELL"] * 5,
        "price": np.random.uniform(10, 20, 10),
        "quantity": np.random.randint(100, 1000, 10),
        "commission": np.random.uniform(10, 50, 10),
    })
    
    # 创建持仓记录
    positions = pd.DataFrame({
        "date": dates[::10],
        "symbol": ["000001.SZ"] * 10,
        "quantity": np.random.randint(100, 1000, 10),
        "price": np.random.uniform(10, 20, 10),
        "value": np.random.uniform(1000, 20000, 10),
    })
    
    # 创建指标
    metrics = {
        "total_return": 0.2,
        "annual_return": 0.15,
        "sharpe_ratio": 1.5,
        "max_drawdown": -0.05,
        "win_rate": 0.6,
        "profit_factor": 1.8,
    }
    
    # 创建元数据
    run_meta = {
        "run_id": "20240101_120000",
        "engine": "hikyuu",
        "price_source": "hikyuu",
        "start_date": "2023-01-01",
        "end_date": "2023-04-10",
        "initial_capital": 1000000,
    }
    
    result = BacktestResult(
        equity_curve=equity_curve,
        trades=trades,
        positions=positions,
        metrics=metrics,
        logs=["回测开始", "回测完成"],
        output_path=None,
        run_meta=run_meta,
    )
    
    return result, tmp_path


def test_backtest_result_save_creates_directory(sample_backtest_result):
    """
    测试：save() 创建输出目录
    
    验证 save() 方法能够创建不存在的输出目录。
    """
    result, tmp_path = sample_backtest_result
    output_dir = tmp_path / "backtest_output"
    
    # 输出目录不应该存在
    assert not output_dir.exists()
    
    # 调用 save()
    returned_path = result.save(output_dir)
    
    # 输出目录应该被创建
    assert output_dir.exists()
    assert returned_path == output_dir


def test_backtest_result_save_equity_curve(sample_backtest_result):
    """
    测试：save() 保存权益曲线为 CSV
    
    验证权益曲线被正确保存为 CSV 文件。
    """
    result, tmp_path = sample_backtest_result
    output_dir = tmp_path / "backtest_output"
    
    result.save(output_dir)
    
    # 检查文件是否存在
    equity_file = output_dir / "equity_curve.csv"
    assert equity_file.exists()
    
    # 读取并验证内容
    loaded_equity = pd.read_csv(equity_file, index_col=0, parse_dates=True)
    assert len(loaded_equity) == len(result.equity_curve)
    assert loaded_equity.index.name == result.equity_curve.index.name


def test_backtest_result_save_trades(sample_backtest_result):
    """
    测试：save() 保存交易记录为 CSV
    
    验证交易记录被正确保存为 CSV 文件。
    """
    result, tmp_path = sample_backtest_result
    output_dir = tmp_path / "backtest_output"
    
    result.save(output_dir)
    
    # 检查文件是否存在
    trades_file = output_dir / "trades.csv"
    assert trades_file.exists()
    
    # 读取并验证内容
    loaded_trades = pd.read_csv(trades_file)
    assert len(loaded_trades) == len(result.trades)
    assert list(loaded_trades.columns) == list(result.trades.columns)


def test_backtest_result_save_positions(sample_backtest_result):
    """
    测试：save() 保存持仓记录为 CSV
    
    验证持仓记录被正确保存为 CSV 文件。
    """
    result, tmp_path = sample_backtest_result
    output_dir = tmp_path / "backtest_output"
    
    result.save(output_dir)
    
    # 检查文件是否存在
    positions_file = output_dir / "positions.csv"
    assert positions_file.exists()
    
    # 读取并验证内容
    loaded_positions = pd.read_csv(positions_file)
    assert len(loaded_positions) == len(result.positions)
    assert list(loaded_positions.columns) == list(result.positions.columns)


def test_backtest_result_save_metrics_json(sample_backtest_result):
    """
    测试：save() 保存指标为 JSON
    
    验证绩效指标被正确保存为 JSON 文件。
    """
    result, tmp_path = sample_backtest_result
    output_dir = tmp_path / "backtest_output"
    
    result.save(output_dir)
    
    # 检查文件是否存在
    metrics_file = output_dir / "metrics.json"
    assert metrics_file.exists()
    
    # 读取并验证内容
    with open(metrics_file, "r", encoding="utf-8") as f:
        loaded_metrics = json.load(f)
    
    assert loaded_metrics["total_return"] == result.metrics["total_return"]
    assert loaded_metrics["sharpe_ratio"] == result.metrics["sharpe_ratio"]


def test_backtest_result_save_run_meta_json(sample_backtest_result):
    """
    测试：save() 保存运行元数据为 JSON
    
    验证运行元数据被正确保存为 JSON 文件。
    """
    result, tmp_path = sample_backtest_result
    output_dir = tmp_path / "backtest_output"
    
    result.save(output_dir)
    
    # 检查文件是否存在
    meta_file = output_dir / "run_meta.json"
    assert meta_file.exists()
    
    # 读取并验证内容
    with open(meta_file, "r", encoding="utf-8") as f:
        loaded_meta = json.load(f)
    
    assert loaded_meta["run_id"] == result.run_meta["run_id"]
    assert loaded_meta["engine"] == result.run_meta["engine"]


def test_backtest_result_save_all_files(sample_backtest_result):
    """
    测试：save() 保存所有必需的文件
    
    验证 save() 方法生成所有预期的文件。
    """
    result, tmp_path = sample_backtest_result
    output_dir = tmp_path / "backtest_output"
    
    result.save(output_dir)
    
    # 检查所有文件是否存在
    expected_files = [
        "equity_curve.csv",
        "trades.csv",
        "positions.csv",
        "metrics.json",
        "run_meta.json",
    ]
    
    for filename in expected_files:
        file_path = output_dir / filename
        assert file_path.exists(), f"文件 {filename} 不存在"


def test_backtest_result_save_updates_output_path(sample_backtest_result):
    """
    测试：save() 更新 output_path 属性
    
    验证 save() 方法正确更新 output_path 属性。
    """
    result, tmp_path = sample_backtest_result
    output_dir = tmp_path / "backtest_output"
    
    # 初始 output_path 应为 None
    assert result.output_path is None
    
    # 调用 save()
    result.save(output_dir)
    
    # output_path 应该被更新
    assert result.output_path == output_dir


def test_backtest_result_save_with_numpy_types(tmp_path):
    """
    测试：save() 处理 numpy 类型
    
    验证 save() 方法能够正确序列化包含 numpy 类型的指标。
    """
    # 创建包含 numpy 类型的指标
    dates = pd.date_range(start="2023-01-01", periods=10, freq="D")
    equity_curve = pd.Series(np.linspace(1000000, 1100000, 10), index=dates)
    
    metrics = {
        "total_return": np.float64(0.2),
        "sharpe_ratio": np.float32(1.5),
        "win_count": np.int64(50),
        "array_data": np.array([1, 2, 3, 4, 5]),
    }
    
    result = BacktestResult(
        equity_curve=equity_curve,
        trades=pd.DataFrame({"symbol": ["000001.SZ"]}),
        positions=pd.DataFrame({"symbol": ["000001.SZ"]}),
        metrics=metrics,
        logs=[],
        output_path=None,
        run_meta={"engine": "test"},
    )
    
    output_dir = tmp_path / "backtest_output"
    result.save(output_dir)
    
    # 验证 JSON 文件可以被正确读取
    with open(output_dir / "metrics.json", "r", encoding="utf-8") as f:
        loaded_metrics = json.load(f)
    
    # 验证类型转换正确（numpy 类型被转换为 Python 原生类型）
    assert isinstance(loaded_metrics["total_return"], (int, float))
    assert isinstance(loaded_metrics["sharpe_ratio"], (int, float))
    # JSON 中的数字都是 float 或 int，numpy int64 会被转换为 float（JSON 限制）
    assert isinstance(loaded_metrics["win_count"], (int, float))
    assert isinstance(loaded_metrics["array_data"], list)


def test_backtest_result_save_with_datetime_in_meta(tmp_path):
    """
    测试：save() 处理元数据中的 datetime 对象
    
    验证 save() 方法能够正确序列化包含 datetime 的元数据。
    """
    dates = pd.date_range(start="2023-01-01", periods=10, freq="D")
    equity_curve = pd.Series(np.linspace(1000000, 1100000, 10), index=dates)
    
    run_meta = {
        "engine": "test",
        "created_at": datetime.now(),
        "start_date": datetime(2023, 1, 1),
    }
    
    result = BacktestResult(
        equity_curve=equity_curve,
        trades=pd.DataFrame({"symbol": ["000001.SZ"]}),
        positions=pd.DataFrame({"symbol": ["000001.SZ"]}),
        metrics={"total_return": 0.2},
        logs=[],
        output_path=None,
        run_meta=run_meta,
    )
    
    output_dir = tmp_path / "backtest_output"
    result.save(output_dir)
    
    # 验证 JSON 文件可以被正确读取
    with open(output_dir / "run_meta.json", "r", encoding="utf-8") as f:
        loaded_meta = json.load(f)
    
    # datetime 应该被转换为 ISO 格式字符串
    assert isinstance(loaded_meta["created_at"], str)
    assert isinstance(loaded_meta["start_date"], str)
