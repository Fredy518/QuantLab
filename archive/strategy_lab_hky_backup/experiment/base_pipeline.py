# -*- coding: utf-8 -*-
"""
Base Pipeline for strategy_lab_hky experiments.

Provides a unified interface for experiment pipelines across all modules.
All concrete pipelines (MultiIndexTimingPipeline, FactorCombinationPipeline, etc.)
should inherit from BasePipeline.

Requirements: 5.2, 5.3
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import pandas as pd

from ..core.config_manager import ConfigManager
from ..core.exceptions import StrategyLabError
from ..core.logging import get_logger
from ..core.output_paths import OutputPathResolver, OutputType

logger = get_logger('experiment.base_pipeline')


__all__ = [
    "PipelineStatus",
    "PipelineResult",
    "BasePipeline",
    "PipelineError",
]


class PipelineError(StrategyLabError):
    """Base exception for pipeline-related errors.
    
    Attributes
    ----------
    pipeline_type : str
        The type of pipeline that raised the error.
    stage : str
        The stage where the error occurred.
    reason : str
        The reason for the error.
    """
    
    def __init__(
        self,
        pipeline_type: str,
        stage: str,
        reason: str,
        message: Optional[str] = None,
    ):
        self.pipeline_type = pipeline_type
        self.stage = stage
        self.reason = reason
        if message is None:
            message = f"Pipeline '{pipeline_type}' error at stage '{stage}': {reason}"
        super().__init__(message)


class PipelineStatus(Enum):
    """Enumeration of pipeline execution statuses.
    
    Attributes
    ----------
    SUCCESS : str
        The pipeline completed successfully.
    FAILED : str
        The pipeline failed with an error.
    PARTIAL : str
        The pipeline completed partially (some stages succeeded, some failed).
    RUNNING : str
        The pipeline is currently running.
    PENDING : str
        The pipeline is pending (not yet started).
    """
    SUCCESS = "success"
    FAILED = "failed"
    PARTIAL = "partial"
    RUNNING = "running"
    PENDING = "pending"


@dataclass
class PipelineResult:
    """Standardized pipeline result container.
    
    This dataclass provides a unified structure for pipeline results
    across all experiment implementations.
    
    Attributes
    ----------
    status : PipelineStatus
        The status of the pipeline execution.
    metrics : Dict[str, Any]
        Pipeline metrics (e.g., model performance, IC/IR stats).
    predictions : Optional[pd.DataFrame]
        Model predictions if applicable.
    models : Dict[str, Any]
        Trained models keyed by name/identifier.
    feature_importance : Optional[pd.DataFrame]
        Feature importance ranking.
    output_path : str
        Path to the output directory or file.
    error_message : Optional[str]
        Error message if the pipeline failed.
    start_time : Optional[datetime]
        When the pipeline started.
    end_time : Optional[datetime]
        When the pipeline ended.
    config : Dict[str, Any]
        The configuration used for the pipeline.
    artifacts : Dict[str, str]
        Paths to generated artifacts (models, reports, etc.).
    stages_completed : List[str]
        List of completed pipeline stages.
    """
    status: PipelineStatus
    metrics: Dict[str, Any] = field(default_factory=dict)
    predictions: Optional[pd.DataFrame] = None
    models: Dict[str, Any] = field(default_factory=dict)
    feature_importance: Optional[pd.DataFrame] = None
    output_path: str = ""
    error_message: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    config: Dict[str, Any] = field(default_factory=dict)
    artifacts: Dict[str, str] = field(default_factory=dict)
    stages_completed: List[str] = field(default_factory=list)
    
    @property
    def duration_seconds(self) -> Optional[float]:
        """Get the duration of the pipeline in seconds."""
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return None
    
    @property
    def is_success(self) -> bool:
        """Check if the pipeline was successful."""
        return self.status == PipelineStatus.SUCCESS
    
    @property
    def is_failed(self) -> bool:
        """Check if the pipeline failed."""
        return self.status == PipelineStatus.FAILED
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization.
        
        Note: predictions, models, and feature_importance are not included
        in the dictionary representation as they may be large objects.
        """
        return {
            "status": self.status.value,
            "metrics": self.metrics,
            "has_predictions": self.predictions is not None,
            "model_names": list(self.models.keys()),
            "has_feature_importance": self.feature_importance is not None,
            "output_path": self.output_path,
            "error_message": self.error_message,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": self.duration_seconds,
            "config": self.config,
            "artifacts": self.artifacts,
            "stages_completed": self.stages_completed,
        }
    
    def __str__(self) -> str:
        lines = [
            "PipelineResult:",
            f"  Status: {self.status.value}",
            f"  Stages: {', '.join(self.stages_completed) if self.stages_completed else 'None'}",
            f"  Output: {self.output_path}",
        ]
        if self.duration_seconds:
            lines.append(f"  Duration: {self.duration_seconds:.2f}s")
        if self.error_message:
            lines.append(f"  Error: {self.error_message}")
        if self.metrics:
            lines.append(f"  Metrics: {self.metrics}")
        if self.models:
            lines.append(f"  Models: {list(self.models.keys())}")
        return "\n".join(lines)


