"""
策略评估模块
===========

提供策略绩效评估工具，包括：
- 收益、波动率、夏普比率等绩效指标
- 最大回撤、卡尔玛比率等风险指标
- 胜率、盈亏比等交易统计
- 归因分析（触发来源分析）
- 风险调整收益指标

核心接口:
- StrategyReport: 策略评估报告数据类
- evaluate_strategy(): 主评估函数

设计说明:
- 复用 strategy_lab/analysis/ 现有实现
- 提供统一的高阶接口，隐藏底层复杂性
- 支持多种绩效指标和风险指标
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List
import warnings

import numpy as np
import pandas as pd
from scipy import stats

# 导入现有的经济指标计算实现
from quantlab.strategy_lab.analysis.economic_metrics import (
    EconomicMetricsCalculator,
    calculate_annualized_return,
    calculate_sharpe_ratio,
    calculate_max_drawdown,
    calculate_sortino_ratio,
    calculate_calmar_ratio,
    calculate_information_ratio,
)

# 导入现有的归因分析实现
from quantlab.strategy_lab.analysis.attribution import (
    TriggerAttribution,
    analyze_triggers,
    analyze_trade_timing,
)


@dataclass
class StrategyReport:
    """
    策略评估报告
    
    包含策略绩效的完整评估结果，包括收益、风险、交易统计、归因分析等。
    
    属性：
        strategy_name: 策略名称
        
        # 收益指标
        total_return: 总收益率（小数形式，如 0.15 表示 15%）
        annual_return: 年化收益率
        
        # 风险指标
        volatility: 年化波动率
        max_drawdown: 最大回撤
        max_drawdown_duration: 最大回撤持续天数
        
        # 风险调整指标
        sharpe_ratio: 夏普比率
        sortino_ratio: 索提诺比率
        calmar_ratio: 卡尔玛比率
        information_ratio: 信息比率（相对基准）
        
        # 交易统计
        total_trades: 总交易次数
        win_rate: 胜率
        profit_factor: 盈亏比
        avg_win: 平均盈利
        avg_loss: 平均亏损
        
        # 归因分析
        attribution: 触发归因分析结果
        
        # 其他
        n_periods: 交易日数
        risk_free_rate: 无风险利率
        periods_per_year: 每年交易日数
    """
    
    # 基本信息
    strategy_name: str
    
    # 收益指标
    total_return: float
    annual_return: float
    
    # 风险指标
    volatility: float
    max_drawdown: float
    max_drawdown_duration: int
    
    # 风险调整指标
    sharpe_ratio: float
    sortino_ratio: float
    calmar_ratio: float
    information_ratio: Optional[float] = None
    
    # 交易统计
    total_trades: int = 0
    win_rate: Optional[float] = None
    profit_factor: Optional[float] = None
    avg_win: Optional[float] = None
    avg_loss: Optional[float] = None
    
    # 归因分析
    attribution: Optional[Dict[str, Any]] = None
    
    # 其他
    n_periods: int = 0
    risk_free_rate: float = 0.02
    periods_per_year: int = 252
    
    def __str__(self) -> str:
        """字符串表示"""
        lines = [
            f"StrategyReport({self.strategy_name})",
            f"  总收益率: {self.total_return:.2%}",
            f"  年化收益率: {self.annual_return:.2%}",
            f"  年化波动率: {self.volatility:.2%}",
            f"  夏普比率: {self.sharpe_ratio:.4f}",
            f"  最大回撤: {self.max_drawdown:.2%}",
            f"  卡尔玛比率: {self.calmar_ratio:.4f}",
            f"  总交易次数: {self.total_trades}",
        ]
        
        if self.win_rate is not None:
            lines.append(f"  胜率: {self.win_rate:.2%}")
        
        if self.profit_factor is not None:
            lines.append(f"  盈亏比: {self.profit_factor:.4f}")
        
        return "\n".join(lines)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'strategy_name': self.strategy_name,
            'total_return': self.total_return,
            'annual_return': self.annual_return,
            'volatility': self.volatility,
            'max_drawdown': self.max_drawdown,
            'max_drawdown_duration': self.max_drawdown_duration,
            'sharpe_ratio': self.sharpe_ratio,
            'sortino_ratio': self.sortino_ratio,
            'calmar_ratio': self.calmar_ratio,
            'information_ratio': self.information_ratio,
            'total_trades': self.total_trades,
            'win_rate': self.win_rate,
            'profit_factor': self.profit_factor,
            'avg_win': self.avg_win,
            'avg_loss': self.avg_loss,
            'n_periods': self.n_periods,
        }


def _calculate_annual_return(
    equity_curve: pd.Series,
    periods_per_year: int = 252
) -> float:
    """
    计算年化收益率
    
    参数：
        equity_curve: 权益曲线（净值序列）
        periods_per_year: 每年交易日数
        
    返回：
        年化收益率（小数形式）
    """
    if equity_curve.empty or len(equity_curve) < 2:
        return 0.0
    
    # 计算日收益率
    daily_returns = equity_curve.pct_change().dropna()
    
    return calculate_annualized_return(daily_returns, periods_per_year)


def _calculate_sharpe(
    equity_curve: pd.Series,
    risk_free_rate: float = 0.02,
    periods_per_year: int = 252
) -> float:
    """
    计算夏普比率
    
    参数：
        equity_curve: 权益曲线
        risk_free_rate: 无风险利率
        periods_per_year: 每年交易日数
        
    返回：
        夏普比率
    """
    if equity_curve.empty or len(equity_curve) < 2:
        return 0.0
    
    # 计算日收益率
    daily_returns = equity_curve.pct_change().dropna()
    
    return calculate_sharpe_ratio(daily_returns, risk_free_rate, periods_per_year)


def _calculate_max_drawdown(
    equity_curve: pd.Series
) -> tuple:
    """
    计算最大回撤及持续时间
    
    参数：
        equity_curve: 权益曲线
        
    返回：
        (最大回撤, 最大回撤持续天数)
    """
    if equity_curve.empty or len(equity_curve) < 2:
        return 0.0, 0
    
    return calculate_max_drawdown(equity_curve)


def _calculate_win_rate(trades: pd.DataFrame) -> Optional[float]:
    """
    计算胜率
    
    参数：
        trades: 交易记录 DataFrame
        
    返回：
        胜率（小数形式）或 None（如果没有交易）
    """
    if trades.empty or len(trades) < 2:
        return None

    required_cols = {'action', 'price'}
    if not required_cols.issubset(trades.columns):
        warnings.warn(f"交易记录缺少必要字段 {required_cols}，无法计算胜率")
        return None
    
    # 配对买卖交易
    buy_trades = trades[trades['action'] == 'BUY'].reset_index(drop=True)
    sell_trades = trades[trades['action'] == 'SELL'].reset_index(drop=True)
    
    if len(buy_trades) == 0 or len(sell_trades) == 0:
        return None
    
    # 计算每笔交易收益
    n_pairs = min(len(buy_trades), len(sell_trades))
    wins = 0
    
    for i in range(n_pairs):
        buy_price = buy_trades.iloc[i]['price']
        sell_price = sell_trades.iloc[i]['price']
        
        if sell_price > buy_price:
            wins += 1
    
    return wins / n_pairs if n_pairs > 0 else None


def _calculate_profit_factor(trades: pd.DataFrame) -> Optional[float]:
    """
    计算盈亏比
    
    参数：
        trades: 交易记录 DataFrame
        
    返回：
        盈亏比或 None（如果没有交易）
    """
    if trades.empty or len(trades) < 2:
        return None

    required_cols = {'action', 'price'}
    if not required_cols.issubset(trades.columns):
        warnings.warn(f"交易记录缺少必要字段 {required_cols}，无法计算盈亏比")
        return None
    
    # 配对买卖交易
    buy_trades = trades[trades['action'] == 'BUY'].reset_index(drop=True)
    sell_trades = trades[trades['action'] == 'SELL'].reset_index(drop=True)
    
    if len(buy_trades) == 0 or len(sell_trades) == 0:
        return None
    
    # 计算每笔交易收益
    n_pairs = min(len(buy_trades), len(sell_trades))
    total_profit = 0.0
    total_loss = 0.0
    
    for i in range(n_pairs):
        buy_price = buy_trades.iloc[i]['price']
        sell_price = sell_trades.iloc[i]['price']
        
        pnl = sell_price - buy_price
        
        if pnl > 0:
            total_profit += pnl
        else:
            total_loss += abs(pnl)
    
    if total_loss == 0:
        return float('inf') if total_profit > 0 else 0.0
    
    return total_profit / total_loss


def _perform_attribution(trades: pd.DataFrame) -> Dict[str, Any]:
    """
    执行归因分析
    
    分析交易触发来源。
    
    参数：
        trades: 交易记录 DataFrame
        
    返回：
        归因分析结果字典
    """
    if trades.empty:
        return {}

    required_cols = {'action', 'trigger'}
    if not required_cols.issubset(trades.columns):
        warnings.warn(f"交易记录缺少必要字段 {required_cols}，跳过归因分析")
        return {}
    
    # 统计买卖触发
    buy_triggers = trades.loc[trades['action'] == 'BUY', 'trigger'].value_counts().to_dict()
    sell_triggers = trades.loc[trades['action'] == 'SELL', 'trigger'].value_counts().to_dict()
    
    return {
        'buy_triggers': buy_triggers,
        'sell_triggers': sell_triggers,
        'total_buy_triggers': sum(buy_triggers.values()),
        'total_sell_triggers': sum(sell_triggers.values()),
    }


def _calculate_risk_adjusted_metrics(
    equity_curve: pd.Series,
    risk_free_rate: float = 0.02,
    periods_per_year: int = 252
) -> Dict[str, float]:
    """
    计算风险调整指标
    
    参数：
        equity_curve: 权益曲线
        risk_free_rate: 无风险利率
        periods_per_year: 每年交易日数
        
    返回：
        风险调整指标字典
    """
    if equity_curve.empty or len(equity_curve) < 2:
        return {
            'sortino_ratio': 0.0,
            'calmar_ratio': 0.0,
        }
    
    # 计算日收益率
    daily_returns = equity_curve.pct_change().dropna()
    
    # 索提诺比率
    sortino = calculate_sortino_ratio(daily_returns, risk_free_rate, periods_per_year)
    
    # 卡尔玛比率
    calmar = calculate_calmar_ratio(daily_returns, equity_curve, periods_per_year)
    
    return {
        'sortino_ratio': sortino,
        'calmar_ratio': calmar,
    }


def evaluate_strategy(
    backtest_result: 'BacktestResult',
    strategy_name: str = 'Strategy',
    risk_free_rate: float = 0.02,
    periods_per_year: int = 252,
    benchmark_returns: Optional[pd.Series] = None,
) -> StrategyReport:
    """
    评估策略绩效
    
    计算策略的各项绩效指标、风险指标、交易统计等。
    
    参数：
        backtest_result: 回测结果对象（BacktestResult）
        strategy_name: 策略名称
        risk_free_rate: 无风险利率（默认 2%）
        periods_per_year: 每年交易日数（默认 252）
        benchmark_returns: 基准收益率序列（用于计算信息比率）
        
    返回：
        StrategyReport 对象
        
    示例：
        >>> from quantlab.engines.backtest.interface import BacktestResult
        >>> result = BacktestResult(...)  # 回测结果
        >>> report = evaluate_strategy(result, strategy_name='MyStrategy')
        >>> print(report.sharpe_ratio, report.win_rate)
    """
    
    equity_curve = backtest_result.equity_curve
    trades = backtest_result.trades
    
    # 验证输入
    if equity_curve.empty or len(equity_curve) < 2:
        warnings.warn("权益曲线数据不足，无法进行策略评估")
        return StrategyReport(
            strategy_name=strategy_name,
            total_return=0.0,
            annual_return=0.0,
            volatility=0.0,
            max_drawdown=0.0,
            max_drawdown_duration=0,
            sharpe_ratio=0.0,
            sortino_ratio=0.0,
            calmar_ratio=0.0,
            n_periods=len(equity_curve),
            risk_free_rate=risk_free_rate,
            periods_per_year=periods_per_year,
        )
    
    # 1. 计算收益指标
    total_return = (equity_curve.iloc[-1] / equity_curve.iloc[0] - 1)
    annual_return = _calculate_annual_return(equity_curve, periods_per_year)
    
    # 2. 计算风险指标
    daily_returns = equity_curve.pct_change().dropna()
    volatility = daily_returns.std() * np.sqrt(periods_per_year)
    max_drawdown, max_drawdown_duration = _calculate_max_drawdown(equity_curve)
    
    # 3. 计算风险调整指标
    sharpe_ratio = _calculate_sharpe(equity_curve, risk_free_rate, periods_per_year)
    risk_adjusted = _calculate_risk_adjusted_metrics(
        equity_curve, risk_free_rate, periods_per_year
    )
    sortino_ratio = risk_adjusted['sortino_ratio']
    calmar_ratio = risk_adjusted['calmar_ratio']
    
    # 4. 计算信息比率（如果提供了基准）
    information_ratio = None
    if benchmark_returns is not None:
        try:
            information_ratio = calculate_information_ratio(
                daily_returns, benchmark_returns, periods_per_year
            )
        except Exception as e:
            warnings.warn(f"信息比率计算失败: {e}")
    
    # 5. 计算交易统计
    total_trades = len(trades)
    win_rate = _calculate_win_rate(trades)
    profit_factor = _calculate_profit_factor(trades)
    
    # 计算平均盈利和亏损
    avg_win = None
    avg_loss = None
    if not trades.empty and len(trades) >= 2 and {'action', 'price'}.issubset(trades.columns):
        buy_trades = trades[trades['action'] == 'BUY'].reset_index(drop=True)
        sell_trades = trades[trades['action'] == 'SELL'].reset_index(drop=True)
        
        if len(buy_trades) > 0 and len(sell_trades) > 0:
            n_pairs = min(len(buy_trades), len(sell_trades))
            pnls = []
            
            for i in range(n_pairs):
                buy_price = buy_trades.iloc[i]['price']
                sell_price = sell_trades.iloc[i]['price']
                pnl = (sell_price - buy_price) / buy_price
                pnls.append(pnl)
            
            if pnls:
                wins = [p for p in pnls if p > 0]
                losses = [p for p in pnls if p <= 0]
                
                if wins:
                    avg_win = np.mean(wins)
                if losses:
                    avg_loss = np.mean(losses)
    
    # 6. 执行归因分析
    attribution = _perform_attribution(trades)
    
    return StrategyReport(
        strategy_name=strategy_name,
        total_return=total_return,
        annual_return=annual_return,
        volatility=volatility,
        max_drawdown=max_drawdown,
        max_drawdown_duration=max_drawdown_duration,
        sharpe_ratio=sharpe_ratio,
        sortino_ratio=sortino_ratio,
        calmar_ratio=calmar_ratio,
        information_ratio=information_ratio,
        total_trades=total_trades,
        win_rate=win_rate,
        profit_factor=profit_factor,
        avg_win=avg_win,
        avg_loss=avg_loss,
        attribution=attribution,
        n_periods=len(equity_curve),
        risk_free_rate=risk_free_rate,
        periods_per_year=periods_per_year,
    )
