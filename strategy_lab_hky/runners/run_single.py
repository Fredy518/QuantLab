"""
单策略回测入口

提供命令行接口和编程接口运行单个策略回测
"""

import sys
import os
from pathlib import Path
from typing import Optional, Dict, Any
import pandas as pd
import numpy as np
from datetime import datetime
import argparse

# 添加项目根目录
ROOT_DIR = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))

from strategy_lab_hky.core.bootstrap import bootstrap_runtime
from strategy_lab_hky.strategies.timing_strategy import (
    TimingStrategy, StrategyConfig, BacktestResult
)
from strategy_lab_hky.components.environments.ev_indicator import *
from strategy_lab_hky.components.conditions.cn_indicator import *
from strategy_lab_hky.components.signals.sg_indicator import *
from strategy_lab_hky.components.signals.sg_composite import *
from strategy_lab_hky.components.stoploss.st_indicator import *
from strategy_lab_hky.components.money_managers.mm_position import *

try:
    from strategy_lab_hky.core.db_kdata_loader import DbKDataLoader
    HAS_DB = True
except ImportError:
    HAS_DB = False


# Apply global config + deterministic seeds once at import time
GLOBAL_CONFIG = bootstrap_runtime()
DEFAULT_DATA_DIR = GLOBAL_CONFIG.get('data_root', 'data')

__all__ = [
    'run_single_backtest',
    'run_erp_strategy',
    'run_ma50_strategy',
    'run_combined_strategy',
    'print_result',
]


def load_price_data(
    ts_code: str = '000300.SH',
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None,
    data_dir: str = DEFAULT_DATA_DIR
) -> pd.DataFrame:
    """
    加载价格数据
    
    优先从数据库加载，否则从 CSV 文件加载
    
    Parameters
    ----------
    ts_code : str
        标的代码
    start_date : str
        开始日期
    end_date : str, optional
        结束日期
    data_dir : str
        数据目录
    
    Returns
    -------
    pd.DataFrame
        价格数据
    """
    if HAS_DB:
        try:
            with DbKDataLoader() as loader:
                return loader.load_index_daily(ts_code, start_date, end_date)
        except Exception as e:
            print(f"Warning: Failed to load from database: {e}")
    
    # 从 CSV 加载
    csv_path = Path(data_dir) / 'index_price.csv'
    if csv_path.exists():
        df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
        df = df[df.index >= start_date]
        if end_date:
            df = df[df.index <= end_date]
        return df
    
    raise FileNotFoundError(f"No price data found for {ts_code}")


def run_single_backtest(
    strategy: TimingStrategy,
    ts_code: str = '000300.SH',
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None,
    initial_capital: float = 1000000.0,
    commission: float = 0.001,
    data_dir: str = DEFAULT_DATA_DIR,
    rebalance_freq: str = 'daily'  # 调仓频率：'daily', 'weekly', 'monthly'
) -> BacktestResult:
    """
    运行单个策略回测
    
    Parameters
    ----------
    strategy : TimingStrategy
        策略实例
    ts_code : str
        标的代码
    start_date : str
        开始日期
    end_date : str, optional
        结束日期
    initial_capital : float
        初始资金
    commission : float
        手续费率
    data_dir : str
        数据目录
    rebalance_freq : str
        调仓频率：'daily'（每日）, 'weekly'（每周五）, 'monthly'（月末）
    
    Returns
    -------
    BacktestResult
        回测结果
    """
    # 加载价格数据
    price_data = load_price_data(ts_code, start_date, end_date, data_dir)
    
    # 运行回测
    result = strategy.run_backtest(
        price_data=price_data,
        start_date=start_date,
        end_date=end_date,
        initial_capital=initial_capital,
        commission=commission,
        rebalance_freq=rebalance_freq
    )
    
    return result


