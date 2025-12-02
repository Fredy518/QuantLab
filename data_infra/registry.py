"""
数据注册表

提供统一的数据访问层，支持缓存和延迟加载。
"""

from __future__ import annotations

import logging
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union
from functools import lru_cache

import pandas as pd

logger = logging.getLogger(__name__)


class DataRegistry:
    """数据注册表 - 统一数据访问层
    
    提供以下功能：
    1. 统一的数据获取接口
    2. 内存缓存（可配置 TTL）
    3. 从 CSV/Parquet 文件加载
    4. 按名称获取指标数据
    
    Examples
    --------
    >>> registry = DataRegistry(data_dir="data")
    >>> df = registry.get("valuation")  # 从 data/monthly/valuation.csv 加载
    >>> indicator = registry.get_indicator("HS300_PE_Percentile_10Y")
    
    >>> # 使用缓存
    >>> registry = DataRegistry(data_dir="data", cache_enabled=True)
    >>> df1 = registry.get("valuation")  # 第一次加载
    >>> df2 = registry.get("valuation")  # 从缓存返回
    """
    
    _instance: Optional["DataRegistry"] = None
    
    # 数据集名称到文件位置的映射
    DATA_CATALOG: Dict[str, Dict[str, str]] = {
        # 月度层
        "valuation": {"subdir": "monthly", "file": "valuation.csv"},
        "margin": {"subdir": "monthly", "file": "margin.csv"},
        "pcr_monthly": {"subdir": "monthly", "file": "pcr_monthly.csv"},
        # 周度层
        "market_breadth": {"subdir": "weekly", "file": "market_breadth.csv"},
        "money_flow": {"subdir": "weekly", "file": "money_flow.csv"},
        "futures_basis": {"subdir": "weekly", "file": "futures_basis.csv"},
        "pcr_weekly": {"subdir": "weekly", "file": "pcr_weekly.csv"},
        "new_high_new_low_diff": {"subdir": "weekly", "file": "new_high_new_low_diff.csv"},
        "index_boll_signals": {"subdir": "weekly", "file": "index_boll_signals.csv"},
        "index_ma120_distance": {"subdir": "weekly", "file": "index_ma120_distance.csv"},
        "margin_turnover_ratio": {"subdir": "weekly", "file": "margin_turnover_ratio.csv"},
        "member_position_net_long": {"subdir": "weekly", "file": "member_position_net_long.csv"},
        "member_position_net_chg": {"subdir": "weekly", "file": "member_position_net_chg.csv"},
        "member_position_ratio": {"subdir": "weekly", "file": "member_position_ratio.csv"},
    }
    
    # 指标名称到数据集的反向映射（延迟构建）
    _indicator_to_dataset: Optional[Dict[str, str]] = None
    
    def __init__(
        self,
        data_dir: Union[str, Path] = "data",
        cache_enabled: bool = True,
        cache_ttl_seconds: int = 3600,
    ):
        """
        Parameters
        ----------
        data_dir : str or Path
            数据根目录
        cache_enabled : bool
            是否启用缓存
        cache_ttl_seconds : int
            缓存过期时间（秒）
        """
        self.data_dir = Path(data_dir)
        self.cache_enabled = cache_enabled
        self.cache_ttl_seconds = cache_ttl_seconds
        
        self._cache: Dict[str, Dict[str, Any]] = {}  # {name: {"data": df, "loaded_at": datetime}}
        self._custom_loaders: Dict[str, Callable] = {}
        
        self.logger = logging.getLogger(__name__)
    
    @classmethod
    def get_instance(
        cls, data_dir: Union[str, Path] = "data", **kwargs
    ) -> "DataRegistry":
        """获取单例实例"""
        if cls._instance is None:
            cls._instance = cls(data_dir, **kwargs)
        return cls._instance
    
    @classmethod
    def reset_instance(cls) -> None:
        """重置单例（用于测试）"""
        cls._instance = None
    
    def register_loader(self, name: str, loader: Callable[[], pd.DataFrame]) -> None:
        """注册自定义数据加载器
        
        Parameters
        ----------
        name : str
            数据集名称
        loader : callable
            返回 DataFrame 的函数
        """
        self._custom_loaders[name] = loader
        self.logger.info(f"Registered custom loader for '{name}'")
    
    def get(
        self,
        name: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        columns: Optional[List[str]] = None,
        force_reload: bool = False,
    ) -> pd.DataFrame:
        """获取数据集
        
        Parameters
        ----------
        name : str
            数据集名称
        start_date : str, optional
            过滤开始日期
        end_date : str, optional
            过滤结束日期
        columns : list of str, optional
            要返回的列
        force_reload : bool
            是否强制重新加载
        
        Returns
        -------
        pd.DataFrame
            数据，索引为日期
        """
        # 检查缓存
        if not force_reload and self._is_cached(name):
            df = self._cache[name]["data"]
        else:
            df = self._load(name)
            if self.cache_enabled:
                self._cache[name] = {
                    "data": df,
                    "loaded_at": datetime.now(),
                }
        
        # 应用过滤
        df = self._filter(df, start_date, end_date, columns)
        
        return df.copy()
    
    def get_indicator(
        self,
        indicator_name: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> pd.Series:
        """获取单个指标
        
        Parameters
        ----------
        indicator_name : str
            指标列名，如 "HS300_PE_Percentile_10Y"
        start_date : str, optional
            过滤开始日期
        end_date : str, optional
            过滤结束日期
        
        Returns
        -------
        pd.Series
            指标数据
        """
        # 构建反向映射
        if self._indicator_to_dataset is None:
            self._build_indicator_map()
        
        # 查找数据集
        dataset_name = self._indicator_to_dataset.get(indicator_name)
        
        if dataset_name is None:
            # 尝试从所有数据集中搜索
            dataset_name = self._find_indicator_dataset(indicator_name)
        
        if dataset_name is None:
            raise KeyError(
                f"Indicator '{indicator_name}' not found in any dataset. "
                f"Available datasets: {list(self.DATA_CATALOG.keys())}"
            )
        
        df = self.get(dataset_name, start_date, end_date, columns=[indicator_name])
        
        return df[indicator_name]
    
    def list_datasets(self) -> List[str]:
        """列出所有可用数据集"""
        available = []
        
        for name, info in self.DATA_CATALOG.items():
            path = self.data_dir / info["subdir"] / info["file"]
            if path.exists():
                available.append(name)
        
        # 加上自定义加载器
        available.extend(self._custom_loaders.keys())
        
        return sorted(set(available))
    
    def list_indicators(self, dataset: Optional[str] = None) -> List[str]:
        """列出指标列名
        
        Parameters
        ----------
        dataset : str, optional
            数据集名称，None 表示列出所有
        """
        if dataset:
            df = self.get(dataset)
            return list(df.columns)
        
        # 列出所有指标
        indicators = []
        for ds in self.list_datasets():
            try:
                df = self.get(ds)
                indicators.extend(df.columns.tolist())
            except Exception:
                pass
        
        return sorted(set(indicators))
    
    def clear_cache(self, name: Optional[str] = None) -> None:
        """清除缓存
        
        Parameters
        ----------
        name : str, optional
            数据集名称，None 表示清除所有
        """
        if name:
            self._cache.pop(name, None)
        else:
            self._cache.clear()
    
    def _is_cached(self, name: str) -> bool:
        """检查是否有有效缓存"""
        if name not in self._cache:
            return False
        
        loaded_at = self._cache[name]["loaded_at"]
        elapsed = (datetime.now() - loaded_at).total_seconds()
        
        return elapsed < self.cache_ttl_seconds
    
    def _load(self, name: str) -> pd.DataFrame:
        """加载数据"""
        # 优先使用自定义加载器
        if name in self._custom_loaders:
            return self._custom_loaders[name]()
        
        # 从目录结构加载
        if name not in self.DATA_CATALOG:
            raise KeyError(
                f"Unknown dataset: '{name}'. "
                f"Available: {list(self.DATA_CATALOG.keys())}"
            )
        
        info = self.DATA_CATALOG[name]
        
        # 尝试 parquet 和 csv
        parquet_path = self.data_dir / info["subdir"] / info["file"].replace(".csv", ".parquet")
        csv_path = self.data_dir / info["subdir"] / info["file"]
        
        if parquet_path.exists():
            df = pd.read_parquet(parquet_path)
        elif csv_path.exists():
            df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
        else:
            raise FileNotFoundError(
                f"Data file not found: {csv_path} or {parquet_path}"
            )
        
        # 确保索引是 DatetimeIndex
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)
        
        return df
    
    def _filter(
        self,
        df: pd.DataFrame,
        start_date: Optional[str],
        end_date: Optional[str],
        columns: Optional[List[str]],
    ) -> pd.DataFrame:
        """应用过滤条件"""
        if start_date:
            df = df[df.index >= start_date]
        if end_date:
            df = df[df.index <= end_date]
        if columns:
            missing = set(columns) - set(df.columns)
            if missing:
                self.logger.warning(f"Columns not found: {missing}")
            existing = [c for c in columns if c in df.columns]
            df = df[existing]
        
        return df
    
    def _build_indicator_map(self) -> None:
        """构建指标到数据集的映射"""
        self._indicator_to_dataset = {}
        
        for dataset in self.list_datasets():
            try:
                df = self.get(dataset)
                for col in df.columns:
                    self._indicator_to_dataset[col] = dataset
            except Exception:
                pass
    
    def _find_indicator_dataset(self, indicator_name: str) -> Optional[str]:
        """在所有数据集中搜索指标"""
        for dataset in self.list_datasets():
            try:
                df = self.get(dataset)
                if indicator_name in df.columns:
                    # 更新映射
                    if self._indicator_to_dataset is not None:
                        self._indicator_to_dataset[indicator_name] = dataset
                    return dataset
            except Exception:
                pass
        
        return None


# 便捷函数
def get_registry(data_dir: Union[str, Path] = "data", **kwargs) -> DataRegistry:
    """获取 DataRegistry 单例"""
    return DataRegistry.get_instance(data_dir, **kwargs)
