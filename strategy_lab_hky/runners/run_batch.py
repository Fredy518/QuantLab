"""
批量回测

支持批量运行多个策略、多个参数组合
"""

import sys
import os
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
import pandas as pd
import numpy as np
from datetime import datetime
from itertools import product
from concurrent.futures import ProcessPoolExecutor, as_completed
import json

# 添加项目根目录
ROOT_DIR = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))

from strategy_lab_hky.core.bootstrap import bootstrap_runtime
from strategy_lab_hky.strategies.timing_strategy import (
    TimingStrategy, StrategyConfig, BacktestResult
)
from strategy_lab_hky.runners.run_single import (
    run_single_backtest, load_price_data, print_result
)
from strategy_lab_hky.components.signals.sg_indicator import *
from strategy_lab_hky.components.signals.sg_composite import *


GLOBAL_CONFIG = bootstrap_runtime()
DEFAULT_DATA_DIR = GLOBAL_CONFIG.get('data_root', 'data')

__all__ = [
    'run_batch_backtest',
    'run_parameter_sweep',
    'BatchResult',
    'save_batch_results',
]


class BatchResult:
    """批量回测结果"""
    
    def __init__(self):
        self.results: List[Dict[str, Any]] = []
    
    def add(
        self,
        strategy_name: str,
        params: Dict[str, Any],
        result: BacktestResult
    ):
        """添加一条回测结果"""
        self.results.append({
            'strategy_name': strategy_name,
            'params': params,
            'total_return': result.total_return,
            'annual_return': result.annual_return,
            'volatility': result.volatility,
            'sharpe_ratio': result.sharpe_ratio,
            'max_drawdown': result.max_drawdown,
            'win_rate': result.win_rate,
            'total_trades': result.total_trades,
            'trigger_counts': result.trigger_counts,
        })
    
    def to_dataframe(self) -> pd.DataFrame:
        """转换为 DataFrame"""
        rows = []
        for r in self.results:
            row = {
                'strategy_name': r['strategy_name'],
                'total_return': r['total_return'],
                'annual_return': r['annual_return'],
                'volatility': r['volatility'],
                'sharpe_ratio': r['sharpe_ratio'],
                'max_drawdown': r['max_drawdown'],
                'win_rate': r['win_rate'],
                'total_trades': r['total_trades'],
            }
            # 展开参数
            for k, v in r['params'].items():
                row[f'param_{k}'] = v
            rows.append(row)
        
        return pd.DataFrame(rows)
    
    def get_best(self, metric: str = 'sharpe_ratio', ascending: bool = False) -> Dict[str, Any]:
        """获取最佳结果"""
        if not self.results:
            return {}
        
        sorted_results = sorted(
            self.results,
            key=lambda x: x.get(metric, 0),
            reverse=not ascending
        )
        return sorted_results[0]
    
    def summary(self) -> pd.DataFrame:
        """汇总统计"""
        df = self.to_dataframe()
        if df.empty:
            return df
        
        return df.describe()


def run_batch_backtest(
    strategies: List[Tuple[str, TimingStrategy]],
    ts_code: str = '000300.SH',
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None,
    data_dir: str = DEFAULT_DATA_DIR,
    verbose: bool = True
) -> BatchResult:
    """
    批量运行多个策略
    
    Parameters
    ----------
    strategies : List[Tuple[str, TimingStrategy]]
        策略列表，每个元素为 (策略名称, 策略实例)
    ts_code : str
        标的代码
    start_date : str
        开始日期
    end_date : str, optional
        结束日期
    data_dir : str
        数据目录
    verbose : bool
        是否打印进度
    
    Returns
    -------
    BatchResult
        批量回测结果
    """
    batch_result = BatchResult()
    
    # 加载价格数据（只加载一次）
    price_data = load_price_data(ts_code, start_date, end_date, data_dir)
    
    for i, (name, strategy) in enumerate(strategies):
        if verbose:
            print(f"[{i+1}/{len(strategies)}] Running {name}...")
        
        try:
            result = strategy.run_backtest(
                price_data=price_data,
                start_date=start_date,
                end_date=end_date
            )
            batch_result.add(name, {}, result)
            
            if verbose:
                print(f"  -> Return: {result.total_return:.2f}%, "
                      f"Sharpe: {result.sharpe_ratio:.2f}, "
                      f"MaxDD: {result.max_drawdown:.2f}%")
        
        except Exception as e:
            print(f"  -> Error: {e}")
    
    return batch_result