def run_erp_strategy(
    ts_code: str = '000300.SH',
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None,
    buy_threshold: float = 0.03,
    sell_threshold: float = 0.01,
    data_dir: str = DEFAULT_DATA_DIR
) -> BacktestResult:
    """
    运行 ERP 择时策略
    
    Parameters
    ----------
    ts_code : str
        标的代码
    start_date : str
        开始日期
    end_date : str, optional
        结束日期
    buy_threshold : float
        买入阈值
    sell_threshold : float
        卖出阈值
    data_dir : str
        数据目录
    
    Returns
    -------
    BacktestResult
    """
    # 确定 ERP 列名
    index_map = {
        '000300.SH': 'HS300',
        '000905.SH': 'ZZ500',
        '399006.SZ': 'CYB',
    }
    index_name = index_map.get(ts_code, 'HS300')
    
    # 创建信号组件
    signal = SG_ERP(
        indicator_file=f'{data_dir}/monthly/valuation.csv',
        column=f'{index_name}_ERP',
        buy_threshold=buy_threshold,
        sell_threshold=sell_threshold
    )
    
    # 创建策略
    strategy = TimingStrategy(
        name=f'ERP_Strategy_{index_name}',
        signal=signal
    )
    
    return run_single_backtest(
        strategy=strategy,
        ts_code=ts_code,
        start_date=start_date,
        end_date=end_date,
        data_dir=data_dir
    )


def run_ma50_strategy(
    ts_code: str = '000300.SH',
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None,
    buy_threshold: float = 0.15,
    sell_threshold: float = 0.85,
    data_dir: str = DEFAULT_DATA_DIR
) -> BacktestResult:
    """
    运行 MA50 占比择时策略
    
    Parameters
    ----------
    ts_code : str
        标的代码
    start_date : str
        开始日期
    end_date : str, optional
        结束日期
    buy_threshold : float
        买入阈值（低于此值买入）
    sell_threshold : float
        卖出阈值（高于此值卖出）
    data_dir : str
        数据目录
    
    Returns
    -------
    BacktestResult
    """
    # 创建信号组件
    signal = SG_MA50(
        indicator_file=f'{data_dir}/weekly/market_breadth.csv',
        column='Above_MA50_Ratio',
        buy_threshold=buy_threshold,
        sell_threshold=sell_threshold
    )
    
    # 创建策略
    strategy = TimingStrategy(
        name='MA50_Strategy',
        signal=signal
    )
    
    return run_single_backtest(
        strategy=strategy,
        ts_code=ts_code,
        start_date=start_date,
        end_date=end_date,
        data_dir=data_dir
    )


def run_combined_strategy(
    ts_code: str = '000300.SH',
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None,
    data_dir: str = DEFAULT_DATA_DIR
) -> BacktestResult:
    """
    运行 ERP + MA50 组合策略
    
    月度层：ERP 判断市场环境
    周度层：MA50 占比判断系统条件
    入场：ERP 和 MA50 同时满足
    出场：MA50 超过 90% 止盈
    
    Parameters
    ----------
    ts_code : str
        标的代码
    start_date : str
        开始日期
    end_date : str, optional
        结束日期
    data_dir : str
        数据目录
    
    Returns
    -------
    BacktestResult
    """
    index_map = {
        '000300.SH': 'HS300',
        '000905.SH': 'ZZ500',
        '399006.SZ': 'CYB',
    }
    index_name = index_map.get(ts_code, 'HS300')
    
    # 月度层：ERP 环境判定
    environment = EV_ERP(
        indicator_file=f'{data_dir}/monthly/valuation.csv',
        column=f'{index_name}_ERP',
        threshold=0.02
    )
    
    # 周度层：MA50 条件判定
    condition = CN_MA50(
        indicator_file=f'{data_dir}/weekly/market_breadth.csv',
        column='Above_MA50_Ratio',
        low_threshold=0.15,
        high_threshold=0.85
    )
    
    # 信号：ERP + MA50 组合
    sg_erp = SG_ERP(
        indicator_file=f'{data_dir}/monthly/valuation.csv',
        column=f'{index_name}_ERP',
        buy_threshold=0.03,
        sell_threshold=0.01
    )
    sg_ma50 = SG_MA50(
        indicator_file=f'{data_dir}/weekly/market_breadth.csv',
        column='Above_MA50_Ratio',
        buy_threshold=0.20,
        sell_threshold=0.80
    )
    signal = SG_And(sg_erp, sg_ma50)
    
    # 止损：MA50 超过 90%
    stoploss = ST_MA50(
        indicator_file=f'{data_dir}/weekly/market_breadth.csv',
        column='Above_MA50_Ratio',
        threshold=0.90
    )
    
    # 创建策略
    strategy = TimingStrategy(
        name='ERP_MA50_Combined',
        environment=environment,
        condition=condition,
        signal=signal,
        stoploss=stoploss
    )
    
    return run_single_backtest(
        strategy=strategy,
        ts_code=ts_code,
        start_date=start_date,
        end_date=end_date,
        data_dir=data_dir
    )


