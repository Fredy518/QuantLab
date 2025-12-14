"""
QuantLab 核心基础设施模块

提供项目根目录定位、路径管理、日志、配置、运行元数据管理等基础功能。
这些是稳定内核的核心组件，变更频率低，跨项目复用。
"""

from .project_root import get_project_root, PROJECT_ROOT
from .paths import PathManager, DATA_DIR, OUTPUTS_DIR, RESEARCH_DIR
from .logging import get_logger, setup_logging, LogConfig
from .config import ConfigLoader, load_config, merge_configs, get_nested_value, set_nested_value
from .bootstrap import setup_import_path, is_import_path_setup, auto_setup_import_path
from .run_metadata import RunMetadata

__all__ = [
    "get_project_root",
    "PROJECT_ROOT",
    "PathManager",
    "DATA_DIR",
    "OUTPUTS_DIR", 
    "RESEARCH_DIR",
    "get_logger",
    "setup_logging",
    "LogConfig",
    "ConfigLoader",
    "load_config",
    "merge_configs",
    "get_nested_value",
    "set_nested_value",
    "setup_import_path",
    "is_import_path_setup",
    "auto_setup_import_path",
    "RunMetadata",
]