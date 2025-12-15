"""
数据适配层：将 CSV 指标转换为 hikyuu Indicator

支持：
- 从 CSV 文件加载指标列
- 将 pandas DataFrame 转换为 hikyuu Indicator
- 指标对齐到指定日期序列
"""

import os
import logging
import pandas as pd
import numpy as np
from typing import Optional, List, Dict, Union
from pathlib import Path

logger = logging.getLogger(__name__)

try:
    from hikyuu import Datetime, DatetimeList, PRICELIST, Indicator
    HAS_HIKYUU = True
except ImportError:
    HAS_HIKYUU = False
    logger.warning("hikyuu not installed. Some features will be unavailable.")


__all__ = [
    'load_csv_indicator',
    'df_to_indicator',
    'load_indicator_from_file',
    'IndicatorLoader',
    'DataAligner',
]


def _parse_datetime(dt) -> 'Datetime':
    """将各种日期格式转换为 hikyuu Datetime"""
    if isinstance(dt, Datetime):
        return dt
    if isinstance(dt, pd.Timestamp):
        return Datetime(dt.strftime('%Y%m%d'))
    if isinstance(dt, str):
        # 支持 '2020-01-01' 或 '20200101' 格式
        dt_clean = dt.replace('-', '').replace('/', '')[:8]
        return Datetime(dt_clean)
    if hasattr(dt, 'strftime'):
        return Datetime(dt.strftime('%Y%m%d'))
    raise ValueError(f"Unsupported datetime format: {type(dt)}")


def df_to_indicator(
    df: pd.DataFrame,
    col_name: str,
    date_col: Optional[str] = None,
    fill_method: str = 'ffill'
) -> 'Indicator':
    """
    将 DataFrame 的指定列转换为 hikyuu Indicator
    
    Parameters
    ----------
    df : pd.DataFrame
        数据框，index 应为日期类型或包含日期列
    col_name : str
        要转换的列名
    date_col : str, optional
        日期列名。如果为 None，使用 index 作为日期
    fill_method : str
        缺失值填充方法：'ffill', 'bfill', 'none'
    
    Returns
    -------
    Indicator
        hikyuu 指标对象
    """
    if not HAS_HIKYUU:
        raise ImportError("hikyuu is required for this function")
    
    # 提取数据
    if date_col is not None:
        dates = df[date_col]
        values = df[col_name].values
    else:
        dates = df.index
        values = df[col_name].values
    
    # 处理缺失值
    values = pd.Series(values)
    if fill_method == 'ffill':
        values = values.ffill()
    elif fill_method == 'bfill':
        values = values.bfill()
    values = values.values
    
    # 转换日期
    datetime_list = DatetimeList([_parse_datetime(d) for d in dates])
    
    # 创建 Indicator
    return PRICELIST(values, align_dates=datetime_list)


def load_csv_indicator(
    csv_path: str,
    col_name: str,
    date_col: Optional[str] = None,
    fill_method: str = 'ffill'
) -> 'Indicator':
    """
    从 CSV 文件加载指标列并转换为 hikyuu Indicator
    
    Parameters
    ----------
    csv_path : str
        CSV 文件路径
    col_name : str
        要加载的列名
    date_col : str, optional
        日期列名。如果为 None，假设第一列或 index 为日期
    fill_method : str
        缺失值填充方法
    
    Returns
    -------
    Indicator
        hikyuu 指标对象
    """
    if not HAS_HIKYUU:
        raise ImportError("hikyuu is required for this function")
    
    # 读取 CSV
    df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
    
    if col_name not in df.columns:
        raise ValueError(f"Column '{col_name}' not found in {csv_path}. "
                        f"Available columns: {list(df.columns)}")
    
    return df_to_indicator(df, col_name, date_col, fill_method)


