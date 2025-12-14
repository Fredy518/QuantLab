"""
数据源提供者接口定义

定义研究侧和回测侧的数据源抽象接口。
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional
import pandas as pd


class ResearchDataProvider(ABC):
    """
    研究侧数据提供者接口 - 返回 DataFrame
    
    研究侧数据提供者负责为研究脚本和特征工程提供清洁的数据。
    所有方法返回 pandas DataFrame 或 List，便于数据处理和分析。
    
    需求: 1.1, 1.4
    """

    @abstractmethod
    def get_bars(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime,
        frequency: str = "1d"
    ) -> pd.DataFrame:
        """
        获取行情数据
        
        Args:
            symbols: 股票代码列表（例如 ['000001.SZ', '600000.SH']）
            start_date: 开始日期
            end_date: 结束日期
            frequency: 频率（'1d' 日度, '1w' 周度, '1m' 月度）
            
        Returns:
            MultiIndex DataFrame，索引为 (date, symbol)，包含 OHLCV 列
            列名约定: open, high, low, close, volume, amount
            
        Raises:
            ValueError: 如果参数无效
            ConnectionError: 如果数据源连接失败
        """
        pass

    @abstractmethod
    def get_calendar(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> List[datetime]:
        """
        获取交易日历
        
        Args:
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            交易日期列表，按升序排列
            
        Raises:
            ConnectionError: 如果数据源连接失败
        """
        pass

    def get_adjust_factors(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime
    ) -> pd.DataFrame:
        """
        获取复权因子（可选能力）
        
        默认抛出 NotImplementedError，子类可选择实现。
        
        Args:
            symbols: 股票代码列表
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            MultiIndex DataFrame，索引为 (date, symbol)，包含复权因子列
            
        Raises:
            NotImplementedError: 如果提供者不支持此功能
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} does not support adjust factors"
        )


class BacktestDataProvider(ABC):
    """
    回测侧数据提供者接口 - 返回引擎原生对象
    
    回测侧数据提供者负责为回测引擎提供高性能的数据访问。
    不强制统一返回类型，由子类根据具体引擎定义数据获取方法，
    以保持最佳性能。
    
    例如：
    - HikyuuProvider 提供 get_kdata()、get_indicator() 返回 hikyuu 原生对象
    - 其他引擎可定义自己的数据获取方法
    
    需求: 1.1
    """

    @abstractmethod
    def get_calendar(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> List[datetime]:
        """
        获取交易日历
        
        Args:
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            交易日期列表，按升序排列
            
        Raises:
            ConnectionError: 如果数据源连接失败
        """
        pass
