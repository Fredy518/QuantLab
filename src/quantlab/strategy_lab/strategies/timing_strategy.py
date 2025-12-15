"""
单资产择时策略

整合 EV、CN、SG、ST、MM 组件，构建完整的择时策略
"""

from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
from dataclasses import dataclass, field
from datetime import datetime
import pandas as pd
import numpy as np

from quantlab.strategy_lab.components.environments.ev_indicator import (
    IndicatorEnvironment,
    EV_Indicator,
    EV_ERP,
    EV_Margin,
)
from quantlab.strategy_lab.components.conditions.cn_indicator import (
    IndicatorCondition,
    CN_Indicator,
    CN_MA50,
    CN_PCR,
    CN_Basis,
    CN_Range,
    CN_And,
    CN_Or,
)
from quantlab.strategy_lab.components.signals.sg_indicator import (
    IndicatorSignal,
    SG_Indicator,
    SG_ERP,
    SG_MA50,
    SG_Basis,
    SG_Extreme,
)
from quantlab.strategy_lab.components.signals.sg_composite import (
    CompositeSignal,
    SG_And,
    SG_Or,
    SG_Weighted,
)
from quantlab.strategy_lab.components.stoploss.st_indicator import (
    IndicatorStoploss,
    ST_Indicator,
    ST_MA50,
    ST_Basis,
    ST_Volatility,
    IndicatorTakeProfit,
    TP_Indicator,
    TP_ERP,
)
from quantlab.strategy_lab.components.money_managers.mm_position import (
    FixedPositionMM,
    IndicatorPositionMM,
    MultiThresholdMM,
    MM_Fixed,
    MM_Indicator,
    MM_MultiThreshold,
    MM_ERP,
)

try:
    from hikyuu import System, Stock, KData, Query, Datetime
    HAS_HIKYUU = True
except ImportError:
    HAS_HIKYUU = False


__all__ = [
    'TimingStrategy',
    'StrategyConfig',
    'TradeRecord',
    'BacktestResult',
]


@dataclass
class TradeRecord:
    """交易记录"""
    date: datetime
    action: str  # 'BUY' 或 'SELL'
    price: float
    position: float  # 仓位比例
    trigger: str  # 触发来源：'SG', 'ST', 'TP', 'CN', 'EV'
    indicator_values: Dict[str, float] = field(default_factory=dict)


@dataclass
class BacktestResult:
    """回测结果"""
    trades: List[TradeRecord]
    equity_curve: pd.Series
    benchmark: pd.Series
    
    # 绩效指标
    total_return: float = 0.0
    annual_return: float = 0.0
    volatility: float = 0.0
    sharpe_ratio: float = 0.0
    max_drawdown: float = 0.0
    win_rate: float = 0.0
    total_trades: int = 0
    
    # 归因
    trigger_counts: Dict[str, int] = field(default_factory=dict)


@dataclass
class StrategyConfig:
    """策略配置"""
    name: str
    target: str  # 标的代码，如 '000300.SH'
    
    # 组件配置
    environment: Optional[Dict[str, Any]] = None
    condition: Optional[Dict[str, Any]] = None
    signal: Optional[Dict[str, Any]] = None
    stoploss: Optional[Dict[str, Any]] = None
    take_profit: Optional[Dict[str, Any]] = None
    money_manager: Optional[Dict[str, Any]] = None
    
    # 回测参数
    start_date: str = '2007-01-01'
    end_date: Optional[str] = None
    initial_capital: float = 1000000.0
    commission: float = 0.001


