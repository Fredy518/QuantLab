# -*- coding: utf-8 -*-
"""
Feature Loading and Panel Construction

负责从 DataRegistry 加载所有已注册数据集并构建面板数据结构。

本模块实现了多指数择时系统的特征加载和面板构建功能：
- FeatureLoader: 从 DataRegistry 自动加载所有已注册数据集
- PanelBuilder: 构建 (trade_date, index_id) 面板数据结构

注意：
- 频率上采样 + ffill 逻辑与 data_infra/cleaners 保持一致
- 使用 merge_multi_frequency 进行多频率数据合并
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Tuple, Set

import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


class FeatureLoader:
    """特征加载器 - 从 DataRegistry 加载所有已注册数据集
    
    负责：
    1. 自动加载 DataRegistry 中所有已注册数据集
    2. 按 trade_date 对齐合并（使用 ffill 处理不同频率数据）
    3. 应用缺失值过滤策略（列 >30%，行 >50%）
    
    与 data_infra/cleaners 的一致性：
    - 使用相同的 ffill 逻辑进行频率上采样
    - 遵循相同的缺失值处理策略
    
    Attributes
    ----------
    INDEX_SET : list
        支持的指数集合
    
    Examples
    --------
    >>> config = {'missing_col_threshold': 0.3, 'missing_row_threshold': 0.5}
    >>> loader = FeatureLoader(config)
    >>> features = loader.load_all_features(start_date='2020-01-01')
    >>> print(features.shape)
    """
    
    INDEX_SET = ['HS300', 'ZZ500', 'ZZ1000', 'CYB', 'ZZQZ']
    
    def __init__(self, config: dict):
        """
        Parameters
        ----------
        config : dict
            配置字典，包含：
            - exclude_datasets: 排除的数据集列表
            - missing_col_threshold: 列缺失率阈值（默认 0.3）
            - missing_row_threshold: 行缺失率阈值（默认 0.5）
        """
        self.config = config
        self.exclude_datasets = config.get('exclude_datasets', [])
        self.missing_col_threshold = config.get('missing_col_threshold', 0.3)
        self.missing_row_threshold = config.get('missing_row_threshold', 0.5)
        self._feature_metadata: Dict[str, List[str]] = {}
        self._loaded_datasets: Set[str] = set()
    
    def load_all_features(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        registry=None
    ) -> pd.DataFrame:
        """加载所有已注册数据集，按 trade_date 对齐合并
        
        实现逻辑：
        1. 从 DataRegistry 获取所有可用数据集
        2. 排除配置中指定的数据集
        3. 逐个加载数据集并记录元数据
        4. 使用 outer join 合并所有数据集（保留所有日期）
        5. 应用 ffill 填充时序特征（与 data_infra/cleaners 一致）
        6. 过滤高缺失率的列（>30%）
        7. 过滤高缺失率的行（>50%）
        
        Parameters
        ----------
        start_date : str, optional
            开始日期，格式 'YYYY-MM-DD'
        end_date : str, optional
            结束日期，格式 'YYYY-MM-DD'
        registry : DataRegistry, optional
            数据注册表实例，如果为 None 则使用默认实例
        
        Returns
        -------
        pd.DataFrame
            合并后的特征数据，index=trade_date (DatetimeIndex)
            
        Raises
        ------
        ValueError
            如果没有成功加载任何数据集
            
        Notes
        -----
        - 不同频率的数据（日/周/月）会自动上采样到日频
        - ffill 逻辑与 data_infra/cleaners/alignment.py 保持一致
        - 新注册的 fetcher 会自动包含在后续构建中（Requirements 1.6）
        """
        # 延迟导入避免循环依赖
        if registry is None:
            from data_infra.registry import DataRegistry
            registry = DataRegistry.get_instance()
        
        # 获取可用数据集（Requirements 1.2）
        available_datasets = registry.list_datasets()
        datasets_to_load = [
            ds for ds in available_datasets 
            if ds not in self.exclude_datasets
        ]
        
        logger.info(f"Loading {len(datasets_to_load)} datasets from registry "
                   f"(excluded: {len(self.exclude_datasets)})")
        
        # 重置元数据
        self._feature_metadata = {}
        self._loaded_datasets = set()
        
        # 加载并合并数据集
        dfs = []
        for ds_name in datasets_to_load:
            try:
                df = registry.get(ds_name, start_date=start_date, end_date=end_date)
                if df.empty:
                    logger.warning(f"Dataset '{ds_name}' is empty, skipping")
                    continue
                
                # 确保索引是 DatetimeIndex
                if not isinstance(df.index, pd.DatetimeIndex):
                    df.index = pd.to_datetime(df.index)
                
                # 记录元数据
                self._feature_metadata[ds_name] = list(df.columns)
                self._loaded_datasets.add(ds_name)
                
                dfs.append(df)
                logger.debug(f"Loaded dataset '{ds_name}' with {len(df)} rows, "
                           f"{len(df.columns)} columns")
                
            except FileNotFoundError as e:
                logger.warning(f"Dataset '{ds_name}' file not found: {e}")
                continue
            except Exception as e:
                logger.warning(f"Failed to load dataset '{ds_name}': {e}")
                continue
        
        if not dfs:
            raise ValueError("No datasets loaded successfully")
        
        logger.info(f"Successfully loaded {len(dfs)} datasets")
        
        # 合并所有数据集（按日期对齐）（Requirements 1.3）
        merged = self._merge_datasets(dfs)
        
        # 应用 ffill 填充时序特征（与 data_infra/cleaners 一致）
        # 这处理了不同频率数据的上采样（Requirements 1.3）
        merged = merged.ffill()
        
        # 过滤高缺失率的列（Requirements 1.4）
        merged = self._filter_high_missing_columns(merged)
        
        # 过滤高缺失率的行（Requirements 1.5）
        merged = self._filter_high_missing_rows(merged)
        
        logger.info(f"Final merged features: {len(merged)} rows, {len(merged.columns)} columns")
        
        return merged
    
    def get_feature_metadata(self) -> Dict[str, List[str]]:
        """返回 {dataset_name: [column_names]} 映射
        
        Returns
        -------
        dict
            数据集名称到列名列表的映射
        """
        return self._feature_metadata.copy()
    
    def get_loaded_datasets(self) -> Set[str]:
        """返回已加载的数据集名称集合
        
        Returns
        -------
        set
            已加载的数据集名称
        """
        return self._loaded_datasets.copy()
    
    def _merge_datasets(self, dfs: List[pd.DataFrame]) -> pd.DataFrame:
        """合并多个数据集
        
        使用 outer join 合并，保留所有日期。
        处理重复列名时添加 _dup 后缀。
        合并后显式排序索引，确保日期单调递增。
        
        Parameters
        ----------
        dfs : list of pd.DataFrame
            要合并的数据框列表
            
        Returns
        -------
        pd.DataFrame
            合并后的数据框，索引已排序
        """
        if len(dfs) == 1:
            result = dfs[0].copy()
            # 即使单个数据集也要确保索引排序
            return result.sort_index()
        
        # 使用 outer join 合并，保留所有日期
        merged = dfs[0].copy()
        duplicate_cols_total = []
        
        for df in dfs[1:]:
            # 处理重复列名
            overlap_cols = set(merged.columns) & set(df.columns)
            if overlap_cols:
                # 对重复列添加后缀
                df = df.rename(columns={c: f"{c}_dup" for c in overlap_cols})
                duplicate_cols_total.extend(overlap_cols)
            
            merged = merged.join(df, how='outer')
        
        if duplicate_cols_total:
            logger.warning(f"Renamed {len(duplicate_cols_total)} duplicate columns: "
                         f"{duplicate_cols_total[:5]}{'...' if len(duplicate_cols_total) > 5 else ''}")
        
        # 显式排序索引，确保日期单调递增
        # 与 data_infra/cleaners/alignment.ensure_datetime_index 风格一致
        return merged.sort_index()
    
    def _filter_high_missing_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """过滤缺失率超过阈值的列
        
        Parameters
        ----------
        df : pd.DataFrame
            输入数据框
            
        Returns
        -------
        pd.DataFrame
            过滤后的数据框
        """
        missing_rates = df.isnull().mean()
        cols_to_keep = missing_rates[missing_rates <= self.missing_col_threshold].index
        
        dropped_cols = set(df.columns) - set(cols_to_keep)
        if dropped_cols:
            logger.info(f"Dropped {len(dropped_cols)} columns with missing rate > "
                       f"{self.missing_col_threshold:.1%}")
            logger.debug(f"Dropped columns: {list(dropped_cols)[:10]}...")
        
        return df[cols_to_keep]
    
    def _filter_high_missing_rows(self, df: pd.DataFrame) -> pd.DataFrame:
        """过滤缺失率超过阈值的行
        
        Parameters
        ----------
        df : pd.DataFrame
            输入数据框
            
        Returns
        -------
        pd.DataFrame
            过滤后的数据框
        """
        missing_rates = df.isnull().mean(axis=1)
        rows_to_keep = missing_rates <= self.missing_row_threshold
        
        dropped_rows = (~rows_to_keep).sum()
        if dropped_rows > 0:
            logger.info(f"Dropped {dropped_rows} rows with missing rate > "
                       f"{self.missing_row_threshold:.1%}")
        
        return df[rows_to_keep]


class PanelBuilder:
    """面板数据构建器 - 构建 (trade_date, index_id) 面板数据结构
    
    负责：
    1. 将市场通用特征和指数特异特征合并为面板数据
    2. 使用 inner join 确保所有指数日期对齐
    3. 添加 index_id 的 one-hot 编码
    
    Attributes
    ----------
    INDEX_SET : list
        支持的指数集合：HS300, ZZ500, ZZ1000, CYB, ZZQZ
    """
    
    INDEX_SET = ['HS300', 'ZZ500', 'ZZ1000', 'CYB', 'ZZQZ']
    
    def __init__(self, config: Optional[dict] = None):
        """
        Parameters
        ----------
        config : dict, optional
            配置字典
        """
        self.config = config or {}
    
    def build_panel(
        self,
        market_features: pd.DataFrame,
        index_features: Optional[Dict[str, pd.DataFrame]] = None
    ) -> pd.DataFrame:
        """构建面板数据
        
        Parameters
        ----------
        market_features : pd.DataFrame
            市场通用特征，index=trade_date
        index_features : dict, optional
            指数特异特征，key 为 index_id ('HS300', etc.)
        
        Returns
        -------
        pd.DataFrame
            面板数据，MultiIndex (trade_date, index_id)
            Columns: [market_features..., index_specific_features..., index_onehot...]
        """
        if index_features is None:
            index_features = {}
        
        # 获取所有指数共同的交易日（inner join）
        common_dates = self._get_common_dates(market_features, index_features)
        
        if len(common_dates) == 0:
            raise ValueError("No common trading dates found across all indices")
        
        logger.info(f"Building panel with {len(common_dates)} common trading dates")
        
        # 构建面板数据
        panels = []
        for index_id in self.INDEX_SET:
            # 复制市场特征
            panel = market_features.loc[common_dates].copy()
            panel['index_id'] = index_id
            
            # 添加指数特异特征
            if index_id in index_features:
                idx_df = index_features[index_id].loc[common_dates]
                for col in idx_df.columns:
                    panel[col] = idx_df[col].values
            
            panels.append(panel)
        
        # 合并所有指数的面板
        result = pd.concat(panels, axis=0)
        
        # 设置 MultiIndex
        # 更健壮的方式：先统一索引名为 'trade_date'，再 reset_index
        # 这样无论原 index 是否有名字，都能统一处理
        result.index.name = 'trade_date'
        result = result.reset_index()
        result = result.set_index(['trade_date', 'index_id'])
        result = result.sort_index()
        
        # 添加 one-hot 编码
        result = self.add_index_onehot(result)
        
        logger.info(f"Panel built: {len(result)} rows, {len(result.columns)} columns")
        
        return result
    
    def add_index_onehot(self, panel: pd.DataFrame) -> pd.DataFrame:
        """添加 index_id 的 one-hot 编码列
        
        Parameters
        ----------
        panel : pd.DataFrame
            面板数据，必须有 index_id 在 MultiIndex 中
        
        Returns
        -------
        pd.DataFrame
            添加了 one-hot 列的面板数据
        """
        result = panel.copy()
        
        # 获取 index_id
        index_ids = result.index.get_level_values('index_id')
        
        # 添加 one-hot 列
        for idx in self.INDEX_SET:
            col_name = f'is_{idx}'
            result[col_name] = (index_ids == idx).astype(int)
        
        return result
    
    def _get_common_dates(
        self,
        market_features: pd.DataFrame,
        index_features: Dict[str, pd.DataFrame]
    ) -> pd.DatetimeIndex:
        """获取所有指数共同的交易日
        
        Parameters
        ----------
        market_features : pd.DataFrame
            市场通用特征，index 应为 DatetimeIndex
        index_features : dict
            指数特异特征字典
            
        Returns
        -------
        pd.DatetimeIndex
            所有指数共同的交易日，已排序
            
        Notes
        -----
        - 如果 index_features 中某个 index_id 不在 INDEX_SET 中，会被忽略
        - 如果某个 index_id 在 INDEX_SET 中但不在 index_features 中，
          该指数仍会使用 market_features 构造面板（只是没有特异特征列）
        """
        # 确保 market_features 索引是 DatetimeIndex
        if not isinstance(market_features.index, pd.DatetimeIndex):
            market_features = market_features.copy()
            market_features.index = pd.to_datetime(market_features.index)
        
        # 从市场特征获取日期
        common_dates = set(market_features.index)
        
        # 与每个指数特异特征取交集
        for index_id, df in index_features.items():
            if index_id in self.INDEX_SET:
                # 确保索引是 DatetimeIndex
                if not isinstance(df.index, pd.DatetimeIndex):
                    df = df.copy()
                    df.index = pd.to_datetime(df.index)
                common_dates &= set(df.index)
        
        # 转换为排序的 DatetimeIndex
        return pd.DatetimeIndex(sorted(common_dates))
