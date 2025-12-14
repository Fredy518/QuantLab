"""
归因分析模块

分析交易触发来源，理解策略行为
"""

import sys
from pathlib import Path
from typing import Optional, Dict, Any, List
import pandas as pd
import numpy as np
from collections import defaultdict

ROOT_DIR = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))


__all__ = [
    'TriggerAttribution',
    'analyze_triggers',
    'analyze_trade_timing',
    'generate_attribution_report',
]


class TriggerAttribution:
    """触发归因分析"""
    
    def __init__(self, trades: List):
        """
        Parameters
        ----------
        trades : List[TradeRecord]
            交易记录列表
        """
        self.trades = trades
        self._analyze()
    
    def _analyze(self):
        """分析触发来源"""
        self.buy_triggers = defaultdict(int)
        self.sell_triggers = defaultdict(int)
        self.trigger_returns = defaultdict(list)
        
        buy_trades = [t for t in self.trades if t.action == 'BUY']
        sell_trades = [t for t in self.trades if t.action == 'SELL']
        
        for trade in buy_trades:
            self.buy_triggers[trade.trigger] += 1
        
        for trade in sell_trades:
            self.sell_triggers[trade.trigger] += 1
        
        # 计算每种触发的收益贡献
        for i, sell in enumerate(sell_trades):
            if i < len(buy_trades):
                ret = (sell.price / buy_trades[i].price - 1) * 100
                # 归因到买入触发
                self.trigger_returns[buy_trades[i].trigger].append(ret)
    
    def get_buy_attribution(self) -> Dict[str, int]:
        """获取买入触发归因"""
        return dict(self.buy_triggers)
    
    def get_sell_attribution(self) -> Dict[str, int]:
        """获取卖出触发归因"""
        return dict(self.sell_triggers)

    
    def get_return_attribution(self) -> Dict[str, Dict[str, float]]:
        """获取收益归因"""
        result = {}
        for trigger, returns in self.trigger_returns.items():
            if returns:
                result[trigger] = {
                    'count': len(returns),
                    'total_return': sum(returns),
                    'avg_return': np.mean(returns),
                    'win_rate': len([r for r in returns if r > 0]) / len(returns) * 100
                }
        return result
    
    def summary(self) -> str:
        """生成摘要"""
        lines = [
            "触发归因分析",
            "=" * 40,
            "",
            "买入触发统计:",
        ]
        
        for trigger, count in sorted(self.buy_triggers.items(), key=lambda x: -x[1]):
            lines.append(f"  {trigger}: {count}")
        
        lines.extend([
            "",
            "卖出触发统计:",
        ])
        
        for trigger, count in sorted(self.sell_triggers.items(), key=lambda x: -x[1]):
            lines.append(f"  {trigger}: {count}")
        
        lines.extend([
            "",
            "收益归因:",
        ])
        
        for trigger, stats in self.get_return_attribution().items():
            lines.append(
                f"  {trigger}: 交易{stats['count']}次, "
                f"总收益{stats['total_return']:.2f}%, "
                f"平均{stats['avg_return']:.2f}%, "
                f"胜率{stats['win_rate']:.1f}%"
            )
        
        return "\n".join(lines)


def analyze_triggers(trades: List) -> TriggerAttribution:
    """
    分析交易触发来源
    
    Parameters
    ----------
    trades : List[TradeRecord]
        交易记录列表
    
    Returns
    -------
    TriggerAttribution
        触发归因分析结果
    """
    return TriggerAttribution(trades)


def analyze_trade_timing(
    trades: List,
    price_data: pd.DataFrame
) -> pd.DataFrame:
    """
    分析交易时机
    
    Parameters
    ----------
    trades : List[TradeRecord]
        交易记录列表
    price_data : pd.DataFrame
        价格数据
    
    Returns
    -------
    pd.DataFrame
        交易时机分析结果
    """
    results = []
    
    for trade in trades:
        date = trade.date
        price = trade.price
        
        # 计算交易后的收益
        future_prices = price_data[price_data.index > date]['close']
        
        if len(future_prices) > 0:
            # 1周后收益
            week_later = future_prices.iloc[:5] if len(future_prices) >= 5 else future_prices
            ret_1w = (week_later.iloc[-1] / price - 1) * 100 if len(week_later) > 0 else np.nan
            
            # 1月后收益
            month_later = future_prices.iloc[:22] if len(future_prices) >= 22 else future_prices
            ret_1m = (month_later.iloc[-1] / price - 1) * 100 if len(month_later) > 0 else np.nan
            
            # 3月后收益
            quarter_later = future_prices.iloc[:66] if len(future_prices) >= 66 else future_prices
            ret_3m = (quarter_later.iloc[-1] / price - 1) * 100 if len(quarter_later) > 0 else np.nan
        else:
            ret_1w = ret_1m = ret_3m = np.nan
        
        results.append({
            'date': date,
            'action': trade.action,
            'price': price,
            'trigger': trade.trigger,
            'return_1w': ret_1w,
            'return_1m': ret_1m,
            'return_3m': ret_3m,
        })
    
    return pd.DataFrame(results)


