"""
稳健性测试

支持：
- 样本切分（In-Sample / Out-of-Sample）
- 参数扰动测试
- 交易成本敏感性分析
"""

import sys
import os
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
import pandas as pd
import numpy as np
from datetime import datetime
from dataclasses import dataclass, field

# 添加项目根目录
ROOT_DIR = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))

from strategy_lab_hky.core.bootstrap import bootstrap_runtime
from strategy_lab_hky.strategies.timing_strategy import (
    TimingStrategy, BacktestResult
)
from strategy_lab_hky.runners.run_single import load_price_data


GLOBAL_CONFIG = bootstrap_runtime()
DEFAULT_DATA_DIR = GLOBAL_CONFIG.get('data_root', 'data')

__all__ = [
    'RobustnessResult',
    'run_sample_split_test',
    'run_parameter_perturbation',
    'run_cost_sensitivity',
    'run_full_robustness_test',
]


@dataclass
class RobustnessResult:
    """稳健性测试结果"""
    
    # 样本切分结果
    in_sample_return: float = 0.0
    in_sample_sharpe: float = 0.0
    out_sample_return: float = 0.0
    out_sample_sharpe: float = 0.0
    is_oos_ratio: float = 0.0  # OOS/IS 比率
    
    # 参数扰动结果
    param_perturbation_mean: float = 0.0
    param_perturbation_std: float = 0.0
    param_perturbation_min: float = 0.0
    param_perturbation_max: float = 0.0
    
    # 交易成本敏感性
    cost_sensitivity: Dict[float, float] = field(default_factory=dict)
    
    # 详细结果
    details: Dict[str, Any] = field(default_factory=dict)
    
    def is_robust(self) -> bool:
        """判断策略是否稳健"""
        # 条件1：OOS 收益为正
        if self.out_sample_return <= 0:
            return False
        
        # 条件2：OOS/IS 比率 > 0.5
        if self.is_oos_ratio < 0.5:
            return False
        
        # 条件3：参数扰动标准差不超过均值的 50%
        if self.param_perturbation_mean > 0:
            if self.param_perturbation_std / self.param_perturbation_mean > 0.5:
                return False
        
        return True
    
    def summary(self) -> str:
        """生成摘要报告"""
        lines = [
            "=" * 60,
            "稳健性测试报告",
            "=" * 60,
            "",
            "1. 样本切分测试",
            f"   样本内收益率:    {self.in_sample_return:>10.2f}%",
            f"   样本内夏普比率:  {self.in_sample_sharpe:>10.2f}",
            f"   样本外收益率:    {self.out_sample_return:>10.2f}%",
            f"   样本外夏普比率:  {self.out_sample_sharpe:>10.2f}",
            f"   OOS/IS 比率:     {self.is_oos_ratio:>10.2f}",
            "",
            "2. 参数扰动测试",
            f"   收益率均值:      {self.param_perturbation_mean:>10.2f}%",
            f"   收益率标准差:    {self.param_perturbation_std:>10.2f}%",
            f"   收益率范围:      [{self.param_perturbation_min:.2f}%, {self.param_perturbation_max:.2f}%]",
            "",
            "3. 交易成本敏感性",
        ]
        
        for cost, ret in sorted(self.cost_sensitivity.items()):
            lines.append(f"   成本 {cost*100:.2f}%:      {ret:>10.2f}%")
        
        lines.extend([
            "",
            "=" * 60,
            f"综合评估: {'✅ 策略稳健' if self.is_robust() else '❌ 策略不稳健'}",
            "=" * 60,
        ])
        
        return "\n".join(lines)


