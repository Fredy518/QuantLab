"""
项目根目录定位模块

提供项目根目录检测功能，确保在不同执行上下文中都能正确解析相对路径。
这是稳定内核的基础组件，避免对可选工具箱的反向依赖。

公共 API:
- get_project_root(): 检测项目根目录的函数
- PROJECT_ROOT: 缓存的项目根目录路径常量
"""

from pathlib import Path
from functools import lru_cache


@lru_cache(maxsize=1)
def get_project_root() -> Path:
    """
    获取项目根目录
    
    定位策略：
    1. 从当前文件位置向上查找，直到找到项目根标识符
    2. 项目根标识符：.git 目录或 pyproject.toml 文件
    3. 支持从任意子目录调用（研究脚本、Notebook 等）
    4. 支持 src-layout 结构的免安装导入
    
    Returns:
        Path: 项目根目录的绝对路径
        
    Raises:
        RuntimeError: 如果无法找到项目根目录
        
    Example:
        >>> root = get_project_root()
        >>> (root / "data").exists()
        True
        >>> (root / "src" / "quantlab").exists()
        True
    """
    current = Path(__file__).resolve().parent
    
    # 向上搜索项目根标识符，最多搜索 10 层
    for _ in range(10):
        if (current / ".git").exists() or (current / "pyproject.toml").exists():
            return current
        if current.parent == current:  # 已到达文件系统根目录
            break
        current = current.parent
    
    # 如果找不到标识符，抛出异常而不是使用回退策略
    # 这样可以避免在错误环境中静默失败
    raise RuntimeError(
        "无法找到项目根目录 (未找到 .git 或 pyproject.toml)。"
        "请确保在 QuantLab 项目目录中运行。"
    )


# 导出缓存的项目根目录常量
PROJECT_ROOT = get_project_root()


__all__ = [
    "get_project_root", 
    "PROJECT_ROOT",
]