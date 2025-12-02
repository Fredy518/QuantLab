# -*- coding: utf-8 -*-
"""
Lightweight feature builder.

Given a DataFrame and a feature/label spec, returns (X, y) ready for model
training or inference. This keeps the logic simple and explicit; users can
provide a custom label_fn when needed.
"""

from dataclasses import dataclass
from typing import Callable, Iterable, List, Optional, Tuple

import pandas as pd

from ..core.logging import get_logger

logger = get_logger('features')

__all__ = ["FeatureBuilder", "LabelConfig"]


@dataclass
class LabelConfig:
    """Label construction config."""

    label_col: Optional[str] = None
    horizon: int = 1  # number of rows to look ahead for the label
    label_fn: Optional[Callable[[pd.DataFrame], pd.Series]] = None


class FeatureBuilder:
    """
    Minimal feature/label construction helper.

    Parameters
    ----------
    feature_cols : List[str]
        Column names to use as features.
    label_config : LabelConfig
        How to build the label. Either provide label_col+horizon or label_fn.
    dropna : bool
        Whether to drop rows with NaN in X or y.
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
        """Construct X, y from the provided DataFrame."""
        if df is None or df.empty:
            raise ValueError("Input DataFrame cannot be None or empty")

        # Check for missing feature columns
        if not set(self.feature_cols).issubset(df.columns):
            missing = set(self.feature_cols) - set(df.columns)
            raise KeyError(f"Missing feature columns: {missing}")

        try:
            y = self._build_label(df)
            X = df[self.feature_cols]

            if self.dropna:
                mask = X.notna().all(axis=1) & y.notna()
                X = X.loc[mask]
                y = y.loc[mask]

            if X.empty or y.empty:
                logger.warning("After preprocessing, X or y is empty")
                return X, y

            logger.debug(f"Built features: X.shape={X.shape}, y.shape={y.shape}")
            return X, y

        except Exception as e:
            logger.error(f"Failed to build features: {e}")
            raise RuntimeError(f"Feature building failed: {e}") from e

    def latest_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Get the most recent feature row for inference.

        This skips label generation and only returns the last row of X.
        """
        if df is None or df.empty:
            raise ValueError("Input DataFrame cannot be None or empty")

        if not set(self.feature_cols).issubset(df.columns):
            missing = set(self.feature_cols) - set(df.columns)
            raise KeyError(f"Missing feature columns: {missing}")

        try:
            X = df[self.feature_cols]
            latest = X.tail(1)

            if latest.empty:
                raise ValueError("No data available for latest features")

            return latest
        except Exception as e:
            logger.error(f"Failed to get latest features: {e}")
            raise RuntimeError(f"Latest features extraction failed: {e}") from e
