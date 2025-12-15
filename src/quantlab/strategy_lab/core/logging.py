# -*- coding: utf-8 -*-
"""
日志系统

提供统一的日志管理，支持：
- 控制台输出（彩色）
- 文件输出（自动轮转）
- 结构化日志
- 不同模块独立配置
"""

import logging
import logging.handlers
import sys
import os
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any
import json


__all__ = [
    'get_logger',
    'setup_logging',
    'LogConfig',
    'StructuredFormatter',
]


# 日志级别颜色（仅控制台）
COLORS = {
    'DEBUG': '\033[36m',      # Cyan
    'INFO': '\033[32m',       # Green
    'WARNING': '\033[33m',    # Yellow
    'ERROR': '\033[31m',      # Red
    'CRITICAL': '\033[35m',   # Magenta
    'RESET': '\033[0m',       # Reset
}


class ColoredFormatter(logging.Formatter):
    """带颜色的日志格式化器（仅用于控制台）"""
    
    def __init__(self, fmt: str = None, datefmt: str = None, use_colors: bool = True):
        super().__init__(fmt, datefmt)
        self.use_colors = use_colors and sys.platform != 'win32'  # Windows 需要特殊处理
        
        # Windows 启用 ANSI 颜色支持
        if use_colors and sys.platform == 'win32':
            try:
                import ctypes
                kernel32 = ctypes.windll.kernel32
                kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
                self.use_colors = True
            except Exception:
                self.use_colors = False
    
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


class StructuredFormatter(logging.Formatter):
    """结构化日志格式化器（JSON 格式）"""
    
    def __init__(self, extra_fields: Dict[str, Any] = None):
        super().__init__()
        self.extra_fields = extra_fields or {}
    
    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno,
        }
        
        # 添加额外字段
        log_data.update(self.extra_fields)
        
        # 添加异常信息
        if record.exc_info:
            log_data['exception'] = self.formatException(record.exc_info)
        
        # 添加自定义字段
        if hasattr(record, 'extra_data'):
            log_data['data'] = record.extra_data
        
        return json.dumps(log_data, ensure_ascii=False)


class LogConfig:
    """日志配置"""
    
    def __init__(
        self,
        level: str = 'INFO',
        log_dir: str = 'logs',
        log_file: str = 'strategy_lab.log',
        console_output: bool = True,
        file_output: bool = True,
        structured: bool = False,
        max_bytes: int = 10 * 1024 * 1024,  # 10MB
        backup_count: int = 5,
        format_str: str = None,
    ):
        """
        Parameters
        ----------
        level : str
            日志级别 ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL')
        log_dir : str
            日志目录
        log_file : str
            日志文件名
        console_output : bool
            是否输出到控制台
        file_output : bool
            是否输出到文件
        structured : bool
            是否使用结构化（JSON）格式
        max_bytes : int
            单个日志文件最大字节数
        backup_count : int
            保留的日志文件数量
        format_str : str, optional
            自定义格式字符串
        """
        self.level = level.upper()
        self.log_dir = log_dir
        self.log_file = log_file
        self.console_output = console_output
        self.file_output = file_output
        self.structured = structured
        self.max_bytes = max_bytes
        self.backup_count = backup_count
        self.format_str = format_str or '%(asctime)s | %(levelname)-8s | %(name)s | %(message)s'


# 全局日志配置
_log_config: Optional[LogConfig] = None
_loggers: Dict[str, logging.Logger] = {}


