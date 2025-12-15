# -*- coding: utf-8 -*-
"""
每日信号生成服务

生成每日择时信号，支持：
- 输出到 CSV/JSON 文件
- 输出到数据库（简单实现）
- 信号历史记录

TODO (实盘时):
- 定时任务集成
- 提醒服务集成
"""

from dataclasses import dataclass, asdict
from datetime import datetime, date
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
import json
import logging
import pandas as pd

from ..strategies.timing_strategy import TimingStrategy

logger = logging.getLogger(__name__)


@dataclass
class DailySignal:
    """每日信号"""
    
    # 基本信息
    date: str
    strategy_name: str
    
    # 信号内容
    position_ratio: float           # 目标仓位比例 0-1
    action: str                     # 'hold', 'increase', 'decrease', 'full', 'empty'
    confidence: float               # 置信度 0-1
    
    # 触发因素
    triggers: List[str]             # 触发信号的因素列表
    
    # 指标值
    indicator_values: Dict[str, float]  # 各指标当前值
    
    # 元数据
    generated_at: str = ''
    
    def __post_init__(self):
        if not self.generated_at:
            self.generated_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)
    
    def summary(self) -> str:
        action_map = {
            'hold': '持仓不变',
            'increase': '加仓',
            'decrease': '减仓',
            'full': '满仓',
            'empty': '清仓',
        }
        
        lines = [
            f"日期: {self.date}",
            f"策略: {self.strategy_name}",
            f"操作: {action_map.get(self.action, self.action)}",
            f"目标仓位: {self.position_ratio:.0%}",
            f"置信度: {self.confidence:.0%}",
            f"触发因素: {', '.join(self.triggers) if self.triggers else '无'}",
        ]
        
        if self.indicator_values:
            lines.append("指标值:")
            for name, value in self.indicator_values.items():
                lines.append(f"  {name}: {value:.4f}")
        
        return "\n".join(lines)


