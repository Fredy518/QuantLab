# -*- coding: utf-8 -*-
"""
Tests for SG_MultiIndexModelSignal component.

Tests the signal component that loads ML predictions and generates
position signals for the backtest engine.
"""

import pytest
import pandas as pd
import numpy as np
from pathlib import Path
import tempfile
import shutil


class TestMultiIndexModelSignal:
    """Tests for MultiIndexModelSignal component."""
    
    @pytest.fixture
    def temp_dir(self):
        """Create a temporary directory for test files."""
        temp_path = tempfile.mkdtemp()
        yield temp_path
        shutil.rmtree(temp_path)
    
    @pytest.fixture
    def sample_predictions(self, temp_dir):
        """Create sample prediction parquet file."""
        dates = pd.date_range('2024-01-01', periods=10, freq='D')
        indices = ['HS300', 'ZZ500', 'ZZ1000', 'CYB', 'ZZQZ']
        
        rows = []
        for date in dates:
            for idx in indices:
                # Generate predictions: some above threshold, some below
                pred = 0.3 + 0.5 * np.random.random()  # Range: 0.3 to 0.8
                rows.append({
                    'trade_date': date,
                    'index_id': idx,
                    'prediction': pred,
                    'prediction_window': 5
                })
        
        df = pd.DataFrame(rows)
        path = Path(temp_dir) / 'predictions.parquet'
        df.to_parquet(path, index=False)
        return str(path), df
    
    def test_load_predictions(self, sample_predictions):
        """Test loading predictions from parquet file."""
        from quantlab.strategy_lab.components.signals import SG_MultiIndexModel
        
        path, _ = sample_predictions
        sg = SG_MultiIndexModel(prediction_path=path, threshold=0.55)
        
        assert sg._predictions is not None
        assert len(sg._predictions) == 50  # 10 dates * 5 indices
    
    def test_generate_signal_above_threshold(self, temp_dir):
        """Test signal generation when prediction is above threshold."""
        from quantlab.strategy_lab.components.signals import SG_MultiIndexModel
        
        # Create predictions with known values
        df = pd.DataFrame({
            'trade_date': [pd.Timestamp('2024-01-01')] * 2,
            'index_id': ['HS300', 'ZZ500'],
            'prediction': [0.7, 0.4],  # HS300 above, ZZ500 below threshold
            'prediction_window': [5, 5]
        })
        path = Path(temp_dir) / 'test_preds.parquet'
        df.to_parquet(path, index=False)
        
        sg = SG_MultiIndexModel(prediction_path=str(path), threshold=0.55)
        
        # HS300 prediction (0.7) > threshold (0.55) -> signal = 1.0
        assert sg.generate_signal('2024-01-01', 'HS300') == 1.0
        
        # ZZ500 prediction (0.4) < threshold (0.55) -> signal = 0.0
        assert sg.generate_signal('2024-01-01', 'ZZ500') == 0.0
    
    def test_should_buy_sell(self, temp_dir):
        """Test should_buy and should_sell methods."""
        from quantlab.strategy_lab.components.signals import SG_MultiIndexModel
        
        df = pd.DataFrame({
            'trade_date': [pd.Timestamp('2024-01-01')] * 2,
            'index_id': ['HS300', 'ZZ500'],
            'prediction': [0.7, 0.4],
            'prediction_window': [5, 5]
        })
        path = Path(temp_dir) / 'test_preds.parquet'
        df.to_parquet(path, index=False)
        
        sg = SG_MultiIndexModel(prediction_path=str(path), threshold=0.55)
        
        # HS300: should buy (pred > threshold), should not sell
        assert sg.should_buy('2024-01-01', 'HS300') is True
        assert sg.should_sell('2024-01-01', 'HS300') is False
        
        # ZZ500: should not buy (pred < threshold), should sell
        assert sg.should_buy('2024-01-01', 'ZZ500') is False
        assert sg.should_sell('2024-01-01', 'ZZ500') is True
    
    def test_date_format_conversion(self, temp_dir):
        """Test handling of various date formats."""
        from quantlab.strategy_lab.components.signals import SG_MultiIndexModel
        from datetime import datetime, date
        
        df = pd.DataFrame({
            'trade_date': [pd.Timestamp('2024-01-15')],
            'index_id': ['HS300'],
            'prediction': [0.7],
            'prediction_window': [5]
        })
        path = Path(temp_dir) / 'test_preds.parquet'
        df.to_parquet(path, index=False)
        
        sg = SG_MultiIndexModel(prediction_path=str(path), threshold=0.55)
        
        # Test various date formats
        assert sg.generate_signal('2024-01-15', 'HS300') == 1.0
        assert sg.generate_signal(datetime(2024, 1, 15), 'HS300') == 1.0
        assert sg.generate_signal(pd.Timestamp('2024-01-15'), 'HS300') == 1.0
        assert sg.generate_signal('20240115', 'HS300') == 1.0
    
    def test_missing_prediction_returns_zero(self, temp_dir):
        """Test that missing predictions return 0.0 signal."""
        from quantlab.strategy_lab.components.signals import SG_MultiIndexModel
        
        df = pd.DataFrame({
            'trade_date': [pd.Timestamp('2024-01-01')],
            'index_id': ['HS300'],
            'prediction': [0.7],
            'prediction_window': [5]
        })
        path = Path(temp_dir) / 'test_preds.parquet'
        df.to_parquet(path, index=False)
        
        sg = SG_MultiIndexModel(prediction_path=str(path), threshold=0.55)
        
        # Missing date
        assert sg.generate_signal('2024-01-02', 'HS300') == 0.0
        
        # Missing index
        assert sg.generate_signal('2024-01-01', 'ZZ500') == 0.0
    
    def test_prediction_window_filter(self, temp_dir):
        """Test filtering by prediction window."""
        from quantlab.strategy_lab.components.signals import SG_MultiIndexModel
        
        df = pd.DataFrame({
            'trade_date': [pd.Timestamp('2024-01-01')] * 3,
            'index_id': ['HS300'] * 3,
            'prediction': [0.7, 0.8, 0.9],
            'prediction_window': [1, 5, 10]
        })
        path = Path(temp_dir) / 'test_preds.parquet'
        df.to_parquet(path, index=False)
        
        # Filter for window=5 only
        sg = SG_MultiIndexModel(
            prediction_path=str(path),
            threshold=0.55,
            prediction_window=5
        )
        
        # Should only have 1 prediction (window=5)
        assert len(sg._predictions) == 1
        assert sg.get_prediction('2024-01-01', 'HS300') == 0.8
    
    def test_get_signals(self, temp_dir):
        """Test get_signals method."""
        from quantlab.strategy_lab.components.signals import SG_MultiIndexModel
        
        dates = pd.date_range('2024-01-01', periods=5, freq='D')
        df = pd.DataFrame({
            'trade_date': dates,
            'index_id': ['HS300'] * 5,
            'prediction': [0.3, 0.6, 0.4, 0.7, 0.5],
            'prediction_window': [5] * 5
        })
        path = Path(temp_dir) / 'test_preds.parquet'
        df.to_parquet(path, index=False)
        
        sg = SG_MultiIndexModel(prediction_path=str(path), threshold=0.55)
        
        signals = sg.get_signals('HS300')
        
        assert len(signals) == 5
        assert 'signal' in signals.columns
        # Predictions > 0.55: 0.6, 0.7 -> signals = 1.0
        expected_signals = [0.0, 1.0, 0.0, 1.0, 0.0]
        np.testing.assert_array_equal(signals['signal'].values, expected_signals)
    
    def test_get_available_dates_and_indices(self, sample_predictions):
        """Test get_available_dates and get_available_indices methods."""
        from quantlab.strategy_lab.components.signals import SG_MultiIndexModel
        
        path, _ = sample_predictions
        sg = SG_MultiIndexModel(prediction_path=path, threshold=0.55)
        
        dates = sg.get_available_dates()
        assert len(dates) == 10
        
        indices = sg.get_available_indices()
        assert set(indices) == {'CYB', 'HS300', 'ZZ1000', 'ZZ500', 'ZZQZ'}
    
    def test_file_not_found_error(self):
        """Test that FileNotFoundError is raised for missing file."""
        from quantlab.strategy_lab.components.signals import SG_MultiIndexModel
        
        with pytest.raises(FileNotFoundError):
            SG_MultiIndexModel(prediction_path='/nonexistent/path.parquet')
    
    def test_repr(self, sample_predictions):
        """Test string representation."""
        from quantlab.strategy_lab.components.signals import SG_MultiIndexModel
        
        path, _ = sample_predictions
        sg = SG_MultiIndexModel(prediction_path=path, threshold=0.55)
        
        repr_str = repr(sg)
        assert 'MultiIndexModelSignal' in repr_str
        assert 'threshold=0.55' in repr_str
