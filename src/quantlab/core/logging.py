"""
轻量级日志工具模块

提供简化的日志配置和输出功能，支持：
- 控制台输出（带颜色）
- 文件输出（可选）
- 不同日志级别
- 简单的配置接口

这是从 strategy_lab 提取的核心日志功能，去除了复杂的结构化日志等高级特性。
"""

import logging
import logging.handlers
import sys
import os
from pathlib import Path
from typing import Optional, Dict
from .paths import PathManager


__all__ = [
    'get_logger',
    'setup_logging',
    'LogConfig',
]


# 日志级别颜色映射（仅控制台使用）
COLORS = {
    'DEBUG': '\033[36m',      # 青色
    'INFO': '\033[32m',       # 绿色
    'WARNING': '\033[33m',    # 黄色
    'ERROR': '\033[31m',      # 红色
    'CRITICAL': '\033[35m',   # 紫色
    'RESET': '\033[0m',       # 重置
}


class ColoredFormatter(logging.Formatter):
    """带颜色的日志格式化器（仅用于控制台输出）"""
    
    def __init__(self, fmt: str = None, datefmt: str = None, use_colors: bool = True):
        super().__init__(fmt, datefmt)
        self.use_colors = use_colors and self._colors_supported()
    
    def _colors_supported(self) -> bool:
        """检查是否支持颜色输出"""
        # 检查是否在终端中运行
        if not hasattr(sys.stdout, 'isatty') or not sys.stdout.isatty():
            return False
        
        # Windows 系统需要启用 ANSI 颜色支持
        if sys.platform == 'win32':
            try:
                import ctypes
                kernel32 = ctypes.windll.kernel32
                kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
                return True
            except Exception:
                return False
        
        return True
    
    def format(self, record: logging.LogRecord) -> str:
        # 保存原始 levelname
        original_levelname = record.levelname
        
        if self.use_colors:
            color = COLORS.get(record.levelname, COLORS['RESET'])
            reset = COLORS['RESET']
            record.levelname = f"{color}{record.levelname}{reset}"
        
        result = super().format(record)
        
        # 恢复原始 levelname
        record.levelname = original_levelname
        
        return result


class LogConfig:
    """日志配置类
    
    提供简单的日志配置选项，支持控制台和文件输出。
    """
    
    def __init__(
        self,
        level: str = 'INFO',
        console_output: bool = True,
        file_output: bool = False,
        log_dir: Optional[str] = None,
        log_file: str = 'quantlab.log',
        format_str: Optional[str] = None,
        max_bytes: int = 10 * 1024 * 1024,  # 10MB
        backup_count: int = 3,
    ):
        """
        初始化日志配置
        
        Args:
            level: 日志级别 ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL')
            console_output: 是否输出到控制台
            file_output: 是否输出到文件
            log_dir: 日志目录，如果为 None 则使用项目 outputs 目录
            log_file: 日志文件名
            format_str: 自定义格式字符串
            max_bytes: 单个日志文件最大字节数（用于轮转）
            backup_count: 保留的日志文件数量
        """
        self.level = level.upper()
        self.console_output = console_output
        self.file_output = file_output
        self.log_dir = log_dir or str(PathManager.OUTPUTS_DIR / "logs")
        self.log_file = log_file
        self.format_str = format_str or '%(asctime)s | %(levelname)-8s | %(name)s | %(message)s'
        self.max_bytes = max_bytes
        self.backup_count = backup_count


# 全局配置和日志记录器缓存
_log_config: Optional[LogConfig] = None
_loggers: Dict[str, logging.Logger] = {}