def setup_logging(config: LogConfig = None) -> None:
    """设置全局日志配置
    
    Parameters
    ----------
    config : LogConfig, optional
        日志配置，如果为 None 则使用默认配置
    
    Examples
    --------
    >>> from quantlab.strategy_lab.core.logging import setup_logging, LogConfig
    >>> 
    >>> # 使用默认配置
    >>> setup_logging()
    >>> 
    >>> # 自定义配置
    >>> config = LogConfig(
    ...     level='DEBUG',
    ...     log_dir='logs',
    ...     console_output=True,
    ...     file_output=True,
    ... )
    >>> setup_logging(config)
    """
    global _log_config
    _log_config = config or LogConfig()
    
    # 确保日志目录存在
    if _log_config.file_output:
        log_dir = Path(_log_config.log_dir)
        log_dir.mkdir(parents=True, exist_ok=True)
    
    # 配置根日志记录器（统一命名空间）
    root_logger = logging.getLogger('quantlab.strategy_lab')
    root_logger.setLevel(getattr(logging, _log_config.level))
    
    # 清除现有处理器
    root_logger.handlers.clear()
    
    # 添加控制台处理器
    if _log_config.console_output:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(getattr(logging, _log_config.level))
        
        if _log_config.structured:
            console_handler.setFormatter(StructuredFormatter())
        else:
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
        
        if _log_config.structured:
            file_handler.setFormatter(StructuredFormatter())
        else:
            file_handler.setFormatter(logging.Formatter(
                _log_config.format_str,
                datefmt='%Y-%m-%d %H:%M:%S'
            ))
        
        root_logger.addHandler(file_handler)
    
    # 避免向上传播
    root_logger.propagate = False


def get_logger(name: str = None) -> logging.Logger:
    """获取日志记录器
    
    Parameters
    ----------
    name : str, optional
        日志记录器名称，如果为 None 则使用 'quantlab.strategy_lab'
    
    Returns
    -------
    logging.Logger
    
    Examples
    --------
    >>> from quantlab.strategy_lab.core.logging import get_logger
    >>> 
    >>> logger = get_logger('optimizer')
    >>> logger.info('Starting optimization...')
    >>> logger.debug('Parameters: %s', params)
    """
    if name:
        full_name = f'quantlab.strategy_lab.{name}'
    else:
        full_name = 'quantlab.strategy_lab'
    
    if full_name not in _loggers:
        # 确保全局配置已初始化
        if _log_config is None:
            setup_logging()
        
        _loggers[full_name] = logging.getLogger(full_name)
    
    return _loggers[full_name]


class LoggerAdapter(logging.LoggerAdapter):
    """日志适配器，支持添加额外上下文"""
    
    def __init__(self, logger: logging.Logger, extra: Dict[str, Any] = None):
        super().__init__(logger, extra or {})
    
    def process(self, msg, kwargs):
        # 合并额外数据
        extra = kwargs.get('extra', {})
        extra.update(self.extra)
        kwargs['extra'] = extra
        return msg, kwargs


def get_logger_with_context(name: str, **context) -> LoggerAdapter:
    """获取带上下文的日志记录器
    
    Parameters
    ----------
    name : str
        日志记录器名称
    **context
        额外的上下文信息
    
    Returns
    -------
    LoggerAdapter
    
    Examples
    --------
    >>> logger = get_logger_with_context('backtest', strategy='ERP', ts_code='000300.SH')
    >>> logger.info('Backtest started')  # 自动附带 strategy 和 ts_code 信息
    """
    base_logger = get_logger(name)
    return LoggerAdapter(base_logger, context)


# ============ 便捷函数 ============

def log_execution_time(logger: logging.Logger = None):
    """装饰器：记录函数执行时间
    
    Examples
    --------
    >>> @log_execution_time()
    ... def my_function():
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


def log_function_call(logger: logging.Logger = None, level: int = logging.DEBUG):
    """装饰器：记录函数调用信息
    
    Examples
    --------
    >>> @log_function_call()
    ... def my_function(a, b):
    ...     return a + b
    """
    import functools
    
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            _logger = logger or get_logger()
            
            # 记录调用信息
            args_repr = [repr(a) for a in args[:3]]  # 最多显示3个参数
            kwargs_repr = [f"{k}={v!r}" for k, v in list(kwargs.items())[:3]]
            signature = ", ".join(args_repr + kwargs_repr)
            
            _logger.log(level, f"调用 {func.__name__}({signature})")
            
            return func(*args, **kwargs)
        
        return wrapper
    return decorator


# ============ 初始化 ============

# 自动初始化（使用默认配置）
if _log_config is None:
    # 检查环境变量
    log_level = os.environ.get('STRATEGY_LAB_LOG_LEVEL', 'INFO')
    log_dir = os.environ.get('STRATEGY_LAB_LOG_DIR', 'logs')
    
    setup_logging(LogConfig(
        level=log_level,
        log_dir=log_dir,
        console_output=True,
        file_output=False,  # 默认不输出到文件
    ))