class DailySignalService:
    """每日信号生成服务
    
    Examples
    --------
    >>> service = DailySignalService(strategy, output_dir='signals')
    >>> signal = service.generate()
    >>> print(signal.summary())
    >>> service.save(signal)  # 保存到文件
    """
    
    def __init__(
        self,
        strategy: TimingStrategy,
        output_dir: str = 'signals',
        output_format: str = 'csv',
        data_dir: str = 'data',
    ):
        """
        Parameters
        ----------
        strategy : TimingStrategy
            策略实例
        output_dir : str
            输出目录
        output_format : str
            输出格式: 'csv', 'json', 'both'
        data_dir : str
            数据目录
        """
        self.strategy = strategy
        self.output_dir = Path(output_dir)
        self.output_format = output_format
        self.data_dir = data_dir
        
        # 确保输出目录存在
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def generate(
        self,
        target_date: Union[str, date] = None,
        price_data: pd.DataFrame = None,
    ) -> DailySignal:
        """生成信号
        
        Parameters
        ----------
        target_date : str or date, optional
            目标日期，默认为今天
        price_data : pd.DataFrame, optional
            价格数据，如果为 None 则自动加载
        
        Returns
        -------
        DailySignal
            生成的信号
        """
        if target_date is None:
            target_date = date.today()
        
        if isinstance(target_date, str):
            target_date_str = target_date
        else:
            target_date_str = target_date.strftime('%Y-%m-%d')
        
        # 加载价格数据（如果需要）
        if price_data is None:
            from ..runners.run_single import load_price_data
            # 加载最近一年的数据用于计算
            start_date = (datetime.strptime(target_date_str, '%Y-%m-%d') - pd.Timedelta(days=365)).strftime('%Y-%m-%d')
            price_data = load_price_data('000300.SH', start_date, target_date_str, self.data_dir)
        
        # 获取信号组件的信号
        signal_component = self.strategy.signal
        
        # 获取当前信号
        triggers = []
        indicator_values = {}
        
        should_buy = False
        should_sell = False
        
        if hasattr(signal_component, 'should_buy'):
            should_buy = signal_component.should_buy(target_date_str)
            if should_buy:
                triggers.append('买入信号触发')
        
        if hasattr(signal_component, 'should_sell'):
            should_sell = signal_component.should_sell(target_date_str)
            if should_sell:
                triggers.append('卖出信号触发')
        
        # 获取指标值
        if hasattr(signal_component, 'get_value'):
            value = signal_component.get_value(target_date_str)
            if value is not None:
                indicator_values['main_indicator'] = value
        
        if hasattr(signal_component, '_data') and signal_component._data is not None:
            try:
                target_ts = pd.Timestamp(target_date_str)
                valid_dates = signal_component._data.index[signal_component._data.index <= target_ts]
                if len(valid_dates) > 0:
                    last_date = valid_dates[-1]
                    indicator_values['indicator_value'] = float(signal_component._data.loc[last_date])
            except (KeyError, ValueError, TypeError) as e:
                logger.debug(f"Failed to extract indicator value for {target_date_str}: {e}")
        
        # 获取仓位管理器的目标仓位
        mm = self.strategy.money_manager
        position_ratio = 1.0 if should_buy else (0.0 if should_sell else 0.5)
        
        if hasattr(mm, 'get_position_ratio'):
            try:
                position_ratio = mm.get_position_ratio(target_date_str)
                triggers.append(f'仓位管理器目标: {position_ratio:.0%}')
            except Exception as e:
                logger.debug(f"Failed to get position ratio from money manager: {e}")
        elif hasattr(mm, 'position_ratio'):
            position_ratio = mm.position_ratio if should_buy else (0.0 if should_sell else mm.position_ratio * 0.5)
        
        # 判断操作
        if position_ratio >= 0.95:
            action = 'full'
        elif position_ratio <= 0.05:
            action = 'empty'
        elif should_buy:
            action = 'increase'
        elif should_sell:
            action = 'decrease'
        else:
            action = 'hold'
        
        # 计算置信度（简单实现）
        confidence = 0.5
        if should_buy and not should_sell:
            confidence = 0.8
        elif should_sell and not should_buy:
            confidence = 0.8
        elif not should_buy and not should_sell:
            confidence = 0.5
        else:
            confidence = 0.3  # 信号冲突
        
        return DailySignal(
            date=target_date_str,
            strategy_name=self.strategy.name,
            position_ratio=position_ratio,
            action=action,
            confidence=confidence,
            triggers=triggers,
            indicator_values=indicator_values,
        )
    
    def save(self, signal: DailySignal, append: bool = True):
        """保存信号到文件
        
        Parameters
        ----------
        signal : DailySignal
            要保存的信号
        append : bool
            是否追加到现有文件
        """
        if self.output_format in ['csv', 'both']:
            self._save_csv(signal, append)
        
        if self.output_format in ['json', 'both']:
            self._save_json(signal)
    
    def _save_csv(self, signal: DailySignal, append: bool):
        """保存为 CSV"""
        csv_path = self.output_dir / f"{self.strategy.name}_signals.csv"
        
        # 转换为 DataFrame 行
        row = {
            'date': signal.date,
            'strategy': signal.strategy_name,
            'position_ratio': signal.position_ratio,
            'action': signal.action,
            'confidence': signal.confidence,
            'triggers': '|'.join(signal.triggers),
            'generated_at': signal.generated_at,
        }
        
        # 添加指标值
        for name, value in signal.indicator_values.items():
            row[f'indicator_{name}'] = value
        
        df = pd.DataFrame([row])
        
        if append and csv_path.exists():
            # 读取现有数据
            existing = pd.read_csv(csv_path)
            # 检查是否已存在同一天的记录
            if signal.date not in existing['date'].values:
                df = pd.concat([existing, df], ignore_index=True)
            else:
                # 更新现有记录
                existing.loc[existing['date'] == signal.date] = row
                df = existing
        
        df.to_csv(csv_path, index=False, encoding='utf-8-sig')
        print(f"信号已保存至: {csv_path}")
    
    def _save_json(self, signal: DailySignal):
        """保存为 JSON"""
        json_path = self.output_dir / f"{self.strategy.name}_{signal.date}.json"
        
        with open(json_path, 'w', encoding='utf-8') as f:
            f.write(signal.to_json())
        
        print(f"信号已保存至: {json_path}")
    
    def load_history(self, days: int = 30) -> pd.DataFrame:
        """加载历史信号
        
        Parameters
        ----------
        days : int
            加载最近多少天的信号
        
        Returns
        -------
        pd.DataFrame
            历史信号数据
        """
        csv_path = self.output_dir / f"{self.strategy.name}_signals.csv"
        
        if not csv_path.exists():
            return pd.DataFrame()
        
        df = pd.read_csv(csv_path)
        df['date'] = pd.to_datetime(df['date'])
        df = df.sort_values('date', ascending=False)
        
        if days > 0:
            df = df.head(days)
        
        return df


def generate_daily_signal_report(
    strategies: Dict[str, TimingStrategy],
    target_date: str = None,
    output_dir: str = 'signals',
) -> str:
    """生成多策略每日信号报告
    
    Parameters
    ----------
    strategies : Dict[str, TimingStrategy]
        策略字典
    target_date : str, optional
        目标日期
    output_dir : str
        输出目录
    
    Returns
    -------
    str
        报告内容
    """
    if target_date is None:
        target_date = date.today().strftime('%Y-%m-%d')
    
    lines = [
        "=" * 60,
        f"每日择时信号报告 - {target_date}",
        f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "=" * 60,
        "",
    ]
    
    for name, strategy in strategies.items():
        service = DailySignalService(strategy, output_dir)
        signal = service.generate(target_date)
        service.save(signal)
        
        lines.extend([
            f"【{name}】",
            signal.summary(),
            "",
        ])
    
    lines.append("=" * 60)
    
    report = "\n".join(lines)
    
    # 保存报告
    report_path = Path(output_dir) / f"daily_report_{target_date}.txt"
    report_path.write_text(report, encoding='utf-8')
    print(f"报告已保存至: {report_path}")
    
    return report

