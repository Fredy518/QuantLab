"""
特征构建器模块

提供从特征加载器组装训练数据（X 和 y）的功能，支持：
- X/y 组装与标签构建
- 日期过滤
- NaN 对齐
- 自定义标签构建函数
"""

from typing import Callable, List, Optional, Tuple
import pandas as pd
import numpy as np
import warnings

from .loader import FeatureLoader


class FeatureBuilder:
    """特征构建器
    
    负责从特征加载器组装训练数据（X 和 y），支持日期过滤、NaN 对齐等功能。
    
    设计说明：
    - 接收 FeatureLoader 实例进行特征加载
    - 支持自定义标签构建函数
    - 自动处理日期过滤和 NaN 对齐
    - 区别于现有 strategy_lab 的 FeatureBuilder，专注于研究侧
    
    属性:
        loader: FeatureLoader 实例，用于加载特征数据
    """
    
    def __init__(self, loader: FeatureLoader):
        """
        初始化特征构建器
        
        参数:
            loader: FeatureLoader 实例
        
        异常:
            TypeError: 如果 loader 不是 FeatureLoader 实例
        
        示例:
            >>> from quantlab.data.loader import FeatureLoader
            >>> loader = FeatureLoader(frequency="daily")
            >>> builder = FeatureBuilder(loader)
        """
        if not isinstance(loader, FeatureLoader):
            raise TypeError(
                f"loader 必须是 FeatureLoader 实例，"
                f"但收到: {type(loader)}"
            )
        
        self.loader = loader
    
    def build_xy(
        self,
        feature_names: List[str],
        label_fn: Callable[[pd.DataFrame], pd.Series],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        dropna: bool = True,
        dropna_axis: str = "rows"
    ) -> Tuple[pd.DataFrame, pd.Series]:
        """
        构建 X 和 y
        
        从特征加载器加载特征，使用标签构建函数生成标签，
        然后进行日期过滤和 NaN 对齐。
        
        参数:
            feature_names: 特征名称列表
            label_fn: 标签构建函数，接收 DataFrame 返回 Series
                     函数签名: Callable[[pd.DataFrame], pd.Series]
            start_date: 开始日期（可选），格式为 "YYYY-MM-DD"
            end_date: 结束日期（可选），格式为 "YYYY-MM-DD"
            dropna: 是否删除包含 NaN 的行/列，默认为 True
            dropna_axis: 删除 NaN 的轴向，支持 "rows" 或 "columns"
                        默认为 "rows"（删除包含 NaN 的行）
        
        返回:
            Tuple[pd.DataFrame, pd.Series]: (X, y) 元组
                - X: 特征数据，索引为日期
                - y: 标签数据，索引为日期
        
        异常:
            ValueError: 如果特征名称列表为空或标签构建失败
            FileNotFoundError: 如果特征文件不存在
        
        示例:
            >>> from quantlab.data.loader import FeatureLoader
            >>> from quantlab.data.builder import FeatureBuilder
            >>> 
            >>> loader = FeatureLoader(frequency="daily")
            >>> builder = FeatureBuilder(loader)
            >>> 
            >>> # 定义标签构建函数
            >>> def label_fn(df):
            ...     return df["close"].pct_change(5).shift(-5)
            >>> 
            >>> # 构建 X 和 y
            >>> X, y = builder.build_xy(
            ...     feature_names=["momentum", "value"],
            ...     label_fn=label_fn,
            ...     start_date="2020-01-01",
            ...     end_date="2023-12-31"
            ... )
            >>> print(X.shape, y.shape)
            (750, 6000) (750,)
        """
        if not feature_names:
            raise ValueError("特征名称列表不能为空")
        
        if not callable(label_fn):
            raise ValueError(
                f"label_fn 必须是可调用的函数，"
                f"但收到: {type(label_fn)}"
            )
        
        # 1. 加载特征
        try:
            X = self.loader.load_multiple(feature_names)
        except Exception as e:
            raise ValueError(
                f"加载特征失败: {e}"
            )
        
        # 2. 日期过滤
        if start_date is not None:
            X = X[X.index >= start_date]
        
        if end_date is not None:
            X = X[X.index <= end_date]
        
        # 3. 构建标签
        try:
            y = label_fn(X)
        except Exception as e:
            raise ValueError(
                f"标签构建函数执行失败: {e}"
            )
        
        # 验证标签是 Series
        if not isinstance(y, pd.Series):
            raise ValueError(
                f"标签构建函数必须返回 pd.Series，"
                f"但返回: {type(y)}"
            )
        
        # 4. 对齐索引（确保 X 和 y 的索引相同）
        # 使用交集确保两者都有数据
        common_index = X.index.intersection(y.index)
        X = X.loc[common_index]
        y = y.loc[common_index]
        
        # 5. NaN 对齐
        if dropna:
            if dropna_axis == "rows":
                # 删除任何列包含 NaN 的行
                valid_mask = X.notna().all(axis=1) & y.notna()
                X = X[valid_mask]
                y = y[valid_mask]
            elif dropna_axis == "columns":
                # 删除任何行包含 NaN 的列（先删列，再删行）
                valid_mask = X.notna().all(axis=0)
                X = X.loc[:, valid_mask]
                # 对行做过滤：既要保证 X 行无 NaN，也要保证 y 非 NaN
                valid_rows = X.notna().all(axis=1) & y.notna()
                X = X[valid_rows]
                y = y[valid_rows]
            else:
                raise ValueError(
                    f"不支持的 dropna_axis: {dropna_axis}。"
                    f"支持的值: 'rows', 'columns'"
                )
        
        return X, y
    
    def build_label_forward_return(
        self,
        price_col: str = "close",
        periods: int = 5,
        compound: bool = False
    ) -> Callable[[pd.DataFrame], pd.Series]:
        """
        构建前向收益率标签
        
        生成一个标签构建函数，计算前向收益率。
        
        参数:
            price_col: 价格列名，默认为 "close"
            periods: 前向周期数，默认为 5
            compound: 是否使用复合收益率，默认为 False（简单收益率）
                     - False: 简单收益率 = (P_t+n - P_t) / P_t
                     - True: 复合收益率 = (P_t+n / P_t) - 1
        
        返回:
            Callable[[pd.DataFrame], pd.Series]: 标签构建函数
        
        异常:
            ValueError: 如果 periods 不是正整数
        
        示例:
            >>> from quantlab.data.loader import FeatureLoader
            >>> from quantlab.data.builder import FeatureBuilder
            >>> 
            >>> loader = FeatureLoader(frequency="daily")
            >>> builder = FeatureBuilder(loader)
            >>> 
            >>> # 创建标签构建函数
            >>> label_fn = builder.build_label_forward_return(
            ...     price_col="close",
            ...     periods=5,
            ...     compound=False
            ... )
            >>> 
            >>> # 在 build_xy 中使用
            >>> X, y = builder.build_xy(
            ...     feature_names=["momentum"],
            ...     label_fn=label_fn
            ... )
        """
        if not isinstance(periods, int) or periods <= 0:
            raise ValueError(
                f"periods 必须是正整数，"
                f"但收到: {periods}"
            )
        
        def label_fn(df: pd.DataFrame) -> pd.Series:
            """
            计算前向收益率
            
            参数:
                df: 包含价格列的 DataFrame
            
            返回:
                pd.Series: 前向收益率序列
            """
            if price_col not in df.columns:
                raise ValueError(
                    f"价格列 '{price_col}' 不在 DataFrame 中。"
                    f"可用列: {list(df.columns)}"
                )
            
            prices = df[price_col]
            
            if compound:
                # 复合收益率：(P_t+n / P_t) - 1
                returns = (prices / prices.shift(periods)) - 1
            else:
                # 简单收益率：(P_t+n - P_t) / P_t
                returns = prices.pct_change(periods)
            
            # 向后移动 periods 个周期，使得标签对应于当前时刻的前向收益
            # 例如：第 t 行的标签是 t+periods 的收益率
            returns = returns.shift(-periods)
            
            return returns
        
        return label_fn
    
    def build_label_forward_return_log(
        self,
        price_col: str = "close",
        periods: int = 5
    ) -> Callable[[pd.DataFrame], pd.Series]:
        """
        构建前向对数收益率标签
        
        生成一个标签构建函数，计算前向对数收益率。
        对数收益率 = ln(P_t+n / P_t)
        
        参数:
            price_col: 价格列名，默认为 "close"
            periods: 前向周期数，默认为 5
        
        返回:
            Callable[[pd.DataFrame], pd.Series]: 标签构建函数
        
        示例:
            >>> from quantlab.data.loader import FeatureLoader
            >>> from quantlab.data.builder import FeatureBuilder
            >>> 
            >>> loader = FeatureLoader(frequency="daily")
            >>> builder = FeatureBuilder(loader)
            >>> 
            >>> # 创建对数收益率标签构建函数
            >>> label_fn = builder.build_label_forward_return_log(
            ...     price_col="close",
            ...     periods=5
            ... )
        """
        if not isinstance(periods, int) or periods <= 0:
            raise ValueError(
                f"periods 必须是正整数，"
                f"但收到: {periods}"
            )
        
        def label_fn(df: pd.DataFrame) -> pd.Series:
            """计算前向对数收益率"""
            if price_col not in df.columns:
                raise ValueError(
                    f"价格列 '{price_col}' 不在 DataFrame 中。"
                    f"可用列: {list(df.columns)}"
                )
            
            prices = df[price_col]
            
            # 对数收益率：ln(P_t+n / P_t)
            log_returns = np.log(prices / prices.shift(periods))
            
            # 向后移动 periods 个周期
            log_returns = log_returns.shift(-periods)
            
            return log_returns
        
        return label_fn
    
    def build_label_binary_return(
        self,
        price_col: str = "close",
        periods: int = 5,
        threshold: float = 0.0
    ) -> Callable[[pd.DataFrame], pd.Series]:
        """
        构建二分类标签（上涨/下跌）
        
        生成一个标签构建函数，根据前向收益率生成二分类标签。
        
        参数:
            price_col: 价格列名，默认为 "close"
            periods: 前向周期数，默认为 5
            threshold: 分类阈值，默认为 0.0
                      - 收益率 > threshold: 标签为 1（上涨）
                      - 收益率 <= threshold: 标签为 0（下跌）
        
        返回:
            Callable[[pd.DataFrame], pd.Series]: 标签构建函数
        
        示例:
            >>> from quantlab.data.loader import FeatureLoader
            >>> from quantlab.data.builder import FeatureBuilder
            >>> 
            >>> loader = FeatureLoader(frequency="daily")
            >>> builder = FeatureBuilder(loader)
            >>> 
            >>> # 创建二分类标签构建函数
            >>> label_fn = builder.build_label_binary_return(
            ...     price_col="close",
            ...     periods=5,
            ...     threshold=0.0
            ... )
        """
        if not isinstance(periods, int) or periods <= 0:
            raise ValueError(
                f"periods 必须是正整数，"
                f"但收到: {periods}"
            )
        
        def label_fn(df: pd.DataFrame) -> pd.Series:
            """计算二分类标签"""
            if price_col not in df.columns:
                raise ValueError(
                    f"价格列 '{price_col}' 不在 DataFrame 中。"
                    f"可用列: {list(df.columns)}"
                )
            
            prices = df[price_col]
            
            # 计算前向收益率
            returns = prices.pct_change(periods)
            
            # 向后移动 periods 个周期
            returns = returns.shift(-periods)
            
            # 二分类：1 表示上涨，0 表示下跌
            labels = (returns > threshold).astype(int)
            
            return labels
        
        return label_fn
    
    def get_data_info(self, X: pd.DataFrame, y: pd.Series) -> dict:
        """
        获取数据集的基本信息
        
        参数:
            X: 特征数据
            y: 标签数据
        
        返回:
            dict: 包含数据集信息的字典
        
        示例:
            >>> X, y = builder.build_xy(...)
            >>> info = builder.get_data_info(X, y)
            >>> print(info["n_samples"])
            750
        """
        n_samples, n_features = X.shape
        
        # 计算缺失值
        X_missing = X.isna().sum().sum()
        y_missing = y.isna().sum()
        
        # 计算标签分布（如果是二分类）
        label_dist = None
        if y.dtype in [int, np.int32, np.int64]:
            label_dist = y.value_counts().to_dict()
        
        info = {
            "n_samples": n_samples,
            "n_features": n_features,
            "date_range": (X.index.min(), X.index.max()),
            "X_missing_values": X_missing,
            "y_missing_values": y_missing,
            "X_missing_ratio": X_missing / (n_samples * n_features) if n_samples * n_features > 0 else 0,
            "y_missing_ratio": y_missing / n_samples if n_samples > 0 else 0,
            "label_distribution": label_dist,
        }
        
        return info


__all__ = [
    "FeatureBuilder",
]
