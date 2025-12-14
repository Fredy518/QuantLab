"""
数据获取器基类

定义所有数据获取器的通用接口和注册机制。
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Type

import pandas as pd

from data_infra.connection import ConnectionManager, get_connection_manager

logger = logging.getLogger(__name__)


class BaseFetcher(ABC):
    """数据获取器基类
    
    所有具体的数据获取器都应继承此类并实现 `fetch` 方法。
    
    Attributes
    ----------
    name : str
        数据集名称（用于文件命名和注册）
    frequency : str
        数据频率: "daily", "weekly", "monthly"
    output_subdir : str
        输出子目录: "daily", "weekly", "monthly"
    
    Examples
    --------
    >>> class MyFetcher(BaseFetcher):
    ...     name = "my_data"
    ...     frequency = "daily"
    ...     output_subdir = "daily"
    ...     
    ...     def fetch(self, start_date, end_date):
    ...         # 实现数据获取逻辑
    ...         return pd.DataFrame(...)
    """
    
    # 子类必须定义
    name: ClassVar[str]
    frequency: ClassVar[str]
    output_subdir: ClassVar[str]
    
    def __init__(self, connection: Optional[ConnectionManager] = None):
        """
        Parameters
        ----------
        connection : ConnectionManager, optional
            数据库连接管理器，默认使用全局单例
        """
        self._conn = connection or get_connection_manager()
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
    
    @abstractmethod
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取原始数据
        
        Parameters
        ----------
        start_date : str
            开始日期，格式 YYYY-MM-DD
        end_date : str
            结束日期，格式 YYYY-MM-DD
        
        Returns
        -------
        pd.DataFrame
            原始数据，索引为日期
        """
        pass
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """清洗数据（可选覆盖）
        
        默认实现：排序索引、去重、删除全空行。
        子类可覆盖此方法添加特定清洗逻辑。
        
        注意：此方法保证输出数据：
        1. 索引为 DatetimeIndex
        2. 按索引升序排列
        3. 索引无重复（保留最后一条）
        4. 无全空行
        
        Parameters
        ----------
        df : pd.DataFrame
            原始数据
        
        Returns
        -------
        pd.DataFrame
            清洗后的数据
        """
        if df.empty:
            return df
        
        # 确保索引是 datetime
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)
        
        # 排序
        df = df.sort_index()
        
        # 去重索引（保留最后一条，通常是最新数据）
        if df.index.duplicated().any():
            dup_count = df.index.duplicated().sum()
            self.logger.debug(f"Removing {dup_count} duplicate index entries (keeping last)")
            df = df[~df.index.duplicated(keep='last')]
        
        # 删除全空行
        df = df.dropna(how="all")
        
        return df
    
    def run(
        self,
        start_date: str,
        end_date: str,
        output_dir: Path,
        save_format: str = "csv",
    ) -> Optional[Path]:
        """执行完整的获取-清洗-保存流程
        
        Parameters
        ----------
        start_date : str
            开始日期
        end_date : str
            结束日期
        output_dir : Path
            输出根目录
        save_format : str, default "csv"
            保存格式: "csv" 或 "parquet"
        
        Returns
        -------
        Path or None
            保存的文件路径，空数据时返回 None
        """
        self.logger.info(f"Fetching {self.name} from {start_date} to {end_date}")
        
        # 获取数据
        df = self.fetch(start_date, end_date)
        
        if df.empty:
            self.logger.warning(f"[{self.name}] No data fetched (empty DataFrame)")
            return None
        
        # 清洗数据
        df = self.clean(df)
        
        # clean 后再次检查空数据
        if df.empty:
            self.logger.warning(f"[{self.name}] Data empty after clean, skipping save")
            return None
        
        # 保存
        subdir = output_dir / self.output_subdir
        subdir.mkdir(parents=True, exist_ok=True)
        
        if save_format == "parquet":
            path = subdir / f"{self.name}.parquet"
            df.to_parquet(path)
        else:
            path = subdir / f"{self.name}.csv"
            df.to_csv(path, encoding="utf-8-sig")
        
        self.logger.info(f"Saved {path} ({len(df)} rows)")
        return path
    
    def query(self, sql: str, params: Optional[tuple] = None) -> pd.DataFrame:
        """执行 SQL 查询
        
        Parameters
        ----------
        sql : str
            SQL 查询语句，支持 %s 占位符参数化
        params : tuple, optional
            SQL 参数，用于替换 %s 占位符
        
        Returns
        -------
        pd.DataFrame
            查询结果
        
        Examples
        --------
        >>> # 参数化查询（推荐）
        >>> df = self.query(
        ...     "SELECT * FROM tushare.stock_daily WHERE trade_date BETWEEN %s AND %s",
        ...     (start_date, end_date)
        ... )
        >>> 
        >>> # 旧式字符串拼接（兼容但不推荐）
        >>> df = self.query(f"SELECT * FROM tushare.stock_daily WHERE trade_date = '{date}'")
        """
        return self._conn.query_to_dataframe(sql, params)


class FetcherRegistry:
    """数据获取器注册表
    
    管理所有可用的数据获取器，支持按名称查找和批量执行。
    
    Examples
    --------
    >>> FetcherRegistry.register(ValuationFetcher)
    >>> fetcher = FetcherRegistry.get("valuation")
    >>> fetcher.run(...)
    """
    
    _registry: ClassVar[Dict[str, Type[BaseFetcher]]] = {}
    
    @classmethod
    def register(cls, fetcher_class: Type[BaseFetcher]) -> Type[BaseFetcher]:
        """注册获取器类
        
        可作为装饰器使用：
        
        >>> @FetcherRegistry.register
        ... class MyFetcher(BaseFetcher):
        ...     name = "my_data"
        ...     ...
        """
        cls._registry[fetcher_class.name] = fetcher_class
        return fetcher_class
    
    @classmethod
    def get(cls, name: str) -> BaseFetcher:
        """获取获取器实例"""
        if name not in cls._registry:
            raise KeyError(f"Unknown fetcher: {name}. Available: {list(cls._registry.keys())}")
        return cls._registry[name]()
    
    @classmethod
    def list_all(cls) -> List[str]:
        """列出所有已注册的获取器名称"""
        return list(cls._registry.keys())
    
    @classmethod
    def run_all(
        cls,
        start_date: str,
        end_date: str,
        output_dir: Path,
        names: Optional[List[str]] = None,
    ) -> Dict[str, Path]:
        """批量执行获取器
        
        Parameters
        ----------
        start_date : str
            开始日期
        end_date : str
            结束日期
        output_dir : Path
            输出目录
        names : list of str, optional
            要执行的获取器名称，None 表示全部
        
        Returns
        -------
        dict
            {name: output_path} 映射
        """
        if names is None:
            names = cls.list_all()
        
        results = {}
        for name in names:
            try:
                fetcher = cls.get(name)
                path = fetcher.run(start_date, end_date, output_dir)
                results[name] = path
            except Exception as e:
                logger.error(f"Failed to run {name}: {e}")
                results[name] = None
        
        return results
