# -*- coding: utf-8 -*-
"""
策略组合

实现多策略独立回测 + 权重合成净值。
当前版本支持：
- equal: 等权重
- custom: 自定义权重

TODO (未来扩展):
- risk_parity: 风险平价
- min_variance: 最小方差
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Union
import numpy as np
import pandas as pd

from ..strategies.timing_strategy import TimingStrategy, BacktestResult


@dataclass
class PortfolioResult:
    """组合策略回测结果"""
    
    # 组合净值
    portfolio_equity: pd.Series
    
    # 各策略结果
    strategy_results: Dict[str, BacktestResult]
    strategy_weights: Dict[str, float]
    
    # 组合指标
    total_return: float = 0.0
    annual_return: float = 0.0
    max_drawdown: float = 0.0
    sharpe_ratio: float = 0.0
    
    def __post_init__(self):
        """计算组合指标"""
        if len(self.portfolio_equity) > 1:
            self.total_return = (self.portfolio_equity.iloc[-1] / self.portfolio_equity.iloc[0] - 1) * 100
            
            # 年化收益
            days = (self.portfolio_equity.index[-1] - self.portfolio_equity.index[0]).days
            if days > 0:
                self.annual_return = (1 + self.total_return / 100) ** (365 / days) - 1
                self.annual_return *= 100
            
            # 最大回撤
            running_max = self.portfolio_equity.cummax()
            drawdown = (self.portfolio_equity - running_max) / running_max
            self.max_drawdown = drawdown.min() * 100
            
            # Sharpe
            returns = self.portfolio_equity.pct_change().dropna()
            if len(returns) > 0 and returns.std() > 0:
                self.sharpe_ratio = returns.mean() / returns.std() * np.sqrt(252)
    
    def summary(self) -> str:
        lines = [
            "=" * 60,
            "组合策略回测结果",
            "=" * 60,
            "",
            "策略权重:",
        ]
        
        for name, weight in self.strategy_weights.items():
            lines.append(f"  {name}: {weight:.1%}")
        
        lines.extend([
            "",
            "组合表现:",
            f"  总收益率:    {self.total_return:.2f}%",
            f"  年化收益率:  {self.annual_return:.2f}%",
            f"  最大回撤:    {self.max_drawdown:.2f}%",
            f"  Sharpe比率:  {self.sharpe_ratio:.2f}",
            "",
            "各策略表现:",
        ])
        
        for name, result in self.strategy_results.items():
            lines.append(
                f"  {name}: 收益 {result.total_return:.2f}%, "
                f"Sharpe {result.sharpe_ratio:.2f}"
            )
        
        lines.append("=" * 60)
        return "\n".join(lines)


class StrategyPortfolio:
    """策略组合
    
    支持多策略独立回测 + 权重合成净值。
    
    Examples
    --------
    >>> portfolio = StrategyPortfolio(
    ...     strategies={
    ...         'erp': erp_strategy,
    ...         'ma50': ma50_strategy,
    ...     },
    ...     allocation='equal'  # 或 'custom'
    ... )
    >>> result = portfolio.backtest(price_data, start_date='2010-01-01')
    >>> print(result.summary())
    """
    
    SUPPORTED_ALLOCATIONS = ['equal', 'custom']
    
    def __init__(
        self,
        strategies: Dict[str, TimingStrategy],
        allocation: str = 'equal',
        weights: Dict[str, float] = None,
    ):
        """
        Parameters
        ----------
        strategies : Dict[str, TimingStrategy]
            策略字典，key 为策略名称
        allocation : str
            配置方式: 'equal' (等权重), 'custom' (自定义权重)
        weights : Dict[str, float], optional
            自定义权重（仅 allocation='custom' 时需要）
        """
        self.strategies = strategies
        self.allocation = allocation
        
        if allocation == 'custom':
            if weights is None:
                raise ValueError("Custom allocation requires weights parameter")
            self.weights = weights
        else:
            # 等权重
            n = len(strategies)
            self.weights = {name: 1.0 / n for name in strategies.keys()}
        
        # 归一化权重
        total = sum(self.weights.values())
        self.weights = {k: v / total for k, v in self.weights.items()}
    
    def backtest(
        self,
        price_data: pd.DataFrame = None,
        ts_code: str = '000300.SH',
        start_date: str = '2010-01-01',
        end_date: Optional[str] = None,
        data_dir: str = 'data',
        initial_capital: float = 1000000.0,
        commission: float = 0.001,
        **kwargs
    ) -> PortfolioResult:
        """运行组合回测
        
        Parameters
        ----------
        price_data : pd.DataFrame, optional
            价格数据
        ts_code : str
            标的代码
        start_date : str
            开始日期
        end_date : str, optional
            结束日期
        data_dir : str
            数据目录
        initial_capital : float
            初始资金
        commission : float
            手续费率
        
        Returns
        -------
        PortfolioResult
            组合回测结果
        """
        # 加载数据
        if price_data is None:
            from ..runners.run_single import load_price_data
            price_data = load_price_data(ts_code, start_date, end_date, data_dir)
        
        # 各策略独立回测
        strategy_results = {}
        equity_curves = {}
        
        for name, strategy in self.strategies.items():
            try:
                result = strategy.run_backtest(
                    price_data=price_data,
                    start_date=start_date,
                    end_date=end_date,
                    initial_capital=initial_capital,
                    commission=commission,
                    **kwargs
                )
                strategy_results[name] = result
                
                # 归一化净值曲线
                equity = result.equity_curve
                equity_normalized = equity / equity.iloc[0]
                equity_curves[name] = equity_normalized
                
            except Exception as e:
                print(f"Warning: Strategy {name} failed: {e}")
        
        if not equity_curves:
            raise ValueError("No strategy succeeded")
        
        # 合成组合净值
        df = pd.DataFrame(equity_curves)
        df = df.ffill().dropna()
        
        portfolio_normalized = pd.Series(0.0, index=df.index)
        for name, weight in self.weights.items():
            if name in df.columns:
                portfolio_normalized += df[name] * weight
        
        # 转换为实际净值
        portfolio_equity = portfolio_normalized * initial_capital
        
        return PortfolioResult(
            portfolio_equity=portfolio_equity,
            strategy_results=strategy_results,
            strategy_weights={k: v for k, v in self.weights.items() if k in strategy_results},
        )
    
    def plot_equity_curves(
        self,
        result: PortfolioResult,
        figsize: tuple = (12, 6),
    ):
        """绘制净值曲线
        
        Parameters
        ----------
        result : PortfolioResult
            组合回测结果
        figsize : tuple
            图片大小
        """
        try:
            import matplotlib.pyplot as plt
        except ImportError:
            print("需要安装 matplotlib: pip install matplotlib")
            return
        
        fig, ax = plt.subplots(figsize=figsize)
        
        # 绘制各策略净值（归一化）
        for name, sr in result.strategy_results.items():
            equity_norm = sr.equity_curve / sr.equity_curve.iloc[0]
            ax.plot(equity_norm, label=f'{name} ({result.strategy_weights[name]:.0%})', alpha=0.7)
        
        # 绘制组合净值（归一化）
        portfolio_norm = result.portfolio_equity / result.portfolio_equity.iloc[0]
        ax.plot(portfolio_norm, label='组合', linewidth=2, color='black')
        
        ax.set_title('策略组合净值曲线')
        ax.set_xlabel('日期')
        ax.set_ylabel('净值（归一化）')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.show()

