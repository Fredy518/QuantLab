"""
数据对齐模块

提供日期对齐、频率转换等功能。
"""

from __future__ import annotations

from typing import List, Literal, Optional, Union

import pandas as pd


def align_to_trading_days(
    df: pd.DataFrame,
    trading_calendar: pd.DatetimeIndex,
    method: Literal["ffill", "bfill", "nearest"] = "ffill",
    limit: Optional[int] = None,
) -> pd.DataFrame:
    """将数据对齐到交易日历
    
    Parameters
    ----------
    df : pd.DataFrame
        源数据（可能是月度、周度等低频数据）
    trading_calendar : pd.DatetimeIndex
        交易日历
    method : str, default "ffill"
        填充方法:
        - "ffill": 前向填充，limit 为最大填充行数
        - "bfill": 后向填充，limit 为最大填充行数  
        - "nearest": 最近邻匹配，limit 为最大容忍天数（默认 7 天）
    limit : int, optional
        对于 ffill/bfill：最大填充行数
        对于 nearest：最大容忍天数，默认 7 天；超出则填 NaN
    
    Returns
    -------
    pd.DataFrame
        对齐后的数据
    
    Notes
    -----
    使用 nearest 模式时，若 limit=None 则默认容忍 7 天。
    数据稀疏时可能匹配到较远日期，建议明确设置 limit。
    """
    import logging
    logger = logging.getLogger(__name__)
    
    # 重新索引到交易日
    aligned = df.reindex(trading_calendar)
    
    if method == "ffill":
        aligned = aligned.ffill(limit=limit)
    elif method == "bfill":
        aligned = aligned.bfill(limit=limit)
    elif method == "nearest":
        # nearest 模式：limit 作为天数容忍度
        tolerance_days = limit if limit is not None else 7
        if limit is None:
            logger.debug(f"align_to_trading_days: nearest mode using default tolerance={tolerance_days} days")
        aligned = df.reindex(trading_calendar, method="nearest", tolerance=pd.Timedelta(days=tolerance_days))
    
    return aligned


def resample_to_frequency(
    df: pd.DataFrame,
    target_freq: Literal["D", "W", "M", "Q", "Y"],
    agg_method: Union[str, dict] = "last",
) -> pd.DataFrame:
    """将数据重采样到目标频率
    
    Parameters
    ----------
    df : pd.DataFrame
        源数据
    target_freq : str
        目标频率: "D"（日）, "W"（周）, "M"（月）, "Q"（季）, "Y"（年）
    agg_method : str or dict
        聚合方法，可以是 "last", "first", "mean", "sum" 等，
        或者每列指定的字典 {"col1": "mean", "col2": "sum"}
    
    Returns
    -------
    pd.DataFrame
        重采样后的数据
    """
    resampler = df.resample(target_freq)
    
    if isinstance(agg_method, str):
        return getattr(resampler, agg_method)()
    else:
        return resampler.agg(agg_method)


def merge_multi_frequency(
    dataframes: List[pd.DataFrame],
    target_index: pd.DatetimeIndex,
    fill_method: Literal["ffill", "bfill", "nearest"] = "ffill",
    on_conflict: Literal["keep_first", "keep_last", "raise"] = "keep_first",
    fill_limit: Optional[int] = None,
) -> pd.DataFrame:
    """合并多个不同频率的数据到同一索引
    
    Parameters
    ----------
    dataframes : list of pd.DataFrame
        多个数据框（可以是不同频率）
    target_index : pd.DatetimeIndex
        目标索引
    fill_method : str, default "ffill"
        填充方法: "ffill", "bfill", "nearest"
    on_conflict : str, default "keep_first"
        列名冲突处理策略:
        - "keep_first": 保留先出现的列（静默）
        - "keep_last": 使用后出现的列覆盖
        - "raise": 抛出异常
    fill_limit : int, optional
        最大填充数量
    
    Returns
    -------
    pd.DataFrame
        合并后的数据
    
    Raises
    ------
    ValueError
        当 on_conflict="raise" 且存在列名冲突时
    """
    import logging
    logger = logging.getLogger(__name__)
    
    result = pd.DataFrame(index=target_index)
    skipped_cols: List[str] = []
    
    for i, df in enumerate(dataframes):
        aligned = df.reindex(target_index)
        
        if fill_method == "ffill":
            aligned = aligned.ffill(limit=fill_limit)
        elif fill_method == "bfill":
            aligned = aligned.bfill(limit=fill_limit)
        elif fill_method == "nearest":
            # nearest 需要使用 reindex 的 method 参数
            aligned = df.reindex(target_index, method="nearest", 
                                 tolerance=pd.Timedelta(days=fill_limit or 7))
        
        for col in aligned.columns:
            if col in result.columns:
                if on_conflict == "raise":
                    raise ValueError(f"列名冲突: '{col}' 在 DataFrame #{i} 中重复出现")
                elif on_conflict == "keep_last":
                    result[col] = aligned[col]
                else:  # keep_first
                    skipped_cols.append(col)
            else:
                result[col] = aligned[col]
    
    if skipped_cols:
        # 完整列表放在 debug 级别
        logger.debug(f"merge_multi_frequency: Full list of skipped columns: {skipped_cols}")
        # 概要信息放在 warning 级别
        logger.warning(
            f"merge_multi_frequency: 跳过 {len(skipped_cols)} 个重复列 "
            f"(on_conflict='keep_first'): {skipped_cols[:5]}{'...' if len(skipped_cols) > 5 else ''}"
        )
    
    return result


def get_trading_calendar(
    start_date: str,
    end_date: str,
    market: str = "SSE",
) -> pd.DatetimeIndex:
    """获取交易日历
    
    Parameters
    ----------
    start_date : str
        开始日期
    end_date : str
        结束日期
    market : str, default "SSE"
        市场代码
    
    Returns
    -------
    pd.DatetimeIndex
        交易日列表
    
    Notes
    -----
    简化实现：使用工作日近似，生产环境应接入真实交易日历。
    """
    # TODO: 接入真实交易日历（如 tushare trade_cal）
    # 这里使用工作日近似
    return pd.bdate_range(start=start_date, end=end_date)


def ensure_datetime_index(df: pd.DataFrame, date_column: Optional[str] = None) -> pd.DataFrame:
    """确保 DataFrame 使用 DatetimeIndex
    
    Parameters
    ----------
    df : pd.DataFrame
        输入数据
    date_column : str, optional
        日期列名，如果提供则将该列转为索引
    
    Returns
    -------
    pd.DataFrame
        使用 DatetimeIndex 的数据
    """
    result = df.copy()
    
    if date_column and date_column in result.columns:
        result[date_column] = pd.to_datetime(result[date_column])
        result = result.set_index(date_column)
    
    if not isinstance(result.index, pd.DatetimeIndex):
        result.index = pd.to_datetime(result.index)
    
    return result.sort_index()
