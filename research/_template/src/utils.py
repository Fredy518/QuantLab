"""
项目私有工具函数

本模块包含项目特定的辅助函数。
"""

import pandas as pd
import numpy as np
from typing import List, Optional


def calculate_custom_metric(returns: pd.Series, **kwargs) -> float:
    """
    计算自定义指标
    
    Args:
        returns: 收益率序列
        **kwargs: 其他参数
        
    Returns:
        指标值
    """
    # 示例：计算自定义风险调整收益
    annual_return = returns.mean() * 252
    annual_vol = returns.std() * np.sqrt(252)
    
    if annual_vol == 0:
        return 0
    
    return annual_return / annual_vol


def prepare_features(df: pd.DataFrame, feature_cols: List[str]) -> pd.DataFrame:
    """
    准备特征数据
    
    Args:
        df: 原始数据 DataFrame
        feature_cols: 特征列名列表
        
    Returns:
        处理后的特征 DataFrame
    """
    # 选择特征列
    features = df[feature_cols].copy()
    
    # 处理缺失值
    features = features.fillna(method='ffill').fillna(method='bfill')
    
    return features


def filter_by_date_range(
    df: pd.DataFrame,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
) -> pd.DataFrame:
    """
    按日期范围过滤数据
    
    Args:
        df: 输入 DataFrame（需要 DatetimeIndex）
        start_date: 开始日期（YYYY-MM-DD）
        end_date: 结束日期（YYYY-MM-DD）
        
    Returns:
        过滤后的 DataFrame
    """
    result = df.copy()
    
    if start_date:
        result = result[result.index >= start_date]
    
    if end_date:
        result = result[result.index <= end_date]
    
    return result