class BasePipeline(ABC):
    """Abstract base class for all experiment pipelines.
    
    Provides a unified interface for running experiments, including
    data loading, model training, evaluation, and result saving.
    All concrete pipelines should inherit from this class and implement
    the abstract methods.
    
    The pipeline follows the template method pattern, where the base class
    defines the overall execution flow and subclasses implement specific
    stage logic.
    
    Parameters
    ----------
    config : Union[str, dict]
        Configuration for the pipeline. Can be:
        - str: Path to a configuration file (YAML or Python)
        - dict: Already parsed configuration dictionary
    
    Attributes
    ----------
    config : dict
        The parsed configuration dictionary.
    output_dir : str
        Output directory for results.
    
    Examples
    --------
    >>> class MyPipeline(BasePipeline):
    ...     def run(self):
    ...         # Implementation
    ...         pass
    >>> 
    >>> pipeline = MyPipeline({'output_dir': 'outputs/'})
    >>> result = pipeline.run()
    """
    
    # Pipeline type identifier (should be overridden by subclasses)
    PIPELINE_TYPE: str = "base"
    
    # Pipeline stages (should be overridden by subclasses)
    STAGES: List[str] = ["load_data", "train_model", "evaluate", "save_results"]
    
    def __init__(self, config: Union[str, dict]):
        """Initialize the pipeline with configuration.
        
        Parameters
        ----------
        config : Union[str, dict]
            Configuration path (str) or dictionary (dict).
        """
        self._raw_config = config
        self._config: Optional[Dict[str, Any]] = None
        self._output_dir: Optional[str] = None
        self._current_stage: Optional[str] = None
        self._stages_completed: List[str] = []
    
    @property
    def config(self) -> Dict[str, Any]:
        """Get the parsed configuration dictionary.
        
        Lazy loading: configuration is loaded on first access.
        """
        if self._config is None:
            self._config = self._load_config()
        return self._config
    
    @property
    def output_dir(self) -> str:
        """Get the output directory."""
        if self._output_dir is None:
            # Use new default path from OutputPathResolver
            default_path = str(OutputPathResolver.get_base_path(OutputType.EXPERIMENTS))
            self._output_dir = self.config.get('output_dir', default_path)
        return self._output_dir
    
    @abstractmethod
    def run(self) -> PipelineResult:
        """Execute the pipeline.
        
        This is the main entry point for running experiments.
        Subclasses must implement this method.
        
        Returns
        -------
        PipelineResult
            Standardized pipeline result containing status, metrics,
            predictions, models, and any error messages.
        
        Raises
        ------
        PipelineError
            If the pipeline fails.
        """
        raise NotImplementedError
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file or return dict.
        
        Supports two input types:
        - str: Path to configuration file, loaded via ConfigManager
        - dict: Already parsed configuration, returned directly
        
        Returns
        -------
        Dict[str, Any]
            The parsed configuration dictionary.
        
        Raises
        ------
        TypeError
            If config is neither str nor dict.
        PipelineError
            If configuration loading fails.
        """
        if isinstance(self._raw_config, str):
            try:
                return ConfigManager.load_config(self._raw_config)
            except Exception as e:
                raise PipelineError(
                    self.PIPELINE_TYPE,
                    "config_load",
                    f"Failed to load config from '{self._raw_config}': {e}"
                ) from e
        elif isinstance(self._raw_config, dict):
            return self._raw_config
        else:
            raise TypeError(
                f"config must be str or dict, got {type(self._raw_config).__name__}"
            )
    
    @abstractmethod
    def _load_data(self) -> Dict[str, Any]:
        """Load data for the pipeline.
        
        This method should load all necessary data (features, labels, etc.)
        for the experiment.
        
        Returns
        -------
        Dict[str, Any]
            Dictionary containing loaded data with keys like:
            - 'X': Feature matrix
            - 'y': Target variable
            - 'metadata': Additional metadata
        
        Raises
        ------
        PipelineError
            If data loading fails.
        """
        raise NotImplementedError
    
    @abstractmethod
    def _train_model(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Train model(s) using the loaded data.
        
        Parameters
        ----------
        data : Dict[str, Any]
            Data dictionary from _load_data().
        
        Returns
        -------
        Dict[str, Any]
            Dictionary containing:
            - 'models': Trained model(s)
            - 'metrics': Training metrics
            - 'feature_importance': Feature importance (if applicable)
        
        Raises
        ------
        PipelineError
            If training fails.
        """
        raise NotImplementedError
    
    @abstractmethod
    def _evaluate(
        self,
        data: Dict[str, Any],
        train_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Evaluate the trained model(s).
        
        Parameters
        ----------
        data : Dict[str, Any]
            Data dictionary from _load_data().
        train_result : Dict[str, Any]
            Training result from _train_model().
        
        Returns
        -------
        Dict[str, Any]
            Dictionary containing:
            - 'metrics': Evaluation metrics
            - 'predictions': Model predictions
        
        Raises
        ------
        PipelineError
            If evaluation fails.
        """
        raise NotImplementedError
    
    @abstractmethod
    def _save_results(
        self,
        data: Dict[str, Any],
        train_result: Dict[str, Any],
        eval_result: Dict[str, Any],
        output_path: Path
    ) -> Dict[str, str]:
        """Save pipeline results.
        
        Parameters
        ----------
        data : Dict[str, Any]
            Data dictionary from _load_data().
        train_result : Dict[str, Any]
            Training result from _train_model().
        eval_result : Dict[str, Any]
            Evaluation result from _evaluate().
        output_path : Path
            Path to save results.
        
        Returns
        -------
        Dict[str, str]
            Dictionary of artifact names to file paths.
        
        Raises
        ------
        PipelineError
            If saving fails.
        """
        raise NotImplementedError
    
    def _create_output_dir(self, subdir: Optional[str] = None) -> Path:
        """Create output directory for this pipeline run.
        
        Parameters
        ----------
        subdir : str, optional
            Subdirectory name. If not provided, uses timestamp.
        
        Returns
        -------
        Path
            Path to the created output directory.
        """
        base_dir = Path(self.output_dir)
        
        if subdir is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            subdir = f"{self.PIPELINE_TYPE}_{timestamp}"
        
        output_path = base_dir / subdir
        output_path.mkdir(parents=True, exist_ok=True)
        
        logger.debug(f"Created output directory: {output_path}")
        return output_path
    
    def _create_pipeline_result(
        self,
        status: PipelineStatus,
        metrics: Optional[Dict[str, Any]] = None,
        predictions: Optional[pd.DataFrame] = None,
        models: Optional[Dict[str, Any]] = None,
        feature_importance: Optional[pd.DataFrame] = None,
        output_path: str = "",
        error_message: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        artifacts: Optional[Dict[str, str]] = None,
    ) -> PipelineResult:
        """Create a standardized PipelineResult.
        
        Helper method for creating PipelineResult with common defaults.
        
        Parameters
        ----------
        status : PipelineStatus
            The status of the pipeline.
        metrics : Dict[str, Any], optional
            Pipeline metrics.
        predictions : pd.DataFrame, optional
            Model predictions.
        models : Dict[str, Any], optional
            Trained models.
        feature_importance : pd.DataFrame, optional
            Feature importance.
        output_path : str, optional
            Path to output directory.
        error_message : str, optional
            Error message if failed.
        start_time : datetime, optional
            When the pipeline started.
        end_time : datetime, optional
            When the pipeline ended.
        artifacts : Dict[str, str], optional
            Paths to generated artifacts.
        
        Returns
        -------
        PipelineResult
            The created pipeline result.
        """
        return PipelineResult(
            status=status,
            metrics=metrics or {},
            predictions=predictions,
            models=models or {},
            feature_importance=feature_importance,
            output_path=output_path,
            error_message=error_message,
            start_time=start_time,
            end_time=end_time,
            config=self.config,
            artifacts=artifacts or {},
            stages_completed=self._stages_completed.copy(),
        )
    
    def _log_stage_start(self, stage: str) -> None:
        """Log stage start.
        
        Parameters
        ----------
        stage : str
            The stage name.
        """
        self._current_stage = stage
        logger.info(f"[{self.PIPELINE_TYPE}] Starting stage: {stage}")
    
    def _log_stage_end(self, stage: str) -> None:
        """Log stage end and mark as completed.
        
        Parameters
        ----------
        stage : str
            The stage name.
        """
        self._stages_completed.append(stage)
        logger.info(f"[{self.PIPELINE_TYPE}] Completed stage: {stage}")
    
    def _log_pipeline_start(self) -> datetime:
        """Log pipeline start and return start time.
        
        Returns
        -------
        datetime
            The start time.
        """
        start_time = datetime.now()
        logger.info(
            f"Starting {self.PIPELINE_TYPE} pipeline at {start_time.isoformat()}"
        )
        return start_time
    
    def _log_pipeline_end(
        self,
        start_time: datetime,
        status: PipelineStatus,
        error_message: Optional[str] = None,
    ) -> datetime:
        """Log pipeline end and return end time.
        
        Parameters
        ----------
        start_time : datetime
            When the pipeline started.
        status : PipelineStatus
            The final status.
        error_message : str, optional
            Error message if failed.
        
        Returns
        -------
        datetime
            The end time.
        """
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        
        if status == PipelineStatus.SUCCESS:
            logger.info(
                f"Completed {self.PIPELINE_TYPE} pipeline in {duration:.2f}s"
            )
        elif status == PipelineStatus.FAILED:
            logger.error(
                f"Failed {self.PIPELINE_TYPE} pipeline after {duration:.2f}s: {error_message}"
            )
        else:
            logger.warning(
                f"Finished {self.PIPELINE_TYPE} pipeline with status {status.value} "
                f"in {duration:.2f}s"
            )
        
        return end_time
    
    def validate_config(self, schema: Dict[str, Any]) -> Dict[str, Any]:
        """Validate configuration against a schema.
        
        Parameters
        ----------
        schema : Dict[str, Any]
            Schema to validate against.
        
        Returns
        -------
        Dict[str, Any]
            Validated configuration with defaults applied.
        
        Raises
        ------
        PipelineError
            If validation fails.
        """
        try:
            return ConfigManager.validate_config(self.config, schema)
        except Exception as e:
            raise PipelineError(
                self.PIPELINE_TYPE,
                "config_validation",
                f"Configuration validation failed: {e}"
            ) from e
