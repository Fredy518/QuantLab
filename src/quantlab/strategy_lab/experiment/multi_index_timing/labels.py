# -*- coding: utf-8 -*-
"""
Label Generation

生成回归和分类标签，支持滚动分位数计算。

本模块实现了多指数择时系统的标签生成功能：
- 回归标签：未来 N 日累计收益
- 二分类标签：收益方向（正/非正）
- 多分类标签：基于滚动分位数的 5 类标签

关键设计：
- 滚动分位数使用 shift(1) 避免前视偏差
- 按 index_id 分组计算，确保不同指数独立
- 最后 N 行标记为 NaN（无法计算未来收益）
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Tuple

import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


class LabelGenerator:
    """标签生成器 - 生成回归和分类标签
    
    负责：
    1. 计算未来 N 日累计收益（回归标签）
    2. 计算二分类标签（方向）
    3. 使用滚动分位数计算多分类标签
    
    Attributes
    ----------
    VALID_WINDOWS : set
        有效的预测窗口集合：{1, 5, 10}
        
    Examples
    --------
    >>> config = {'windows': [1, 5, 10], 'quantile_lookback': 756}
    >>> generator = LabelGenerator(config)
    >>> labels, valid_mask = generator.generate_regression_labels(index_returns, window=5)
    """
    
    VALID_WINDOWS = {1, 5, 10}
    
    def __init__(self, config: dict):
        """
        Parameters
        ----------
        config : dict
            配置字典，包含：
            - windows: 预测窗口列表（默认 [1, 5, 10]）
            - quantile_lookback: 滚动分位数回看窗口（默认 756）
            - quantile_thresholds: 分位数阈值（默认 [0.2, 0.4, 0.6, 0.8]）
        """
        self.config = config
        self.prediction_windows = config.get('windows', [1, 5, 10])
        self.quantile_lookback = config.get('quantile_lookback', 756)
        self.quantile_thresholds = config.get('quantile_thresholds', [0.2, 0.4, 0.6, 0.8])
    
    def generate_regression_labels(
        self,
        index_returns: pd.DataFrame,
        window: int
    ) -> Tuple[pd.Series, pd.Series]:
        """计算未来 N 日累计收益
        
        计算公式：y_{t,i} = (P_{t+N} - P_t) / P_t
        
        其中 P_t 是 t 日收盘价，P_{t+N} 是 t+N 日收盘价。
        这是 close-to-close 的累计收益，不考虑交易成本。
        
        Parameters
        ----------
        index_returns : pd.DataFrame
            指数收益数据，MultiIndex (trade_date, index_id)，
            必须包含 'close' 列
        window : int
            预测窗口（1, 5, 10）
        
        Returns
        -------
        labels : pd.Series
            回归标签（未来 N 日累计收益），最后 N 行为 NaN
        valid_mask : pd.Series
            有效样本掩码（True 表示可用于训练，最后 N 行为 False）
        
        Raises
        ------
        ValueError
            如果 window 不在 VALID_WINDOWS 中
            
        Notes
        -----
        - 按 index_id 分组计算，确保每个指数独立处理
        - 最后 N 行无法计算未来收益，标记为 NaN（Requirements 2.6）
        - 返回的 valid_mask 可用于过滤训练数据（Requirements 2.7）
        
        **Validates: Requirements 2.1, 2.6, 2.7**
        """
        if window not in self.VALID_WINDOWS:
            raise ValueError(
                f"Invalid window {window}, must be in {self.VALID_WINDOWS}"
            )
        
        # 验证输入数据
        if 'close' not in index_returns.columns:
            raise ValueError("index_returns must contain 'close' column")
        
        if not isinstance(index_returns.index, pd.MultiIndex):
            raise ValueError("index_returns must have MultiIndex (trade_date, index_id)")
        
        # 按 index_id 分组计算
        labels_list = []
        for index_id, group in index_returns.groupby(level='index_id'):
            # 确保按日期排序
            group = group.sort_index(level='trade_date')
            
            # 获取收盘价
            close = group['close']
            
            # 计算未来 N 日累计收益: (P_{t+N} - P_t) / P_t
            # shift(-window) 将未来的价格移到当前位置
            future_close = close.shift(-window)
            returns = (future_close - close) / close
            
            labels_list.append(returns)
        
        # 合并结果
        result = pd.concat(labels_list)
        result = result.sort_index()
        result.name = f'y_reg_{window}d'
        
        # 生成有效掩码（非 NaN 的位置）
        # 最后 N 行因为无法计算未来收益，会是 NaN
        valid_mask = ~result.isna()
        valid_mask.name = f'valid_mask_{window}d'
        
        logger.debug(f"Generated regression labels for window={window}: "
                    f"{valid_mask.sum()} valid samples out of {len(result)}")
        
        return result, valid_mask
    
    def generate_binary_labels(
        self,
        index_returns: pd.DataFrame,
        window: int
    ) -> Tuple[pd.Series, pd.Series]:
        """生成二分类标签（方向）
        
        分类规则：
        - 1: 正收益 (return > 0)
        - 0: 非正收益 (return <= 0)
        
        Parameters
        ----------
        index_returns : pd.DataFrame
            指数收益数据，MultiIndex (trade_date, index_id)，
            必须包含 'close' 列
        window : int
            预测窗口（1, 5, 10）
        
        Returns
        -------
        labels : pd.Series
            二分类标签（1 表示正收益，0 表示非正收益）
        valid_mask : pd.Series
            有效样本掩码
            
        Notes
        -----
        - 从回归标签派生，保持相同的 valid_mask
        - NaN 位置保持为 NaN（不参与训练）
        
        **Validates: Requirements 2.2**
        """
        reg_labels, valid_mask = self.generate_regression_labels(index_returns, window)
        
        # 转换为二分类：正收益为 1，非正收益为 0
        # 使用 np.where 保持 NaN 位置
        binary_labels = pd.Series(
            np.where(valid_mask, (reg_labels > 0).astype(int), np.nan),
            index=reg_labels.index,
            name=f'y_cls_binary_{window}d'
        )
        
        logger.debug(f"Generated binary labels for window={window}: "
                    f"{(binary_labels == 1).sum()} positive, "
                    f"{(binary_labels == 0).sum()} non-positive")
        
        return binary_labels, valid_mask
    
    def generate_multiclass_labels(
        self,
        index_returns: pd.DataFrame,
        window: int,
        num_classes: int = 5
    ) -> Tuple[pd.Series, pd.Series]:
        """使用滚动分位数生成多分类标签
        
        分类规则（基于滚动分位数阈值）：
        - 0: large_drop (≤ P20)
        - 1: small_drop (P20 < r ≤ P40)
        - 2: sideways (P40 < r ≤ P60)
        - 3: small_rise (P60 < r ≤ P80)
        - 4: large_rise (> P80)
        
        Parameters
        ----------
        index_returns : pd.DataFrame
            指数收益数据，MultiIndex (trade_date, index_id)，
            必须包含 'close' 列
        window : int
            预测窗口（1, 5, 10）
        num_classes : int
            分类数量（默认 5，目前仅支持 5 类）
        
        Returns
        -------
        labels : pd.Series
            多分类标签（0-4）
        valid_mask : pd.Series
            有效样本掩码
            
        Notes
        -----
        - 滚动分位数按 index_id 分组计算，确保不同指数独立
        - 使用 shift(1) 避免前视偏差（Requirements 2.8）
        - 回看窗口默认 756 天（约 3 年）
        
        **Validates: Requirements 2.4, 2.5**
        """
        if num_classes != 5:
            raise ValueError(f"Only 5 classes supported, got {num_classes}")
        
        reg_labels, valid_mask = self.generate_regression_labels(index_returns, window)
        
        # 按 index_id 分组计算滚动分位数
        multiclass_labels_list = []
        
        for index_id, group in reg_labels.groupby(level='index_id'):
            # 确保按日期排序
            group = group.sort_index(level='trade_date')
            
            # 计算滚动分位数阈值（使用 shift(1) 避免前视偏差）
            quantiles = self._compute_rolling_quantiles(group, self.quantile_lookback)
            
            # 根据分位数阈值分类
            labels = self._bin_by_quantiles(group, quantiles)
            multiclass_labels_list.append(labels)
        
        # 合并结果
        result = pd.concat(multiclass_labels_list)
        result = result.sort_index()
        result.name = f'y_cls_5class_{window}d'
        
        # 更新 valid_mask：除了最后 N 行，还要排除分位数计算不足的行
        # 分位数为 NaN 的位置也应该标记为无效
        quantile_valid = ~result.isna()
        combined_valid_mask = valid_mask & quantile_valid
        combined_valid_mask.name = f'valid_mask_{window}d'
        
        logger.debug(f"Generated multiclass labels for window={window}: "
                    f"{combined_valid_mask.sum()} valid samples")
        
        return result, combined_valid_mask
    
    def _compute_rolling_quantiles(
        self,
        returns: pd.Series,
        lookback: int
    ) -> pd.DataFrame:
        """计算滚动分位数阈值
        
        关键设计：
        - 使用 shift(1) 确保只用 t-1 及之前的数据，避免前视偏差
        - 按单个指数计算，不混合不同指数的分布
        
        Parameters
        ----------
        returns : pd.Series
            单个指数的收益序列（已按日期排序）
        lookback : int
            回看窗口（默认 756 天，约 3 年）
        
        Returns
        -------
        pd.DataFrame
            滚动分位数阈值，列为 ['P20', 'P40', 'P60', 'P80']
            
        Notes
        -----
        - min_periods 设为 lookback // 4（至少需要 1/4 窗口的数据）
        - 这确保了早期数据也能计算分位数，但精度较低
        
        **Validates: Requirements 2.3, 2.8**
        """
        quantile_cols = {}
        quantile_names = ['P20', 'P40', 'P60', 'P80']
        
        # 使用 shift(1) 避免前视偏差：只使用 t-1 及之前的数据
        shifted_returns = returns.shift(1)
        
        for q, name in zip(self.quantile_thresholds, quantile_names):
            rolling_q = shifted_returns.rolling(
                window=lookback, 
                min_periods=max(lookback // 4, 20)  # 至少需要 1/4 窗口的数据
            ).quantile(q)
            quantile_cols[name] = rolling_q
        
        return pd.DataFrame(quantile_cols, index=returns.index)
    
    def _bin_by_quantiles(
        self,
        returns: pd.Series,
        quantiles: pd.DataFrame
    ) -> pd.Series:
        """根据分位数阈值分类
        
        分类规则：
        - 0: large_drop (r ≤ P20)
        - 1: small_drop (P20 < r ≤ P40)
        - 2: sideways (P40 < r ≤ P60)
        - 3: small_rise (P60 < r ≤ P80)
        - 4: large_rise (r > P80)
        
        Parameters
        ----------
        returns : pd.Series
            收益序列
        quantiles : pd.DataFrame
            分位数阈值，列为 ['P20', 'P40', 'P60', 'P80']
        
        Returns
        -------
        pd.Series
            分类标签（0-4），分位数为 NaN 的位置返回 NaN
            
        **Validates: Requirements 2.4**
        """
        # 初始化为 NaN
        labels = pd.Series(index=returns.index, dtype=float)
        labels[:] = np.nan
        
        # 获取分位数阈值
        p20 = quantiles['P20']
        p40 = quantiles['P40']
        p60 = quantiles['P60']
        p80 = quantiles['P80']
        
        # 只在分位数有效的位置进行分类
        valid_quantiles = ~(p20.isna() | p40.isna() | p60.isna() | p80.isna())
        
        # 分类规则（按顺序判断，确保互斥）
        # 0: large_drop (r ≤ P20)
        mask_0 = valid_quantiles & (returns <= p20)
        labels[mask_0] = 0
        
        # 1: small_drop (P20 < r ≤ P40)
        mask_1 = valid_quantiles & (returns > p20) & (returns <= p40)
        labels[mask_1] = 1
        
        # 2: sideways (P40 < r ≤ P60)
        mask_2 = valid_quantiles & (returns > p40) & (returns <= p60)
        labels[mask_2] = 2
        
        # 3: small_rise (P60 < r ≤ P80)
        mask_3 = valid_quantiles & (returns > p60) & (returns <= p80)
        labels[mask_3] = 3
        
        # 4: large_rise (r > P80)
        mask_4 = valid_quantiles & (returns > p80)
        labels[mask_4] = 4
        
        return labels
