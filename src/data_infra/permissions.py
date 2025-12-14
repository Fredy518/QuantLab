"""
数据访问权限管理

明确 data/ 目录的访问权限规则：
- 默认仅 data_infra 可写入 data/
- 研究代码只读消费 data/
- 提供权限检查和警告机制

权限规则：
- 白名单模块（data_infra 及其子模块）可以写入 data/
- 其他模块只能读取 data/
- 自动检测调用者模块，无需手动指定
"""

import logging
import os
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class DataAccessPermissionManager:
    """数据访问权限管理器
    
    负责检查和强制执行 data/ 目录的访问权限规则。
    使用栈检查自动检测调用者模块，支持权限检查、断言和警告。
    """
    
    # 允许写入 data/ 的模块白名单
    WRITE_ALLOWED_MODULES = {
        "data_infra",
        "data_infra.materialization",
        "data_infra.pipeline",
    }
    
    def __init__(self, data_dir: Path = Path("data")):
        """初始化权限管理器
        
        参数
        ----
        data_dir : Path
            data/ 目录路径，默认为 "data"
        """
        self.data_dir = Path(data_dir)
    
    @staticmethod
    def get_caller_module() -> Optional[str]:
        """获取调用者的模块名
        
        通过检查调用栈，找到第一个不在本模块的调用者模块。
        
        返回
        ----
        str or None
            调用者模块名，如果无法确定则返回 None
        """
        import inspect
        
        frame = inspect.currentframe()
        try:
            # 向上遍历调用栈，找到第一个不在本模块的调用者
            while frame:
                module_name = frame.f_globals.get("__name__", "")
                if module_name and not module_name.startswith("data_infra.permissions"):
                    return module_name
                frame = frame.f_back
        finally:
            del frame
        
        return None
    
    def check_write_permission(self, caller_module: Optional[str] = None) -> bool:
        """检查是否有写入权限
        
        参数
        ----
        caller_module : str, optional
            调用者模块名，如果为 None 则自动检测
        
        返回
        ----
        bool
            是否有写入权限
        """
        if caller_module is None:
            caller_module = self.get_caller_module()
        
        if caller_module is None:
            logger.warning("无法确定调用者模块，权限检查失败")
            return False
        
        # 检查是否在白名单中
        is_allowed = any(
            caller_module.startswith(allowed)
            for allowed in self.WRITE_ALLOWED_MODULES
        )
        
        return is_allowed
    
    def assert_write_permission(self, caller_module: Optional[str] = None) -> None:
        """断言有写入权限，否则抛出异常
        
        参数
        ----
        caller_module : str, optional
            调用者模块名，如果为 None 则自动检测
        
        异常
        ----
        PermissionError
            如果没有写入权限
        """
        if caller_module is None:
            caller_module = self.get_caller_module()
        
        if not self.check_write_permission(caller_module):
            raise PermissionError(
                f"模块 '{caller_module}' 没有写入 data/ 目录的权限。"
                f"只有 data_infra 模块允许写入 data/。"
                f"研究代码应该使用 FeatureLoader 等 API 只读消费 data/。"
            )
    
    def warn_if_write_attempt(self, caller_module: Optional[str] = None) -> None:
        """如果尝试写入但没有权限，发出警告
        
        参数
        ----
        caller_module : str, optional
            调用者模块名，如果为 None 则自动检测
        """
        if caller_module is None:
            caller_module = self.get_caller_module()
        
        if not self.check_write_permission(caller_module):
            logger.warning(
                f"模块 '{caller_module}' 尝试写入 data/ 目录。"
                f"不推荐这样做。只有 data_infra 模块应该写入 data/。"
                f"如需更新数据，请使用 data_infra pipeline。"
            )


# 全局权限管理器实例
_permission_manager = DataAccessPermissionManager()


def check_write_permission(caller_module: Optional[str] = None) -> bool:
    """检查写入权限（便捷函数）
    
    参数
    ----
    caller_module : str, optional
        调用者模块名，如果为 None 则自动检测
    
    返回
    ----
    bool
        是否有写入权限
    """
    return _permission_manager.check_write_permission(caller_module)


def assert_write_permission(caller_module: Optional[str] = None) -> None:
    """断言写入权限（便捷函数）
    
    参数
    ----
    caller_module : str, optional
        调用者模块名，如果为 None 则自动检测
    
    异常
    ----
    PermissionError
        如果没有写入权限
    """
    return _permission_manager.assert_write_permission(caller_module)


def warn_if_write_attempt(caller_module: Optional[str] = None) -> None:
    """警告写入尝试（便捷函数）
    
    参数
    ----
    caller_module : str, optional
        调用者模块名，如果为 None 则自动检测
    """
    return _permission_manager.warn_if_write_attempt(caller_module)
