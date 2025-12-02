"""FeatureTransformer centralizes feature calculations and replay.

This module provides a unified interface for feature standardization that can
be saved (fit) on training data and later replayed (transform) on validation
or inference data, avoiding data leakage.

Example
-------
>>> from strategy_lab_hky.features import FeatureTransformer
>>> import pandas as pd
>>>
>>> # Training phase: fit on TRAINING data only
>>> train_df = pd.read_csv("train.csv", index_col=0, parse_dates=True)
>>> specs = [
...     {"column": "Above_MA50_Ratio", "method": "rolling_zscore", "window": 52},
...     {"column": "limit_up_down_ratio", "method": "zscore"},
... ]
>>> transformer = FeatureTransformer(specs)
>>> train_transformed = transformer.fit_transform(train_df, data_hash="v1.0")
>>> transformer.save("models/feature_params.json")
>>>
>>> # Inference phase: load and transform WITHOUT re-fitting
>>> transformer2 = FeatureTransformer.load("models/feature_params.json")
>>> test_df = pd.read_csv("test.csv", index_col=0, parse_dates=True)
>>> test_transformed = transformer2.transform(test_df)  # uses saved params

Warning
-------
Always call ``fit()`` or ``fit_transform()`` on the **training set only**.
Calling ``fit()`` on validation/test data causes data leakage and invalidates
your model evaluation.
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, TypedDict, Union

import numpy as np
import pandas as pd

from .transforms import (
    rolling_percentile,
    rolling_sum,
    rolling_zscore,
    zscore,
    minmax_scale,
    quantile_bins,
)

logger = logging.getLogger(__name__)

# Schema version for forward compatibility
_SCHEMA_VERSION = "1.0"

_SUPPORTED_METHODS = {"zscore", "minmax", "quantile", "rolling_zscore", "rolling_percentile", "rolling_sum"}

_METHOD_SUFFIX = {
    "zscore": "Z",
    "minmax": "MinMax",
    "quantile": "Bin",
    "rolling_zscore": "RZ",
    "rolling_percentile": "RP",
    "rolling_sum": "RS",
}


class FeatureSpec(TypedDict, total=False):
    """Type hints for feature specification dict."""
    column: str  # required
    method: str
    window: int
    quantiles: List[float]
    output: str
    name: str


class TransformError(Exception):
    """Custom exception for transform errors with context."""
    def __init__(self, message: str, stage: str, spec_name: str):
        self.stage = stage
        self.spec_name = spec_name
        super().__init__(f"[{stage}] spec '{spec_name}': {message}")


class FeatureTransformer:
    """Fit/transform helper that can be saved and replayed.
    
    Parameters
    ----------
    specs : list of dict, optional
        Feature specification list. Each spec must contain:
        - ``column`` (str): source column name
        - ``method`` (str): one of zscore, minmax, quantile, rolling_zscore,
          rolling_percentile, rolling_sum
        - ``window`` (int): required for rolling_* methods, must be > 1
        - ``quantiles`` (list of float): optional for quantile method
        - ``output`` (str): optional custom output column name
        - ``name`` (str): optional spec identifier

    Attributes
    ----------
    state : dict
        Fitted parameters for each spec (mean/std, min/max, boundaries, etc.)
        Use `get_state()` for a safe copy.
    metadata : dict
        Fit metadata including timestamp, data hash, seed info
    is_fitted : bool
        Whether the transformer has been fitted
    """

    def __init__(self, specs: Optional[List[Dict[str, Any]]] = None):
        self.specs = specs or []
        self._state: Dict[str, Dict[str, Any]] = {}
        self.metadata: Dict[str, Any] = {}
        self._validate_specs()

    @property
    def state(self) -> Dict[str, Dict[str, Any]]:
        """Access state (read-only view recommended, use get_state() for copy)."""
        return self._state
    
    @state.setter
    def state(self, value: Dict[str, Dict[str, Any]]) -> None:
        self._state = value

    @property
    def is_fitted(self) -> bool:
        """Check if transformer has been fitted."""
        return len(self._state) > 0

    def get_state(self) -> Dict[str, Dict[str, Any]]:
        """Return a deep copy of state for safe external use."""
        return copy.deepcopy(self._state)

    def copy(self) -> "FeatureTransformer":
        """Create a deep copy of this transformer."""
        new = FeatureTransformer(copy.deepcopy(self.specs))
        new._state = copy.deepcopy(self._state)
        new.metadata = copy.deepcopy(self.metadata)
        return new

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------
    def _validate_specs(self) -> None:
        """Validate specs at init time to catch errors early."""
        seen_outputs: Set[str] = set()
        for i, spec in enumerate(self.specs):
            if not isinstance(spec, dict):
                raise TypeError(f"Spec at index {i} must be a dict, got {type(spec)}")
            
            # Required: column
            if "column" not in spec:
                raise ValueError(f"Spec at index {i} missing required 'column' field")
            
            # Validate method
            method = spec.get("method", "zscore")
            if method not in _SUPPORTED_METHODS:
                raise ValueError(
                    f"Spec at index {i}: unsupported method '{method}'. "
                    f"Supported: {sorted(_SUPPORTED_METHODS)}"
                )
            
            # Validate window for rolling methods
            if method.startswith("rolling_"):
                window = spec.get("window")
                if window is None:
                    raise ValueError(f"Spec at index {i}: rolling method '{method}' requires 'window'")
                if not isinstance(window, int) or window <= 1:
                    raise ValueError(f"Spec at index {i}: window must be int > 1, got {window}")
            
            # Validate quantiles
            if method == "quantile":
                quantiles = spec.get("quantiles", [0.25, 0.5, 0.75])
                if not all(0 < q < 1 for q in quantiles):
                    raise ValueError(f"Spec at index {i}: quantiles must be in (0, 1)")
            
            # Check duplicate output names
            output_name = self._output_name(spec)
            if output_name in seen_outputs:
                raise ValueError(f"Duplicate output name '{output_name}' detected in specs")
            seen_outputs.add(output_name)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def fit(
        self, 
        df: pd.DataFrame, 
        data_hash: Optional[str] = None, 
        seed: Optional[int] = None,
        auto_hash: bool = False,
    ) -> "FeatureTransformer":
        """Fit transformer on training data.
        
        Parameters
        ----------
        df : pd.DataFrame
            Training data to fit on
        data_hash : str, optional
            Hash or version identifier of the input data for reproducibility.
            Strongly recommended for production use.
        seed : int, optional
            Random seed used (for logging/metadata purposes)
        auto_hash : bool, default False
            If True and data_hash is None, auto-compute hash from df shape and columns.
        
        Raises
        ------
        TransformError
            If a required column is missing
        """
        # Auto-compute data hash if requested
        if auto_hash and data_hash is None:
            data_hash = self._compute_data_hash(df)
        
        # Warn if no data_hash for reproducibility tracking
        if data_hash is None:
            warnings.warn(
                "fit() called without data_hash. Consider providing data_hash or "
                "auto_hash=True for better reproducibility tracking.",
                UserWarning,
                stacklevel=2,
            )
        
        for spec in self.specs:
            key = self._spec_key(spec)
            try:
                self._state[key] = self._fit_spec(df, spec)
            except KeyError as e:
                raise TransformError(str(e), stage="fit", spec_name=key) from e
        
        # Record metadata for reproducibility
        self.metadata = {
            "fit_timestamp": datetime.now(timezone.utc).isoformat(),
            "data_hash": data_hash,
            "seed": seed,
            "n_rows": len(df),
            "n_specs": len(self.specs),
        }
        return self

    def transform(self, df: pd.DataFrame, inplace: bool = False) -> pd.DataFrame:
        """Transform data using fitted parameters.
        
        Parameters
        ----------
        df : pd.DataFrame
            Data to transform
        inplace : bool, default False
            If True, modify df in place
        
        Returns
        -------
        pd.DataFrame
            Transformed data with new feature columns
        
        Raises
        ------
        RuntimeError
            If transformer has not been fitted
        TransformError
            If a required column is missing
        """
        if not self.is_fitted:
            raise RuntimeError(
                "FeatureTransformer has not been fitted. "
                "Call fit() or fit_transform() first."
            )
        
        # Warn if data_hash was not set during fit
        if self.metadata.get("data_hash") is None:
            logger.debug("Transforming with a model fitted without data_hash tracking.")
        
        target = df if inplace else df.copy()
        for spec in self.specs:
            key = self._spec_key(spec)
            column = spec["column"]
            if column not in df.columns:
                raise TransformError(
                    f"Column '{column}' not found in input DataFrame",
                    stage="transform",
                    spec_name=key,
                )
            series = df[column]
            params = self._state.get(key, {})
            target[self._output_name(spec)] = self._apply_transform(series, spec, params, key)
        return target

    def fit_transform(self, df: pd.DataFrame, inplace: bool = False, **fit_kwargs) -> pd.DataFrame:
        return self.fit(df, **fit_kwargs).transform(df, inplace=inplace)

    def save(self, path: Union[str, Path]) -> None:
        """Save specs, state and metadata to JSON file."""
        if not self.is_fitted:
            raise RuntimeError("Cannot save unfitted transformer. Call fit() first.")
        
        payload = {
            "schema_version": _SCHEMA_VERSION,
            "specs": self.specs,
            "state": self._state,
            "metadata": self.metadata,
        }
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Union[str, Path]) -> "FeatureTransformer":
        """Load transformer from JSON file."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        
        # Check schema version for forward compatibility
        schema_version = data.get("schema_version", "1.0")
        if schema_version != _SCHEMA_VERSION:
            warnings.warn(
                f"Loading feature state with schema version {schema_version}, "
                f"current version is {_SCHEMA_VERSION}. Some fields may be incompatible.",
                UserWarning,
            )
        
        transformer = cls(data.get("specs", []))
        transformer._state = data.get("state", {})
        transformer.metadata = data.get("metadata", {})
        return transformer

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _spec_key(self, spec: Dict[str, Any]) -> str:
        return spec.get("name") or self._output_name(spec)

    def _output_name(self, spec: Dict[str, Any]) -> str:
        if spec.get("output"):
            return spec["output"]
        suffix = _METHOD_SUFFIX.get(spec.get("method", "zscore"), spec.get("method", "feat"))
        return f"{spec['column']}_{suffix}"

    def _compute_data_hash(self, df: pd.DataFrame) -> str:
        """Compute a lightweight hash from DataFrame shape and column names."""
        content = f"{df.shape}:{sorted(df.columns.tolist())}"
        return hashlib.md5(content.encode()).hexdigest()[:12]

    def _fit_spec(self, df: pd.DataFrame, spec: Dict[str, Any]) -> Dict[str, Any]:
        method = spec.get("method", "zscore")
        column = spec["column"]
        spec_key = self._spec_key(spec)
        
        if column not in df.columns:
            raise KeyError(f"Column '{column}' not found in DataFrame")

        series = df[column].dropna()
        params: Dict[str, Any] = {"method": method}

        if method == "zscore":
            mean_val = float(series.mean()) if len(series) > 0 else 0.0
            std_val = float(series.std()) if len(series) > 1 else 0.0
            params["mean"] = mean_val
            params["std"] = std_val
            # Flag zero variance for downstream awareness
            if std_val == 0:
                params["_zero_variance"] = True
                logger.warning(
                    f"[fit] spec '{spec_key}': zero variance detected (std=0). "
                    "Transform will return zeros."
                )
        elif method == "minmax":
            min_val = float(series.min()) if len(series) > 0 else 0.0
            max_val = float(series.max()) if len(series) > 0 else 0.0
            params["min"] = min_val
            params["max"] = max_val
            # Flag constant series
            if min_val == max_val:
                params["_constant"] = True
                logger.warning(
                    f"[fit] spec '{spec_key}': constant series (min=max={min_val}). "
                    "Transform will return zeros."
                )
        elif method == "quantile":
            quantiles = spec.get("quantiles", [0.25, 0.5, 0.75])
            params["boundaries"] = [float(v) for v in df[column].quantile(quantiles)]
            params["quantiles"] = list(quantiles)
        elif method in {"rolling_zscore", "rolling_percentile", "rolling_sum"}:
            window: int = spec.get("window")  # type: ignore[assignment]
            if not window or window <= 1:
                raise ValueError(f"Spec requires a window > 1, got {window}")
            params["window"] = window
            # Warn if window > data length
            if window > len(df):
                logger.warning(
                    f"[fit] spec '{spec_key}': window ({window}) > data length ({len(df)}). "
                    "Transform may return mostly NaN."
                )
        else:
            raise ValueError(f"Unsupported method '{method}'")

        return params

    def _apply_transform(
        self, 
        series: pd.Series, 
        spec: Dict[str, Any], 
        params: Dict[str, Any],
        spec_key: str,
    ) -> pd.Series:
        """Apply transform with safety checks for edge cases."""
        method = spec.get("method", "zscore")

        if method == "zscore":
            # Safe handling: zero variance returns zeros
            if params.get("_zero_variance"):
                logger.debug(f"[transform] spec '{spec_key}': returning zeros (zero variance)")
                return pd.Series(0.0, index=series.index)
            return zscore(series, params.get("mean", 0.0), params.get("std", 1.0))
        
        if method == "minmax":
            # Safe handling: constant series returns zeros
            if params.get("_constant"):
                logger.debug(f"[transform] spec '{spec_key}': returning zeros (constant)")
                return pd.Series(0.0, index=series.index)
            return minmax_scale(series, params.get("min", 0.0), params.get("max", 1.0))
        
        if method == "quantile":
            return quantile_bins(series, params.get("boundaries", []))
        
        if method == "rolling_zscore":
            window: int = spec.get("window") or params.get("window", 2)
            result = rolling_zscore(series, window)
            self._check_rolling_nan_ratio(result, spec_key, window, len(series))
            return result
        
        if method == "rolling_percentile":
            window = spec.get("window") or params.get("window", 2)
            result = rolling_percentile(series, window)
            self._check_rolling_nan_ratio(result, spec_key, window, len(series))
            return result
        
        if method == "rolling_sum":
            window = spec.get("window") or params.get("window", 2)
            result = rolling_sum(series, window)
            self._check_rolling_nan_ratio(result, spec_key, window, len(series))
            return result
        
        raise ValueError(f"Unsupported method '{method}'")

    def _check_rolling_nan_ratio(
        self, 
        result: pd.Series, 
        spec_key: str, 
        window: int, 
        data_len: int,
    ) -> None:
        """Warn if rolling transform produces excessive NaN."""
        nan_ratio = result.isna().mean()
        if nan_ratio > 0.5:
            logger.warning(
                f"[transform] spec '{spec_key}': {nan_ratio:.1%} NaN values. "
                f"window={window}, data_len={data_len}. Consider smaller window."
            )


__all__ = ["FeatureTransformer", "FeatureSpec", "TransformError"]
