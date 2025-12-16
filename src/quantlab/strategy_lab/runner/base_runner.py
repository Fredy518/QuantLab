# -*- coding: utf-8 -*-
"""
基础运行器 - Base Runner

为 strategy_lab_hky 提供统一的实验运行接口。
所有具体运行器（SingleRunner、BatchRunner 等）应继承自 BaseRunner。

需求: 6.1, 6.2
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
    """运行器相关错误的基础异常类。
    
    属性
    ----------
    runner_type : str
        引发错误的运行器类型。
    reason : str
        错误的原因。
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
    """运行状态枚举类。
    
    属性
    ----------
    SUCCESS : str
        运行成功完成。
    FAILED : str
        运行失败并出现错误。
    PARTIAL : str
        运行部分完成（某些任务成功，某些失败）。
    CANCELLED : str
        运行被用户取消。
    RUNNING : str
        运行正在进行中。
    PENDING : str
        运行等待中（尚未开始）。
    """
    SUCCESS = "success"
    FAILED = "failed"
    PARTIAL = "partial"
    CANCELLED = "cancelled"
    RUNNING = "running"
    PENDING = "pending"


@dataclass
class RunResult:
    """标准化的运行结果容器。
    
    本数据类为所有运行器实现提供统一的结构来存储运行结果。
    
    属性
    ----------
    status : RunStatus
        运行的状态。
    metrics : Dict[str, Any]
        运行指标（例如性能指标、计时）。
    output_path : str
        输出目录或文件的路径。
    error_message : Optional[str]
        运行失败时的错误消息。
    start_time : Optional[datetime]
        运行开始的时间。
    end_time : Optional[datetime]
        运行结束的时间。
    config : Dict[str, Any]
        用于运行的配置。
    artifacts : Dict[str, str]
        生成的工件的路径（模型、报告等）。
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
        """获取运行的持续时间（秒）。"""
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return None
    
    @property
    def is_success(self) -> bool:
        """检查运行是否成功。"""
        return self.status == RunStatus.SUCCESS
    
    @property
    def is_failed(self) -> bool:
        """检查运行是否失败。"""
        return self.status == RunStatus.FAILED
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典用于序列化。"""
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
        """从字典创建 RunResult。"""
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
    """所有运行器的抽象基类。
    
    为运行实验、保存结果和管理配置提供统一接口。
    所有具体运行器应继承此类并实现抽象方法。
    
    运行器遵循模板方法模式，其中基类定义整体运行流程，
    子类实现具体的执行逻辑。
    
    参数
    ----------
    config : Union[str, dict]
        运行器的配置。可以是：
        - str：配置文件的路径（YAML 或 Python）
        - dict：已解析的配置字典
    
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

