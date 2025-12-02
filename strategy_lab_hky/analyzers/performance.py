"""
绩效分析模块

计算和展示策略绩效指标
"""

import sys
from pathlib import Path
from typing import Optional, Dict, Any, List
import pandas as pd
import numpy as np
from dataclasses import dataclass

ROOT_DIR = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))


__all__ = [
    'PerformanceMetrics',
    'calculate_metrics',
    'compare_strategies',
    'generate_report',
]


@dataclass
class PerformanceMetrics:
    """绩效指标"""
    total_return: float = 0.0
    annual_return: float = 0.0
    volatility: float = 0.0
    sharpe_ratio: float = 0.0
    sortino_ratio: float = 0.0
    max_drawdown: float = 0.0
    max_drawdown_duration: int = 0  # 最大回撤持续天数
    calmar_ratio: float = 0.0
    win_rate: float = 0.0
    profit_factor: float = 0.0
    avg_win: float = 0.0
    avg_loss: float = 0.0
    total_trades: int = 0
    
    def to_dict(self) -> Dict[str, float]:
        """转换为字典"""
        return {
            '总收益率 (%)': self.total_return,
            '年化收益率 (%)': self.annual_return,
            '年化波动率 (%)': self.volatility,
            '夏普比率': self.sharpe_ratio,
            '索提诺比率': self.sortino_ratio,
            '最大回撤 (%)': self.max_drawdown,
            '最大回撤持续天数': self.max_drawdown_duration,
            '卡尔玛比率': self.calmar_ratio,
            '胜率 (%)': self.win_rate,
            '盈亏比': self.profit_factor,
            '平均盈利 (%)': self.avg_win,
            '平均亏损 (%)': self.avg_loss,
            '总交易次数': self.total_trades,
        }


def calculate_metrics(
    equity_curve: pd.Series,
    trades: List = None,
    risk_free_rate: float = 0.02,
    periods_per_year: int = 252
) -> PerformanceMetrics:
    """
    计算绩效指标
    
    Parameters
    ----------
    equity_curve : pd.Series
        权益曲线
    trades : List, optional
        交易记录列表
    risk_free_rate : float
        无风险利率
    periods_per_year : int
        每年交易日数
    
    Returns
    -------
    PerformanceMetrics
        绩效指标
    """
    metrics = PerformanceMetrics()
    
    if equity_curve.empty or len(equity_curve) < 2:
        return metrics
    
    # 总收益率
    metrics.total_return = (equity_curve.iloc[-1] / equity_curve.iloc[0] - 1) * 100
    
    # 年化收益率
    years = (equity_curve.index[-1] - equity_curve.index[0]).days / 365.25
    if years > 0:
        metrics.annual_return = ((equity_curve.iloc[-1] / equity_curve.iloc[0]) ** (1/years) - 1) * 100
    
    # 日收益率
    daily_returns = equity_curve.pct_change().dropna()
    
    # 年化波动率
    metrics.volatility = daily_returns.std() * np.sqrt(periods_per_year) * 100
    
    # 夏普比率
    excess_return = metrics.annual_return - risk_free_rate * 100
    if metrics.volatility > 0:
        metrics.sharpe_ratio = excess_return / metrics.volatility
    
    # 索提诺比率（只考虑下行波动）
    downside_returns = daily_returns[daily_returns < 0]
    if len(downside_returns) > 0:
        downside_vol = downside_returns.std() * np.sqrt(periods_per_year) * 100
        if downside_vol > 0:
            metrics.sortino_ratio = excess_return / downside_vol
    
    # 最大回撤
    cummax = equity_curve.cummax()
    drawdown = (equity_curve - cummax) / cummax
    metrics.max_drawdown = abs(drawdown.min()) * 100
    
    # 最大回撤持续天数
    in_drawdown = drawdown < 0
    if in_drawdown.any():
        drawdown_periods = []
        start = None
        for i, (date, is_dd) in enumerate(in_drawdown.items()):
            if is_dd and start is None:
                start = date
            elif not is_dd and start is not None:
                drawdown_periods.append((date - start).days)
                start = None
        if start is not None:
            drawdown_periods.append((equity_curve.index[-1] - start).days)
        
        if drawdown_periods:
            metrics.max_drawdown_duration = max(drawdown_periods)
    
    # 卡尔玛比率
    if metrics.max_drawdown > 0:
        metrics.calmar_ratio = metrics.annual_return / metrics.max_drawdown
    
    # 交易相关指标
    if trades:
        buy_trades = [t for t in trades if t.action == 'BUY']
        sell_trades = [t for t in trades if t.action == 'SELL']
        
        metrics.total_trades = len(trades)
        
        # 计算每笔交易收益
        trade_returns = []
        for i, sell in enumerate(sell_trades):
            if i < len(buy_trades):
                ret = (sell.price / buy_trades[i].price - 1) * 100
                trade_returns.append(ret)
        
        if trade_returns:
            wins = [r for r in trade_returns if r > 0]
            losses = [r for r in trade_returns if r <= 0]
            
            # 胜率
            metrics.win_rate = len(wins) / len(trade_returns) * 100
            
            # 平均盈利和亏损
            if wins:
                metrics.avg_win = np.mean(wins)
            if losses:
                metrics.avg_loss = np.mean(losses)
            
            # 盈亏比
            if losses and np.mean(losses) != 0:
                metrics.profit_factor = abs(np.mean(wins) / np.mean(losses)) if wins else 0
    
    return metrics


