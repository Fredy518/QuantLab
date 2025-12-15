# -*- coding: utf-8 -*-
"""
Serializers for Multi-Index Timing Prediction System.

Provides:
- ModelSerializer: Save/load trained models with metadata
- PredictionSerializer: Save/load prediction DataFrames as parquet

Wraps strategy_lab_hky.ml_models.model_manager for model persistence.
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import pandas as pd

logger = logging.getLogger(__name__)


class ModelSerializer:
    """Model serializer for multi-index timing models.
    
    Wraps strategy_lab_hky.ml_models.model_manager to save models with
    extended metadata including training_period, feature_list, hyperparams,
    seed, and code_version.
    
    Directory structure:
        outputs/experiments/multi_index_timing/{run_id}/
            model.pkl
            metadata.json
    
    Attributes
    ----------
    output_dir : Path
        Base output directory for experiments
    """
    
    DEFAULT_OUTPUT_DIR = 'outputs/experiments/multi_index_timing'
    
    def __init__(self, output_dir: Optional[str] = None):
        """
        Parameters
        ----------
        output_dir : str, optional
            Base output directory. Defaults to DEFAULT_OUTPUT_DIR.
        """
        self.output_dir = Path(output_dir or self.DEFAULT_OUTPUT_DIR)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def save(
        self,
        model: Any,
        run_id: str,
        training_period: Optional[Dict[str, str]] = None,
        feature_list: Optional[List[str]] = None,
        hyperparams: Optional[Dict[str, Any]] = None,
        seed: Optional[int] = None,
        code_version: Optional[str] = None,
        metrics: Optional[Dict[str, float]] = None,
        **extra_metadata
    ) -> Path:
        """Save model with metadata.
        
        Parameters
        ----------
        model : Any
            Trained model object (must have save/load methods or be joblib-serializable)
        run_id : str
            Unique identifier for this run/experiment
        training_period : dict, optional
            Training period info, e.g., {'start': '2020-01-01', 'end': '2023-12-31'}
        feature_list : list, optional
            List of feature column names used for training
        hyperparams : dict, optional
            Model hyperparameters
        seed : int, optional
            Random seed used for training
        code_version : str, optional
            Code version hash or git commit
        metrics : dict, optional
            Training/validation metrics
        **extra_metadata
            Additional metadata fields
        
        Returns
        -------
        Path
            Path to the saved model directory
        """
        import joblib
        
        # Create run directory
        run_dir = self.output_dir / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        
        model_path = run_dir / 'model.pkl'
        metadata_path = run_dir / 'metadata.json'
        
        try:
            # Save model using joblib (compatible with sklearn/lightgbm)
            # Check if model has its own save method
            if hasattr(model, 'save'):
                model.save(model_path)
            else:
                joblib.dump(model, model_path)
            
            # Compute checksum
            with open(model_path, 'rb') as f:
                checksum = hashlib.md5(f.read()).hexdigest()
            
            # Build metadata
            metadata = {
                'run_id': run_id,
                'created_at': datetime.now().isoformat(),
                'training_period': training_period or {},
                'feature_list': feature_list or [],
                'hyperparams': hyperparams or {},
                'seed': seed,
                'code_version': code_version or self._get_code_version(),
                'metrics': metrics or {},
                'file_size_bytes': model_path.stat().st_size,
                'checksum': checksum,
                **extra_metadata
            }
            
            # Save metadata
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=2, ensure_ascii=False, default=str)
            
            logger.info(f"Model saved: {run_dir}")
            return run_dir
            
        except Exception as e:
            logger.error(f"Failed to save model {run_id}: {e}")
            # Clean up partial saves
            if model_path.exists():
                model_path.unlink()
            if metadata_path.exists():
                metadata_path.unlink()
            raise RuntimeError(f"Model save failed: {e}") from e
    
    def load(self, run_id: str) -> Any:
        """Load model by run_id.
        
        Parameters
        ----------
        run_id : str
            Run identifier
        
        Returns
        -------
        model : Any
            Loaded model object
        """
        import joblib
        
        run_dir = self.output_dir / run_id
        model_path = run_dir / 'model.pkl'
        
        if not model_path.exists():
            raise FileNotFoundError(f"Model not found: {run_id}")
        
        try:
            # Verify checksum if metadata exists
            metadata_path = run_dir / 'metadata.json'
            if metadata_path.exists():
                metadata = self.get_metadata(run_id)
                
                with open(model_path, 'rb') as f:
                    actual_checksum = hashlib.md5(f.read()).hexdigest()
                
                if actual_checksum != metadata.get('checksum'):
                    logger.warning(f"Checksum mismatch for {run_id}, model may be corrupted")
            
            # Load model
            model = joblib.load(model_path)
            logger.info(f"Model loaded: {run_id}")
            return model
            
        except Exception as e:
            logger.error(f"Failed to load model {run_id}: {e}")
            raise RuntimeError(f"Model load failed: {e}") from e
    
    def get_metadata(self, run_id: str) -> Dict[str, Any]:
        """Get model metadata.
        
        Parameters
        ----------
        run_id : str
            Run identifier
        
        Returns
        -------
        dict
            Model metadata
        """
        metadata_path = self.output_dir / run_id / 'metadata.json'
        
        if not metadata_path.exists():
            raise FileNotFoundError(f"Metadata not found: {run_id}")
        
        with open(metadata_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def list_runs(self) -> List[Dict[str, Any]]:
        """List all saved runs with metadata.
        
        Returns
        -------
        list
            List of run info dictionaries, sorted by creation time (newest first)
        """
        runs = []
        
        for run_dir in self.output_dir.iterdir():
            if not run_dir.is_dir():
                continue
            
            metadata_path = run_dir / 'metadata.json'
            model_path = run_dir / 'model.pkl'
            
            if metadata_path.exists():
                try:
                    with open(metadata_path, 'r', encoding='utf-8') as f:
                        metadata = json.load(f)
                    
                    metadata['exists'] = model_path.exists()
                    runs.append(metadata)
                except Exception as e:
                    logger.warning(f"Error reading metadata for {run_dir.name}: {e}")
        
        # Sort by creation time (newest first)
        runs.sort(key=lambda x: x.get('created_at', ''), reverse=True)
        return runs
    
    def delete(self, run_id: str) -> bool:
        """Delete a saved run.
        
        Parameters
        ----------
        run_id : str
            Run identifier
        
        Returns
        -------
        bool
            True if deleted successfully
        """
        import shutil
        
        run_dir = self.output_dir / run_id
        
        if not run_dir.exists():
            logger.warning(f"Run not found: {run_id}")
            return False
        
        try:
            shutil.rmtree(run_dir)
            logger.info(f"Run deleted: {run_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete run {run_id}: {e}")
            return False
    
    def _get_code_version(self) -> str:
        """Get current code version (git commit hash if available)."""
        try:
            import subprocess
            result = subprocess.run(
                ['git', 'rev-parse', 'HEAD'],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                return result.stdout.strip()[:8]
        except Exception as e:
            logger.debug(f"Failed to get git commit hash: {e}")
        return 'unknown'



class PredictionSerializer:
    """Prediction serializer for multi-index timing predictions.
    
    Saves predictions as parquet files with schema:
        - trade_date (datetime): Trading date
        - index_id (str): Index identifier
        - prediction (float): Model prediction value
        - prediction_window (int): Prediction window (1, 5, or 10 days)
    
    Directory structure:
        outputs/experiments/multi_index_timing/{run_id}/
            predictions.parquet
    
    Attributes
    ----------
    output_dir : Path
        Base output directory for experiments
    """
    
    DEFAULT_OUTPUT_DIR = 'outputs/experiments/multi_index_timing'
    REQUIRED_COLUMNS = ['trade_date', 'index_id', 'prediction', 'prediction_window']
    
    def __init__(self, output_dir: Optional[str] = None):
        """
        Parameters
        ----------
        output_dir : str, optional
            Base output directory. Defaults to DEFAULT_OUTPUT_DIR.
        """
        self.output_dir = Path(output_dir or self.DEFAULT_OUTPUT_DIR)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def save(
        self,
        predictions: pd.DataFrame,
        run_id: str,
        filename: str = 'predictions.parquet'
    ) -> Path:
        """Save predictions as parquet.
        
        Parameters
        ----------
        predictions : pd.DataFrame
            Predictions DataFrame. Can have either:
            - MultiIndex (trade_date, index_id) with 'prediction' and 'prediction_window' columns
            - Flat DataFrame with columns: trade_date, index_id, prediction, prediction_window
        run_id : str
            Run identifier
        filename : str
            Output filename (default: predictions.parquet)
        
        Returns
        -------
        Path
            Path to saved parquet file
        """
        # Create run directory
        run_dir = self.output_dir / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        
        output_path = run_dir / filename
        
        # Normalize DataFrame format
        df = self._normalize_predictions(predictions)
        
        # Validate required columns
        missing_cols = set(self.REQUIRED_COLUMNS) - set(df.columns)
        if missing_cols:
            raise ValueError(f"Missing required columns: {missing_cols}")
        
        # Ensure correct dtypes
        df = df.copy()
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        df['index_id'] = df['index_id'].astype(str)
        df['prediction'] = df['prediction'].astype(float)
        df['prediction_window'] = df['prediction_window'].astype(int)
        
        # Save as parquet
        df.to_parquet(output_path, index=False)
        
        logger.info(f"Predictions saved: {output_path} ({len(df)} rows)")
        return output_path
    
    def load(self, run_id: str, filename: str = 'predictions.parquet') -> pd.DataFrame:
        """Load predictions from parquet.
        
        Parameters
        ----------
        run_id : str
            Run identifier
        filename : str
            Filename to load (default: predictions.parquet)
        
        Returns
        -------
        pd.DataFrame
            Predictions DataFrame with columns:
            trade_date, index_id, prediction, prediction_window
        """
        input_path = self.output_dir / run_id / filename
        
        if not input_path.exists():
            raise FileNotFoundError(f"Predictions not found: {input_path}")
        
        df = pd.read_parquet(input_path)
        
        # Ensure correct dtypes after loading
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        df['index_id'] = df['index_id'].astype(str)
        
        logger.info(f"Predictions loaded: {input_path} ({len(df)} rows)")
        return df
    
    def load_as_multiindex(
        self,
        run_id: str,
        filename: str = 'predictions.parquet'
    ) -> pd.DataFrame:
        """Load predictions with MultiIndex (trade_date, index_id).
        
        Parameters
        ----------
        run_id : str
            Run identifier
        filename : str
            Filename to load
        
        Returns
        -------
        pd.DataFrame
            Predictions with MultiIndex (trade_date, index_id)
        """
        df = self.load(run_id, filename)
        df = df.set_index(['trade_date', 'index_id'])
        df = df.sort_index()
        return df
    
    def _normalize_predictions(self, predictions: pd.DataFrame) -> pd.DataFrame:
        """Normalize predictions to flat DataFrame format.
        
        Parameters
        ----------
        predictions : pd.DataFrame
            Input predictions (MultiIndex or flat)
        
        Returns
        -------
        pd.DataFrame
            Flat DataFrame with required columns
        """
        df = predictions.copy()
        
        # Handle MultiIndex
        if isinstance(df.index, pd.MultiIndex):
            # Check if index has trade_date and index_id levels
            if 'trade_date' in df.index.names and 'index_id' in df.index.names:
                df = df.reset_index()
            else:
                # Try to use first two levels as trade_date and index_id
                df = df.reset_index()
                if len(df.columns) >= 2:
                    # Rename first two columns if they're unnamed
                    cols = list(df.columns)
                    if cols[0] not in self.REQUIRED_COLUMNS:
                        df = df.rename(columns={cols[0]: 'trade_date'})
                    if cols[1] not in self.REQUIRED_COLUMNS:
                        df = df.rename(columns={cols[1]: 'index_id'})
        
        return df
    
    def list_predictions(self, run_id: str) -> List[str]:
        """List all prediction files for a run.
        
        Parameters
        ----------
        run_id : str
            Run identifier
        
        Returns
        -------
        list
            List of prediction filenames
        """
        run_dir = self.output_dir / run_id
        
        if not run_dir.exists():
            return []
        
        return [f.name for f in run_dir.glob('*.parquet')]
    
    def delete(self, run_id: str, filename: str = 'predictions.parquet') -> bool:
        """Delete a prediction file.
        
        Parameters
        ----------
        run_id : str
            Run identifier
        filename : str
            Filename to delete
        
        Returns
        -------
        bool
            True if deleted successfully
        """
        file_path = self.output_dir / run_id / filename
        
        if not file_path.exists():
            logger.warning(f"Prediction file not found: {file_path}")
            return False
        
        try:
            file_path.unlink()
            logger.info(f"Prediction file deleted: {file_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete prediction file: {e}")
            return False


__all__ = ['ModelSerializer', 'PredictionSerializer']