def setup_logging(config: Optional[LogConfig] = None) -> None:
    """
    设置全局日志配置
    
    Args:
        config: 日志配置对象，如果为 None 则使用默认配置
        
    Example:
        >>> from quantlab.core.logging import setup_logging, LogConfig
        >>> 
        >>> # 使用默认配置
        >>> setup_logging()
        >>> 
        >>> # 自定义配置
        >>> config = LogConfig(
        ...     level='DEBUG',
        ...     console_output=True,
        ...     file_output=True,
        ...     log_dir='logs'
        ... )
        >>> setup_logging(config)
    """
    global _log_config
    _log_config = config or LogConfig()
    
    # 确保日志目录存在
    if _log_config.file_output:
        log_dir = Path(_log_config.log_dir)
        PathManager.ensure_dir(log_dir)
    
    # 配置根日志记录器
    root_logger = logging.getLogger('quantlab')
    root_logger.setLevel(getattr(logging, _log_config.level))
    
    # 清除现有处理器
    root_logger.handlers.clear()
    
    # 添加控制台处理器
    if _log_config.console_output:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(getattr(logging, _log_config.level))
        console_handler.setFormatter(ColoredFormatter(
            _log_config.format_str,
            datefmt='%Y-%m-%d %H:%M:%S'
        ))
        root_logger.addHandler(console_handler)
    
    # 添加文件处理器
    if _log_config.file_output:
        log_path = Path(_log_config.log_dir) / _log_config.log_file
        
        file_handler = logging.handlers.RotatingFileHandler(
            log_path,
            maxBytes=_log_config.max_bytes,
            backupCount=_log_config.backup_count,
            encoding='utf-8',
        )
        file_handler.setLevel(getattr(logging, _log_config.level))
        file_handler.setFormatter(logging.Formatter(
            _log_config.format_str,
            datefmt='%Y-%m-%d %H:%M:%S'
        ))
        root_logger.addHandler(file_handler)
    
    # 避免向上传播到根日志记录器
    root_logger.propagate = False


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """
    获取日志记录器
    
    Args:
        name: 日志记录器名称，如果为 None 则使用 'quantlab'
        
    Returns:
        logging.Logger: 配置好的日志记录器
        
    Example:
        >>> from quantlab.core.logging import get_logger
        >>> 
        >>> logger = get_logger('data')
        >>> logger.info('开始加载数据...')
        >>> logger.debug('调试信息: %s', debug_info)
    """
    if name:
        full_name = f'quantlab.{name}'
    else:
        full_name = 'quantlab'
    
    if full_name not in _loggers:
        # 确保全局配置已初始化
        if _log_config is None:
            setup_logging()
        
        _loggers[full_name] = logging.getLogger(full_name)
    
    return _loggers[full_name]


def log_execution_time(logger: Optional[logging.Logger] = None):
    """
    装饰器：记录函数执行时间
    
    Args:
        logger: 日志记录器，如果为 None 则使用默认记录器
        
    Example:
        >>> @log_execution_time()
        ... def expensive_function():
        ...     # 耗时操作
        ...     pass
    """
    import functools
    import time
    
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            _logger = logger or get_logger()
            start_time = time.time()
            
            _logger.debug(f"开始执行 {func.__name__}")
            
            try:
                result = func(*args, **kwargs)
                elapsed = time.time() - start_time
                _logger.info(f"{func.__name__} 执行完成，耗时 {elapsed:.2f}s")
                return result
            
            except Exception as e:
                elapsed = time.time() - start_time
                _logger.error(f"{func.__name__} 执行失败，耗时 {elapsed:.2f}s: {e}")
                raise
        
        return wrapper
    return decorator


# ============ 自动初始化 ============

# 检查环境变量并自动初始化默认配置
if _log_config is None:
    log_level = os.environ.get('QUANTLAB_LOG_LEVEL', 'INFO')
    console_output = os.environ.get('QUANTLAB_LOG_CONSOLE', 'true').lower() == 'true'
    file_output = os.environ.get('QUANTLAB_LOG_FILE', 'false').lower() == 'true'
    
    setup_logging(LogConfig(
        level=log_level,
        console_output=console_output,
        file_output=file_output,
    ))