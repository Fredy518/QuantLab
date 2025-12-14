# -*- coding: utf-8 -*-
"""
Rolling / walk-forward training utilities.

These helpers stay lightweight and only depend on the model/feature interfaces
defined in this repo.
"""

from dataclasses import dataclass
from typing import Callable, List, Optional

import pandas as pd

from quantlab.strategy_lab.core.logging import get_logger
from quantlab.strategy_lab.data import FeatureBuilder
from quantlab.strategy_lab.model import BaseMLModel

__all__ = ["FoldResult", "WalkForwardResult", "WalkForwardTrainer"]

logger = get_logger("ml_pipeline.trainer")


@dataclass
class FoldResult:
    """Result from a single walk-forward fold."""
    train_start: int
    train_end: int
    test_start: int
    test_end: int
    train_size: int
    test_size: int
    metric: float | None


@dataclass
class WalkForwardResult:
    """Aggregated result from walk-forward training."""
    folds: List[FoldResult]
    last_model: Optional[BaseMLModel]
    
    @property
    def avg_metric(self) -> Optional[float]:
        """Average metric across all folds."""
        valid_metrics = [f.metric for f in self.folds if f.metric is not None]
        if not valid_metrics:
            return None
        return sum(valid_metrics) / len(valid_metrics)
    
    @property
    def n_folds(self) -> int:
        """Number of completed folds."""
        return len(self.folds)


class WalkForwardTrainer:
    """Simple walk-forward training loop."""

    def __init__(self, train_span: int, test_span: int, step: int):
        """
        Parameters
        ----------
        train_span : int
            Number of rows in each training window.
        test_span : int
            Number of rows in each test window.
        step : int
            Step size to advance the window.
        """
        self.train_span = train_span
        self.test_span = test_span
        self.step = step

    def _iter_slices(self, n: int):
        """Generate train/test slice indices."""
        start = 0
        while True:
            train_start = start
            train_end = train_start + self.train_span
            test_start = train_end
            test_end = test_start + self.test_span
            if test_end > n:
                break
            yield (train_start, train_end, test_start, test_end)
            start += self.step

    def _count_folds(self, n: int) -> int:
        """Count total number of folds for given data length."""
        count = 0
        for _ in self._iter_slices(n):
            count += 1
        return count

    def run(
        self,
        data: pd.DataFrame,
        feature_builder: FeatureBuilder,
        model_factory: Callable[[], BaseMLModel],
        metric_fn: Optional[Callable[[pd.Series, pd.Series], float]] = None,
    ) -> WalkForwardResult:
        """
        Train models in a walk-forward manner.

        Parameters
        ----------
        data : pd.DataFrame
            Source data sorted by time index.
        feature_builder : FeatureBuilder
            Used to build X, y for each window.
        model_factory : Callable
            Zero-arg factory returning a new, unfitted model.
        metric_fn : Callable, optional
            Metric function taking (y_true, y_pred). Defaults to accuracy.
            
        Returns
        -------
        WalkForwardResult
            Contains list of fold results and the last trained model.
        """
        # Validate inputs
        if data is None or data.empty:
            raise ValueError("Input data cannot be None or empty")

        if not callable(model_factory):
            raise TypeError("model_factory must be callable")

        if not isinstance(feature_builder, FeatureBuilder):
            raise TypeError("feature_builder must be a FeatureBuilder instance")

        try:
            folds: List[FoldResult] = []
            last_model: Optional[BaseMLModel] = None

            n = len(data)
            metric_fn = metric_fn or self._default_metric
        
            total_folds = self._count_folds(n)
            logger.info(f"Starting walk-forward training: {total_folds} folds, "
                       f"train_span={self.train_span}, test_span={self.test_span}, step={self.step}")

            for fold_idx, (train_start, train_end, test_start, test_end) in enumerate(self._iter_slices(n)):
                train_df = data.iloc[train_start:train_end]
                test_df = data.iloc[test_start:test_end]

                if len(train_df) == 0 or len(test_df) == 0:
                    logger.warning(f"Fold {fold_idx + 1}: Empty train/test data, skipping")
                    continue

                X_train, y_train = feature_builder.build(train_df)
                X_test, y_test = feature_builder.build(test_df)

                if len(X_train) == 0 or len(X_test) == 0:
                    logger.warning(f"Fold {fold_idx + 1}: Empty features after building, skipping")
                    continue

                logger.debug(f"Fold {fold_idx + 1}/{total_folds}: "
                            f"train[{train_start}:{train_end}] ({len(X_train)} samples), "
                            f"test[{test_start}:{test_end}] ({len(X_test)} samples)")

                model = model_factory()
                model.fit(X_train, y_train)

                # 对于AUC指标，优先使用predict_proba获取概率预测
                if metric_fn.__name__ == 'auc_fn':
                    try:
                        # 尝试使用增强的AUC函数，传递模型对象
                        if hasattr(metric_fn, '__code__') and 'model' in metric_fn.__code__.co_varnames:
                            # 新的AUC函数支持模型参数
                            preds = X_test  # 传递特征矩阵，让AUC函数内部调用predict_proba
                            metric = metric_fn(y_test, preds, model)
                        else:
                            # 旧的AUC函数，只传递预测结果
                            if hasattr(model, 'predict_proba'):
                                preds_proba = model.predict_proba(X_test)
                                # 对于二分类，取正类概率
                                if preds_proba.ndim == 2 and preds_proba.shape[1] > 1:
                                    preds = preds_proba[:, 1]
                                else:
                                    preds = preds_proba
                                preds = pd.Series(preds, index=y_test.index)
                            else:
                                preds = pd.Series(model.predict(X_test), index=y_test.index)
                            metric = metric_fn(y_test, preds)
                    except Exception as e:
                        # 如果增强AUC失败，回退到传统方法
                        preds = pd.Series(model.predict(X_test), index=y_test.index)
                        metric = metric_fn(y_test, preds)
                else:
                    preds = pd.Series(model.predict(X_test), index=y_test.index)
                    metric = metric_fn(y_test, preds)

                folds.append(
                    FoldResult(
                        train_start=train_start,
                        train_end=train_end,
                        test_start=test_start,
                        test_end=test_end,
                        train_size=len(X_train),
                        test_size=len(X_test),
                        metric=metric,
                    )
                )
                
                logger.debug(f"Fold {fold_idx + 1} metric: {metric:.4f}" if metric is not None else f"Fold {fold_idx + 1} metric: N/A")

                last_model = model

        except Exception as e:
            logger.error(f"Walk-forward training failed: {e}")
            raise RuntimeError(f"Walk-forward training failed: {e}") from e

        result = WalkForwardResult(folds=folds, last_model=last_model)
        
        if result.avg_metric is not None:
            logger.info(f"Walk-forward complete: {result.n_folds} folds, avg_metric={result.avg_metric:.4f}")
        else:
            logger.info(f"Walk-forward complete: {result.n_folds} folds")
            
        return result

    @staticmethod
    def _default_metric(y_true: pd.Series, y_pred: pd.Series) -> float | None:
        """Default metric: accuracy."""
        if len(y_true) == 0:
            return None
        try:
            return float((y_true == y_pred).mean())
        except Exception:
            return None
