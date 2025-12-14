# -*- coding: utf-8 -*-
"""
轻量级特征构造器。

给定一个 DataFrame 和特征/标签规格，返回 (X, y) 供模型训练或推理使用。
这样可以保持逻辑简单明确；用户可以在需要时提供自定义的 label_fn。
"""

from dataclasses import dataclass
from typing import Callable, Iterable, List, Optional, Tuple

import pandas as pd

from ..core.logging import get_logger

logger = get_logger('data')

__all__ = ["FeatureBuilder", "LabelConfig"]


@dataclass
class LabelConfig:
    """标签构造配置。"""

    label_col: Optional[str] = None
    horizon: int = 1  # number of rows to look ahead for the label
    label_fn: Optional[Callable[[pd.DataFrame], pd.Series]] = None


class FeatureBuilder:
    """
    最小化的特征/标签构造助手类。

    参数
    ----------
    feature_cols : List[str]
        用作特征的列名称。
    label_config : LabelConfig
        如何构造标签。要么提供 label_col+horizon，要么提供 label_fn。
    dropna : bool
        是否删除 X 或 y 中含有 NaN 的行。
    """

    def __init__(
        self,
        feature_cols: List[str],
        label_config: LabelConfig,
        dropna: bool = True,
    ):
        self.feature_cols = feature_cols
        self.label_config = label_config
        self.dropna = dropna

    def _build_label(self, df: pd.DataFrame) -> pd.Series:
        cfg = self.label_config
        if cfg.label_fn is not None:
            return cfg.label_fn(df)
        if cfg.label_col is not None:
            if cfg.horizon == 0:
                return df[cfg.label_col]
            return df[cfg.label_col].shift(-cfg.horizon)
        raise ValueError("Either label_fn or label_col must be provided in LabelConfig.")

    def build(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series]:
        """从提供的 DataFrame 构造 X, y。"""
        if df is None or df.empty:
            raise ValueError("输入 DataFrame 不能为 None 或空")

        # 检查缺失的特征列
        if not set(self.feature_cols).issubset(df.columns):
            missing = set(self.feature_cols) - set(df.columns)
            raise KeyError(f"缺失的特征列: {missing}")

        try:
            y = self._build_label(df)
            X = df[self.feature_cols]

            if self.dropna:
                mask = X.notna().all(axis=1) & y.notna()
                X = X.loc[mask]
                y = y.loc[mask]

            if X.empty or y.empty:
                logger.warning("预处理后，X 或 y 为空")
                return X, y

            logger.debug(f"构造特征完成: X.shape={X.shape}, y.shape={y.shape}")
            return X, y

        except Exception as e:
            logger.error(f"特征构造失败: {e}")
            raise RuntimeError(f"特征构造失败: {e}") from e

    def latest_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        获取用于推理的最新特征行。

        跳过标签生成，仅返回 X 的最后一行。
        """
        if df is None or df.empty:
            raise ValueError("输入 DataFrame 不能为 None 或空")

        if not set(self.feature_cols).issubset(df.columns):
            missing = set(self.feature_cols) - set(df.columns)
            raise KeyError(f"缺失的特征列: {missing}")

        try:
            X = df[self.feature_cols]
            latest = X.tail(1)

            if latest.empty:
                raise ValueError("最新特征无可用数据")

            return latest
        except Exception as e:
            logger.error(f"获取最新特征失败: {e}")
            raise RuntimeError(f"最新特征提取失败: {e}") from e