def run_sample_split_test(
    strategy: TimingStrategy,
    price_data: pd.DataFrame,
    split_ratio: float = 0.7,
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None,
    min_samples: int = 10
) -> Tuple[BacktestResult, BacktestResult]:
    """
    样本切分测试
    
    Parameters
    ----------
    strategy : TimingStrategy
        策略实例
    price_data : pd.DataFrame
        价格数据
    split_ratio : float
        样本内占比，必须在 (0, 1) 范围内
    start_date : str
        开始日期
    end_date : str, optional
        结束日期
    min_samples : int
        样本内和样本外的最小样本量，默认 10
    
    Returns
    -------
    Tuple[BacktestResult, BacktestResult]
        (样本内结果, 样本外结果)
    
    Raises
    ------
    ValueError
        当数据量不足或 split_ratio 无效时抛出
    """
    # 校验 split_ratio 范围
    if not (0 < split_ratio < 1):
        raise ValueError(f"split_ratio 必须在 (0, 1) 范围内，当前值: {split_ratio}")
    
    # 筛选日期范围
    data = price_data.copy()
    data = data[data.index >= start_date]
    if end_date:
        data = data[data.index <= end_date]
    
    # 计算切分点
    n = len(data)
    
    # 校验最小样本量
    min_total_samples = min_samples * 2
    if n < min_total_samples:
        raise ValueError(
            f"数据量不足：需要至少 {min_total_samples} 条数据（样本内外各 {min_samples} 条），"
            f"当前仅有 {n} 条"
        )
    
    split_idx = int(n * split_ratio)
    
    # 确保切分后两部分都有足够数据
    split_idx = max(split_idx, min_samples)  # 样本内至少 min_samples 条
    split_idx = min(split_idx, n - min_samples)  # 样本外至少 min_samples 条
    
    split_date = data.index[split_idx]
    
    # 样本内回测
    in_sample_data = data.iloc[:split_idx]
    in_sample_result = strategy.run_backtest(
        price_data=in_sample_data,
        start_date=str(in_sample_data.index[0].date()),
        end_date=str(in_sample_data.index[-1].date())
    )
    
    # 样本外回测
    out_sample_data = data.iloc[split_idx:]
    out_sample_result = strategy.run_backtest(
        price_data=out_sample_data,
        start_date=str(out_sample_data.index[0].date()),
        end_date=str(out_sample_data.index[-1].date())
    )
    
    return in_sample_result, out_sample_result


def run_parameter_perturbation(
    strategy_factory,
    base_params: Dict[str, float],
    perturbation_pct: float = 0.1,
    n_samples: int = 20,
    price_data: pd.DataFrame = None,
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None
) -> List[float]:
    """
    参数扰动测试
    
    Parameters
    ----------
    strategy_factory : callable
        策略工厂函数
    base_params : Dict[str, float]
        基准参数
    perturbation_pct : float
        扰动比例（如 0.1 表示 ±10%）
    n_samples : int
        采样次数
    price_data : pd.DataFrame
        价格数据
    start_date : str
        开始日期
    end_date : str, optional
        结束日期
    
    Returns
    -------
    List[float]
        各次扰动的收益率列表
    """
    returns = []
    
    for _ in range(n_samples):
        # 生成扰动参数
        perturbed_params = {}
        for k, v in base_params.items():
            # 在 [v * (1 - pct), v * (1 + pct)] 范围内随机
            low = v * (1 - perturbation_pct)
            high = v * (1 + perturbation_pct)
            perturbed_params[k] = np.random.uniform(low, high)
        
        try:
            # 创建策略
            strategy = strategy_factory(perturbed_params)
            
            # 运行回测
            result = strategy.run_backtest(
                price_data=price_data,
                start_date=start_date,
                end_date=end_date
            )
            
            returns.append(result.total_return)
        
        except Exception as e:
            print(f"Warning: Perturbation failed: {e}")
    
    return returns


def run_cost_sensitivity(
    strategy: TimingStrategy,
    price_data: pd.DataFrame,
    cost_levels: List[float] = None,
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None
) -> Dict[float, float]:
    """
    交易成本敏感性分析
    
    Parameters
    ----------
    strategy : TimingStrategy
        策略实例
    price_data : pd.DataFrame
        价格数据
    cost_levels : List[float], optional
        成本水平列表
    start_date : str
        开始日期
    end_date : str, optional
        结束日期
    
    Returns
    -------
    Dict[float, float]
        {成本水平: 收益率}
    """
    if cost_levels is None:
        cost_levels = [0.0, 0.001, 0.002, 0.003, 0.005]
    
    results = {}
    
    for cost in cost_levels:
        result = strategy.run_backtest(
            price_data=price_data,
            start_date=start_date,
            end_date=end_date,
            commission=cost
        )
        results[cost] = result.total_return
    
    return results