def load_indicator_from_file(
    file_path: str,
    col_name: str,
    **kwargs
) -> 'Indicator':
    """
    从文件加载指标（支持 CSV 和 Parquet）
    
    Parameters
    ----------
    file_path : str
        文件路径
    col_name : str
        列名
    **kwargs
        传递给 df_to_indicator 的参数
    
    Returns
    -------
    Indicator
    """
    ext = Path(file_path).suffix.lower()
    
    if ext == '.csv':
        df = pd.read_csv(file_path, index_col=0, parse_dates=True)
    elif ext in ('.parquet', '.pq'):
        df = pd.read_parquet(file_path)
        if not isinstance(df.index, pd.DatetimeIndex):
            # 尝试找日期列
            date_cols = [c for c in df.columns if 'date' in c.lower()]
            if date_cols:
                # 显式转换为 DatetimeIndex
                df = df.set_index(pd.to_datetime(df[date_cols[0]]))
            else:
                # 尝试将现有索引转换为 DatetimeIndex
                try:
                    df.index = pd.to_datetime(df.index)
                except (ValueError, TypeError) as e:
                    logger.debug(f"Failed to parse index as datetime, keeping original: {e}")
    else:
        raise ValueError(f"Unsupported file format: {ext}")
    
    return df_to_indicator(df, col_name, **kwargs)



class IndicatorLoader:
    """
    指标加载器：管理多个指标文件的加载和缓存
    
    Example
    -------
    >>> loader = IndicatorLoader(base_dir='data')
    >>> erp = loader.load('monthly/valuation.csv', 'HS300_ERP')
    >>> ma50 = loader.load('weekly/market_breadth.csv', 'Above_MA50_Ratio')
    """
    
    def __init__(self, base_dir: str = 'data'):
        """
        Parameters
        ----------
        base_dir : str
            指标文件的基础目录
        """
        self.base_dir = Path(base_dir)
        self._cache: Dict[str, 'Indicator'] = {}
        self._df_cache: Dict[str, pd.DataFrame] = {}
    
    def load(
        self,
        file_path: str,
        col_name: str,
        use_cache: bool = True,
        **kwargs
    ) -> 'Indicator':
        """
        加载指标
        
        Parameters
        ----------
        file_path : str
            相对于 base_dir 的文件路径
        col_name : str
            列名
        use_cache : bool
            是否使用缓存
        **kwargs
            传递给 df_to_indicator 的参数（如 fill_method, date_col）
        
        Returns
        -------
        Indicator
        """
        # 构建缓存键，包含所有影响结果的参数
        fill_method = kwargs.get('fill_method', 'ffill')
        date_col = kwargs.get('date_col', '__index__')
        cache_key = f"{file_path}::{col_name}::fill={fill_method}::date_col={date_col}"
        
        if use_cache and cache_key in self._cache:
            return self._cache[cache_key]
        
        full_path = self.base_dir / file_path
        
        if not full_path.exists():
            raise FileNotFoundError(f"Indicator file not found: {full_path}")
        
        # 加载 DataFrame（带缓存）
        if use_cache and file_path in self._df_cache:
            df = self._df_cache[file_path]
        else:
            ext = full_path.suffix.lower()
            if ext == '.csv':
                df = pd.read_csv(full_path, index_col=0, parse_dates=True)
            elif ext in ('.parquet', '.pq'):
                df = pd.read_parquet(full_path)
                # 确保索引为 DatetimeIndex
                if not isinstance(df.index, pd.DatetimeIndex):
                    date_cols = [c for c in df.columns if 'date' in c.lower()]
                    if date_cols:
                        df = df.set_index(pd.to_datetime(df[date_cols[0]]))
                    else:
                        try:
                            df.index = pd.to_datetime(df.index)
                        except (ValueError, TypeError) as e:
                            logger.debug(f"Failed to parse index as datetime in load_df: {e}")
            else:
                raise ValueError(f"Unsupported file format: {ext}")
            
            if use_cache:
                self._df_cache[file_path] = df
        
        # 转换为 Indicator
        indicator = df_to_indicator(df, col_name, **kwargs)
        
        if use_cache:
            self._cache[cache_key] = indicator
        
        return indicator
    
    def load_df(self, file_path: str, use_cache: bool = True) -> pd.DataFrame:
        """
        加载原始 DataFrame（不转换为 Indicator）
        
        Parameters
        ----------
        file_path : str
            相对于 base_dir 的文件路径
        use_cache : bool
            是否使用缓存
        
        Returns
        -------
        pd.DataFrame
        """
        if use_cache and file_path in self._df_cache:
            return self._df_cache[file_path]
        
        full_path = self.base_dir / file_path
        
        if not full_path.exists():
            raise FileNotFoundError(f"File not found: {full_path}")
        
        ext = full_path.suffix.lower()
        if ext == '.csv':
            df = pd.read_csv(full_path, index_col=0, parse_dates=True)
        elif ext in ('.parquet', '.pq'):
            df = pd.read_parquet(full_path)
            # 确保索引为 DatetimeIndex
            if not isinstance(df.index, pd.DatetimeIndex):
                date_cols = [c for c in df.columns if 'date' in c.lower()]
                if date_cols:
                    df = df.set_index(pd.to_datetime(df[date_cols[0]]))
                else:
                    try:
                        df.index = pd.to_datetime(df.index)
                    except (ValueError, TypeError) as e:
                        logger.debug(f"Failed to parse index as datetime in get_df: {e}")
        else:
            raise ValueError(f"Unsupported file format: {ext}")
        
        if use_cache:
            self._df_cache[file_path] = df
        
        return df
    
    def list_columns(self, file_path: str) -> List[str]:
        """列出文件中的所有列名"""
        df = self.load_df(file_path)
        return list(df.columns)
    
    def clear_cache(self):
        """清空缓存"""
        self._cache.clear()
        self._df_cache.clear()
    
    def get_available_files(self, pattern: str = '*.csv') -> List[str]:
        """获取可用的指标文件列表"""
        files = []
        for f in self.base_dir.rglob(pattern):
            files.append(str(f.relative_to(self.base_dir)))
        return sorted(files)



