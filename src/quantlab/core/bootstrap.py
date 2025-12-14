"""
src-layout 免安装导入支持模块

提供自动路径设置功能，使研究脚本和 Notebook 能够在不安装包的情况下导入 quantlab 模块。
这对于研究工作区中的快速试错和探索非常重要。

使用方式：
1. 在研究脚本或 Notebook 开头调用 setup_import_path()
2. 或者使用环境变量 PYTHONPATH=src
3. 或者使用 pip install -e . 进行开发安装

推荐在研究项目中使用方式 1，因为它最简单且不需要额外配置。
"""

import sys
from pathlib import Path
from typing import Optional
from .project_root import get_project_root


__all__ = [
    'setup_import_path',
    'is_import_path_setup',
    'get_src_path',
]


def get_src_path() -> Path:
    """
    获取 src 目录路径
    
    Returns:
        Path: src 目录的绝对路径
        
    Example:
        >>> src_path = get_src_path()
        >>> str(src_path)
        '.../QuantLab/src'
    """
    return get_project_root() / "src"


def is_import_path_setup() -> bool:
    """
    检查 src 目录是否已添加到 sys.path
    
    Returns:
        bool: 如果 src 目录在 sys.path 中则返回 True
        
    Example:
        >>> if not is_import_path_setup():
        ...     setup_import_path()
    """
    src_path = str(get_src_path())
    return src_path in sys.path


def setup_import_path(force: bool = False) -> bool:
    """
    设置导入路径，将 src 目录添加到 sys.path
    
    这使得可以直接导入 quantlab 模块而无需安装包。
    如果 src 目录已经在 sys.path 中，则不会重复添加。
    
    Args:
        force: 是否强制重新添加路径（即使已存在）
        
    Returns:
        bool: 如果成功添加或路径已存在则返回 True
        
    Raises:
        RuntimeError: 如果无法找到项目根目录或 src 目录不存在
        
    Example:
        >>> # 在研究脚本开头使用
        >>> from quantlab.core.bootstrap import setup_import_path
        >>> setup_import_path()
        >>> 
        >>> # 现在可以导入 quantlab 模块
        >>> from quantlab.core import PathManager
        >>> from quantlab.data import FeatureLoader
    """
    try:
        src_path = get_src_path()
    except RuntimeError as e:
        raise RuntimeError(f"无法设置导入路径: {e}")
    
    if not src_path.exists():
        raise RuntimeError(f"src 目录不存在: {src_path}")
    
    src_path_str = str(src_path)
    
    # 检查是否已经添加
    if not force and src_path_str in sys.path:
        return True
    
    # 添加到 sys.path 的开头，确保优先级
    if src_path_str in sys.path:
        sys.path.remove(src_path_str)
    
    sys.path.insert(0, src_path_str)
    
    return True


def auto_setup_import_path() -> bool:
    """
    自动设置导入路径（如果尚未设置）
    
    这是一个便捷函数，会自动检查并设置导入路径。
    适合在模块导入时自动调用。
    
    Returns:
        bool: 设置是否成功
        
    Example:
        >>> # 在模块顶部自动设置
        >>> from quantlab.core.bootstrap import auto_setup_import_path
        >>> auto_setup_import_path()
    """
    if is_import_path_setup():
        return True
    
    try:
        return setup_import_path()
    except RuntimeError:
        # 静默失败，可能在已安装的环境中运行
        return False


def create_bootstrap_snippet() -> str:
    """
    创建用于研究脚本的 bootstrap 代码片段
    
    Returns:
        str: 可以复制粘贴到研究脚本中的代码
        
    Example:
        >>> snippet = create_bootstrap_snippet()
        >>> print(snippet)
        # QuantLab Bootstrap - 添加到研究脚本开头
        import sys
        from pathlib import Path
        ...
    """
    return '''# QuantLab Bootstrap - 添加到研究脚本开头
import sys
from pathlib import Path

# 自动添加 src 目录到 Python 路径
project_root = Path(__file__).resolve()
for _ in range(10):  # 最多向上查找 10 层
    if (project_root / ".git").exists() or (project_root / "pyproject.toml").exists():
        src_path = project_root / "src"
        if src_path.exists() and str(src_path) not in sys.path:
            sys.path.insert(0, str(src_path))
        break
    if project_root.parent == project_root:
        break
    project_root = project_root.parent

# 现在可以导入 quantlab 模块
from quantlab.core import PathManager, get_logger
'''


def create_notebook_bootstrap() -> str:
    """
    创建用于 Jupyter Notebook 的 bootstrap 代码
    
    Returns:
        str: 适合在 Notebook 中使用的代码
        
    Example:
        >>> code = create_notebook_bootstrap()
        >>> # 在 Notebook 第一个 cell 中运行这段代码
    """
    return '''# QuantLab Notebook Bootstrap
# 在 Notebook 第一个 cell 中运行此代码

import sys
from pathlib import Path

def setup_quantlab_imports():
    """设置 QuantLab 导入路径"""
    # 从当前工作目录开始查找项目根
    current = Path.cwd()
    
    for _ in range(10):
        if (current / ".git").exists() or (current / "pyproject.toml").exists():
            src_path = current / "src"
            if src_path.exists():
                src_str = str(src_path)
                if src_str not in sys.path:
                    sys.path.insert(0, src_str)
                    print(f"✓ 已添加到 Python 路径: {src_path}")
                    return True
                else:
                    print(f"✓ Python 路径已包含: {src_path}")
                    return True
        if current.parent == current:
            break
        current = current.parent
    
    print("✗ 未找到 QuantLab 项目根目录")
    return False

# 执行设置
if setup_quantlab_imports():
    print("✓ QuantLab 导入设置完成")
    
    # 测试导入
    try:
        from quantlab.core import PathManager
        print("✓ 可以导入 quantlab.core")
    except ImportError as e:
        print(f"✗ 导入测试失败: {e}")
else:
    print("✗ QuantLab 导入设置失败")
'''


def print_usage_guide():
    """
    打印使用指南
    
    显示如何在不同场景中使用 bootstrap 功能。
    """
    print("""
QuantLab Bootstrap 使用指南
==========================

1. 研究脚本中使用：
   在 Python 脚本开头添加：
   
   from quantlab.core.bootstrap import setup_import_path
   setup_import_path()
   
   # 现在可以导入 quantlab 模块
   from quantlab.core import PathManager

2. Jupyter Notebook 中使用：
   在第一个 cell 中运行：
   
   from quantlab.core.bootstrap import create_notebook_bootstrap
   exec(create_notebook_bootstrap())

3. 备选方案：
   
   方案 A - 环境变量：
   set PYTHONPATH=%cd%\\src  # Windows
   export PYTHONPATH=$PWD/src  # Linux/Mac
   
   方案 B - 开发安装：
   pip install -e .

4. 检查设置：
   
   from quantlab.core.bootstrap import is_import_path_setup
   print("导入路径已设置:", is_import_path_setup())

注意：推荐在研究项目中使用方案 1，因为它最简单且无需额外配置。
""")


# 自动设置（可选）
# 如果环境变量 QUANTLAB_AUTO_BOOTSTRAP=true，则自动设置导入路径
import os
if os.environ.get('QUANTLAB_AUTO_BOOTSTRAP', '').lower() == 'true':
    auto_setup_import_path()