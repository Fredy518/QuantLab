# -*- coding: utf-8 -*-
"""
Multi-Index Model Signal Component (SG)

Loads ML model predictions from PredictionSerializer and generates
position signals for the backtest engine.

This component bridges the multi_index_timing prediction system with
the existing TimingStrategy backtest framework.

**注意**: prediction parquet 的 MultiIndex schema 必须与 Data Models 一致
(trade_date: Timestamp, index_id: str)，否则回测时会踩索引 bug
"""

import sys
from pathlib import Path
from typing import Optional, Union
import pandas as pd
import numpy as np
import logging

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

try:
    from hikyuu import SignalBase, Datetime
    HAS_HIKYUU = True
except ImportError:
    HAS_HIKYUU = False
    class SignalBase:
        pass
    Datetime = None


__all__ = [
    'MultiIndexModelSignal',
    'SG_MultiIndexModel',
]

logger = logging.getLogger(__name__)


class MultiIndexModelSignal(SignalBase):
    """
    Multi-Index Model Signal Generator.
    
    Loads predictions from PredictionSerializer and generates position signals
    based on a configurable threshold. Designed to integrate with the existing
    TimingStrategy backtest framework.
    
    Signal Logic:
    - Position = 1.0 (full position) if prediction > threshold
    - Position = 0.0 (no position) otherwise
    
    Attributes
    ----------
    predictions : pd.DataFrame
        Loaded predictions with MultiIndex (trade_date, index_id)
    threshold : float
        Signal threshold for position decision
    prediction_window : int, optional
        Filter predictions by window (1, 5, or 10 days)
    """
    
    # Valid index identifiers
    INDEX_SET = {'HS300', 'ZZ500', 'ZZ1000', 'CYB', 'ZZQZ'}
    
    def __init__(
        self,
        prediction_path: str,
        threshold: float = 0.55,
        prediction_window: Optional[int] = None,
        name: str = 'SG_MultiIndexModel'
    ):
        """
        Parameters
        ----------
        prediction_path : str
            Path to prediction parquet file
        threshold : float
            Threshold for generating buy signal (default: 0.55)
            Position = 1.0 if prediction > threshold, else 0.0
        prediction_window : int, optional
            Filter predictions by window (1, 5, or 10 days)
            If None, uses all predictions
        name : str
            Component name
        """
        if HAS_HIKYUU:
            super().__init__(name)
        
        self.prediction_path = prediction_path
        self.threshold = threshold
        self.prediction_window = prediction_window
        self._name = name
        
        # Load and index predictions
        self._predictions: Optional[pd.DataFrame] = None
        self._prediction_lookup: dict = {}
        self._load_predictions()
    
    def _load_predictions(self):
        """Load predictions from parquet file and build lookup index."""
        path = Path(self.prediction_path)
        
        if not path.exists():
            raise FileNotFoundError(f"Prediction file not found: {self.prediction_path}")
        
        # Load parquet
        df = pd.read_parquet(path)
        
        # Ensure correct dtypes
        if 'trade_date' in df.columns:
            df['trade_date'] = pd.to_datetime(df['trade_date'])
        if 'index_id' in df.columns:
            df['index_id'] = df['index_id'].astype(str)
        
        # Filter by prediction window if specified
        if self.prediction_window is not None and 'prediction_window' in df.columns:
            df = df[df['prediction_window'] == self.prediction_window]
        
        # Store raw predictions
        self._predictions = df
        
        # Build lookup dictionary for fast access: (date, index_id) -> prediction
        self._build_lookup()
        
        logger.info(
            f"Loaded {len(df)} predictions from {path.name}, "
            f"threshold={self.threshold}, window={self.prediction_window}"
        )
    
    def _build_lookup(self):
        """Build lookup dictionary for fast prediction access."""
        self._prediction_lookup = {}
        
        if self._predictions is None or self._predictions.empty:
            return
        
        for _, row in self._predictions.iterrows():
            date = pd.Timestamp(row['trade_date'])
            index_id = str(row['index_id'])
            prediction = float(row['prediction'])
            
            # Normalize date to date-only (no time component)
            date_key = date.normalize()
            
            self._prediction_lookup[(date_key, index_id)] = prediction
    
    def _normalize_date(self, date) -> pd.Timestamp:
        """
        Normalize date to pd.Timestamp for consistent lookup.
        
        Handles various date formats:
        - hikyuu.Datetime
        - datetime.datetime
        - datetime.date
        - str (various formats)
        - pd.Timestamp
        
        Parameters
        ----------
        date : various
            Input date in any supported format
        
        Returns
        -------
        pd.Timestamp
            Normalized timestamp (date only, no time)
        """
        if HAS_HIKYUU and Datetime is not None and isinstance(date, Datetime):
            # hikyuu.Datetime format: YYYYMMDD or YYYYMMDDHHMM
            dt_str = str(date)
            if len(dt_str) >= 8:
                dt_str = dt_str[:8]  # Take YYYYMMDD part
            return pd.Timestamp(dt_str).normalize()
        
        # Convert to Timestamp and normalize to date-only
        return pd.Timestamp(date).normalize()
    
    def get_prediction(self, date, index_id: str) -> Optional[float]:
        """
        Get prediction value for a specific date and index.
        
        Parameters
        ----------
        date : various
            Trading date (supports hikyuu.Datetime, datetime, str, Timestamp)
        index_id : str
            Index identifier ('HS300', 'ZZ500', 'ZZ1000', 'CYB', 'ZZQZ')
        
        Returns
        -------
        float or None
            Prediction value, or None if not found
        """
        date_key = self._normalize_date(date)
        index_id = str(index_id)
        
        return self._prediction_lookup.get((date_key, index_id))
    
    def generate_signal(self, date, index_id: str) -> float:
        """
        Generate position signal for a specific date and index.
        
        Parameters
        ----------
        date : various
            Trading date (supports hikyuu.Datetime, datetime, str, Timestamp)
        index_id : str
            Index identifier ('HS300', 'ZZ500', 'ZZ1000', 'CYB', 'ZZQZ')
        
        Returns
        -------
        float
            Position signal: 1.0 (full position) or 0.0 (no position)
        """
        pred = self.get_prediction(date, index_id)
        
        if pred is None or np.isnan(pred):
            # No prediction available, default to no position
            return 0.0
        
        return 1.0 if pred > self.threshold else 0.0
    
    def should_buy(self, date, index_id: str = 'HS300') -> bool:
        """
        Determine if should buy (enter position).
        
        Compatible with existing signal component interface.
        
        Parameters
        ----------
        date : various
            Trading date
        index_id : str
            Index identifier (default: 'HS300')
        
        Returns
        -------
        bool
            True if should enter position
        """
        return self.generate_signal(date, index_id) > 0.5
    
    def should_sell(self, date, index_id: str = 'HS300') -> bool:
        """
        Determine if should sell (exit position).
        
        Compatible with existing signal component interface.
        Note: This is the inverse of should_buy for simple threshold strategy.
        
        Parameters
        ----------
        date : various
            Trading date
        index_id : str
            Index identifier (default: 'HS300')
        
        Returns
        -------
        bool
            True if should exit position
        """
        return self.generate_signal(date, index_id) < 0.5
    
    def get_signals(
        self,
        index_id: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> pd.DataFrame:
        """
        Get all signals for a specific index within date range.
        
        Parameters
        ----------
        index_id : str
            Index identifier
        start_date : str, optional
            Start date filter
        end_date : str, optional
            End date filter
        
        Returns
        -------
        pd.DataFrame
            DataFrame with columns: trade_date, prediction, signal
        """
        if self._predictions is None or self._predictions.empty:
            return pd.DataFrame(columns=['trade_date', 'prediction', 'signal'])
        
        # Filter by index_id
        df = self._predictions[self._predictions['index_id'] == index_id].copy()
        
        if df.empty:
            return pd.DataFrame(columns=['trade_date', 'prediction', 'signal'])
        
        # Apply date filters
        if start_date:
            df = df[df['trade_date'] >= pd.Timestamp(start_date)]
        if end_date:
            df = df[df['trade_date'] <= pd.Timestamp(end_date)]
        
        # Generate signals
        df['signal'] = (df['prediction'] > self.threshold).astype(float)
        
        return df[['trade_date', 'prediction', 'signal']].sort_values('trade_date')
    
    def get_all_signals(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> pd.DataFrame:
        """
        Get all signals for all indices within date range.
        
        Parameters
        ----------
        start_date : str, optional
            Start date filter
        end_date : str, optional
            End date filter
        
        Returns
        -------
        pd.DataFrame
            DataFrame with columns: trade_date, index_id, prediction, signal
        """
        if self._predictions is None or self._predictions.empty:
            return pd.DataFrame(columns=['trade_date', 'index_id', 'prediction', 'signal'])
        
        df = self._predictions.copy()
        
        # Apply date filters
        if start_date:
            df = df[df['trade_date'] >= pd.Timestamp(start_date)]
        if end_date:
            df = df[df['trade_date'] <= pd.Timestamp(end_date)]
        
        # Generate signals
        df['signal'] = (df['prediction'] > self.threshold).astype(float)
        
        return df[['trade_date', 'index_id', 'prediction', 'signal']].sort_values(
            ['trade_date', 'index_id']
        )
    
    def get_available_dates(self) -> pd.DatetimeIndex:
        """Get all available prediction dates."""
        if self._predictions is None or self._predictions.empty:
            return pd.DatetimeIndex([])
        
        return pd.DatetimeIndex(self._predictions['trade_date'].unique()).sort_values()
    
    def get_available_indices(self) -> list:
        """Get all available index identifiers."""
        if self._predictions is None or self._predictions.empty:
            return []
        
        return sorted(self._predictions['index_id'].unique().tolist())
    
    def _calculate(self, kdata):
        """
        hikyuu callback: Calculate signals for KData.
        
        Note: This method is called by hikyuu backtest engine.
        For multi-index timing, we need to know which index we're trading.
        """
        if not HAS_HIKYUU or kdata is None:
            return
        
        # Try to determine index_id from kdata
        # This is a simplified implementation - in practice, you may need
        # to configure the index mapping based on the stock code
        index_id = 'HS300'  # Default
        
        total = kdata.size()
        
        for i in range(total):
            k = kdata[i]
            if self.should_buy(k.datetime, index_id):
                self._addBuySignal(k.datetime)
            if self.should_sell(k.datetime, index_id):
                self._addSellSignal(k.datetime)
    
    def _clone(self):
        """hikyuu callback: Clone object."""
        return MultiIndexModelSignal(
            prediction_path=self.prediction_path,
            threshold=self.threshold,
            prediction_window=self.prediction_window,
            name=self._name
        )
    
    def __repr__(self):
        n_preds = len(self._predictions) if self._predictions is not None else 0
        return (
            f"MultiIndexModelSignal(path={self.prediction_path}, "
            f"threshold={self.threshold}, window={self.prediction_window}, "
            f"n_predictions={n_preds})"
        )


def SG_MultiIndexModel(
    prediction_path: str,
    threshold: float = 0.55,
    prediction_window: Optional[int] = None,
    name: str = 'SG_MultiIndexModel'
) -> MultiIndexModelSignal:
    """
    Create a Multi-Index Model Signal component.
    
    Factory function for creating MultiIndexModelSignal instances.
    
    Parameters
    ----------
    prediction_path : str
        Path to prediction parquet file
    threshold : float
        Threshold for generating buy signal (default: 0.55)
        Position = 1.0 if prediction > threshold, else 0.0
    prediction_window : int, optional
        Filter predictions by window (1, 5, or 10 days)
    name : str
        Component name
    
    Returns
    -------
    MultiIndexModelSignal
        Configured signal component
    
    Example
    -------
    >>> sg = SG_MultiIndexModel(
    ...     prediction_path='outputs/experiments/multi_index_timing/run_001/predictions.parquet',
    ...     threshold=0.55,
    ...     prediction_window=5
    ... )
    >>> sg.generate_signal('2024-01-15', 'HS300')
    1.0
    >>> sg.should_buy('2024-01-15', 'ZZ500')
    True
    """
    return MultiIndexModelSignal(
        prediction_path=prediction_path,
        threshold=threshold,
        prediction_window=prediction_window,
        name=name
    )
