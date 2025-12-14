"""
特征加载器模块

提供从 Feature Store 加载特征数据的功能，支持：
- 单个特征加载
- 多个特征合并加载
- 多频率对齐（日度/周度/月度）
- 快照支持（用于多项目复现）
- 向后兼容旧布局（data/daily|weekly|monthly）
"""

from pathlib import Path
from typing import List, Optional, Union
import pandas as pd
import numpy as np
import warnings

from quantlab.core.paths import PathManager


class FeatureLoader:
    """特征加载器
    
    从 Feature Store 加载特征数据，支持多频率对齐和快照管理。
    
    设计说明：
    - 默认从 data/feature_store/<freq>/ 读取
    - 支持按 snapshot_id 从 data/snapshots/<snapshot_id>/feature_store/<freq>/ 读取
    - 多频率对齐时使用 forward fill，确保无 lookahead 泄漏
    - 向后兼容旧布局 data/daily|weekly|monthly
    
    属性:
        frequency: 频率类型 ("daily", "weekly", "monthly")
        base_path: 特征存储的基础路径
        snapshot_id: 快照ID（可选，用于多项目复现）
    """
    
    def __init__(
        self,
        frequency: str = "daily",
        snapshot_id: Optional[str] = None,
        use_legacy_layout: bool = False
    ):
        """
        初始化特征加载器
        
        参数:
            frequency: 频率类型，支持 "daily", "weekly", "monthly"
            snapshot_id: 快照ID，如果指定则从快照目录读取；否则从默认目录读取
            use_legacy_layout: 是否使用旧布局（data/daily|weekly|monthly）
                              默认为 False，使用新布局（data/feature_store/<freq>/）
        
        异常:
            ValueError: 如果频率类型不支持
            FileNotFoundError: 如果指定的路径不存在
        
        示例:
            >>> # 从默认目录加载日度特征
            >>> loader = FeatureLoader(frequency="daily")
            >>> 
            >>> # 从快照加载特征（用于复现）
            >>> loader = FeatureLoader(frequency="daily", snapshot_id="20231201_120000")
            >>> 
            >>> # 使用旧布局
            >>> loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        """
        # 验证频率类型
        valid_frequencies = ["daily", "weekly", "monthly"]
        if frequency not in valid_frequencies:
            raise ValueError(
                f"不支持的频率类型: {frequency}。"
                f"支持的频率: {valid_frequencies}"
            )
        
        self.frequency = frequency
        self.snapshot_id = snapshot_id
        self.use_legacy_layout = use_legacy_layout
        
        # 确定基础路径
        self.base_path = self._get_base_path()
        
        # 验证路径存在
        if not self.base_path.exists():
            raise FileNotFoundError(
                f"特征存储路径不存在: {self.base_path}\n"
                f"频率: {frequency}, 快照ID: {snapshot_id}, "
                f"使用旧布局: {use_legacy_layout}"
            )
    
    def _get_base_path(self) -> Path:
        """
        获取特征存储的基础路径
        
        优先级：
        1. 如果指定了 snapshot_id，使用快照路径
        2. 如果 use_legacy_layout=True，使用旧布局路径
        3. 否则使用新布局路径
        
        返回:
            Path: 特征存储的基础路径
        """
        if self.snapshot_id:
            # 快照路径：data/snapshots/<snapshot_id>/feature_store/<freq>/
            snapshot_path = (
                PathManager.SNAPSHOTS_DIR / 
                self.snapshot_id / 
                "feature_store" / 
                self.frequency
            )
            return snapshot_path
        
        if self.use_legacy_layout:
            # 旧布局路径：data/daily|weekly|monthly/
            legacy_mapping = {
                "daily": PathManager.DATA_DIR / "daily",
                "weekly": PathManager.DATA_DIR / "weekly",
                "monthly": PathManager.DATA_DIR / "monthly",
            }
            return legacy_mapping[self.frequency]
        
        # 新布局路径：data/feature_store/daily|weekly|monthly/
        return PathManager.get_feature_store_path(self.frequency)
    
    def load(self, feature_name: str) -> pd.DataFrame:
        """
        加载单个特征
        
        参数:
            feature_name: 特征名称（不含 .csv 后缀）
        
        返回:
            pd.DataFrame: 特征数据，索引为日期（DatetimeIndex）
        
        异常:
            FileNotFoundError: 如果特征文件不存在
        
        示例:
            >>> loader = FeatureLoader(frequency="daily")
            >>> df = loader.load("momentum")
            >>> print(df.shape)
            (252, 3000)
        """
        csv_path = self.base_path / f"{feature_name}.csv"
        parquet_path = self.base_path / f"{feature_name}.parquet"

        if csv_path.exists():
            # 读取 CSV，第一列作为索引（日期），自动解析日期
            df = pd.read_csv(
                csv_path,
                index_col=0,
                parse_dates=True,
            )
        elif parquet_path.exists():
            # Parquet：通常会保留索引类型；这里仍做一次 to_datetime 兜底
            df = pd.read_parquet(parquet_path)
            if not isinstance(df.index, pd.DatetimeIndex):
                df.index = pd.to_datetime(df.index)
        else:
            raise FileNotFoundError(
                f"特征文件不存在: {csv_path} 或 {parquet_path}\n"
                f"特征名: {feature_name}, 路径: {self.base_path}"
            )

        # 保证索引有序，避免下游 join/ffill 出现隐式排序差异
        if not df.index.is_monotonic_increasing:
            df = df.sort_index()

        return df
    
    def load_multiple(
        self,
        feature_names: List[str],
        join_method: str = "inner"
    ) -> pd.DataFrame:
        """
        加载多个特征并合并
        
        参数:
            feature_names: 特征名称列表
            join_method: 合并方式，支持 "inner", "outer", "left", "right"
                        默认为 "inner"（交集）
        
        返回:
            pd.DataFrame: 合并后的特征数据
        
        异常:
            FileNotFoundError: 如果任何特征文件不存在
            ValueError: 如果 join_method 不支持
        
        示例:
            >>> loader = FeatureLoader(frequency="daily")
            >>> features = ["momentum", "value", "quality"]
            >>> df = loader.load_multiple(features)
            >>> print(df.shape)
            (250, 9000)  # 3 个特征 × 3000 只股票
        """
        if not feature_names:
            raise ValueError("特征名称列表不能为空")
        
        valid_join_methods = ["inner", "outer", "left", "right"]
        if join_method not in valid_join_methods:
            raise ValueError(
                f"不支持的合并方式: {join_method}。"
                f"支持的方式: {valid_join_methods}"
            )
        
        # 加载所有特征
        dfs = []
        for feature_name in feature_names:
            df = self.load(feature_name)
            dfs.append(df)
        
        # 合并特征
        if len(dfs) == 1:
            return dfs[0]
        
        # 使用指定的合并方式
        result = dfs[0]
        for df in dfs[1:]:
            result = result.join(df, how=join_method)
        
        return result
    
    def align_frequencies(
        self,
        daily_features: Optional[List[str]] = None,
        weekly_features: Optional[List[str]] = None,
        monthly_features: Optional[List[str]] = None,
        target_freq: str = "daily",
        fill_method: str = "ffill"
    ) -> pd.DataFrame:
        """
        多频率对齐
        
        将不同频率的特征对齐到目标频率。使用 forward fill 对齐，
        确保只使用当期及之前的信息，不产生 lookahead 泄漏。
        
        重要约束:
        - 只能使用当期及之前信息对齐，不得跨期泄漏未来信息
        - 例如：周度特征对齐到日度时，周五的值可用于下周一到周五，
          但不能提前使用下周的值
        
        参数:
            daily_features: 日度特征名称列表（可选）
            weekly_features: 周度特征名称列表（可选）
            monthly_features: 月度特征名称列表（可选）
            target_freq: 目标频率，支持 "daily", "weekly", "monthly"
            fill_method: 填充方法，支持 "ffill"（forward fill）
                        默认为 "ffill"
        
        返回:
            pd.DataFrame: 对齐后的特征数据，索引为目标频率的日期
        
        异常:
            ValueError: 如果没有指定任何特征或目标频率不支持
        
        示例:
            >>> loader = FeatureLoader()
            >>> df = loader.align_frequencies(
            ...     daily_features=["momentum"],
            ...     weekly_features=["value"],
            ...     monthly_features=["quality"],
            ...     target_freq="daily"
            ... )
            >>> print(df.shape)
            (252, 3000)
        """
        # 验证至少指定了一个特征列表
        if not any([daily_features, weekly_features, monthly_features]):
            raise ValueError(
                "必须至少指定一个特征列表 "
                "(daily_features, weekly_features, 或 monthly_features)"
            )
        
        # 验证目标频率
        valid_freqs = ["daily", "weekly", "monthly"]
        if target_freq not in valid_freqs:
            raise ValueError(
                f"不支持的目标频率: {target_freq}。"
                f"支持的频率: {valid_freqs}"
            )
        
        # 验证填充方法
        if fill_method != "ffill":
            raise ValueError(
                f"当前仅支持 'ffill' 填充方法，不支持: {fill_method}"
            )
        
        # 加载各频率的特征
        dfs_to_align = []
        
        if daily_features:
            daily_loader = FeatureLoader(
                frequency="daily",
                snapshot_id=self.snapshot_id,
                use_legacy_layout=self.use_legacy_layout
            )
            daily_df = daily_loader.load_multiple(daily_features)
            dfs_to_align.append(daily_df)
        
        if weekly_features:
            weekly_loader = FeatureLoader(
                frequency="weekly",
                snapshot_id=self.snapshot_id,
                use_legacy_layout=self.use_legacy_layout
            )
            weekly_df = weekly_loader.load_multiple(weekly_features)
            dfs_to_align.append(weekly_df)
        
        if monthly_features:
            monthly_loader = FeatureLoader(
                frequency="monthly",
                snapshot_id=self.snapshot_id,
                use_legacy_layout=self.use_legacy_layout
            )
            monthly_df = monthly_loader.load_multiple(monthly_features)
            dfs_to_align.append(monthly_df)
        
        # 合并所有特征（使用外连接以保留所有日期）
        if len(dfs_to_align) == 1:
            combined_df = dfs_to_align[0]
        else:
            combined_df = dfs_to_align[0]
            for df in dfs_to_align[1:]:
                combined_df = combined_df.join(df, how="outer")
        
        # 获取目标频率的日期索引
        target_loader = FeatureLoader(
            frequency=target_freq,
            snapshot_id=self.snapshot_id,
            use_legacy_layout=self.use_legacy_layout
        )
        
        # 创建目标频率的日期索引
        # 通过加载任意特征来获取目标频率的日期
        try:
            # 尝试列出目标频率目录中的第一个特征
            target_path = target_loader.base_path
            feature_files = sorted(
                list(target_path.glob("*.csv")) + list(target_path.glob("*.parquet"))
            )
            
            if not feature_files:
                raise ValueError(
                    f"目标频率目录为空: {target_path}"
                )
            
            # 加载第一个特征以获取目标频率的日期索引
            first_feature = feature_files[0].stem
            target_df = target_loader.load(first_feature)
            target_index = target_df.index
        except Exception as e:
            raise ValueError(
                f"无法获取目标频率 {target_freq} 的日期索引: {e}"
            )
        
        # 重新索引到目标频率，使用 forward fill 对齐
        # 这确保了只使用当期及之前的信息
        aligned_df = combined_df.reindex(
            combined_df.index.union(target_index)
        ).sort_index()
        
        # 应用 forward fill（确保无 lookahead）
        aligned_df = aligned_df.ffill()
        
        # 过滤到目标频率的日期
        aligned_df = aligned_df.loc[target_index]
        
        return aligned_df
    
    def list_available_features(self) -> List[str]:
        """
        列出当前路径下可用的所有特征
        
        返回:
            List[str]: 特征名称列表（不含 .csv 后缀）
        
        示例:
            >>> loader = FeatureLoader(frequency="daily")
            >>> features = loader.list_available_features()
            >>> print(len(features))
            60
        """
        feature_files = list(self.base_path.glob("*.csv")) + list(self.base_path.glob("*.parquet"))
        feature_names = {f.stem for f in feature_files}
        return sorted(feature_names)
    
    def get_feature_shape(self, feature_name: str) -> tuple:
        """
        获取特征的形状（行数、列数）
        
        参数:
            feature_name: 特征名称
        
        返回:
            tuple: (行数, 列数)
        
        示例:
            >>> loader = FeatureLoader(frequency="daily")
            >>> shape = loader.get_feature_shape("momentum")
            >>> print(shape)
            (252, 3000)
        """
        df = self.load(feature_name)
        return df.shape


__all__ = [
    "FeatureLoader",
]
