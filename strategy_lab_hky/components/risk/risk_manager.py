# -*- coding: utf-8 -*-
"""
风险控制模块

提供全面的风险管理功能：
- 回撤控制
- 波动率缩放
- 最大持仓限制
- 连续亏损保护
- 动态止损
- 风险预算
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
from datetime import datetime, timedelta
import numpy as np
import pandas as pd
import logging

# 获取日志记录器
logger = logging.getLogger('strategy_lab_hky.risk')


__all__ = [
    'RiskConfig',
    'RiskManager',
    'DrawdownController',
    'VolatilityScaler',
    'PositionLimiter',
    'LossStreakProtector',
    'DynamicStopLoss',
    'RiskBudget',
    'RiskSignal',
    'CompositeRiskManager',
]


@dataclass
class RiskSignal:
    """风险信号"""
    
    signal_type: str  # 'reduce', 'exit', 'pause', 'resume'
    source: str  # 风控模块名称
    reason: str
    timestamp: datetime = field(default_factory=datetime.now)
    severity: str = 'warning'  # 'info', 'warning', 'critical'
    suggested_action: str = ''
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __str__(self) -> str:
        return f"[{self.severity.upper()}] {self.source}: {self.reason}"


@dataclass
class RiskConfig:
    """风险控制配置"""
    
    # 回撤控制
    max_drawdown: float = 0.20  # 最大回撤限制
    drawdown_warning: float = 0.10  # 回撤预警阈值
    drawdown_reduce_ratio: float = 0.50  # 触发预警时减仓比例
    
    # 波动率控制
    target_volatility: float = 0.15  # 目标年化波动率
    volatility_lookback: int = 20  # 波动率计算窗口
    volatility_scale_min: float = 0.2  # 最小波动率缩放
    volatility_scale_max: float = 2.0  # 最大波动率缩放
    
    # 持仓限制
    max_position: float = 1.0  # 最大仓位
    min_position: float = 0.0  # 最小仓位
    position_step: float = 0.1  # 仓位调整步长
    
    # 连续亏损保护
    max_loss_streak: int = 3  # 最大连续亏损次数
    loss_streak_pause_days: int = 5  # 暂停交易天数
    
    # 动态止损
    trailing_stop: float = 0.05  # 跟踪止损比例
    atr_stop_multiple: float = 2.0  # ATR 止损倍数
    
    # 风险预算
    daily_var_limit: float = 0.02  # 日 VaR 限制
    weekly_var_limit: float = 0.05  # 周 VaR 限制
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'max_drawdown': self.max_drawdown,
            'drawdown_warning': self.drawdown_warning,
            'drawdown_reduce_ratio': self.drawdown_reduce_ratio,
            'target_volatility': self.target_volatility,
            'volatility_lookback': self.volatility_lookback,
            'volatility_scale_min': self.volatility_scale_min,
            'volatility_scale_max': self.volatility_scale_max,
            'max_position': self.max_position,
            'min_position': self.min_position,
            'max_loss_streak': self.max_loss_streak,
            'trailing_stop': self.trailing_stop,
            'atr_stop_multiple': self.atr_stop_multiple,
            'daily_var_limit': self.daily_var_limit,
            'weekly_var_limit': self.weekly_var_limit,
        }


class BaseRiskController(ABC):
    """风控模块基类"""
    
    def __init__(self, name: str = 'BaseRisk'):
        self.name = name
        self._signals: List[RiskSignal] = []
    
    @abstractmethod
    def check(self, context: Dict[str, Any]) -> Optional[RiskSignal]:
        """检查风险
        
        Parameters
        ----------
        context : Dict
            上下文信息，包括当前仓位、收益、价格等
        
        Returns
        -------
        RiskSignal or None
            如果有风险，返回风险信号
        """
        pass
    
    def reset(self):
        """重置状态"""
        self._signals.clear()
    
    @property
    def signals(self) -> List[RiskSignal]:
        """获取所有信号"""
        return self._signals.copy()


class DrawdownController(BaseRiskController):
    """回撤控制器
    
    监控回撤水平，在达到预警/限制阈值时发出信号
    
    Examples
    --------
    >>> controller = DrawdownController(
    ...     max_drawdown=0.20,
    ...     warning_threshold=0.10,
    ...     reduce_ratio=0.5
    ... )
    >>> signal = controller.check({
    ...     'current_value': 90,
    ...     'peak_value': 100,
    ... })
    """
    
    def __init__(
        self,
        max_drawdown: float = 0.20,
        warning_threshold: float = 0.10,
        reduce_ratio: float = 0.5,
    ):
        super().__init__('DrawdownController')
        self.max_drawdown = max_drawdown
        self.warning_threshold = warning_threshold
        self.reduce_ratio = reduce_ratio
        
        self._peak_value = 0.0
        self._in_warning = False
    
    def check(self, context: Dict[str, Any]) -> Optional[RiskSignal]:
        current_value = context.get('current_value', context.get('equity', 0))
        peak_value = context.get('peak_value', self._peak_value)
        
        # 更新峰值
        if current_value > self._peak_value:
            self._peak_value = current_value
            peak_value = current_value
        
        if peak_value <= 0:
            return None
        
        # 计算回撤
        drawdown = (peak_value - current_value) / peak_value
        
        # 检查最大回撤
        if drawdown >= self.max_drawdown:
            signal = RiskSignal(
                signal_type='exit',
                source=self.name,
                reason=f'回撤达到最大限制: {drawdown:.1%} >= {self.max_drawdown:.1%}',
                severity='critical',
                suggested_action='立即清仓',
                metadata={'drawdown': drawdown, 'threshold': self.max_drawdown}
            )
            self._signals.append(signal)
            return signal
        
        # 检查预警阈值
        if drawdown >= self.warning_threshold and not self._in_warning:
            self._in_warning = True
            signal = RiskSignal(
                signal_type='reduce',
                source=self.name,
                reason=f'回撤达到预警: {drawdown:.1%} >= {self.warning_threshold:.1%}',
                severity='warning',
                suggested_action=f'减仓至 {self.reduce_ratio:.0%}',
                metadata={'drawdown': drawdown, 'reduce_to': self.reduce_ratio}
            )
            self._signals.append(signal)
            return signal
        
        # 回撤恢复
        if drawdown < self.warning_threshold * 0.5 and self._in_warning:
            self._in_warning = False
            signal = RiskSignal(
                signal_type='resume',
                source=self.name,
                reason=f'回撤恢复: {drawdown:.1%}',
                severity='info',
                suggested_action='可恢复正常仓位',
            )
            self._signals.append(signal)
            return signal
        
        return None
    
    def reset(self):
        super().reset()
        self._peak_value = 0.0
        self._in_warning = False


class VolatilityScaler(BaseRiskController):
    """波动率缩放器
    
    根据市场波动率动态调整仓位
    
    Examples
    --------
    >>> scaler = VolatilityScaler(
    ...     target_volatility=0.15,
    ...     lookback=20
    ... )
    >>> scale = scaler.get_scale(returns_series)
    """
    
    def __init__(
        self,
        target_volatility: float = 0.15,
        lookback: int = 20,
        scale_min: float = 0.2,
        scale_max: float = 2.0,
        annualization: int = 252,
    ):
        super().__init__('VolatilityScaler')
        self.target_volatility = target_volatility
        self.lookback = lookback
        self.scale_min = scale_min
        self.scale_max = scale_max
        self.annualization = annualization
        
        self._current_scale = 1.0
    
    def get_scale(self, returns: pd.Series) -> float:
        """计算波动率缩放因子
        
        Parameters
        ----------
        returns : pd.Series
            收益率序列
        
        Returns
        -------
        float
            缩放因子
        """
        if len(returns) < self.lookback:
            return 1.0
        
        # 计算实际波动率
        recent_returns = returns.tail(self.lookback)
        realized_vol = recent_returns.std() * np.sqrt(self.annualization)
        
        if realized_vol <= 0:
            return 1.0
        
        # 计算缩放因子
        scale = self.target_volatility / realized_vol
        scale = np.clip(scale, self.scale_min, self.scale_max)
        
        self._current_scale = scale
        return scale
    
    def check(self, context: Dict[str, Any]) -> Optional[RiskSignal]:
        returns = context.get('returns')
        if returns is None or len(returns) < self.lookback:
            return None
        
        scale = self.get_scale(returns)
        
        if scale < 0.5:
            signal = RiskSignal(
                signal_type='reduce',
                source=self.name,
                reason=f'波动率过高，缩放因子 {scale:.2f}',
                severity='warning',
                suggested_action=f'仓位缩放至 {scale:.0%}',
                metadata={'scale': scale}
            )
            self._signals.append(signal)
            return signal
        
        return None
    
    @property
    def current_scale(self) -> float:
        """当前缩放因子"""
        return self._current_scale


class PositionLimiter(BaseRiskController):
    """持仓限制器
    
    限制最大/最小仓位，防止过度集中
    """
    
    def __init__(
        self,
        max_position: float = 1.0,
        min_position: float = 0.0,
        step: float = 0.1,
    ):
        super().__init__('PositionLimiter')
        self.max_position = max_position
        self.min_position = min_position
        self.step = step
    
    def limit(self, target_position: float) -> float:
        """限制仓位
        
        Parameters
        ----------
        target_position : float
            目标仓位
        
        Returns
        -------
        float
            限制后的仓位
        """
        return np.clip(target_position, self.min_position, self.max_position)
    
    def round_to_step(self, position: float) -> float:
        """将仓位四舍五入到步长"""
        return round(position / self.step) * self.step
    
    def check(self, context: Dict[str, Any]) -> Optional[RiskSignal]:
        current_position = context.get('position', 0)
        
        if current_position > self.max_position:
            signal = RiskSignal(
                signal_type='reduce',
                source=self.name,
                reason=f'仓位超限: {current_position:.0%} > {self.max_position:.0%}',
                severity='warning',
                suggested_action=f'减仓至 {self.max_position:.0%}',
            )
            self._signals.append(signal)
            return signal
        
        return None


class LossStreakProtector(BaseRiskController):
    """连续亏损保护
    
    在连续亏损后暂停交易，防止情绪化决策
    """
    
    def __init__(
        self,
        max_streak: int = 3,
        pause_periods: int = 5,
    ):
        super().__init__('LossStreakProtector')
        self.max_streak = max_streak
        self.pause_periods = pause_periods
        
        self._loss_streak = 0
        self._pause_until = None
    
    def record_trade(self, is_win: bool):
        """记录交易结果
        
        Parameters
        ----------
        is_win : bool
            是否盈利
        """
        if is_win:
            self._loss_streak = 0
        else:
            self._loss_streak += 1
    
    def check(self, context: Dict[str, Any]) -> Optional[RiskSignal]:
        current_date = context.get('date', datetime.now())
        
        # 检查是否在暂停期
        if self._pause_until and current_date < self._pause_until:
            return RiskSignal(
                signal_type='pause',
                source=self.name,
                reason=f'暂停交易中，恢复日期: {self._pause_until}',
                severity='info',
            )
        
        # 检查连续亏损
        if self._loss_streak >= self.max_streak:
            self._pause_until = current_date + timedelta(days=self.pause_periods)
            signal = RiskSignal(
                signal_type='pause',
                source=self.name,
                reason=f'连续亏损 {self._loss_streak} 次，暂停交易',
                severity='warning',
                suggested_action=f'暂停至 {self._pause_until}',
                metadata={'loss_streak': self._loss_streak}
            )
            self._signals.append(signal)
            self._loss_streak = 0  # 重置
            return signal
        
        return None
    
    @property
    def is_paused(self) -> bool:
        """是否处于暂停状态"""
        if self._pause_until is None:
            return False
        return datetime.now() < self._pause_until
    
    def reset(self):
        super().reset()
        self._loss_streak = 0
        self._pause_until = None


class DynamicStopLoss(BaseRiskController):
    """动态止损
    
    支持跟踪止损和 ATR 止损
    """
    
    def __init__(
        self,
        trailing_stop: float = 0.05,
        atr_multiple: float = 2.0,
        atr_period: int = 14,
    ):
        super().__init__('DynamicStopLoss')
        self.trailing_stop = trailing_stop
        self.atr_multiple = atr_multiple
        self.atr_period = atr_period
        
        self._entry_price = 0.0
        self._highest_price = 0.0
        self._stop_price = 0.0
    
    def set_entry(self, price: float):
        """设置入场价格"""
        self._entry_price = price
        self._highest_price = price
        self._stop_price = price * (1 - self.trailing_stop)
    
    def update(self, current_price: float, atr: float = None):
        """更新止损价格
        
        Parameters
        ----------
        current_price : float
            当前价格
        atr : float, optional
            ATR 值
        """
        if current_price > self._highest_price:
            self._highest_price = current_price
            
            # 跟踪止损
            trailing_stop_price = current_price * (1 - self.trailing_stop)
            
            # ATR 止损
            if atr is not None:
                atr_stop_price = current_price - self.atr_multiple * atr
                self._stop_price = max(self._stop_price, trailing_stop_price, atr_stop_price)
            else:
                self._stop_price = max(self._stop_price, trailing_stop_price)
    
    def check(self, context: Dict[str, Any]) -> Optional[RiskSignal]:
        current_price = context.get('price', 0)
        atr = context.get('atr')
        
        if self._entry_price <= 0:
            return None
        
        # 更新止损
        self.update(current_price, atr)
        
        # 检查是否触发止损
        if current_price <= self._stop_price:
            loss_pct = (current_price - self._entry_price) / self._entry_price
            signal = RiskSignal(
                signal_type='exit',
                source=self.name,
                reason=f'触发动态止损: 价格 {current_price:.2f} <= 止损价 {self._stop_price:.2f}',
                severity='critical',
                suggested_action='止损出场',
                metadata={
                    'entry_price': self._entry_price,
                    'stop_price': self._stop_price,
                    'loss_pct': loss_pct,
                }
            )
            self._signals.append(signal)
            return signal
        
        return None
    
    @property
    def stop_price(self) -> float:
        """当前止损价"""
        return self._stop_price
    
    def reset(self):
        super().reset()
        self._entry_price = 0.0
        self._highest_price = 0.0
        self._stop_price = 0.0


class RiskBudget(BaseRiskController):
    """风险预算
    
    基于 VaR 的风险预算管理
    """
    
    def __init__(
        self,
        daily_var_limit: float = 0.02,
        weekly_var_limit: float = 0.05,
        confidence_level: float = 0.95,
    ):
        super().__init__('RiskBudget')
        self.daily_var_limit = daily_var_limit
        self.weekly_var_limit = weekly_var_limit
        self.confidence_level = confidence_level
    
    def calculate_var(self, returns: pd.Series, confidence: float = None) -> float:
        """计算历史 VaR
        
        Parameters
        ----------
        returns : pd.Series
            收益率序列
        confidence : float, optional
            置信水平
        
        Returns
        -------
        float
            VaR 值（正数表示损失）
        """
        if confidence is None:
            confidence = self.confidence_level
        
        if len(returns) < 10:
            return 0.0
        
        var = -np.percentile(returns, (1 - confidence) * 100)
        return max(var, 0)
    
    def check(self, context: Dict[str, Any]) -> Optional[RiskSignal]:
        returns = context.get('returns')
        if returns is None or len(returns) < 20:
            return None
        
        # 计算日 VaR
        daily_var = self.calculate_var(returns.tail(252))
        
        if daily_var > self.daily_var_limit:
            signal = RiskSignal(
                signal_type='reduce',
                source=self.name,
                reason=f'日 VaR 超限: {daily_var:.2%} > {self.daily_var_limit:.2%}',
                severity='warning',
                suggested_action='降低仓位',
                metadata={'daily_var': daily_var}
            )
            self._signals.append(signal)
            return signal
        
        # 计算周 VaR（使用5日滚动收益）
        if len(returns) >= 5:
            weekly_returns = returns.rolling(5).sum().dropna()
            if len(weekly_returns) >= 20:
                weekly_var = self.calculate_var(weekly_returns)
                
                if weekly_var > self.weekly_var_limit:
                    signal = RiskSignal(
                        signal_type='reduce',
                        source=self.name,
                        reason=f'周 VaR 超限: {weekly_var:.2%} > {self.weekly_var_limit:.2%}',
                        severity='warning',
                        suggested_action='降低仓位',
                        metadata={'weekly_var': weekly_var}
                    )
                    self._signals.append(signal)
                    return signal
        
        return None


class CompositeRiskManager:
    """组合风险管理器
    
    整合多个风控模块，统一管理
    
    Examples
    --------
    >>> config = RiskConfig(max_drawdown=0.15, target_volatility=0.10)
    >>> manager = CompositeRiskManager(config)
    >>> 
    >>> # 检查风险
    >>> signals = manager.check_all({
    ...     'equity': 95,
    ...     'peak_value': 100,
    ...     'returns': returns_series,
    ...     'position': 0.8,
    ... })
    >>> 
    >>> # 获取建议仓位
    >>> suggested = manager.get_suggested_position(target=1.0, context=context)
    """
    
    def __init__(self, config: RiskConfig = None):
        """
        Parameters
        ----------
        config : RiskConfig, optional
            风控配置
        """
        self.config = config or RiskConfig()
        
        # 初始化各风控模块
        self.drawdown_controller = DrawdownController(
            max_drawdown=self.config.max_drawdown,
            warning_threshold=self.config.drawdown_warning,
            reduce_ratio=self.config.drawdown_reduce_ratio,
        )
        
        self.volatility_scaler = VolatilityScaler(
            target_volatility=self.config.target_volatility,
            lookback=self.config.volatility_lookback,
            scale_min=self.config.volatility_scale_min,
            scale_max=self.config.volatility_scale_max,
        )
        
        self.position_limiter = PositionLimiter(
            max_position=self.config.max_position,
            min_position=self.config.min_position,
            step=self.config.position_step,
        )
        
        self.loss_protector = LossStreakProtector(
            max_streak=self.config.max_loss_streak,
            pause_periods=self.config.loss_streak_pause_days,
        )
        
        self.dynamic_stop = DynamicStopLoss(
            trailing_stop=self.config.trailing_stop,
            atr_multiple=self.config.atr_stop_multiple,
        )
        
        self.risk_budget = RiskBudget(
            daily_var_limit=self.config.daily_var_limit,
            weekly_var_limit=self.config.weekly_var_limit,
        )
        
        self._controllers = [
            self.drawdown_controller,
            self.volatility_scaler,
            self.position_limiter,
            self.loss_protector,
            self.dynamic_stop,
            self.risk_budget,
        ]
    
    def check_all(self, context: Dict[str, Any]) -> List[RiskSignal]:
        """检查所有风控条件
        
        Parameters
        ----------
        context : Dict
            上下文信息
        
        Returns
        -------
        List[RiskSignal]
            风险信号列表
        """
        signals = []
        
        for controller in self._controllers:
            try:
                signal = controller.check(context)
                if signal:
                    signals.append(signal)
                    logger.warning(str(signal))
            except Exception as e:
                logger.error(f"{controller.name} 检查失败: {e}")
        
        return signals
    
    def get_suggested_position(
        self,
        target_position: float,
        context: Dict[str, Any],
    ) -> float:
        """获取建议仓位
        
        综合各风控模块的建议，计算最终仓位
        
        Parameters
        ----------
        target_position : float
            目标仓位
        context : Dict
            上下文信息
        
        Returns
        -------
        float
            建议仓位
        """
        position = target_position
        
        # 波动率缩放
        if 'returns' in context:
            scale = self.volatility_scaler.get_scale(context['returns'])
            position *= scale
        
        # 检查风险信号
        signals = self.check_all(context)
        
        for signal in signals:
            if signal.signal_type == 'exit':
                position = 0.0
                break
            elif signal.signal_type == 'pause':
                position = 0.0
                break
            elif signal.signal_type == 'reduce':
                reduce_to = signal.metadata.get('reduce_to', 0.5)
                position = min(position, target_position * reduce_to)
        
        # 应用持仓限制
        position = self.position_limiter.limit(position)
        position = self.position_limiter.round_to_step(position)
        
        return position
    
    def record_trade_result(self, is_win: bool):
        """记录交易结果"""
        self.loss_protector.record_trade(is_win)
    
    def set_entry(self, price: float):
        """设置入场价格（用于动态止损）"""
        self.dynamic_stop.set_entry(price)
    
    def update_stop(self, current_price: float, atr: float = None):
        """更新止损价格"""
        self.dynamic_stop.update(current_price, atr)
    
    def reset(self):
        """重置所有风控模块"""
        for controller in self._controllers:
            controller.reset()
    
    @property
    def is_trading_paused(self) -> bool:
        """是否暂停交易"""
        return self.loss_protector.is_paused
    
    @property
    def current_stop_price(self) -> float:
        """当前止损价"""
        return self.dynamic_stop.stop_price
    
    def summary(self) -> str:
        """生成状态摘要"""
        lines = [
            "=" * 50,
            "风险管理状态",
            "=" * 50,
            f"波动率缩放: {self.volatility_scaler.current_scale:.2f}",
            f"止损价格: {self.dynamic_stop.stop_price:.2f}",
            f"交易暂停: {self.is_trading_paused}",
        ]
        
        # 统计信号
        all_signals = []
        for c in self._controllers:
            all_signals.extend(c.signals)
        
        if all_signals:
            lines.append(f"")
            lines.append(f"最近信号 ({len(all_signals)}):")
            for s in all_signals[-5:]:
                lines.append(f"  - {s}")
        
        return "\n".join(lines)


# 便捷函数
def create_risk_manager(
    max_drawdown: float = 0.20,
    target_volatility: float = 0.15,
    **kwargs
) -> CompositeRiskManager:
    """创建风险管理器
    
    Parameters
    ----------
    max_drawdown : float
        最大回撤限制
    target_volatility : float
        目标波动率
    **kwargs
        其他 RiskConfig 参数
    
    Returns
    -------
    CompositeRiskManager
    """
    config = RiskConfig(
        max_drawdown=max_drawdown,
        target_volatility=target_volatility,
        **kwargs
    )
    return CompositeRiskManager(config)