class DataAligner:
    """数据对齐器
    
    统一处理 monthly/weekly → daily 的数据对齐，
    避免各组件各写一遍对齐逻辑。
    
    对齐方式：
    - 低频数据向高频对齐：使用 ffill（向前填充）
    - 多个指标对齐到同一日期索引：使用 inner join + dropna
    
    Examples
    --------
    >>> aligner = DataAligner(data_dir='data')
    >>> 
    >>> # 加载并对齐到日度
    >>> erp_daily = aligner.load_and_align(
    ...     'monthly/valuation.csv', 'HS300_ERP',
    ...     target_index=price_data.index
    ... )
    >>> 
    >>> # 对齐多个指标
    >>> aligned = aligner.align_multiple(
    ...     [('monthly/valuation.csv', 'HS300_ERP'),
    ...      ('weekly/pcr_weekly.csv', 'PCR_OI')],
    ...     target_index=price_data.index
    ... )
    """
    
    def __init__(
        self,
        data_dir: str = 'data',
        fill_method: str = 'ffill',
        join_method: str = 'inner',
    ):
        """
        Parameters
        ----------
        data_dir : str
            数据目录
        fill_method : str
            填充方式: 'ffill' (前向填充), 'bfill' (后向填充), None (不填充)
        join_method : str
            合并方式: 'inner', 'outer'
        """
        self.data_dir = Path(data_dir)
        self.fill_method = fill_method
        self.join_method = join_method
        self._loader = IndicatorLoader(data_dir)
    
    def load_series(
        self,
        file_path: str,
        column: str,
        fill_method: str = None,
    ) -> pd.Series:
        """加载指标序列
        
        Parameters
        ----------
        file_path : str
            文件路径（相对于 data_dir）
        column : str
            列名
        fill_method : str, optional
            填充方式，默认使用实例设置
        
        Returns
        -------
        pd.Series
        """
        fill = fill_method or self.fill_method
        
        df = self._loader.load_df(file_path)
        
        if column not in df.columns:
            raise ValueError(f"Column '{column}' not found in {file_path}")
        
        series = df[column].copy()
        
        if fill == 'ffill':
            series = series.ffill()
        elif fill == 'bfill':
            series = series.bfill()
        
        return series
    
    def load_and_align(
        self,
        file_path: str,
        column: str,
        target_index: pd.DatetimeIndex,
        fill_method: str = None,
    ) -> pd.Series:
        """加载并对齐到目标日期索引
        
        Parameters
        ----------
        file_path : str
            文件路径
        column : str
            列名
        target_index : pd.DatetimeIndex
            目标日期索引
        fill_method : str, optional
            填充方式
        
        Returns
        -------
        pd.Series
            对齐后的序列
        """
        series = self.load_series(file_path, column, fill_method)
        
        # 对齐到目标索引
        aligned = series.reindex(target_index)
        
        # 填充缺失值
        fill = fill_method or self.fill_method
        if fill == 'ffill':
            aligned = aligned.ffill()
        elif fill == 'bfill':
            aligned = aligned.bfill()
        
        return aligned
    
    def align_multiple(
        self,
        indicators: List[tuple],
        target_index: pd.DatetimeIndex = None,
        dropna: bool = True,
    ) -> pd.DataFrame:
        """对齐多个指标
        
        Parameters
        ----------
        indicators : List[tuple]
            指标列表，每项为 (file_path, column) 或 (file_path, column, name)
        target_index : pd.DatetimeIndex, optional
            目标日期索引，如果为 None 则使用 inner join
        dropna : bool
            是否删除包含 NaN 的行
        
        Returns
        -------
        pd.DataFrame
            对齐后的 DataFrame
        """
        series_list = []
        names = []
        
        for item in indicators:
            if len(item) == 2:
                file_path, column = item
                name = column
            else:
                file_path, column, name = item
            
            series = self.load_series(file_path, column)
            series.name = name
            series_list.append(series)
            names.append(name)
        
        # 合并
        if target_index is not None:
            df = pd.DataFrame({name: s.reindex(target_index) for name, s in zip(names, series_list)})
        else:
            df = pd.concat(series_list, axis=1, join=self.join_method)
        
        # 填充
        if self.fill_method == 'ffill':
            df = df.ffill()
        elif self.fill_method == 'bfill':
            df = df.bfill()
        
        if dropna:
            df = df.dropna()
        
        return df
    
    def align_price_and_indicator(
        self,
        price_data: pd.DataFrame,
        file_path: str,
        column: str,
        price_col: str = 'close',
    ) -> pd.DataFrame:
        """对齐价格数据和指标
        
        采用标准的数据对齐策略：
        1. Inner join
        2. dropna
        
        Parameters
        ----------
        price_data : pd.DataFrame
            价格数据
        file_path : str
            指标文件路径
        column : str
            指标列名
        price_col : str
            价格列名
        
        Returns
        -------
        pd.DataFrame
            对齐后的数据，包含 price_col 和指标列
        """
        indicator = self.load_series(file_path, column)
        
        # 合并
        price_series = price_data[price_col]
        df = pd.DataFrame({
            price_col: price_series,
            column: indicator,
        })
        
        # Inner join 效果：只保留两者都有数据的日期
        df = df.ffill()  # 先填充低频数据
        df = df.dropna()  # 删除任一为 NaN 的行
        
        return df
    
    @classmethod
    def from_registry(
        cls,
        indicator_name: str,
        registry: 'IndicatorRegistry' = None,
        data_dir: str = 'data',
    ) -> tuple:
        """从注册表获取指标路径和列名
        
        Parameters
        ----------
        indicator_name : str
            指标名称
        registry : IndicatorRegistry, optional
            注册表
        data_dir : str
            数据目录
        
        Returns
        -------
        tuple
            (file_path, column)
        """
        if registry is None:
            from ..core.indicator_registry import get_default_registry
            registry = get_default_registry()
        
        config = registry.get(indicator_name)
        if config is None:
            raise ValueError(f"Indicator '{indicator_name}' not found in registry")
        
        # 优先使用标准化列
        column = config.standardized_column or config.column
        file_path = config.standardized_file or config.file_path
        
        return file_path, column
