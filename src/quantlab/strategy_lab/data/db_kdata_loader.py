"""
数据库行情加载器：从 PostgreSQL 加载 K 线数据到 hikyuu

支持：
- 从数据库加载指数行情
- 转换为 hikyuu KData 格式
- 与 CSV 指标数据对齐
"""

import os
from pathlib import Path
from typing import Optional, List, Dict, Tuple
from datetime import datetime
import pandas as pd
import numpy as np

try:
    from data_infra.database_reader import DatabaseReader
    HAS_DB = True
except ImportError:
    HAS_DB = False
    import logging
    logger = logging.getLogger(__name__)
    logger.warning("data_infra.database_reader not available")

try:
    from hikyuu import (
        Datetime, DatetimeList, KRecord, KRecordList, KData,
        Query, Stock, StockManager, PRICELIST
    )
    HAS_HIKYUU = True
except ImportError:
    HAS_HIKYUU = False
    import logging
    logger = logging.getLogger(__name__)
    logger.warning("hikyuu not installed")


__all__ = [
    'DbKDataLoader',
    'load_index_kdata',
    'get_trading_calendar',
]


class DbKDataLoader:
    """
    数据库 K 线加载器
    
    从 PostgreSQL 数据库加载指数行情数据
    """
    
    # 指数代码映射
    INDEX_MAP = {
        '000300.SH': 'HS300',
        '000905.SH': 'ZZ500',
        '399006.SZ': 'CYB',
        '000852.SH': 'ZZ1000',
        '000001.SH': 'SHINDEX',
    }
    
    def __init__(self):
        if not HAS_DB:
            raise ImportError("database_reader is required")
        self.reader = DatabaseReader()
    
    def load_index_daily(
        self,
        ts_code: str,
        start_date: str = '2007-01-01',
        end_date: Optional[str] = None
    ) -> pd.DataFrame:
        """
        加载指数日线数据
        
        Parameters
        ----------
        ts_code : str
            指数代码，如 '000300.SH'
        start_date : str
            开始日期
        end_date : str, optional
            结束日期，默认为今天
        
        Returns
        -------
        pd.DataFrame
            包含 OHLCV 的 DataFrame
        """
        if end_date is None:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        query = f"""
        SELECT trade_date, open, high, low, close, volume, amount
        FROM tushare.index_factor_pro
        WHERE ts_code = '{ts_code}'
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY trade_date
        """
        
        data = self.reader.execute_query(query)
        if not data:
            return pd.DataFrame()
        
        df = pd.DataFrame(data)
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        df = df.set_index('trade_date')
        
        # 转换数据类型
        for col in ['open', 'high', 'low', 'close', 'volume', 'amount']:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        return df
    
    def load_as_krecords(
        self,
        ts_code: str,
        start_date: str = '2007-01-01',
        end_date: Optional[str] = None
    ) -> 'KRecordList':
        """
        加载为 hikyuu KRecordList 格式
        
        Parameters
        ----------
        ts_code : str
            指数代码
        start_date : str
            开始日期
        end_date : str, optional
            结束日期
        
        Returns
        -------
        KRecordList
            hikyuu K 线记录列表
        """
        if not HAS_HIKYUU:
            raise ImportError("hikyuu is required")
        
        df = self.load_index_daily(ts_code, start_date, end_date)
        
        if df.empty:
            return KRecordList()
        
        records = KRecordList()
        for idx, row in df.iterrows():
            k = KRecord()
            k.datetime = Datetime(idx.strftime('%Y%m%d'))
            k.open = float(row['open']) if pd.notna(row['open']) else 0.0
            k.high = float(row['high']) if pd.notna(row['high']) else 0.0
            k.low = float(row['low']) if pd.notna(row['low']) else 0.0
            k.close = float(row['close']) if pd.notna(row['close']) else 0.0
            k.volume = float(row['volume']) if pd.notna(row.get('volume', 0)) else 0.0
            k.amount = float(row['amount']) if pd.notna(row.get('amount', 0)) else 0.0
            records.append(k)
        
        return records
    
    def get_close_indicator(
        self,
        ts_code: str,
        start_date: str = '2007-01-01',
        end_date: Optional[str] = None
    ) -> 'PRICELIST':
        """
        获取收盘价 Indicator
        
        Parameters
        ----------
        ts_code : str
            指数代码
        start_date : str
            开始日期
        end_date : str, optional
            结束日期
        
        Returns
        -------
        Indicator
            收盘价指标
        """
        if not HAS_HIKYUU:
            raise ImportError("hikyuu is required")
        
        df = self.load_index_daily(ts_code, start_date, end_date)
        
        if df.empty:
            return PRICELIST([])
        
        dates = DatetimeList([Datetime(d.strftime('%Y%m%d')) for d in df.index])
        return PRICELIST(df['close'].values, align_dates=dates)
    
    def get_trading_calendar(
        self,
        start_date: str = '2007-01-01',
        end_date: Optional[str] = None,
        market: str = 'SH'
    ) -> List[datetime]:
        """
        获取交易日历
        
        Parameters
        ----------
        start_date : str
            开始日期
        end_date : str, optional
            结束日期
        market : str
            市场代码
        
        Returns
        -------
        List[datetime]
            交易日列表
        """
        if end_date is None:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        # 使用上证指数的交易日作为交易日历
        query = f"""
        SELECT DISTINCT trade_date
        FROM tushare.index_factor_pro
        WHERE ts_code = '000001.SH'
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY trade_date
        """
        
        data = self.reader.execute_query(query)
        if not data:
            return []
        
        return [pd.to_datetime(row['trade_date']) for row in data]
    
    def close(self):
        """关闭数据库连接"""
        if hasattr(self, 'reader') and self.reader:
            self.reader.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


def load_index_kdata(
    ts_code: str,
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None
) -> pd.DataFrame:
    """
    便捷函数：加载指数 K 线数据
    
    Parameters
    ----------
    ts_code : str
        指数代码
    start_date : str
        开始日期
    end_date : str, optional
        结束日期
    
    Returns
    -------
    pd.DataFrame
    """
    with DbKDataLoader() as loader:
        return loader.load_index_daily(ts_code, start_date, end_date)


def get_trading_calendar(
    start_date: str = '2007-01-01',
    end_date: Optional[str] = None
) -> List[datetime]:
    """
    便捷函数：获取交易日历
    
    Parameters
    ----------
    start_date : str
        开始日期
    end_date : str, optional
        结束日期
    
    Returns
    -------
    List[datetime]
    """
    with DbKDataLoader() as loader:
        return loader.get_trading_calendar(start_date, end_date)
