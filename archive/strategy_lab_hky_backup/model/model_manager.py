# -*- coding: utf-8 -*-
"""
Model manager for saving, loading, and managing ML models.

Provides utilities for:
- Model versioning and metadata tracking
- Compression for large models
- Cleanup of old model versions
- Model registry and discovery

Note: This file was migrated from ml_models/model_manager.py as part of the
model layer restructuring (Task 8.1).
"""

import hashlib
import json
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import joblib

from .base import BaseMLModel
from ..core.logging import get_logger

logger = get_logger('model.manager')


@dataclass
class ModelMetadata:
    """Model metadata for tracking and versioning."""

    model_name: str
    model_type: str
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    version: str = "1.0.0"
    framework: str = ""
    parameters: Dict[str, Any] = field(default_factory=dict)
    metrics: Dict[str, float] = field(default_factory=dict)
    feature_columns: List[str] = field(default_factory=list)
    target_column: Optional[str] = None
    training_data_info: Dict[str, Any] = field(default_factory=dict)
    file_size_bytes: int = 0
    checksum: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'model_name': self.model_name,
            'model_type': self.model_type,
            'created_at': self.created_at,
            'version': self.version,
            'framework': self.framework,
            'parameters': self.parameters,
            'metrics': self.metrics,
            'feature_columns': self.feature_columns,
            'target_column': self.target_column,
            'training_data_info': self.training_data_info,
            'file_size_bytes': self.file_size_bytes,
            'checksum': self.checksum,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ModelMetadata':
        """Create from dictionary."""
        return cls(**data)


