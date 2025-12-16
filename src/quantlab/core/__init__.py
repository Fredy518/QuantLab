"""
QuantLab 核心基础设施模块

提供项目根目录定位、路径管理、日志、配置、运行元数据管理等基础功能。
这些是稳定内核的核心组件，变更频率低，跨项目复用。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .project_root import get_project_root, PROJECT_ROOT
from .paths import PathManager, DATA_DIR, OUTPUTS_DIR, RESEARCH_DIR
from .logging import get_logger, setup_logging, LogConfig
from .config import ConfigLoader, load_config, merge_configs, get_nested_value, set_nested_value
from .bootstrap import setup_import_path, is_import_path_setup, auto_setup_import_path
from .run_metadata import RunMetadata

# qlib_store 属于“派生存储/可选能力”，避免在导入 quantlab.core 时强依赖 pandas/数据库驱动。
if TYPE_CHECKING:
    from .qlib_store import (  # pragma: no cover
        QLIB_STORE_META_FILENAME,
        QlibStoreMeta,
        QlibStoreBuilder,
        latest_qlib_store_meta,
        resolve_qlib_store_dir,
        build_qlib_store,
        update_qlib_store,
    )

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
    "QLIB_STORE_META_FILENAME",
    "QlibStoreMeta",
    "QlibStoreBuilder",
    "latest_qlib_store_meta",
    "resolve_qlib_store_dir",
    "build_qlib_store",
    "update_qlib_store",
]


def __getattr__(name: str) -> Any:
    """懒加载可选能力，避免 core 的硬依赖膨胀。"""
    if name in {
        "QLIB_STORE_META_FILENAME",
        "QlibStoreMeta",
        "QlibStoreBuilder",
        "latest_qlib_store_meta",
        "resolve_qlib_store_dir",
        "build_qlib_store",
        "update_qlib_store",
    }:
        from . import qlib_store as _qs

        value = getattr(_qs, name)
        globals()[name] = value
        return value

    raise AttributeError(name)