def print_result(result: BacktestResult, strategy_name: str = 'Strategy'):
    """
    打印回测结果
    
    Parameters
    ----------
    result : BacktestResult
        回测结果
    strategy_name : str
        策略名称
    """
    print(f"\n{'='*60}")
    print(f"策略回测结果: {strategy_name}")
    print(f"{'='*60}")
    
    print(f"\n绩效指标:")
    print(f"  总收益率:     {result.total_return:>10.2f}%")
    print(f"  年化收益率:   {result.annual_return:>10.2f}%")
    print(f"  年化波动率:   {result.volatility:>10.2f}%")
    print(f"  夏普比率:     {result.sharpe_ratio:>10.2f}")
    print(f"  最大回撤:     {result.max_drawdown:>10.2f}%")
    print(f"  胜率:         {result.win_rate:>10.2f}%")
    print(f"  总交易次数:   {result.total_trades:>10d}")
    
    print(f"\n触发来源统计:")
    for trigger, count in result.trigger_counts.items():
        if count > 0:
            print(f"  {trigger}: {count}")
    
    print(f"\n最近 5 笔交易:")
    for trade in result.trades[-5:]:
        print(f"  {trade.date.strftime('%Y-%m-%d')} | {trade.action:4s} | "
              f"价格: {trade.price:>10.2f} | 触发: {trade.trigger}")
    
    # 基准对比
    if result.benchmark is not None and len(result.benchmark) > 0:
        benchmark_return = (result.benchmark.iloc[-1] / result.benchmark.iloc[0] - 1) * 100
        print(f"\n基准收益率:     {benchmark_return:>10.2f}%")
        print(f"超额收益:       {result.total_return - benchmark_return:>10.2f}%")
    
    print(f"\n{'='*60}\n")


def main():
    """命令行入口"""
    parser = argparse.ArgumentParser(description='运行单策略回测')
    parser.add_argument('--strategy', type=str, default='erp',
                       choices=['erp', 'ma50', 'combined'],
                       help='策略类型')
    parser.add_argument('--code', type=str, default='000300.SH',
                       help='标的代码')
    parser.add_argument('--start', type=str, default='2007-01-01',
                       help='开始日期')
    parser.add_argument('--end', type=str, default=None,
                       help='结束日期')
    parser.add_argument('--data-dir', type=str, default=DEFAULT_DATA_DIR,
                       help='数据目录')
    
    args = parser.parse_args()
    
    # 运行策略
    if args.strategy == 'erp':
        result = run_erp_strategy(
            ts_code=args.code,
            start_date=args.start,
            end_date=args.end,
            data_dir=args.data_dir
        )
        print_result(result, 'ERP Strategy')
    
    elif args.strategy == 'ma50':
        result = run_ma50_strategy(
            ts_code=args.code,
            start_date=args.start,
            end_date=args.end,
            data_dir=args.data_dir
        )
        print_result(result, 'MA50 Strategy')
    
    elif args.strategy == 'combined':
        result = run_combined_strategy(
            ts_code=args.code,
            start_date=args.start,
            end_date=args.end,
            data_dir=args.data_dir
        )
        print_result(result, 'ERP + MA50 Combined')


if __name__ == '__main__':
    main()