def run_full_robustness_test(
    strategy: TimingStrategy,
    strategy_factory=None,
    base_params: Dict[str, float] = None,
    ts_code: str = '000300.SH',
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None,
    data_dir: str = DEFAULT_DATA_DIR,
    split_ratio: float = 0.7,
    perturbation_pct: float = 0.1,
    n_perturbation_samples: int = 20,
    cost_levels: List[float] = None,
    verbose: bool = True
) -> RobustnessResult:
    """
    运行完整稳健性测试
    
    Parameters
    ----------
    strategy : TimingStrategy
        策略实例
    strategy_factory : callable, optional
        策略工厂函数（用于参数扰动）
    base_params : Dict[str, float], optional
        基准参数（用于参数扰动）
    ts_code : str
        标的代码
    start_date : str
        开始日期
    end_date : str, optional
        结束日期
    data_dir : str
        数据目录
    split_ratio : float
        样本切分比例
    perturbation_pct : float
        参数扰动比例
    n_perturbation_samples : int
        参数扰动采样次数
    cost_levels : List[float], optional
        成本水平列表
    verbose : bool
        是否打印进度
    
    Returns
    -------
    RobustnessResult
        稳健性测试结果
    """
    result = RobustnessResult()
    
    # 加载价格数据
    price_data = load_price_data(ts_code, start_date, end_date, data_dir)
    
    # 1. 样本切分测试
    if verbose:
        print("Running sample split test...")
    
    in_sample, out_sample = run_sample_split_test(
        strategy=strategy,
        price_data=price_data,
        split_ratio=split_ratio,
        start_date=start_date,
        end_date=end_date
    )
    
    result.in_sample_return = in_sample.total_return
    result.in_sample_sharpe = in_sample.sharpe_ratio
    result.out_sample_return = out_sample.total_return
    result.out_sample_sharpe = out_sample.sharpe_ratio
    
    # 计算 OOS/IS 比率
    if result.in_sample_return > 0:
        result.is_oos_ratio = result.out_sample_return / result.in_sample_return
    else:
        result.is_oos_ratio = 0.0
    
    if verbose:
        print(f"  IS Return: {result.in_sample_return:.2f}%, "
              f"OOS Return: {result.out_sample_return:.2f}%")
    
    # 2. 参数扰动测试
    if strategy_factory is not None and base_params is not None:
        if verbose:
            print("Running parameter perturbation test...")
        
        perturbation_returns = run_parameter_perturbation(
            strategy_factory=strategy_factory,
            base_params=base_params,
            perturbation_pct=perturbation_pct,
            n_samples=n_perturbation_samples,
            price_data=price_data,
            start_date=start_date,
            end_date=end_date
        )
        
        if perturbation_returns:
            result.param_perturbation_mean = np.mean(perturbation_returns)
            result.param_perturbation_std = np.std(perturbation_returns)
            result.param_perturbation_min = np.min(perturbation_returns)
            result.param_perturbation_max = np.max(perturbation_returns)
            
            if verbose:
                print(f"  Mean: {result.param_perturbation_mean:.2f}%, "
                      f"Std: {result.param_perturbation_std:.2f}%")
    
    # 3. 交易成本敏感性
    if verbose:
        print("Running cost sensitivity analysis...")
    
    result.cost_sensitivity = run_cost_sensitivity(
        strategy=strategy,
        price_data=price_data,
        cost_levels=cost_levels,
        start_date=start_date,
        end_date=end_date
    )
    
    if verbose:
        for cost, ret in sorted(result.cost_sensitivity.items()):
            print(f"  Cost {cost*100:.2f}%: {ret:.2f}%")
    
    # 存储详细结果
    result.details = {
        'in_sample_result': in_sample,
        'out_sample_result': out_sample,
    }
    
    return result


def main():
    """示例：运行稳健性测试"""
    import argparse
    
    parser = argparse.ArgumentParser(description='稳健性测试')
    parser.add_argument('--code', type=str, default='000300.SH',
                       help='标的代码')
    parser.add_argument('--start', type=str, default='2007-01-01',
                       help='开始日期')
    parser.add_argument('--end', type=str, default=None,
                       help='结束日期')
    parser.add_argument('--data-dir', type=str, default=DEFAULT_DATA_DIR,
                       help='数据目录')
    
    args = parser.parse_args()
    
    # 创建示例策略
    from strategy_lab_hky.components.signals.sg_indicator import SG_ERP
    
    signal = SG_ERP(
        indicator_file=f'{args.data_dir}/monthly/valuation.csv',
        column='HS300_ERP',
        buy_threshold=0.03,
        sell_threshold=0.01
    )
    
    strategy = TimingStrategy(
        name='ERP_Strategy',
        signal=signal
    )
    
    # 定义策略工厂
    def erp_factory(params):
        from strategy_lab_hky.components.signals.sg_indicator import SG_ERP
        
        signal = SG_ERP(
            indicator_file=f'{args.data_dir}/monthly/valuation.csv',
            column='HS300_ERP',
            buy_threshold=params['buy_threshold'],
            sell_threshold=params['sell_threshold']
        )
        return TimingStrategy(name='ERP_Strategy', signal=signal)
    
    base_params = {
        'buy_threshold': 0.03,
        'sell_threshold': 0.01
    }
    
    # 运行稳健性测试
    print("Starting robustness test...")
    result = run_full_robustness_test(
        strategy=strategy,
        strategy_factory=erp_factory,
        base_params=base_params,
        ts_code=args.code,
        start_date=args.start,
        end_date=args.end,
        data_dir=args.data_dir
    )
    
    # 打印报告
    print(result.summary())


if __name__ == '__main__':
    main()