def compare_strategies(
    results: Dict[str, 'BacktestResult'],
    metrics_list: List[str] = None
) -> pd.DataFrame:
    """
    对比多个策略的绩效
    
    Parameters
    ----------
    results : Dict[str, BacktestResult]
        策略结果字典
    metrics_list : List[str], optional
        要对比的指标列表
    
    Returns
    -------
    pd.DataFrame
        对比表格
    """
    if metrics_list is None:
        metrics_list = [
            'total_return', 'annual_return', 'volatility',
            'sharpe_ratio', 'max_drawdown', 'win_rate', 'total_trades'
        ]
    
    data = []
    for name, result in results.items():
        row = {'策略': name}
        for metric in metrics_list:
            row[metric] = getattr(result, metric, 0)
        data.append(row)
    
    df = pd.DataFrame(data)
    df = df.set_index('策略')
    
    return df


def generate_report(
    result: 'BacktestResult',
    strategy_name: str = 'Strategy',
    output_path: Optional[str] = None
) -> str:
    """
    生成绩效报告
    
    Parameters
    ----------
    result : BacktestResult
        回测结果
    strategy_name : str
        策略名称
    output_path : str, optional
        输出文件路径
    
    Returns
    -------
    str
        报告文本
    """
    metrics = calculate_metrics(result.equity_curve, result.trades)
    
    lines = [
        f"# {strategy_name} 绩效报告",
        "",
        f"生成时间: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## 绩效指标",
        "",
        "| 指标 | 值 |",
        "|------|-----|",
    ]
    
    for name, value in metrics.to_dict().items():
        if isinstance(value, float):
            lines.append(f"| {name} | {value:.2f} |")
        else:
            lines.append(f"| {name} | {value} |")
    
    lines.extend([
        "",
        "## 交易统计",
        "",
        f"- 总交易次数: {result.total_trades}",
        f"- 买入次数: {len([t for t in result.trades if t.action == 'BUY'])}",
        f"- 卖出次数: {len([t for t in result.trades if t.action == 'SELL'])}",
        "",
        "### 触发来源统计",
        "",
    ])
    
    for trigger, count in result.trigger_counts.items():
        if count > 0:
            lines.append(f"- {trigger}: {count}")
    
    lines.extend([
        "",
        "## 最近交易记录",
        "",
        "| 日期 | 操作 | 价格 | 触发 |",
        "|------|------|------|------|",
    ])
    
    for trade in result.trades[-10:]:
        lines.append(
            f"| {trade.date.strftime('%Y-%m-%d')} | {trade.action} | "
            f"{trade.price:.2f} | {trade.trigger} |"
        )
    
    report = "\n".join(lines)
    
    if output_path:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(report)
        print(f"Report saved to {output_path}")
    
    return report

