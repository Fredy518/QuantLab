# -*- coding: utf-8 -*-
"""
Glue code to plug ML models into strategy components.

These wrappers stay model-agnostic and only rely on the shared interfaces
defined in ml_models and features.
"""

from dataclasses import dataclass, field
from typing import Dict, Optional

import numpy as np
import pandas as pd

from quantlab.strategy_lab.data import FeatureBuilder
from quantlab.strategy_lab.model import BaseMLModel

__all__ = ["WeeklyRegimeModel", "DailySignalModel"]


def _safe_positive_proba(model: BaseMLModel, X: pd.DataFrame) -> Optional[float]:
    """Safely extract positive class probability from model prediction."""
    if not hasattr(model, "predict_proba"):
        return None
    try:
        probs = model.predict_proba(X)
        if probs.ndim == 2 and probs.shape[1] >= 2:
            return float(probs[-1, 1])
    except Exception:
        return None
    return None


@dataclass
class WeeklyRegimeModel:
    """
    Use a weekly-trained model to infer regime and position cap.

    Parameters
    ----------
    model : BaseMLModel
        Fitted model.
    feature_builder : FeatureBuilder
        Builds the latest feature row from weekly data.
    bullish_threshold : float
        Probability threshold to label as bull.
    bearish_threshold : float
        Probability threshold to label as bear (below this => bear).
    position_caps : Dict[str, float]
        Mapping from regime -> max position (0..1).
    """

    model: BaseMLModel
    feature_builder: FeatureBuilder
    bullish_threshold: float = 0.55
    bearish_threshold: float = 0.45
    position_caps: Dict[str, float] = field(
        default_factory=lambda: {"bull": 1.0, "neutral": 0.6, "bear": 0.2}
    )

    def predict(self, weekly_df: pd.DataFrame) -> Dict[str, object]:
        """
        Predict regime and position cap from weekly data.
        
        Parameters
        ----------
        weekly_df : pd.DataFrame
            Weekly market data with feature columns.
            
        Returns
        -------
        dict
            Contains 'regime' (str), 'position_cap' (float), and optionally 'prob' (float).
        """
        X_latest = self.feature_builder.latest_features(weekly_df)
        if X_latest.empty:
            return {"regime": "neutral", "position_cap": self.position_caps.get("neutral", 0.5)}

        proba = _safe_positive_proba(self.model, X_latest)
        if proba is None:
            # fallback to class prediction
            pred = self.model.predict(X_latest)[-1]
            regime = str(pred)
        else:
            if proba >= self.bullish_threshold:
                regime = "bull"
            elif proba <= self.bearish_threshold:
                regime = "bear"
            else:
                regime = "neutral"

        cap = self.position_caps.get(regime, self.position_caps.get("neutral", 0.5))
        return {"regime": regime, "position_cap": cap, "prob": proba}


@dataclass
class DailySignalModel:
    """
    Use a daily-trained model to generate entry/exit probabilities.

    Parameters
    ----------
    model : BaseMLModel
        Fitted model.
    feature_builder : FeatureBuilder
        Builds the latest feature row from daily data.
    buy_threshold : float
        Probability threshold for a buy/entry signal.
    sell_threshold : float
        Probability threshold for a sell/exit signal (if using symmetric labels).
    """

    model: BaseMLModel
    feature_builder: FeatureBuilder
    buy_threshold: float = 0.55
    sell_threshold: float = 0.45

    def predict(self, daily_df: pd.DataFrame) -> Dict[str, object]:
        """
        Predict trading action from daily data.
        
        Parameters
        ----------
        daily_df : pd.DataFrame
            Daily market data with feature columns.
            
        Returns
        -------
        dict
            Contains 'action' (str: 'buy', 'sell', or 'hold') and optionally 'prob' (float).
        """
        X_latest = self.feature_builder.latest_features(daily_df)
        if X_latest.empty:
            return {"action": "hold", "prob": None}

        proba = _safe_positive_proba(self.model, X_latest)
        if proba is None:
            pred = self.model.predict(X_latest)[-1]
            action = "buy" if pred else "sell"
            return {"action": action, "prob": None}

        if proba >= self.buy_threshold:
            action = "buy"
        elif proba <= self.sell_threshold:
            action = "sell"
        else:
            action = "hold"

        return {"action": action, "prob": proba}
