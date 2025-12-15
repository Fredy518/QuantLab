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
    >>> registry = DataRegistry(data_dir="data/feature_store")
    >>> df = registry.get("valuation")  # 从 data/feature_store/monthly/valuation.csv 加载
    >>> indicator = registry.get_indicator("HS300_PE_Percentile_10Y")
    
    >>> # 使用缓存
    >>> registry = DataRegistry(data_dir="data/feature_store", cache_enabled=True)
    >>> df1 = registry.get("valuation")  # 第一次加载
    >>> df2 = registry.get("valuation")  # 从缓存返回
    """
    
    _instance: Optional["DataRegistry"] = None
    
    # 数据集名称到文件位置的映射
    # 约定：
    # - 大部分指标以日频为“原始层”，保存到 data/daily
    # - 少量真正低频/快照类指标仍保存在 monthly
    # - 早期生成的周度聚合文件（如 pcr_weekly、member_position_*）继续保留在 weekly
    DATA_CATALOG: Dict[str, Dict[str, str]] = {
        # 月度层（慢变量 / 快照）
        "valuation": {"subdir": "monthly", "file": "valuation.csv"},
        "margin": {"subdir": "monthly", "file": "margin.csv"},

        # 日度层（主数据层）
        "market_breadth": {"subdir": "daily", "file": "market_breadth.csv"},
        "new_high_new_low_diff": {"subdir": "daily", "file": "new_high_new_low_diff.csv"},
        "money_flow": {"subdir": "daily", "file": "money_flow.csv"},
        "futures_basis": {"subdir": "daily", "file": "futures_basis.csv"},
        "index_boll_signals": {"subdir": "daily", "file": "index_boll_signals.csv"},
        "index_ma120_distance": {"subdir": "daily", "file": "index_ma120_distance.csv"},
        "margin_turnover_ratio": {"subdir": "daily", "file": "margin_turnover_ratio.csv"},
        "margin_detail": {"subdir": "daily", "file": "margin_detail.csv"},
        "industry_return": {"subdir": "daily", "file": "industry_return.csv"},
        "industry_breadth": {"subdir": "daily", "file": "industry_breadth.csv"},
        "market_industry_flow": {"subdir": "daily", "file": "market_industry_flow.csv"},
        "analyst_revision": {"subdir": "daily", "file": "analyst_revision.csv"},
        "consensus_eps": {"subdir": "daily", "file": "consensus_eps.csv"},
        "rating_momentum": {"subdir": "daily", "file": "rating_momentum.csv"},
        "etf_flow": {"subdir": "daily", "file": "etf_flow.csv"},
        "index_factor_pro": {"subdir": "daily", "file": "index_factor_pro.csv"},
        "index_trend_features": {"subdir": "daily", "file": "index_trend_features.csv"},
        "index_momentum_features": {"subdir": "daily", "file": "index_momentum_features.csv"},
        "index_volatility_features": {"subdir": "daily", "file": "index_volatility_features.csv"},
        "index_sentiment_features": {"subdir": "daily", "file": "index_sentiment_features.csv"},
        "index_divergence_features": {"subdir": "daily", "file": "index_divergence_features.csv"},
        "style_index_return": {"subdir": "daily", "file": "style_index_return.csv"},
        "style_momentum": {"subdir": "daily", "file": "style_momentum.csv"},
        "etf_flow_momentum": {"subdir": "daily", "file": "etf_flow_momentum.csv"},
        "pcr": {"subdir": "daily", "file": "pcr.csv"},
        # 涨跌停行为特征（短线情绪）
        "limit_updown_features": {"subdir": "daily", "file": "limit_updown_features.csv"},
        "limit_industry_distribution": {"subdir": "daily", "file": "limit_industry_distribution.csv"},
        "index_fundamental": {"subdir": "daily", "file": "index_fundamental.csv"},
        "index_roe": {"subdir": "monthly", "file": "index_roe.csv"},
        "index_peg": {"subdir": "monthly", "file": "index_peg.csv"},
        "market_return_distribution": {"subdir": "daily", "file": "market_return_distribution.csv"},
        "market_valuation_distribution": {"subdir": "daily", "file": "market_valuation_distribution.csv"},
        "market_turnover_distribution": {"subdir": "daily", "file": "market_turnover_distribution.csv"},
        "market_momentum_distribution": {"subdir": "daily", "file": "market_momentum_distribution.csv"},
        "market_size_dispersion": {"subdir": "daily", "file": "market_size_dispersion.csv"},
        "market_volatility_distribution": {"subdir": "daily", "file": "market_volatility_distribution.csv"},
        # 宏观利率
        "macro_bond_rate": {"subdir": "daily", "file": "macro_bond_rate.csv"},
        "macro_rate_percentile": {"subdir": "daily", "file": "macro_rate_percentile.csv"},
        # 龙虎榜特征
        "dragon_tiger": {"subdir": "daily", "file": "dragon_tiger.csv"},
        "dragon_tiger_inst": {"subdir": "daily", "file": "dragon_tiger_inst.csv"},

        # 大宗交易
        "blocktrade": {"subdir": "daily", "file": "blocktrade.csv"},
        # 风险偏好代理（边缘市场资金流向）
        "cb_risk_appetite": {"subdir": "daily", "file": "cb_risk_appetite.csv"},
        "st_risk_appetite": {"subdir": "daily", "file": "st_risk_appetite.csv"},
        "bse_risk_appetite": {"subdir": "daily", "file": "bse_risk_appetite.csv"},
        "micro_cap_risk_appetite": {"subdir": "daily", "file": "micro_cap_risk_appetite.csv"},
        "risk_appetite_composite": {"subdir": "daily", "file": "risk_appetite_composite.csv"},
        # 期货/期权/波动率相关
        "futures_basis_acceleration": {"subdir": "daily", "file": "futures_basis_acceleration.csv"},
        "futures_top20_position": {"subdir": "daily", "file": "futures_top20_position.csv"},
        "member_position": {"subdir": "daily", "file": "member_position.csv"},
        "index_acceleration_features": {"subdir": "daily", "file": "index_acceleration_features.csv"},
        "style_acceleration": {"subdir": "daily", "file": "style_acceleration.csv"},
        "volatility_acceleration": {"subdir": "daily", "file": "volatility_acceleration.csv"},
        "option_iv": {"subdir": "daily", "file": "option_iv.csv"},
        "iv_term_structure": {"subdir": "daily", "file": "iv_term_structure.csv"},
        "index_volatility": {"subdir": "daily", "file": "index_volatility.csv"},
        "futures_position_advanced": {"subdir": "daily", "file": "futures_position_advanced.csv"},
        # 横截面技术特征
        "market_technical": {"subdir": "daily", "file": "market_technical.csv"},
        # 周度聚合层（保留以兼容历史策略/笔记本）
        "pcr_weekly": {"subdir": "weekly", "file": "pcr_weekly.csv"},
        # 周频版本（稀疏事件数据）
        "analyst_revision_weekly": {"subdir": "weekly", "file": "analyst_revision_weekly.csv"},
        "dragon_tiger_weekly": {"subdir": "weekly", "file": "dragon_tiger_weekly.csv"},
        "dragon_tiger_inst_weekly": {"subdir": "weekly", "file": "dragon_tiger_inst_weekly.csv"},
        "blocktrade_weekly": {"subdir": "weekly", "file": "blocktrade_weekly.csv"},
        "repurchase_weekly": {"subdir": "weekly", "file": "repurchase_weekly.csv"},
        "holdertrade_weekly": {"subdir": "weekly", "file": "holdertrade_weekly.csv"},
    }
    
    # 指标名称到数据集的反向映射（延迟构建）
    _indicator_to_dataset: Optional[Dict[str, str]] = None
    
    def __init__(
        self,
        data_dir: Union[str, Path] = "data/feature_store",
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
        cls, data_dir: Union[str, Path] = "data/feature_store", **kwargs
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
        force_refresh_map: bool = False,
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
        force_refresh_map : bool
            是否强制刷新指标映射
        
        Returns
        -------
        pd.Series
            指标数据
        """
        # 构建反向映射
        if self._indicator_to_dataset is None or force_refresh_map:
            self._build_indicator_map()
        
        # 查找数据集
        dataset_name = self._indicator_to_dataset.get(indicator_name)
        
        if dataset_name is None:
            # 尝试从所有数据集中搜索（会自动更新映射）
            dataset_name = self._find_indicator_dataset(indicator_name)
        
        if dataset_name is None:
            # 最后尝试：强制刷新映射后再找一次
            self._build_indicator_map()
            dataset_name = self._indicator_to_dataset.get(indicator_name)
        
        if dataset_name is None:
            raise KeyError(
                f"Indicator '{indicator_name}' not found in any dataset. "
                f"Available datasets: {list(self.DATA_CATALOG.keys())}"
            )
        
        df = self.get(dataset_name, start_date, end_date, columns=[indicator_name])
        
        return df[indicator_name]
    
    def refresh_indicator_map(self) -> None:
        """强制刷新指标到数据集的映射
        
        当新增数据集或列后调用此方法以更新映射。
        """
        self._build_indicator_map()
        self.logger.info("Indicator map refreshed")
    
    def list_datasets(self) -> List[str]:
        """列出所有可用数据集（同时检查 csv 和 parquet 格式）"""
        available = []
        
        for name, info in self.DATA_CATALOG.items():
            csv_path = self.data_dir / info["subdir"] / info["file"]
            parquet_path = self.data_dir / info["subdir"] / info["file"].replace(".csv", ".parquet")
            if csv_path.exists() or parquet_path.exists():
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
            except Exception as e:
                self.logger.debug(f"Failed to load indicators from dataset '{ds}': {e}")
        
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
            except Exception as e:
                self.logger.debug(f"Failed to build indicator map for dataset '{dataset}': {e}")
    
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
            except Exception as e:
                self.logger.debug(f"Failed to search for indicator '{indicator_name}' in dataset '{dataset}': {e}")
        
        return None


# 便捷函数
def get_registry(data_dir: Union[str, Path] = "data/feature_store", **kwargs) -> DataRegistry:
    """获取 DataRegistry 单例"""
    return DataRegistry.get_instance(data_dir, **kwargs)