def run_parameter_sweep(
    strategy_factory,
    param_grid: Dict[str, List[Any]],
    ts_code: str = '000300.SH',
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None,
    data_dir: str = DEFAULT_DATA_DIR,
    verbose: bool = True
) -> BatchResult:
    """
    参数扫描
    
    Parameters
    ----------
    strategy_factory : callable
        策略工厂函数，接受参数字典，返回 TimingStrategy
    param_grid : Dict[str, List[Any]]
        参数网格，如 {'buy_threshold': [0.02, 0.03, 0.04], 'sell_threshold': [0.01, 0.015]}
    ts_code : str
        标的代码
    start_date : str
        开始日期
    end_date : str, optional
        结束日期
    data_dir : str
        数据目录
    verbose : bool
        是否打印进度
    
    Returns
    -------
    BatchResult
        批量回测结果
    
    Example
    -------
    >>> def erp_factory(params):
    ...     signal = SG_ERP(
    ...         buy_threshold=params['buy_threshold'],
    ...         sell_threshold=params['sell_threshold']
    ...     )
    ...     return TimingStrategy(name='ERP', signal=signal)
    >>> 
    >>> result = run_parameter_sweep(
    ...     erp_factory,
    ...     {'buy_threshold': [0.02, 0.03], 'sell_threshold': [0.01, 0.015]}
    ... )
    """
    batch_result = BatchResult()
    
    # 生成参数组合
    param_names = list(param_grid.keys())
    param_values = list(param_grid.values())
    param_combinations = list(product(*param_values))
    
    if verbose:
        print(f"Total combinations: {len(param_combinations)}")
    
    # 加载价格数据（只加载一次）
    price_data = load_price_data(ts_code, start_date, end_date, data_dir)
    
    for i, values in enumerate(param_combinations):
        params = dict(zip(param_names, values))
        
        if verbose:
            print(f"[{i+1}/{len(param_combinations)}] Params: {params}")
        
        try:
            # 创建策略
            strategy = strategy_factory(params)
            
            # 运行回测
            result = strategy.run_backtest(
                price_data=price_data,
                start_date=start_date,
                end_date=end_date
            )
            
            batch_result.add(strategy.name, params, result)
            
            if verbose:
                print(f"  -> Return: {result.total_return:.2f}%, "
                      f"Sharpe: {result.sharpe_ratio:.2f}")
        
        except Exception as e:
            print(f"  -> Error: {e}")
    
    return batch_result


def run_indicator_comparison(
    indicators: List[Dict[str, Any]],
    ts_code: str = '000300.SH',
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None,
    data_dir: str = DEFAULT_DATA_DIR
) -> BatchResult:
    """
    运行多个指标的对比回测
    
    Parameters
    ----------
    indicators : List[Dict[str, Any]]
        指标配置列表，每个元素包含：
        - name: 指标名称
        - file_path: 指标文件路径
        - column: 列名
        - buy_threshold: 买入阈值
        - sell_threshold: 卖出阈值
        - signal_type: 信号类型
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
    BatchResult
    """
    strategies = []
    
    for ind_cfg in indicators:
        signal = SG_Indicator(
            indicator_file=f"{data_dir}/{ind_cfg['file_path']}",
            column=ind_cfg['column'],
            buy_threshold=ind_cfg['buy_threshold'],
            sell_threshold=ind_cfg['sell_threshold'],
            signal_type=ind_cfg.get('signal_type', 'contrarian'),
            name=f"SG_{ind_cfg['name']}"
        )
        
        strategy = TimingStrategy(
            name=ind_cfg['name'],
            signal=signal
        )
        
        strategies.append((ind_cfg['name'], strategy))
    
    return run_batch_backtest(
        strategies=strategies,
        ts_code=ts_code,
        start_date=start_date,
        end_date=end_date,
        data_dir=data_dir
    )


def save_batch_results(
    batch_result: BatchResult,
    output_path: str,
    format: str = 'csv'
):
    """
    保存批量回测结果
    
    Parameters
    ----------
    batch_result : BatchResult
        批量回测结果
    output_path : str
        输出路径
    format : str
        格式：'csv' 或 'json'
    """
    if format == 'csv':
        df = batch_result.to_dataframe()
        df.to_csv(output_path, index=False)
    elif format == 'json':
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(batch_result.results, f, indent=2, ensure_ascii=False)
    else:
        raise ValueError(f"Unsupported format: {format}")
    
    print(f"Results saved to {output_path}")


def main():
    """示例：运行批量回测"""
    import argparse
    
    parser = argparse.ArgumentParser(description='批量策略回测')
    parser.add_argument('--code', type=str, default='000300.SH',
                       help='标的代码')
    parser.add_argument('--start', type=str, default='2007-01-01',
                       help='开始日期')
    parser.add_argument('--end', type=str, default=None,
                       help='结束日期')
    parser.add_argument('--data-dir', type=str, default=DEFAULT_DATA_DIR,
                       help='数据目录')
    parser.add_argument('--output', type=str, default='batch_results.csv',
                       help='输出文件路径')
    
    args = parser.parse_args()
    
    # 定义要对比的指标
    indicators = [
        {
            'name': 'ERP',
            'file_path': 'monthly/valuation.csv',
            'column': 'HS300_ERP',
            'buy_threshold': 0.03,
            'sell_threshold': 0.01,
            'signal_type': 'momentum'
        },
        {
            'name': 'MA50_Ratio',
            'file_path': 'weekly/market_breadth.csv',
            'column': 'Above_MA50_Ratio',
            'buy_threshold': 0.15,
            'sell_threshold': 0.85,
            'signal_type': 'contrarian'
        },
        {
            'name': 'IC_Basis',
            'file_path': 'weekly/futures_basis.csv',
            'column': 'IC_Basis',
            'buy_threshold': 50.0,
            'sell_threshold': -20.0,
            'signal_type': 'momentum'
        },
    ]
    
    print("Running indicator comparison...")
    result = run_indicator_comparison(
        indicators=indicators,
        ts_code=args.code,
        start_date=args.start,
        end_date=args.end,
        data_dir=args.data_dir
    )
    
    # 打印结果
    print("\n" + "="*60)
    print("Batch Results Summary")
    print("="*60)
    
    df = result.to_dataframe()
    print(df.to_string(index=False))
    
    # 获取最佳策略
    best = result.get_best('sharpe_ratio')
    print(f"\nBest Strategy (by Sharpe): {best.get('strategy_name')}")
    print(f"  Sharpe Ratio: {best.get('sharpe_ratio', 0):.2f}")
    print(f"  Annual Return: {best.get('annual_return', 0):.2f}%")
    
    # 保存结果
    save_batch_results(result, args.output)


if __name__ == '__main__':
    main()