class TimingStrategy:
    """
    单资产择时策略
    
    整合各组件，实现完整的择时逻辑：
    1. EV 判断市场环境是否允许交易
    2. CN 判断系统是否有效
    3. SG 产生买卖信号
    4. ST/TP 控制出场
    5. MM 控制仓位
    """
    
    def __init__(
        self,
        name: str = 'TimingStrategy',
        environment=None,
        condition=None,
        signal=None,
        stoploss=None,
        take_profit=None,
        money_manager=None
    ):
        """
        Parameters
        ----------
        name : str
            策略名称
        environment : IndicatorEnvironment, optional
            市场环境组件
        condition : IndicatorCondition, optional
            系统条件组件
        signal : IndicatorSignal, optional
            信号组件
        stoploss : IndicatorStoploss, optional
            止损组件
        take_profit : IndicatorTakeProfit, optional
            止盈组件
        money_manager : MoneyManagerBase, optional
            资金管理组件
        """
        self.name = name
        self.environment = environment
        self.condition = condition
        self.signal = signal
        self.stoploss = stoploss
        self.take_profit = take_profit
        self.money_manager = money_manager or MM_Fixed(1.0)
        
        # 状态
        self._position = 0.0  # 当前仓位
        self._trades: List[TradeRecord] = []
    
    @classmethod
    def from_config(cls, config: StrategyConfig) -> 'TimingStrategy':
        """
        从配置创建策略
        
        Parameters
        ----------
        config : StrategyConfig
            策略配置
        
        Returns
        -------
        TimingStrategy
        """
        # 创建环境组件
        environment = None
        if config.environment:
            env_cfg = config.environment
            if env_cfg.get('type') == 'indicator':
                environment = EV_Indicator(
                    indicator_file=env_cfg['indicator_file'],
                    column=env_cfg['column'],
                    threshold=env_cfg['threshold'],
                    direction=env_cfg.get('direction', 'above'),
                    name=env_cfg.get('name', 'EV')
                )
        
        # 创建条件组件
        condition = None
        if config.condition:
            cn_cfg = config.condition
            if cn_cfg.get('type') == 'indicator':
                condition = CN_Indicator(
                    indicator_file=cn_cfg['indicator_file'],
                    column=cn_cfg['column'],
                    threshold=cn_cfg['threshold'],
                    direction=cn_cfg.get('direction', 'below'),
                    name=cn_cfg.get('name', 'CN')
                )
            elif cn_cfg.get('type') == 'range':
                condition = CN_Range(
                    indicator_file=cn_cfg['indicator_file'],
                    column=cn_cfg['column'],
                    low_threshold=cn_cfg['low_threshold'],
                    high_threshold=cn_cfg['high_threshold'],
                    name=cn_cfg.get('name', 'CN_Range')
                )
        
        # 创建信号组件
        signal = None
        if config.signal:
            sg_cfg = config.signal
            if sg_cfg.get('type') == 'indicator':
                signal = SG_Indicator(
                    indicator_file=sg_cfg['indicator_file'],
                    column=sg_cfg['column'],
                    buy_threshold=sg_cfg['buy_threshold'],
                    sell_threshold=sg_cfg['sell_threshold'],
                    signal_type=sg_cfg.get('signal_type', 'contrarian'),
                    name=sg_cfg.get('name', 'SG')
                )
            elif sg_cfg.get('type') == 'composite':
                # 创建组合信号
                components = []
                for comp_cfg in sg_cfg.get('components', []):
                    comp = SG_Indicator(
                        indicator_file=comp_cfg['indicator_file'],
                        column=comp_cfg['column'],
                        buy_threshold=comp_cfg['buy_threshold'],
                        sell_threshold=comp_cfg['sell_threshold'],
                        signal_type=comp_cfg.get('signal_type', 'contrarian'),
                        name=comp_cfg.get('name', 'SG_Component')
                    )
                    components.append(comp)
                
                logic = sg_cfg.get('logic', 'AND')
                if logic == 'AND':
                    signal = SG_And(*components)
                else:
                    signal = SG_Or(*components)
        
        # 创建止损组件
        stoploss = None
        if config.stoploss:
            st_cfg = config.stoploss
            if st_cfg.get('type') == 'indicator':
                stoploss = ST_Indicator(
                    indicator_file=st_cfg['indicator_file'],
                    column=st_cfg['column'],
                    threshold=st_cfg['threshold'],
                    direction=st_cfg.get('direction', 'above'),
                    name=st_cfg.get('name', 'ST')
                )
        
        # 创建止盈组件
        take_profit = None
        if config.take_profit:
            tp_cfg = config.take_profit
            if tp_cfg.get('type') == 'indicator':
                take_profit = TP_Indicator(
                    indicator_file=tp_cfg['indicator_file'],
                    column=tp_cfg['column'],
                    threshold=tp_cfg['threshold'],
                    direction=tp_cfg.get('direction', 'below'),
                    name=tp_cfg.get('name', 'TP')
                )
        
        # 创建资金管理组件
        money_manager = None
        if config.money_manager:
            mm_cfg = config.money_manager
            if mm_cfg.get('type') == 'fixed':
                money_manager = MM_Fixed(
                    position_ratio=mm_cfg.get('position_ratio', 1.0)
                )
            elif mm_cfg.get('type') == 'indicator':
                money_manager = MM_Indicator(
                    indicator_file=mm_cfg['indicator_file'],
                    column=mm_cfg['column'],
                    min_position=mm_cfg.get('min_position', 0.0),
                    max_position=mm_cfg.get('max_position', 1.0),
                    low_threshold=mm_cfg.get('low_threshold'),
                    high_threshold=mm_cfg.get('high_threshold'),
                    signal_type=mm_cfg.get('signal_type', 'momentum'),
                    name=mm_cfg.get('name', 'MM')
                )
        
        return cls(
            name=config.name,
            environment=environment,
            condition=condition,
            signal=signal,
            stoploss=stoploss,
            take_profit=take_profit,
            money_manager=money_manager
        )
    
    def should_buy(self, date) -> Tuple[bool, str]:
        """
        判断是否应该买入
        
        Parameters
        ----------
        date : datetime or str
            日期
        
        Returns
        -------
        Tuple[bool, str]
            (是否买入, 触发来源)
        """
        # 检查环境
        if self.environment is not None:
            if not self.environment.is_valid(date):
                return False, 'EV_BLOCKED'
        
        # 检查条件
        if self.condition is not None:
            if not self.condition.is_valid(date):
                return False, 'CN_BLOCKED'
        
        # 检查信号
        if self.signal is not None:
            if self.signal.should_buy(date):
                return True, 'SG'
        
        return False, ''
    
    def should_sell(self, date) -> Tuple[bool, str]:
        """
        判断是否应该卖出
        
        Parameters
        ----------
        date : datetime or str
            日期
        
        Returns
        -------
        Tuple[bool, str]
            (是否卖出, 触发来源)
        """
        # 检查止损
        if self.stoploss is not None:
            if self.stoploss.should_stop(date):
                return True, 'ST'
        
        # 检查止盈
        if self.take_profit is not None:
            if self.take_profit.should_take_profit(date):
                return True, 'TP'
        
        # 检查环境（环境变差时卖出）
        if self.environment is not None:
            if not self.environment.is_valid(date):
                return True, 'EV'
        
        # 检查条件（条件不满足时卖出）
        if self.condition is not None:
            if not self.condition.is_valid(date):
                return True, 'CN'
        
        # 检查信号
        if self.signal is not None:
            if self.signal.should_sell(date):
                return True, 'SG'
        
        return False, ''
    
    def get_position_ratio(self, date) -> float:
        """获取仓位比例"""
        return self.money_manager.get_position_ratio(date)
    
    def get_indicator_values(self, date) -> Dict[str, float]:
        """获取各组件的指标值"""
        values = {}
        
        if self.environment is not None and hasattr(self.environment, 'get_value'):
            val = self.environment.get_value(date)
            if val is not None:
                values['EV'] = val
        
        if self.condition is not None and hasattr(self.condition, 'get_value'):
            val = self.condition.get_value(date)
            if val is not None:
                values['CN'] = val
        
        if self.signal is not None and hasattr(self.signal, 'get_value'):
            val = self.signal.get_value(date)
            if val is not None:
                values['SG'] = val
        
        return values
    
    def run_backtest(
        self,
        price_data: pd.DataFrame,
        start_date: str = '2007-01-01',
        end_date: Optional[str] = None,
        initial_capital: float = 1000000.0,
        commission: float = 0.001,
        rebalance_freq: str = 'daily'  # 'daily', 'weekly', 'monthly'
    ) -> BacktestResult:
        """
        运行回测
        
        Parameters
        ----------
        price_data : pd.DataFrame
            价格数据，需包含 'close' 列，index 为日期
        start_date : str
            开始日期
        end_date : str, optional
            结束日期
        initial_capital : float
            初始资金
        commission : float
            手续费率
        
        Returns
        -------
        BacktestResult
            回测结果
        """
        # 筛选日期范围
        data = price_data.copy()
        data = data[data.index >= start_date]
        if end_date:
            data = data[data.index <= end_date]
        
        if data.empty:
            raise ValueError("No data in specified date range")
        
        # 初始化
        self._position = 0.0
        self._trades = []
        cash = initial_capital
        holdings = 0  # 使用整数持仓
        equity_curve = []
        trigger_counts = {'SG': 0, 'ST': 0, 'TP': 0, 'EV': 0, 'CN': 0, 'MM': 0}
        last_rebalance_period = None
        
        # 检查是否使用多阈值仓位管理（渐进式调整）
        use_progressive_positioning = hasattr(self.money_manager, 'thresholds') and hasattr(self.money_manager, 'positions')
        
        # 逐日回测
        for date, row in data.iterrows():
            price = row['close']
            
            # 判断是否应该调仓
            should_rebalance = False
            if rebalance_freq == 'weekly':
                # 周度调仓：只在周五调仓
                if date.weekday() == 4:  # Friday
                    current_period = (date.year, date.isocalendar()[1])  # (year, week)
                    if last_rebalance_period != current_period:
                        should_rebalance = True
                        last_rebalance_period = current_period
            elif rebalance_freq == 'monthly':
                # 月度调仓：月末调仓（每月只调仓一次）
                current_period = (date.year, date.month)  # (year, month)
                if last_rebalance_period != current_period:
                    if len(data) > 0:
                        try:
                            next_date = data.index[data.index.get_loc(date) + 1]
                            if next_date.month != date.month:
                                should_rebalance = True
                                last_rebalance_period = current_period
                        except (IndexError, KeyError):
                            should_rebalance = True  # 最后一天
                            last_rebalance_period = current_period
            else:  # daily
                should_rebalance = True
            
            # 如果使用渐进式仓位管理，需要考虑环境/条件/止损等风控
            if use_progressive_positioning and should_rebalance:
                # 首先检查环境和条件是否允许交易
                if self.environment and not self.environment.is_valid(date):
                    # 环境不允许交易，保持当前仓位不变
                    equity = cash + holdings * price
                    equity_curve.append({'date': date, 'equity': equity})
                    continue

                if self.condition and not self.condition.is_valid(date):
                    # 条件不允许交易，保持当前仓位不变
                    equity = cash + holdings * price
                    equity_curve.append({'date': date, 'equity': equity})
                    continue

                # 检查止盈是否触发强制平仓
                if self.take_profit and self.take_profit.should_take_profit(date) and holdings > 0:
                    # 触发止盈，强制平仓
                    sell_size = holdings
                    sell_value = sell_size * price
                    cash = cash + sell_value * (1 - commission)
                    holdings = 0
                    self._position = 0.0

                    # 记录交易
                    trade = TradeRecord(
                        date=date,
                        action='TAKE_PROFIT',
                        price=price,
                        position=0.0,
                        trigger='TP',
                        indicator_values=self.get_indicator_values(date)
                    )
                    self._trades.append(trade)
                    trigger_counts['TP'] = trigger_counts.get('TP', 0) + 1

                    equity = cash + holdings * price
                    equity_curve.append({'date': date, 'equity': equity})
                    continue

                # 检查止损是否强制平仓
                if self.stoploss and self.stoploss.should_stop(date) and holdings > 0:
                    # 触发止损，强制平仓
                    sell_size = holdings
                    sell_value = sell_size * price
                    cash = cash + sell_value * (1 - commission)
                    holdings = 0
                    self._position = 0.0

                    # 记录交易
                    trade = TradeRecord(
                        date=date,
                        action='STOP_LOSS',
                        price=price,
                        position=0.0,
                        trigger='ST',
                        indicator_values=self.get_indicator_values(date)
                    )
                    self._trades.append(trade)
                    trigger_counts['ST'] = trigger_counts.get('ST', 0) + 1

                    equity = cash + holdings * price
                    equity_curve.append({'date': date, 'equity': equity})
                    continue

                # 检查信号组件是否建议卖出（仅当有持仓时）
                if self.signal and holdings > 0:
                    should_sell_signal, sell_trigger = self.should_sell(date)
                    if should_sell_signal:
                        # 信号建议卖出，强制平仓
                        sell_size = holdings
                        sell_value = sell_size * price
                        cash = cash + sell_value * (1 - commission)
                        holdings = 0
                        self._position = 0.0

                        # 记录交易
                        trade = TradeRecord(
                            date=date,
                            action='SELL',
                            price=price,
                            position=0.0,
                            trigger=sell_trigger,
                            indicator_values=self.get_indicator_values(date)
                        )
                        self._trades.append(trade)
                        trigger_counts[sell_trigger] = trigger_counts.get(sell_trigger, 0) + 1

                        equity = cash + holdings * price
                        equity_curve.append({'date': date, 'equity': equity})
                        continue

                # 计算目标仓位
                target_position_ratio = self.get_position_ratio(date)

                # 如果目标仓位为 None 或 NaN，跳过
                if target_position_ratio is None or (isinstance(target_position_ratio, float) and np.isnan(target_position_ratio)):
                    equity = cash + holdings * price
                    equity_curve.append({'date': date, 'equity': equity})
                    continue

                # 检查信号组件是否允许买入（仅当需要增加仓位时）
                # 如果信号组件返回不应买入，则限制目标仓位不能高于当前仓位
                equity_before = cash + holdings * price
                current_position_value = holdings * price
                current_position_ratio = current_position_value / equity_before if equity_before > 0 else 0.0

                if self.signal and target_position_ratio > current_position_ratio:
                    should_buy_signal, _ = self.should_buy(date)
                    if not should_buy_signal:
                        # 信号不建议买入，保持当前仓位
                        target_position_ratio = current_position_ratio

                # 计算目标持仓价值
                target_value = equity_before * target_position_ratio
                target_size = int(target_value / price)  # 使用 int() 取整

                current_size = holdings  # holdings 已经是整数
                size_diff = target_size - current_size

                # 根据仓位差异执行买入或卖出
                if size_diff > 0:
                    # 需要买入
                    buy_size = size_diff
                    buy_value = buy_size * price
                    # 考虑佣金：实际需要支付的现金 = 买入金额 * (1 + commission)
                    required_cash = buy_value * (1 + commission)
                    
                    if required_cash <= cash:
                        # 有足够现金，直接买入
                        actual_buy_value = buy_value
                        actual_commission = buy_value * commission
                        holdings += buy_size
                        cash = cash - actual_buy_value - actual_commission
                    else:
                        # 现金不足，买入最大可用金额（向下取整）
                        max_buy_value = cash / (1 + commission)
                        max_buy_size = int(max_buy_value / price)
                        if max_buy_size > 0:
                            actual_buy_value = max_buy_size * price
                            actual_commission = actual_buy_value * commission
                            holdings += max_buy_size
                            cash = cash - actual_buy_value - actual_commission
                        else:
                            actual_buy_value = 0
                            actual_commission = 0
                    
                    # 记录交易（只在有实际交易时记录）
                    if actual_buy_value > 0:
                        trade = TradeRecord(
                            date=date,
                            action='REBALANCE',
                            price=price,
                            position=target_position_ratio,
                            trigger='REBALANCE',
                            indicator_values=self.get_indicator_values(date)
                        )
                        self._trades.append(trade)
                        trigger_counts['MM'] = trigger_counts.get('MM', 0) + 1
                elif size_diff < 0:
                    # 需要卖出
                    sell_size = min(abs(size_diff), holdings)  # 防护性检查：不能卖出超过持有数量
                    if sell_size > 0:
                        sell_value = sell_size * price
                        # 考虑佣金：实际收到的现金 = 卖出金额 * (1 - commission)
                        actual_sell_value = sell_value * (1 - commission)
                        actual_commission = sell_value * commission
                        
                        holdings -= sell_size
                        cash = cash + actual_sell_value
                        
                        # 记录交易
                        trade = TradeRecord(
                            date=date,
                            action='REBALANCE',
                            price=price,
                            position=target_position_ratio,
                            trigger='REBALANCE',
                            indicator_values=self.get_indicator_values(date)
                        )
                        self._trades.append(trade)
                        trigger_counts['MM'] = trigger_counts.get('MM', 0) + 1
                
                # 更新仓位（即使没有交易也更新，因为目标仓位可能变化）
                self._position = target_position_ratio
            
            # 如果不使用渐进式仓位管理，使用原来的全进全出逻辑
            elif not use_progressive_positioning:
                if self._position == 0:
                    # 无持仓，检查买入信号
                    should_buy, trigger = self.should_buy(date)
                    if should_buy:
                        # 计算交易前的权益（用于计算买入金额）
                        equity_before = cash + holdings * price
                        
                        # 计算仓位
                        position_ratio = self.get_position_ratio(date)
                        
                        # 计算目标买入金额
                        target_buy_value = equity_before * position_ratio
                        # 总支出 = 买入金额 + 佣金 = buy_value * (1 + commission)
                        # 确保总支出不超过可用现金
                        max_buy_value = cash / (1 + commission)
                        actual_buy_value = min(target_buy_value, max_buy_value)
                        
                        # 计算买入数量（统一使用整数持仓）
                        buy_size = int(actual_buy_value / price)
                        if buy_size > 0:
                            actual_buy_value = buy_size * price
                            actual_commission = actual_buy_value * commission
                            
                            # 买入
                            holdings = buy_size  # 整数持仓
                            cash = cash - actual_buy_value - actual_commission
                            self._position = position_ratio
                            
                            # 记录交易
                            trade = TradeRecord(
                                date=date,
                                action='BUY',
                                price=price,
                                position=position_ratio,
                                trigger=trigger,
                                indicator_values=self.get_indicator_values(date)
                            )
                            self._trades.append(trade)
                            trigger_counts[trigger] = trigger_counts.get(trigger, 0) + 1
                else:
                    # 有持仓，检查卖出信号
                    should_sell, trigger = self.should_sell(date)
                    if should_sell:
                        # 卖出（整数持仓）
                        sell_size = holdings  # holdings 已经是整数
                        sell_value = sell_size * price
                        cash = cash + sell_value * (1 - commission)
                        holdings = 0
                        self._position = 0.0
                        
                        # 记录交易
                        trade = TradeRecord(
                            date=date,
                            action='SELL',
                            price=price,
                            position=0.0,
                            trigger=trigger,
                            indicator_values=self.get_indicator_values(date)
                        )
                        self._trades.append(trade)
                        trigger_counts[trigger] = trigger_counts.get(trigger, 0) + 1
            
            # 交易后计算并记录当日权益（确保最后一天交易也被记录）
            equity = cash + holdings * price
            equity_curve.append({'date': date, 'equity': equity})
        
        # 转换为 DataFrame
        equity_df = pd.DataFrame(equity_curve).set_index('date')['equity']
        
        # 计算绩效指标
        total_return = (equity_df.iloc[-1] / initial_capital - 1) * 100
        
        # 年化收益率
        years = (equity_df.index[-1] - equity_df.index[0]).days / 365.25
        annual_return = ((equity_df.iloc[-1] / initial_capital) ** (1/years) - 1) * 100 if years > 0 else 0
        
        # 波动率
        daily_returns = equity_df.pct_change().dropna()
        volatility = daily_returns.std() * np.sqrt(252) * 100
        
        # 夏普比率
        sharpe_ratio = (annual_return / volatility) if volatility > 0 else 0
        
        # 最大回撤
        cummax = equity_df.cummax()
        drawdown = (equity_df - cummax) / cummax
        max_drawdown = abs(drawdown.min()) * 100
        
        # 胜率
        buy_trades = [t for t in self._trades if t.action == 'BUY']
        sell_trades = [t for t in self._trades if t.action == 'SELL']
        
        wins = 0
        for i, sell in enumerate(sell_trades):
            if i < len(buy_trades):
                if sell.price > buy_trades[i].price:
                    wins += 1
        
        win_rate = (wins / len(sell_trades) * 100) if sell_trades else 0
        
        # 基准收益
        benchmark = data['close'] / data['close'].iloc[0] * initial_capital
        
        return BacktestResult(
            trades=self._trades,
            equity_curve=equity_df,
            benchmark=benchmark,
            total_return=total_return,
            annual_return=annual_return,
            volatility=volatility,
            sharpe_ratio=sharpe_ratio,
            max_drawdown=max_drawdown,
            win_rate=win_rate,
            total_trades=len(self._trades),
            trigger_counts=trigger_counts
        )
    
    def __repr__(self):
        components = []
        if self.environment:
            components.append(f"EV={self.environment}")
        if self.condition:
            components.append(f"CN={self.condition}")
        if self.signal:
            components.append(f"SG={self.signal}")
        if self.stoploss:
            components.append(f"ST={self.stoploss}")
        if self.take_profit:
            components.append(f"TP={self.take_profit}")
        if self.money_manager:
            components.append(f"MM={self.money_manager}")
        
        return f"TimingStrategy({self.name}, {', '.join(components)})"

