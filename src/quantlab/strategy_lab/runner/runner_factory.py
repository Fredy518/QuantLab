# -*- coding: utf-8 -*-
"""
Runner Factory for strategy_lab_hky.

Provides a factory pattern for creating runners of different types.
This ensures consistent runner creation across all modules.

Requirements: 6.1, 6.3
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Type, Union

from .base_runner import BaseRunner, RunResult, RunStatus, RunnerError
from ..core.logging import get_logger

logger = get_logger('runner.runner_factory')


__all__ = [
    "RunnerFactory",
    "RunnerCreationError",
]


class RunnerCreationError(RunnerError):
    """Raised when runner creation fails.
    
    Attributes
    ----------
    runner_type : str
        The type of runner that failed to create.
    reason : str
        The reason for the failure.
    """
    
    def __init__(
        self,
        runner_type: str,
        reason: str,
        message: Optional[str] = None,
    ):
        if message is None:
            message = f"Failed to create runner '{runner_type}': {reason}"
        super().__init__(runner_type, reason, message)


class RunnerFactory:
    """Factory for creating runners.
    
    Provides a unified interface for creating runners of different types.
    Uses a registration pattern to allow extensibility.
    
    Supported runner types:
    - 'single': Single strategy runner
    - 'batch': Batch strategy runner
    - 'robustness': Robustness testing runner
    - 'multi_index_timing': Multi-index timing runner
    - 'factor_combination': Factor combination runner
    - 'comparison': Experiment comparison runner
    
    Examples
    --------
    >>> config = {'output_dir': 'outputs/', 'strategy_type': 'erp'}
    >>> runner = RunnerFactory.create_runner('single', config)
    >>> result = runner.run()
    
    >>> # Register a custom runner
    >>> RunnerFactory.register('custom', CustomRunner)
    >>> runner = RunnerFactory.create_runner('custom', config)
    """
    
    # Registry of runner classes
    _runners: Dict[str, Type[BaseRunner]] = {}
    
    @classmethod
    def register(cls, runner_type: str, runner_class: Type[BaseRunner]) -> None:
        """Register a runner class.
        
        Parameters
        ----------
        runner_type : str
            The runner type identifier (e.g., 'single', 'batch').
        runner_class : Type[BaseRunner]
            The runner class to register.
        
        Raises
        ------
        TypeError
            If runner_class is not a subclass of BaseRunner.
        """
        if not issubclass(runner_class, BaseRunner):
            raise TypeError(
                f"runner_class must be a subclass of BaseRunner, "
                f"got {runner_class}"
            )
        cls._runners[runner_type] = runner_class
        logger.debug(f"Registered runner: {runner_type} -> {runner_class.__name__}")
    
    @classmethod
    def unregister(cls, runner_type: str) -> bool:
        """Unregister a runner class.
        
        Parameters
        ----------
        runner_type : str
            The runner type identifier to unregister.
        
        Returns
        -------
        bool
            True if the runner was unregistered, False if it wasn't registered.
        """
        if runner_type in cls._runners:
            del cls._runners[runner_type]
            logger.debug(f"Unregistered runner: {runner_type}")
            return True
        return False
    
    @classmethod
    def create_runner(
        cls,
        runner_type: str,
        config: Union[str, dict],
    ) -> BaseRunner:
        """Create a runner of the specified type.
        
        Parameters
        ----------
        runner_type : str
            The runner type identifier.
        config : Union[str, dict]
            Configuration for the runner. Can be:
            - str: Path to a configuration file
            - dict: Already parsed configuration dictionary
        
        Returns
        -------
        BaseRunner
            The created runner instance.
        
        Raises
        ------
        RunnerCreationError
            If the runner type is not supported or creation fails.
        """
        if runner_type not in cls._runners:
            supported = list(cls._runners.keys())
            raise RunnerCreationError(
                runner_type,
                f"Unsupported runner type. Supported types: {supported}"
            )
        
        runner_class = cls._runners[runner_type]
        
        try:
            runner = runner_class(config)
            logger.info(f"Created runner: {runner_type}")
            return runner
        except Exception as e:
            raise RunnerCreationError(runner_type, str(e)) from e
    
    @classmethod
    def get_supported_types(cls) -> List[str]:
        """Get list of supported runner types.
        
        Returns
        -------
        List[str]
            List of supported runner type identifiers.
        """
        return list(cls._runners.keys())
    
    @classmethod
    def is_supported(cls, runner_type: str) -> bool:
        """Check if a runner type is supported.
        
        Parameters
        ----------
        runner_type : str
            The runner type identifier.
        
        Returns
        -------
        bool
            True if the runner type is supported.
        """
        return runner_type in cls._runners
    
    @classmethod
    def get_runner_class(cls, runner_type: str) -> Optional[Type[BaseRunner]]:
        """Get the runner class for a given type.
        
        Parameters
        ----------
        runner_type : str
            The runner type identifier.
        
        Returns
        -------
        Optional[Type[BaseRunner]]
            The runner class, or None if not registered.
        """
        return cls._runners.get(runner_type)
    
    @classmethod
    def clear_registry(cls) -> None:
        """Clear all registered runners.
        
        This is mainly useful for testing.
        """
        cls._runners.clear()
        logger.debug("Cleared runner registry")


# =============================================================================
# Register default runners (lazy registration)
# =============================================================================

# Runner type -> module path, class name
_DEFAULT_RUNNERS = {
    'single': ('.run_single', 'SingleRunner'),
    'batch': ('.run_batch', 'BatchRunner'),
    'robustness': ('.run_robustness', 'RobustnessRunner'),
    'multi_index_timing': ('.run_multi_index_timing', 'MultiIndexTimingRunner'),
    'factor_combination': ('.run_factor_combination', 'FactorCombinationRunner'),
    'comparison': ('.run_comparison', 'ComparisonRunner'),
}

_runners_registered = False


def _register_default_runners():
    """Register all default runners with lazy loading.
    
    Each runner is imported only when first accessed, preventing
    import failures from blocking the entire factory.
    """
    global _runners_registered
    if _runners_registered:
        return
    
    for runner_type, (module_path, class_name) in _DEFAULT_RUNNERS.items():
        try:
            import importlib
            module = importlib.import_module(module_path, package='quantlab.strategy_lab.runner')
            runner_class = getattr(module, class_name)
            RunnerFactory.register(runner_type, runner_class)
        except ImportError as e:
            logger.warning(f"Failed to register runner '{runner_type}': {e}")
        except Exception as e:
            logger.warning(f"Unexpected error registering runner '{runner_type}': {e}")
    
    _runners_registered = True


# Register runners at import time (with error tolerance)
_register_default_runners()