def analyze_indicator_effectiveness(
    trades: List,
    indicator_name: str = 'SG'
) -> Dict[str, Any]:
    """
    分析指标有效性
    
    Parameters
    ----------
    trades : List[TradeRecord]
        交易记录列表
    indicator_name : str
        指标名称（在 indicator_values 中的键）
    
    Returns
    -------
    Dict[str, Any]
        指标有效性分析结果
    """
    buy_values = []
    sell_values = []
    
    for trade in trades:
        if indicator_name in trade.indicator_values:
            value = trade.indicator_values[indicator_name]
            if trade.action == 'BUY':
                buy_values.append(value)
            else:
                sell_values.append(value)
    
    result = {
        'indicator': indicator_name,
        'buy_count': len(buy_values),
        'sell_count': len(sell_values),
    }
    
    if buy_values:
        result['buy_mean'] = np.mean(buy_values)
        result['buy_std'] = np.std(buy_values)
        result['buy_min'] = np.min(buy_values)
        result['buy_max'] = np.max(buy_values)
    
    if sell_values:
        result['sell_mean'] = np.mean(sell_values)
        result['sell_std'] = np.std(sell_values)
        result['sell_min'] = np.min(sell_values)
        result['sell_max'] = np.max(sell_values)
    
    return result


def generate_attribution_report(
    result: 'BacktestResult',
    price_data: pd.DataFrame = None,
    output_path: Optional[str] = None
) -> str:
    """
    生成归因分析报告
    
    Parameters
    ----------
    result : BacktestResult
        回测结果
    price_data : pd.DataFrame, optional
        价格数据（用于时机分析）
    output_path : str, optional
        输出文件路径
    
    Returns
    -------
    str
        报告文本
    """
    attribution = analyze_triggers(result.trades)
    
    lines = [
        "# 归因分析报告",
        "",
        "## 触发来源统计",
        "",
        "### 买入触发",
        "",
        "| 触发类型 | 次数 | 占比 |",
        "|----------|------|------|",
    ]
    
    total_buys = sum(attribution.buy_triggers.values())
    for trigger, count in sorted(attribution.buy_triggers.items(), key=lambda x: -x[1]):
        pct = count / total_buys * 100 if total_buys > 0 else 0
        lines.append(f"| {trigger} | {count} | {pct:.1f}% |")
    
    lines.extend([
        "",
        "### 卖出触发",
        "",
        "| 触发类型 | 次数 | 占比 |",
        "|----------|------|------|",
    ])
    
    total_sells = sum(attribution.sell_triggers.values())
    for trigger, count in sorted(attribution.sell_triggers.items(), key=lambda x: -x[1]):
        pct = count / total_sells * 100 if total_sells > 0 else 0
        lines.append(f"| {trigger} | {count} | {pct:.1f}% |")
    
    lines.extend([
        "",
        "## 收益归因",
        "",
        "| 买入触发 | 交易次数 | 总收益 | 平均收益 | 胜率 |",
        "|----------|----------|--------|----------|------|",
    ])
    
    for trigger, stats in attribution.get_return_attribution().items():
        lines.append(
            f"| {trigger} | {stats['count']} | "
            f"{stats['total_return']:.2f}% | "
            f"{stats['avg_return']:.2f}% | "
            f"{stats['win_rate']:.1f}% |"
        )
    
    # 交易时机分析
    if price_data is not None and not price_data.empty:
        timing_df = analyze_trade_timing(result.trades, price_data)
        
        lines.extend([
            "",
            "## 交易时机分析",
            "",
            "### 买入后收益统计",
            "",
        ])
        
        buy_timing = timing_df[timing_df['action'] == 'BUY']
        if not buy_timing.empty:
            for col in ['return_1w', 'return_1m', 'return_3m']:
                values = buy_timing[col].dropna()
                if len(values) > 0:
                    period = col.replace('return_', '')
                    lines.append(
                        f"- {period}后: 平均 {values.mean():.2f}%, "
                        f"胜率 {(values > 0).mean() * 100:.1f}%"
                    )
    
    report = "\n".join(lines)
    
    if output_path:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(report)
        print(f"Attribution report saved to {output_path}")
    
    return report
