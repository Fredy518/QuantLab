# -*- coding: utf-8 -*-
"""
Runner Factory - 运行器工厂

为 strategy_lab_hky 提供工厂模式来创建不同类型的运行器。
这确保了所有模块中运行器创建的一致性。

需求: 6.1, 6.3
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
    """运行器创建失败时抛出的异常。
    
    属性
    ----------
    runner_type : str
        创建失败的运行器类型。
    reason : str
        失败的原因。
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
    """运行器创建工厂。
    
    为创建不同类型的运行器提供统一接口。
    使用注册模式来允许扩展性。
    
    支持的运行器类型:
    - 'single': 单策略运行器
    - 'batch': 批量策略运行器
    - 'robustness': 稳健性测试运行器
    - 'multi_index_timing': 多指数择时运行器
    - 'factor_combination': 因子组合运行器
    - 'comparison': 实验比较运行器
    
    示例
    --------
    >>> config = {'output_dir': 'outputs/', 'strategy_type': 'erp'}
    >>> runner = RunnerFactory.create_runner('single', config)
    >>> result = runner.run()
    
    >>> # 注册自定义运行器
    >>> RunnerFactory.register('custom', CustomRunner)
    >>> runner = RunnerFactory.create_runner('custom', config)
    """
    
    # Registry of runner classes
    _runners: Dict[str, Type[BaseRunner]] = {}
    
    @classmethod
    def register(cls, runner_type: str, runner_class: Type[BaseRunner]) -> None:
        """注册一个运行器类。
        
        参数
        ----------
        runner_type : str
            运行器类型标识符（例如 'single', 'batch'）。
        runner_class : Type[BaseRunner]
            要注册的运行器类。
        
        异常
        ------
        TypeError
            如果 runner_class 不是 BaseRunner 的子类。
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
        """注销一个运行器类。
        
        参数
        ----------
        runner_type : str
            要注销的运行器类型标识符。
        
        返回值
        -------
        bool
            如果运行器被注销返回 True，如果未注册返回 False。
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
        """创建指定类型的运行器。
        
        参数
        ----------
        runner_type : str
            运行器类型标识符。
        config : Union[str, dict]
            运行器的配置。可以是:
            - str: 配置文件的路径
            - dict: 已解析的配置字典
        
        返回值
        -------
        BaseRunner
            创建的运行器实例。
        
        异常
        ------
        RunnerCreationError
            如果运行器类型不支持或创建失败。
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
