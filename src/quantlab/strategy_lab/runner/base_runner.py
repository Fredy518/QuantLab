# -*- coding: utf-8 -*-
"""
Base Runner for strategy_lab_hky.

Provides a unified interface for running experiments across all modules.
All concrete runners (SingleRunner, BatchRunner, etc.) should inherit from BaseRunner.

Requirements: 6.1, 6.2
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from ..core.config_manager import ConfigManager
from ..core.exceptions import StrategyLabError
from ..core.logging import get_logger
from ..core.output_paths import OutputPathResolver, OutputType

logger = get_logger('runner.base_runner')


__all__ = [
    "RunStatus",
    "RunResult",
    "BaseRunner",
    "RunnerError",
]


class RunnerError(StrategyLabError):
    """Base exception for runner-related errors.
    
    Attributes
    ----------
    runner_type : str
        The type of runner that raised the error.
    reason : str
        The reason for the error.
    """
    
    def __init__(
        self,
        runner_type: str,
        reason: str,
        message: Optional[str] = None,
    ):
        self.runner_type = runner_type
        self.reason = reason
        if message is None:
            message = f"Runner '{runner_type}' error: {reason}"
        super().__init__(message)


class RunStatus(Enum):
    """Enumeration of run statuses.
    
    Attributes
    ----------
    SUCCESS : str
        The run completed successfully.
    FAILED : str
        The run failed with an error.
    PARTIAL : str
        The run completed partially (some tasks succeeded, some failed).
    CANCELLED : str
        The run was cancelled by the user.
    RUNNING : str
        The run is currently in progress.
    PENDING : str
        The run is pending (not yet started).
    """
    SUCCESS = "success"
    FAILED = "failed"
    PARTIAL = "partial"
    CANCELLED = "cancelled"
    RUNNING = "running"
    PENDING = "pending"


@dataclass
class RunResult:
    """Standardized run result container.
    
    This dataclass provides a unified structure for run results
    across all runner implementations.
    
    Attributes
    ----------
    status : RunStatus
        The status of the run.
    metrics : Dict[str, Any]
        Run metrics (e.g., performance metrics, timing).
    output_path : str
        Path to the output directory or file.
    error_message : Optional[str]
        Error message if the run failed.
    start_time : Optional[datetime]
        When the run started.
    end_time : Optional[datetime]
        When the run ended.
    config : Dict[str, Any]
        The configuration used for the run.
    artifacts : Dict[str, str]
        Paths to generated artifacts (models, reports, etc.).
    """
    status: RunStatus
    metrics: Dict[str, Any] = field(default_factory=dict)
    output_path: str = ""
    error_message: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    config: Dict[str, Any] = field(default_factory=dict)
    artifacts: Dict[str, str] = field(default_factory=dict)
    
    @property
    def duration_seconds(self) -> Optional[float]:
        """Get the duration of the run in seconds."""
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return None
    
    @property
    def is_success(self) -> bool:
        """Check if the run was successful."""
        return self.status == RunStatus.SUCCESS
    
    @property
    def is_failed(self) -> bool:
        """Check if the run failed."""
        return self.status == RunStatus.FAILED
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "status": self.status.value,
            "metrics": self.metrics,
            "output_path": self.output_path,
            "error_message": self.error_message,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": self.duration_seconds,
            "config": self.config,
            "artifacts": self.artifacts,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RunResult":
        """Create a RunResult from a dictionary."""
        return cls(
            status=RunStatus(data["status"]),
            metrics=data.get("metrics", {}),
            output_path=data.get("output_path", ""),
            error_message=data.get("error_message"),
            start_time=datetime.fromisoformat(data["start_time"]) if data.get("start_time") else None,
            end_time=datetime.fromisoformat(data["end_time"]) if data.get("end_time") else None,
            config=data.get("config", {}),
            artifacts=data.get("artifacts", {}),
        )
    
    def __str__(self) -> str:
        lines = [
            "RunResult:",
            f"  Status: {self.status.value}",
            f"  Output: {self.output_path}",
        ]
        if self.duration_seconds:
            lines.append(f"  Duration: {self.duration_seconds:.2f}s")
        if self.error_message:
            lines.append(f"  Error: {self.error_message}")
        if self.metrics:
            lines.append(f"  Metrics: {self.metrics}")
        return "\n".join(lines)


class BaseRunner(ABC):
    """Abstract base class for all runners.
    
    Provides a unified interface for running experiments, saving results,
    and managing configuration. All concrete runners should inherit from
    this class and implement the abstract methods.
    
    The runner follows the template method pattern, where the base class
    defines the overall run flow and subclasses implement specific
    execution logic.
    
    Parameters
    ----------
    config : Union[str, dict]
        Configuration for the runner. Can be:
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
    >>> class SingleRunner(BaseRunner):
    ...     def run(self):
    ...         # Implementation
    ...         pass
    >>> 
    >>> runner = SingleRunner({'output_dir': 'outputs/'})
    >>> result = runner.run()
    """
    
    # Runner type identifier (should be overridden by subclasses)
    RUNNER_TYPE: str = "base"
    
    def __init__(self, config: Union[str, dict]):
        """Initialize the runner with configuration.
        
        Parameters
        ----------
        config : Union[str, dict]
            Configuration path (str) or dictionary (dict).
        """
        self._raw_config = config
        self._config: Optional[Dict[str, Any]] = None
        self._output_dir: Optional[str] = None
    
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
    def run(self) -> RunResult:
        """Execute the run.
        
        This is the main entry point for running experiments.
        Subclasses must implement this method.
        
        Returns
        -------
        RunResult
            Standardized run result containing status, metrics,
            output path, and any error messages.
        
        Raises
        ------
        RunnerError
            If the run fails.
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
        RunnerError
            If configuration loading fails.
        """
        if isinstance(self._raw_config, str):
            try:
                return ConfigManager.load_config(self._raw_config)
            except Exception as e:
                raise RunnerError(
                    self.RUNNER_TYPE,
                    f"Failed to load config from '{self._raw_config}': {e}"
                ) from e
        elif isinstance(self._raw_config, dict):
            return self._raw_config
        else:
            raise TypeError(
                f"config must be str or dict, got {type(self._raw_config).__name__}"
            )
    
    def _save_results(
        self,
        results: Dict[str, Any],
        output_path: Union[str, Path],
        format: str = "json",
    ) -> str:
        """Save results to file.
        
        Parameters
        ----------
        results : Dict[str, Any]
            Results dictionary to save.
        output_path : Union[str, Path]
            Path to save the results.
        format : str, optional
            Output format: 'json' or 'yaml'. Default is 'json'.
        
        Returns
        -------
        str
            The path where results were saved.
        
        Raises
        ------
        RunnerError
            If saving fails.
        """
        path = Path(output_path)
        
        # Create parent directories if needed
        path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            if format == "json":
                with path.open("w", encoding="utf-8") as f:
                    json.dump(results, f, indent=2, default=str)
            elif format == "yaml":
                import yaml
                with path.open("w", encoding="utf-8") as f:
                    yaml.dump(results, f, default_flow_style=False)
            else:
                raise ValueError(f"Unsupported format: {format}")
            
            logger.info(f"Results saved to {path}")
            return str(path)
            
        except Exception as e:
            raise RunnerError(
                self.RUNNER_TYPE,
                f"Failed to save results to '{path}': {e}"
            ) from e
    
    def _create_output_dir(self, subdir: Optional[str] = None) -> Path:
        """Create output directory for this run.
        
        Uses high-precision timestamp with microseconds and auto-increment
        suffix to ensure uniqueness even under concurrent execution.
        
        Parameters
        ----------
        subdir : str, optional
            Subdirectory name. If not provided, uses timestamp with uniqueness.
        
        Returns
        -------
        Path
            Path to the created output directory.
        """
        base_dir = Path(self.output_dir)
        base_dir.mkdir(parents=True, exist_ok=True)
        
        if subdir is None:
            # Use microsecond precision for better uniqueness
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            base_subdir = f"{self.RUNNER_TYPE}_{timestamp}"
            
            # Ensure uniqueness with auto-increment suffix
            output_path = base_dir / base_subdir
            suffix = 0
            while output_path.exists():
                suffix += 1
                output_path = base_dir / f"{base_subdir}_{suffix}"
            
            output_path.mkdir(parents=True, exist_ok=False)
        else:
            output_path = base_dir / subdir
            output_path.mkdir(parents=True, exist_ok=True)
        
        logger.debug(f"Created output directory: {output_path}")
        return output_path
    
    def _create_run_result(
        self,
        status: RunStatus,
        metrics: Optional[Dict[str, Any]] = None,
        output_path: str = "",
        error_message: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        artifacts: Optional[Dict[str, str]] = None,
    ) -> RunResult:
        """Create a standardized RunResult.
        
        Helper method for creating RunResult with common defaults.
        
        Parameters
        ----------
        status : RunStatus
            The status of the run.
        metrics : Dict[str, Any], optional
            Run metrics.
        output_path : str, optional
            Path to output directory.
        error_message : str, optional
            Error message if failed.
        start_time : datetime, optional
            When the run started.
        end_time : datetime, optional
            When the run ended.
        artifacts : Dict[str, str], optional
            Paths to generated artifacts.
        
        Returns
        -------
        RunResult
            The created run result.
        """
        return RunResult(
            status=status,
            metrics=metrics or {},
            output_path=output_path,
            error_message=error_message,
            start_time=start_time,
            end_time=end_time,
            config=self.config,
            artifacts=artifacts or {},
        )
    
    def _log_run_start(self) -> datetime:
        """Log run start and return start time.
        
        Returns
        -------
        datetime
            The start time.
        """
        start_time = datetime.now()
        logger.info(
            f"Starting {self.RUNNER_TYPE} run at {start_time.isoformat()}"
        )
        return start_time
    
    def _log_run_end(
        self,
        start_time: datetime,
        status: RunStatus,
        error_message: Optional[str] = None,
    ) -> datetime:
        """Log run end and return end time.
        
        Parameters
        ----------
        start_time : datetime
            When the run started.
        status : RunStatus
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
        
        if status == RunStatus.SUCCESS:
            logger.info(
                f"Completed {self.RUNNER_TYPE} run in {duration:.2f}s"
            )
        elif status == RunStatus.FAILED:
            logger.error(
                f"Failed {self.RUNNER_TYPE} run after {duration:.2f}s: {error_message}"
            )
        else:
            logger.warning(
                f"Finished {self.RUNNER_TYPE} run with status {status.value} "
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
        RunnerError
            If validation fails.
        """
        try:
            return ConfigManager.validate_config(self.config, schema)
        except Exception as e:
            raise RunnerError(
                self.RUNNER_TYPE,
                f"Configuration validation failed: {e}"
            ) from e