class ModelManager:
    """Manager for ML model persistence and versioning."""

    def __init__(
        self,
        base_path: Union[str, Path] = "models",
        compress_large_models: bool = True,
        max_model_age_days: int = 30,
        max_total_size_gb: float = 10.0,
    ):
        """
        Initialize model manager.

        Parameters
        ----------
        base_path : str or Path
            Base directory for storing models
        compress_large_models : bool
            Whether to compress models larger than threshold
        max_model_age_days : int
            Maximum age of models to keep (days)
        max_total_size_gb : float
            Maximum total size of all models (GB)
        """
        self.base_path = Path(base_path)
        self.compress_large_models = compress_large_models
        self.max_model_age_days = max_model_age_days
        self.max_total_size_gb = max_total_size_gb
        self.compression_threshold_bytes = 50 * 1024 * 1024  # 50MB

        # Create base directory
        self.base_path.mkdir(parents=True, exist_ok=True)

        # Subdirectories
        self.models_dir = self.base_path / "models"
        self.metadata_dir = self.base_path / "metadata"
        self.backup_dir = self.base_path / "backups"

        for dir_path in [self.models_dir, self.metadata_dir, self.backup_dir]:
            dir_path.mkdir(exist_ok=True)

    def save_model(
        self,
        model: BaseMLModel,
        model_name: str,
        metadata: Optional[ModelMetadata] = None,
        **metadata_kwargs
    ) -> str:
        """
        Save model with metadata and versioning.

        Parameters
        ----------
        model : BaseMLModel
            Trained model to save
        model_name : str
            Name identifier for the model
        metadata : ModelMetadata, optional
            Model metadata, auto-generated if None
        **metadata_kwargs
            Additional metadata fields

        Returns
        -------
        str
            Model ID for later retrieval
        """
        if not model._is_fitted:
            raise ValueError("Cannot save unfitted model")

        # Generate model ID
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        model_id = f"{model_name}_{timestamp}"

        # Create metadata if not provided
        if metadata is None:
            metadata = ModelMetadata(
                model_name=model_name,
                model_type=type(model).__name__,
                **metadata_kwargs
            )

        # Set additional metadata
        metadata.model_name = model_name
        metadata.model_type = type(model).__name__

        # Initialize paths for cleanup in case of errors
        model_path = self.models_dir / f"{model_id}.pkl"
        metadata_path = self.metadata_dir / f"{model_id}.json"

        try:
            # Save model
            model.save(model_path)

            # Update metadata with file info
            file_size = model_path.stat().st_size
            metadata.file_size_bytes = file_size

            # Calculate checksum
            with open(model_path, 'rb') as f:
                metadata.checksum = hashlib.md5(f.read()).hexdigest()

            # Compress if needed
            if self.compress_large_models and file_size > self.compression_threshold_bytes:
                self._compress_model(model_path)

            # Save metadata
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(metadata.to_dict(), f, indent=2, ensure_ascii=False)

            logger.info(f"Model saved: {model_id} ({file_size} bytes)")
            return model_id

        except Exception as e:
            logger.error(f"Failed to save model {model_name}: {e}")
            # Clean up partial saves
            model_path.unlink(missing_ok=True)
            metadata_path.unlink(missing_ok=True)
            raise RuntimeError(f"Model save failed: {e}") from e

    def load_model(self, model_id: str) -> BaseMLModel:
        """
        Load model by ID.

        Parameters
        ----------
        model_id : str
            Model identifier

        Returns
        -------
        BaseMLModel
            Loaded model
        """
        model_path = self.models_dir / f"{model_id}.pkl"

        # Check for compressed version first
        compressed_path = model_path.with_suffix('.pkl.gz')
        if compressed_path.exists():
            model_path = compressed_path

        if not model_path.exists():
            raise FileNotFoundError(f"Model not found: {model_id}")

        try:
            # Verify checksum if metadata exists
            metadata_path = self.metadata_dir / f"{model_id}.json"
            if metadata_path.exists():
                with open(metadata_path, 'r', encoding='utf-8') as f:
                    metadata_dict = json.load(f)
                metadata = ModelMetadata.from_dict(metadata_dict)

                # Verify checksum
                with open(model_path, 'rb') as f:
                    actual_checksum = hashlib.md5(f.read()).hexdigest()

                if actual_checksum != metadata.checksum:
                    logger.warning(f"Checksum mismatch for {model_id}, model may be corrupted")

            model = BaseMLModel.load(model_path)
            logger.info(f"Model loaded: {model_id}")
            return model

        except Exception as e:
            logger.error(f"Failed to load model {model_id}: {e}")
            raise RuntimeError(f"Model load failed: {e}") from e

    def get_model_metadata(self, model_id: str) -> ModelMetadata:
        """Get model metadata."""
        metadata_path = self.metadata_dir / f"{model_id}.json"
        if not metadata_path.exists():
            raise FileNotFoundError(f"Metadata not found: {model_id}")

        with open(metadata_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        return ModelMetadata.from_dict(data)

    def list_models(
        self,
        model_name: Optional[str] = None,
        model_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        List available models with metadata.

        Parameters
        ----------
        model_name : str, optional
            Filter by model name
        model_type : str, optional
            Filter by model type

        Returns
        -------
        List[Dict]
            List of model info dictionaries
        """
        models = []

        for metadata_file in self.metadata_dir.glob("*.json"):
            try:
                with open(metadata_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                metadata = ModelMetadata.from_dict(data)
                model_id = metadata_file.stem

                # Apply filters
                if model_name and metadata.model_name != model_name:
                    continue
                if model_type and metadata.model_type != model_type:
                    continue

                # Check if model file exists
                model_path = self.models_dir / f"{model_id}.pkl"
                compressed_path = model_path.with_suffix('.pkl.gz')
                exists = model_path.exists() or compressed_path.exists()

                models.append({
                    'model_id': model_id,
                    'exists': exists,
                    **metadata.to_dict()
                })

            except Exception as e:
                logger.warning(f"Error reading metadata {metadata_file}: {e}")

        # Sort by creation time (newest first)
        models.sort(key=lambda x: x['created_at'], reverse=True)
        return models

    def delete_model(self, model_id: str) -> bool:
        """Delete model and its metadata."""
        try:
            deleted_any = False
            
            # Remove model file
            model_path = self.models_dir / f"{model_id}.pkl"
            compressed_path = model_path.with_suffix('.pkl.gz')

            for path in [model_path, compressed_path]:
                if path.exists():
                    path.unlink()
                    deleted_any = True

            # Remove metadata
            metadata_path = self.metadata_dir / f"{model_id}.json"
            if metadata_path.exists():
                metadata_path.unlink()
                deleted_any = True

            if deleted_any:
                logger.info(f"Model deleted: {model_id}")
                return True
            else:
                logger.warning(f"Model not found: {model_id}")
                return False

        except Exception as e:
            logger.error(f"Failed to delete model {model_id}: {e}")
            return False

    def cleanup_old_models(self, dry_run: bool = False) -> Dict[str, int]:
        """
        Clean up old models based on age and size limits.

        Parameters
        ----------
        dry_run : bool
            If True, only report what would be deleted

        Returns
        -------
        Dict[str, int]
            Cleanup statistics
        """
        stats = {'checked': 0, 'deleted_age': 0, 'deleted_size': 0}

        # Get all models sorted by creation time
        models = self.list_models()

        # Remove old models
        cutoff_date = datetime.now().timestamp() - (self.max_model_age_days * 24 * 60 * 60)

        for model_info in models:
            stats['checked'] += 1

            if not model_info['exists']:
                continue

            created_timestamp = datetime.fromisoformat(model_info['created_at']).timestamp()

            if created_timestamp < cutoff_date:
                if dry_run:
                    logger.info(f"Would delete old model: {model_info['model_id']}")
                    stats['deleted_age'] += 1
                else:
                    self.delete_model(model_info['model_id'])
                    stats['deleted_age'] += 1

        # Check total size
        total_size = sum(
            model_info['file_size_bytes']
            for model_info in models
            if model_info['exists']
        )

        max_size_bytes = self.max_total_size_gb * 1024 * 1024 * 1024

        if total_size > max_size_bytes:
            # Delete oldest models until under limit
            models_to_delete = []
            current_size = total_size

            for model_info in reversed(models):  # Oldest first
                if current_size <= max_size_bytes:
                    break

                if model_info['exists']:
                    models_to_delete.append(model_info['model_id'])
                    current_size -= model_info['file_size_bytes']

            for model_id in models_to_delete:
                if dry_run:
                    logger.info(f"Would delete model due to size limit: {model_id}")
                    stats['deleted_size'] += 1
                else:
                    self.delete_model(model_id)
                    stats['deleted_size'] += 1

        return stats

    def _compress_model(self, model_path: Path):
        """Compress large model file."""
        try:
            import gzip

            compressed_path = model_path.with_suffix('.pkl.gz')

            with open(model_path, 'rb') as f_in:
                with gzip.open(compressed_path, 'wb', compresslevel=6) as f_out:
                    shutil.copyfileobj(f_in, f_out)

            # Remove original file
            original_size = model_path.stat().st_size
            compressed_size = compressed_path.stat().st_size
            model_path.unlink()

            compression_ratio = compressed_size / original_size
            logger.info(f"Model compressed: {compression_ratio:.2%} of original size")

        except Exception as e:
            logger.warning(f"Model compression failed: {e}")

    def get_storage_stats(self) -> Dict[str, Any]:
        """Get storage statistics."""
        total_size = 0
        model_count = 0
        compressed_count = 0

        for model_file in self.models_dir.glob("*.pkl*"):
            total_size += model_file.stat().st_size
            model_count += 1
            if model_file.suffix == '.gz':
                compressed_count += 1

        return {
            'total_size_bytes': total_size,
            'total_size_mb': total_size / (1024 * 1024),
            'model_count': model_count,
            'compressed_count': compressed_count,
            'metadata_count': len(list(self.metadata_dir.glob("*.json"))),
        }


__all__ = ["ModelManager", "ModelMetadata"]
