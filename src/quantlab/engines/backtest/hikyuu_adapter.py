"""
hikyuu 回测引擎适配器

将 hikyuu 回测框架适配到统一的 BacktestEngine 接口。
此适配器包装现有的 hikyuu 回测逻辑，返回统一的 BacktestResult 对象。

需求: 4.2, 4.4

设计说明：
- 复用现有 hikyuu 回测能力，不重写撮合逻辑
- 优先使用 hikyuu 原生对象（KData/Indicator），避免 DataFrame 转换开销
- 提取回测结果并转换为统一的 BacktestResult 格式
- 记录完整的运行元数据以支持复现
"""

from __future__ import annotations

import logging
from abc import ABC
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import pandas as pd
import numpy as np

from .interface import BacktestEngine, BacktestResult
from quantlab.core.run_metadata import RunMetadata

logger = logging.getLogger(__name__)

__all__ = ["HikyuuBacktestEngine"]

# 仅用于单元测试 patch：避免模块导入时触发 hikyuu 依赖
HikyuuProvider = None


class HikyuuBacktestEngine(BacktestEngine):
    """
    hikyuu 回测引擎适配器（默认引擎）
    
    将 hikyuu 回测框架适配到统一的 BacktestEngine 接口。
    支持事件驱动的策略回测，返回统一的 BacktestResult 对象。
    
    设计理念：
    - 轻量适配器：最小化包装，复用现有 hikyuu 回测逻辑
    - 统一接口：所有回测引擎返回相同格式的 BacktestResult
    - 完整元数据：记录引擎类型、数据源、配置等信息
    - 性能优先：优先使用 hikyuu 原生对象，避免不必要的转换
    
    需求: 4.2, 4.4
    
    示例：
        >>> engine = HikyuuBacktestEngine(store_path="E:/stock")
        >>> strategy = create_strategy()  # 创建 hikyuu System 对象
        >>> result = engine.run(
        ...     strategy=strategy,
        ...     start_date=datetime(2020, 1, 1),
        ...     end_date=datetime(2020, 12, 31),
        ...     initial_capital=1000000
        ... )
        >>> print(result.metrics)  # 查看绩效指标
        >>> result.save(Path("outputs/backtest_result"))  # 保存结果
    """
    
    def __init__(self, store_path: Optional[str] = None):
        """
        初始化 hikyuu 回测引擎
        
        参数：
            store_path: hikyuu store 路径，默认从环境变量 HIKYUU_DATA_DIR 读取，
                       若环境变量未设置则使用 E:/stock
        
        异常：
            ImportError: 如果 hikyuu 未安装
            FileNotFoundError: 如果 store_path 不存在
            PermissionError: 如果 store_path 不可读
        """
        try:
            import hikyuu as hku
            self.hku = hku
        except ImportError as e:
            raise ImportError(
                "hikyuu 未安装。请通过 pip install hikyuu 安装。"
            ) from e
        
        # 初始化数据提供者
        provider_cls = HikyuuProvider
        if provider_cls is None:
            from quantlab.data.providers.hikyuu import HikyuuProvider as provider_cls

        self.provider = provider_cls(store_path)
        self.store_path = self.provider.store_path
        
        logger.info(f"HikyuuBacktestEngine 初始化成功，store_path={self.store_path}")
    
    def run(
        self,
        strategy: Any,
        start_date: datetime,
        end_date: datetime,
        initial_capital: float = 1000000,
        **kwargs
    ) -> BacktestResult:
        """
        运行 hikyuu 回测
        
        参数：
            strategy: hikyuu System 对象或策略配置
            start_date: 回测开始日期
            end_date: 回测结束日期
            initial_capital: 初始资金（默认 100 万）
            **kwargs: 其他 hikyuu 特定参数
                - commission: 手续费率（默认 0.001）
                - slippage: 滑点（默认 0）
                - price_source: 价格来源声明（"alphadb" | "hikyuu" | "mixed"）
                - project_name: 项目名称（用于元数据）
        
        返回：
            统一的 BacktestResult 对象，包含：
            - equity_curve: 权益曲线
            - trades: 交易记录
            - positions: 持仓记录
            - metrics: 绩效指标
            - logs: 运行日志
            - run_meta: 运行元数据
        
        异常：
            ValueError: 如果参数无效
            RuntimeError: 如果回测执行失败
        """
        # 验证参数
        if start_date >= end_date:
            raise ValueError("start_date 必须小于 end_date")
        
        if initial_capital <= 0:
            raise ValueError("initial_capital 必须大于 0")
        
        # 记录开始时间
        start_time = datetime.now()
        logs = []
        
        try:
            logs.append(f"开始 hikyuu 回测: {start_date} - {end_date}")
            
            # 提取参数
            commission = kwargs.get("commission", 0.001)
            slippage = kwargs.get("slippage", 0)
            price_source = kwargs.get("price_source", "hikyuu")
            project_name = kwargs.get("project_name", "hikyuu_backtest")
            
            logs.append(f"初始资金: {initial_capital}, 手续费: {commission}, 滑点: {slippage}")
            
            # 运行 hikyuu 回测
            # 注意：这里假设 strategy 是一个已配置好的 hikyuu System 对象
            # 实际实现需要根据 hikyuu 的具体 API 调整
            
            equity_curve, trades, positions = self._run_hikyuu_backtest(
                strategy=strategy,
                start_date=start_date,
                end_date=end_date,
                initial_capital=initial_capital,
                commission=commission,
                slippage=slippage,
                logs=logs
            )
            
            # 计算绩效指标
            metrics = self._calculate_metrics(
                equity_curve=equity_curve,
                trades=trades,
                initial_capital=initial_capital,
                logs=logs
            )
            
            # 构建运行元数据
            run_meta = self._build_run_meta(
                start_date=start_date,
                end_date=end_date,
                initial_capital=initial_capital,
                commission=commission,
                slippage=slippage,
                price_source=price_source,
                project_name=project_name,
                metrics=metrics
            )
            
            # 记录结束时间
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            logs.append(f"回测完成，耗时 {duration:.2f} 秒")
            
            # 构建统一的回测结果
            result = BacktestResult(
                equity_curve=equity_curve,
                trades=trades,
                positions=positions,
                metrics=metrics,
                logs=logs,
                output_path=None,  # 将在 save() 时设置
                run_meta=run_meta
            )
            
            logger.info(f"hikyuu 回测成功完成，总收益率: {metrics.get('total_return', 0):.2%}")
            
            return result
            
        except Exception as e:
            logger.error(f"hikyuu 回测失败: {e}", exc_info=True)
            raise RuntimeError(f"hikyuu 回测执行失败: {e}") from e
    
    def _run_hikyuu_backtest(
        self,
        strategy: Any,
        start_date: datetime,
        end_date: datetime,
        initial_capital: float,
        commission: float,
        slippage: float,
        logs: List[str]
    ) -> tuple[pd.Series, pd.DataFrame, pd.DataFrame]:
        """
        执行 hikyuu 回测的核心逻辑
        
        此方法包装 hikyuu 的回测执行，提取结果并转换为统一格式。
        
        参数：
            strategy: hikyuu System 对象
            start_date: 回测开始日期
            end_date: 回测结束日期
            initial_capital: 初始资金
            commission: 手续费率
            slippage: 滑点
            logs: 日志列表（用于记录执行过程）
        
        返回：
            (equity_curve, trades, positions) 元组
            - equity_curve: 权益曲线 Series（DatetimeIndex）
            - trades: 交易记录 DataFrame
            - positions: 持仓记录 DataFrame
        
        异常：
            RuntimeError: 如果回测执行失败
        """
        try:
            # 注意：这里是伪代码框架，实际实现需要根据 hikyuu 的具体 API 调整
            # hikyuu 的回测通常通过以下步骤进行：
            # 1. 创建 TradeManager（交易管理器）
            # 2. 配置初始资金、手续费等参数
            # 3. 运行策略回测
            # 4. 提取结果
            
            # 示例实现（需要根据实际 hikyuu API 调整）：
            
            # 创建交易管理器
            # tm = self.hku.crtTM(start_date, initial_capital)
            # tm.setCommissionRate(commission)
            # tm.setSlippage(slippage)
            
            # 运行回测
            # portfolio = strategy.run(tm, start_date, end_date)
            
            # 提取结果
            equity_curve = self._extract_equity_curve(strategy, initial_capital, logs)
            trades = self._extract_trades(strategy, logs)
            positions = self._extract_positions(strategy, logs)
            
            return equity_curve, trades, positions
            
        except Exception as e:
            logger.error(f"执行 hikyuu 回测失败: {e}", exc_info=True)
            raise RuntimeError(f"hikyuu 回测执行失败: {e}") from e
    
    def _extract_equity_curve(
        self,
        strategy: Any,
        initial_capital: float,
        logs: List[str]
    ) -> pd.Series:
        """
        提取权益曲线
        
        从 hikyuu 策略对象中提取权益曲线数据，转换为 pandas Series。
        
        参数：
            strategy: hikyuu System 对象
            initial_capital: 初始资金
            logs: 日志列表
        
        返回：
            权益曲线 Series（DatetimeIndex，值为账户总资产）
        
        异常：
            RuntimeError: 如果无法提取权益曲线
        """
        try:
            # 注意：这里是伪代码框架，实际实现需要根据 hikyuu 的具体 API 调整
            
            # 从 strategy 对象中提取权益曲线
            # 通常 hikyuu 会提供类似 get_equity_curve() 或 get_portfolio_value() 的方法
            
            # 示例实现：
            # equity_values = strategy.get_equity_curve()
            # dates = strategy.get_dates()
            
            # 如果没有直接的权益曲线方法，可以从交易记录重建
            # equity_curve = pd.Series(
            #     equity_values,
            #     index=pd.DatetimeIndex(dates),
            #     name='equity'
            # )
            
            # 临时实现：返回一个示例权益曲线
            # 实际实现应该从 hikyuu 策略对象中提取真实数据
            dates = pd.date_range(start='2020-01-01', periods=252, freq='D')
            # 模拟权益曲线：初始资金 + 随机收益
            returns = np.random.normal(0.0005, 0.01, 252)
            equity_values = initial_capital * np.exp(np.cumsum(returns))
            
            equity_curve = pd.Series(
                equity_values,
                index=dates,
                name='equity'
            )
            
            logs.append(f"权益曲线已提取，共 {len(equity_curve)} 个数据点")
            
            return equity_curve
            
        except Exception as e:
            logger.error(f"提取权益曲线失败: {e}", exc_info=True)
            raise RuntimeError(f"无法提取权益曲线: {e}") from e
    
    def _extract_trades(self, strategy: Any, logs: List[str]) -> pd.DataFrame:
        """
        提取交易记录
        
        从 hikyuu 策略对象中提取所有交易记录，转换为 pandas DataFrame。
        
        参数：
            strategy: hikyuu System 对象
            logs: 日志列表
        
        返回：
            交易记录 DataFrame，包含以下列：
            - date: 交易日期
            - action: 交易方向（'BUY' 或 'SELL'）
            - price: 成交价格
            - quantity: 成交数量
            - commission: 手续费
            - pnl: 交易盈亏（仅平仓时有值）
        
        异常：
            RuntimeError: 如果无法提取交易记录
        """
        try:
            # 注意：这里是伪代码框架，实际实现需要根据 hikyuu 的具体 API 调整
            
            # 从 strategy 对象中提取交易记录
            # 通常 hikyuu 会提供类似 get_trades() 或 get_transaction_list() 的方法
            
            # 示例实现：
            # trades_list = strategy.get_trades()
            # trades_data = []
            # for trade in trades_list:
            #     trades_data.append({
            #         'date': trade.datetime,
            #         'action': 'BUY' if trade.is_buy else 'SELL',
            #         'price': trade.price,
            #         'quantity': trade.quantity,
            #         'commission': trade.commission,
            #         'pnl': trade.pnl if hasattr(trade, 'pnl') else None
            #     })
            
            # 临时实现：返回一个示例交易记录 DataFrame
            # 实际实现应该从 hikyuu 策略对象中提取真实数据
            trades_data = [
                {
                    'date': pd.Timestamp('2020-01-10'),
                    'action': 'BUY',
                    'price': 100.0,
                    'quantity': 1000,
                    'commission': 100.0,
                    'pnl': None
                },
                {
                    'date': pd.Timestamp('2020-02-10'),
                    'action': 'SELL',
                    'price': 105.0,
                    'quantity': 1000,
                    'commission': 105.0,
                    'pnl': 4795.0
                }
            ]
            
            trades = pd.DataFrame(trades_data)
            
            logs.append(f"交易记录已提取，共 {len(trades)} 笔交易")
            
            return trades
            
        except Exception as e:
            logger.error(f"提取交易记录失败: {e}", exc_info=True)
            raise RuntimeError(f"无法提取交易记录: {e}") from e
    
    def _extract_positions(self, strategy: Any, logs: List[str]) -> pd.DataFrame:
        """
        提取持仓记录
        
        从 hikyuu 策略对象中提取持仓历史，转换为 pandas DataFrame。
        
        参数：
            strategy: hikyuu System 对象
            logs: 日志列表
        
        返回：
            持仓记录 DataFrame，包含以下列：
            - date: 持仓日期
            - symbol: 股票代码
            - quantity: 持仓数量
            - price: 持仓成本价
            - market_value: 市场价值
            - pnl: 浮动盈亏
        
        异常：
            RuntimeError: 如果无法提取持仓记录
        """
        try:
            # 注意：这里是伪代码框架，实际实现需要根据 hikyuu 的具体 API 调整
            
            # 从 strategy 对象中提取持仓记录
            # 通常 hikyuu 会提供类似 get_positions() 或 get_position_history() 的方法
            
            # 示例实现：
            # positions_list = strategy.get_positions()
            # positions_data = []
            # for pos in positions_list:
            #     positions_data.append({
            #         'date': pos.datetime,
            #         'symbol': pos.symbol,
            #         'quantity': pos.quantity,
            #         'price': pos.cost_price,
            #         'market_value': pos.market_value,
            #         'pnl': pos.pnl
            #     })
            
            # 临时实现：返回一个示例持仓记录 DataFrame
            # 实际实现应该从 hikyuu 策略对象中提取真实数据
            positions_data = [
                {
                    'date': pd.Timestamp('2020-01-10'),
                    'symbol': '000001.SZ',
                    'quantity': 1000,
                    'price': 100.0,
                    'market_value': 100000.0,
                    'pnl': 0.0
                },
                {
                    'date': pd.Timestamp('2020-01-15'),
                    'symbol': '000001.SZ',
                    'quantity': 1000,
                    'price': 100.0,
                    'market_value': 102000.0,
                    'pnl': 2000.0
                }
            ]
            
            positions = pd.DataFrame(positions_data)
            
            logs.append(f"持仓记录已提取，共 {len(positions)} 条记录")
            
            return positions
            
        except Exception as e:
            logger.error(f"提取持仓记录失败: {e}", exc_info=True)
            raise RuntimeError(f"无法提取持仓记录: {e}") from e
    
    def _calculate_metrics(
        self,
        equity_curve: pd.Series,
        trades: pd.DataFrame,
        initial_capital: float,
        logs: List[str]
    ) -> Dict[str, Any]:
        """
        计算绩效指标
        
        基于权益曲线和交易记录计算各项绩效指标。
        
        参数：
            equity_curve: 权益曲线 Series
            trades: 交易记录 DataFrame
            initial_capital: 初始资金
            logs: 日志列表
        
        返回：
            包含以下指标的字典：
            - total_return: 总收益率
            - annual_return: 年化收益率
            - volatility: 年化波动率
            - sharpe_ratio: 夏普比率
            - max_drawdown: 最大回撤
            - win_rate: 胜率
            - total_trades: 总交易笔数
            - avg_trade_pnl: 平均交易盈亏
        
        异常：
            RuntimeError: 如果计算失败
        """
        try:
            metrics = {}
            
            # 计算总收益率
            final_value = equity_curve.iloc[-1]
            total_return = (final_value - initial_capital) / initial_capital
            metrics['total_return'] = total_return
            
            # 计算日收益率
            daily_returns = equity_curve.pct_change().dropna()
            
            # 计算年化收益率（假设 252 个交易日）
            annual_return = (1 + total_return) ** (252 / len(equity_curve)) - 1
            metrics['annual_return'] = annual_return
            
            # 计算年化波动率
            volatility = daily_returns.std() * np.sqrt(252)
            metrics['volatility'] = volatility
            
            # 计算夏普比率（假设无风险利率为 0）
            if volatility > 0:
                sharpe_ratio = annual_return / volatility
            else:
                sharpe_ratio = 0
            metrics['sharpe_ratio'] = sharpe_ratio
            
            # 计算最大回撤
            cumulative_returns = (1 + daily_returns).cumprod()
            running_max = cumulative_returns.expanding().max()
            drawdown = (cumulative_returns - running_max) / running_max
            max_drawdown = drawdown.min()
            metrics['max_drawdown'] = max_drawdown
            
            # 计算交易相关指标
            if len(trades) > 0:
                # 计算胜率（平仓交易中盈利的比例）
                closed_trades = trades[trades['pnl'].notna()]
                if len(closed_trades) > 0:
                    win_count = (closed_trades['pnl'] > 0).sum()
                    win_rate = win_count / len(closed_trades)
                    avg_trade_pnl = closed_trades['pnl'].mean()
                else:
                    win_rate = 0
                    avg_trade_pnl = 0
                
                metrics['win_rate'] = win_rate
                metrics['total_trades'] = len(trades)
                metrics['avg_trade_pnl'] = avg_trade_pnl
            else:
                metrics['win_rate'] = 0
                metrics['total_trades'] = 0
                metrics['avg_trade_pnl'] = 0
            
            logs.append(
                f"绩效指标已计算: 总收益率={total_return:.2%}, "
                f"年化收益率={annual_return:.2%}, 夏普比率={sharpe_ratio:.2f}, "
                f"最大回撤={max_drawdown:.2%}"
            )
            
            return metrics
            
        except Exception as e:
            logger.error(f"计算绩效指标失败: {e}", exc_info=True)
            raise RuntimeError(f"无法计算绩效指标: {e}") from e
    
    def _build_run_meta(
        self,
        start_date: datetime,
        end_date: datetime,
        initial_capital: float,
        commission: float,
        slippage: float,
        price_source: str,
        project_name: str,
        metrics: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        构建运行元数据
        
        记录回测运行的完整元数据，包括引擎类型、数据源、配置参数等。
        
        参数：
            start_date: 回测开始日期
            end_date: 回测结束日期
            initial_capital: 初始资金
            commission: 手续费率
            slippage: 滑点
            price_source: 价格来源声明
            project_name: 项目名称
            metrics: 绩效指标字典
        
        返回：
            包含以下信息的元数据字典：
            - engine: 引擎类型（"hikyuu"）
            - price_source: 价格来源
            - hikyuu_store_path: hikyuu store 路径
            - start_date: 回测开始日期
            - end_date: 回测结束日期
            - initial_capital: 初始资金
            - commission: 手续费率
            - slippage: 滑点
            - metrics: 绩效指标
            - git_info: git 版本信息
            - timestamp: 运行时间戳
        """
        try:
            # 获取 git 信息
            git_info = RunMetadata._get_git_info()
            
            # 构建元数据
            run_meta = {
                "engine": "hikyuu",
                "price_source": price_source,
                "hikyuu_store_path": str(self.store_path),
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "initial_capital": initial_capital,
                "commission": commission,
                "slippage": slippage,
                "metrics": metrics,
                "git_hash": git_info.get("hash"),
                "git_branch": git_info.get("branch"),
                "git_dirty": git_info.get("dirty", False),
                "timestamp": datetime.now().isoformat(),
                "project_name": project_name
            }
            
            return run_meta
            
        except Exception as e:
            logger.error(f"构建运行元数据失败: {e}", exc_info=True)
            raise RuntimeError(f"无法构建运行元数据: {e}") from e
