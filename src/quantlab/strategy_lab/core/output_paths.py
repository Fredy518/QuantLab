"""
Output path resolution module.

This module provides utilities for managing output paths in a unified way,
supporting experiments, models, and test outputs.

Public API:
- OutputType: Enum for output types (EXPERIMENTS, MODELS, TESTS)
- OutputPathResolver: Class for resolving and managing output paths
- OutputPath: Dataclass for output path representation with serialization

Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7
"""

from pathlib import Path
from datetime import datetime
from enum import Enum
from dataclasses import dataclass
from typing import Union, Optional, Dict, Any


from quantlab.core.paths import PathManager


class OutputType(Enum):
    """
    Enumeration of output types.
    
    - EXPERIMENTS: Experiment results (outputs/experiments/)
    - MODELS: ML models (outputs/models/)
    - TESTS: Test outputs (outputs/tests/)
    """
    EXPERIMENTS = "experiments"
    MODELS = "models"
    TESTS = "tests"


class OutputPathResolver:
    """
    Unified output path resolver.
    
    Provides methods to resolve output paths based on type,
    generate timestamped paths, and ensure directories exist.
    
    Example:
        >>> path = OutputPathResolver.get_base_path(OutputType.EXPERIMENTS)
        >>> path.name
        'experiments'
        >>> path = OutputPathResolver.get_base_path("models")
        >>> path.name
        'models'
    """
    
    OUTPUTS_BASE = PathManager.OUTPUTS_DIR
    
    _TYPE_PATHS: Dict[OutputType, Path] = {
        OutputType.EXPERIMENTS: PathManager.EXPERIMENTS_OUTPUTS,
        OutputType.MODELS: PathManager.MODELS_OUTPUTS,
        OutputType.TESTS: PathManager.OUTPUTS_DIR / "tests",
    }
    
    @classmethod
    def get_base_path(cls, output_type: Union[OutputType, str]) -> Path:
        """
        Get the base output path for a given output type.
        
        Args:
            output_type: OutputType enum or its string value 
                        ("experiments", "models", "tests")
        
        Returns:
            Path: The corresponding output directory path.
        
        Raises:
            ValueError: If output_type is invalid.
        
        Example:
            >>> OutputPathResolver.get_base_path(OutputType.EXPERIMENTS)
            PosixPath('.../outputs/experiments')
            >>> OutputPathResolver.get_base_path("models")
            PosixPath('.../outputs/models')
        """
        # Convert string to OutputType enum
        if isinstance(output_type, str):
            try:
                output_type = OutputType(output_type)
            except ValueError:
                valid_types = [t.value for t in OutputType]
                raise ValueError(
                    f"Invalid output type: '{output_type}'. "
                    f"Valid types: {valid_types}"
                )
        
        # Validate enum type
        if output_type not in cls._TYPE_PATHS:
            valid_types = [t.value for t in OutputType]
            raise ValueError(
                f"Invalid output type: {output_type}. "
                f"Valid types: {valid_types}"
            )
        
        return cls._TYPE_PATHS[output_type]
    
    @classmethod
    def get_timestamped_path(
        cls,
        output_type: Union[OutputType, str],
        prefix: str = "",
        timestamp: Optional[datetime] = None
    ) -> Path:
        """
        Generate a timestamped output path.
        
        Args:
            output_type: Output type (enum or string).
            prefix: Optional prefix for the path name.
            timestamp: Specific timestamp to use (defaults to current time).
        
        Returns:
            Path: A path with format: base_path/{prefix_}YYYYMMDD_HHMMSS
        
        Example:
            >>> path = OutputPathResolver.get_timestamped_path(
            ...     OutputType.EXPERIMENTS, 
            ...     prefix="batch",
            ...     timestamp=datetime(2025, 12, 10, 14, 30, 52)
            ... )
            >>> path.name
            'batch_20251210_143052'
        """
        base = cls.get_base_path(output_type)
        ts = timestamp or datetime.now()
        ts_str = ts.strftime("%Y%m%d_%H%M%S")
        name = f"{prefix}_{ts_str}" if prefix else ts_str
        return base / name
    
    @classmethod
    def ensure_directory(cls, path: Path) -> Path:
        """
        Ensure a directory exists, creating it if necessary.
        
        Args:
            path: The directory path to ensure exists.
        
        Returns:
            Path: The same path (for chaining).
        """
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    @classmethod
    def serialize(cls, path: Path) -> str:
        """
        Serialize a path to a string representation.
        
        Args:
            path: The path to serialize.
        
        Returns:
            str: The absolute path as a string.
        """
        return str(path.resolve())
    
    @classmethod
    def deserialize(cls, path_str: str) -> Path:
        """
        Deserialize a string to a Path object.
        
        Args:
            path_str: The string representation of a path.
        
        Returns:
            Path: The reconstructed Path object.
        """
        return Path(path_str)


@dataclass
class OutputPath:
    """
    Output path data model with serialization support.
    
    Represents an output path with its type, timestamp, and optional prefix.
    Supports serialization/deserialization for persistence.
    
    Attributes:
        base_type: The output type ("experiments", "models", "tests").
        timestamp: The timestamp for the output.
        prefix: Optional prefix for the path name.
    
    Example:
        >>> from datetime import datetime
        >>> op = OutputPath(
        ...     base_type="experiments",
        ...     timestamp=datetime(2025, 12, 10, 14, 30, 52),
        ...     prefix="batch"
        ... )
        >>> op.path.name
        'batch_20251210_143052'
        >>> serialized = op.serialize()
        >>> restored = OutputPath.deserialize(serialized)
        >>> restored.base_type == op.base_type
        True
    """
    base_type: str  # "experiments" | "models" | "tests"
    timestamp: datetime
    prefix: Optional[str] = None
    
    @property
    def path(self) -> Path:
        """
        Generate the full path for this output.
        
        Returns:
            Path: The complete output path.
        """
        base = OutputPathResolver.get_base_path(OutputType(self.base_type))
        ts_str = self.timestamp.strftime("%Y%m%d_%H%M%S")
        name = f"{self.prefix}_{ts_str}" if self.prefix else ts_str
        return base / name
    
    def serialize(self) -> Dict[str, Any]:
        """
        Serialize this OutputPath to a dictionary.
        
        Returns:
            dict: A dictionary representation suitable for JSON serialization.
        """
        return {
            "base_type": self.base_type,
            "timestamp": self.timestamp.isoformat(),
            "prefix": self.prefix,
        }
    
    @classmethod
    def deserialize(cls, data: Dict[str, Any]) -> "OutputPath":
        """
        Deserialize a dictionary to an OutputPath instance.
        
        Args:
            data: A dictionary with base_type, timestamp, and optional prefix.
        
        Returns:
            OutputPath: The reconstructed OutputPath instance.
        """
        return cls(
            base_type=data["base_type"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            prefix=data.get("prefix"),
        )


__all__ = [
    "OutputType",
    "OutputPathResolver",
    "OutputPath",
]
