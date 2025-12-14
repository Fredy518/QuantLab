"""
轻量级配置加载模块

提供简化的配置文件加载和合并功能，支持：
- YAML 和 JSON 配置文件加载
- 配置合并和覆盖机制
- 嵌套配置访问
- 基本的配置验证

这是从 strategy_lab 提取的核心配置功能，去除了复杂的验证和 Python 配置文件支持。

注意：PyYAML 仅在加载 YAML 文件时才需要，采用延迟导入策略。
"""

import json
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from .paths import PathManager
from .logging import get_logger

# PyYAML 延迟导入（仅在需要时导入）
yaml = None


__all__ = [
    'ConfigLoader',
    'load_config',
    'merge_configs',
    'get_nested_value',
    'set_nested_value',
]


logger = get_logger('config')


class ConfigError(Exception):
    """配置相关异常的基类"""
    pass


class ConfigNotFoundError(ConfigError):
    """配置文件未找到异常"""
    
    def __init__(self, config_path: str):
        super().__init__(f"配置文件未找到: {config_path}")
        self.config_path = config_path


class ConfigParseError(ConfigError):
    """配置文件解析异常"""
    
    def __init__(self, config_path: str, parse_error: Exception):
        super().__init__(f"配置文件解析失败 {config_path}: {parse_error}")
        self.config_path = config_path
        self.parse_error = parse_error


class ConfigLoader:
    """配置加载器
    
    提供统一的配置文件加载接口，支持 YAML 和 JSON 格式。
    """
    
    @staticmethod
    def load_config(
        config_path: Union[str, Path],
        config_type: str = "auto",
    ) -> Dict[str, Any]:
        """
        加载配置文件
        
        Args:
            config_path: 配置文件路径，可以是：
                - 绝对路径
                - 相对于项目根目录的路径
                - 相对于 configs/ 目录的路径
            config_type: 配置文件类型 ('yaml', 'json', 'auto')
                如果是 'auto'，则根据文件扩展名自动判断
                
        Returns:
            Dict[str, Any]: 加载的配置字典
            
        Raises:
            ConfigNotFoundError: 配置文件不存在
            ConfigParseError: 配置文件解析失败
            ValueError: 不支持的配置文件类型
            
        Example:
            >>> config = ConfigLoader.load_config("configs/default.yaml")
            >>> config = ConfigLoader.load_config("strategy/momentum.json")
        """
        path = ConfigLoader._resolve_config_path(config_path)
        
        if not path.exists():
            raise ConfigNotFoundError(str(config_path))
        
        # 确定配置文件类型
        if config_type == "auto":
            suffix = path.suffix.lower()
            if suffix in (".yaml", ".yml"):
                config_type = "yaml"
            elif suffix == ".json":
                config_type = "json"
            else:
                raise ValueError(
                    f"无法从扩展名 '{suffix}' 推断配置类型。"
                    f"支持的扩展名: .yaml, .yml, .json"
                )
        
        # 根据类型加载
        if config_type == "yaml":
            return ConfigLoader._load_yaml(path)
        elif config_type == "json":
            return ConfigLoader._load_json(path)
        else:
            raise ValueError(
                f"不支持的配置类型: '{config_type}'。"
                f"支持的类型: 'yaml', 'json', 'auto'"
            )
    
    @staticmethod
    def _resolve_config_path(config_path: Union[str, Path]) -> Path:
        """
        解析配置文件路径
        
        Args:
            config_path: 配置文件路径
            
        Returns:
            Path: 解析后的绝对路径
        """
        path = Path(config_path)
        
        # 如果是绝对路径，直接使用
        if path.is_absolute():
            return path
        
        # 尝试相对于项目根目录
        project_relative = PathManager.PROJECT_ROOT / path
        if project_relative.exists():
            return project_relative
        
        # 尝试相对于 configs 目录
        configs_relative = PathManager.CONFIGS_DIR / path
        if configs_relative.exists():
            return configs_relative
        
        # 返回原始路径（如果不存在会在后续检查中失败）
        return path
    
    @staticmethod
    def _load_yaml(path: Path) -> Dict[str, Any]:
        """
        加载 YAML 配置文件
        
        Args:
            path: YAML 文件路径
            
        Returns:
            Dict[str, Any]: 加载的配置字典
            
        Raises:
            ConfigParseError: YAML 文件解析失败
            ImportError: 如果 PyYAML 未安装
        """
        # 延迟导入 PyYAML（仅在需要时导入）
        global yaml
        if yaml is None:
            try:
                import yaml as yaml_module
                yaml = yaml_module
            except ImportError as exc:
                raise ImportError(
                    "需要安装 PyYAML 来支持 YAML 配置文件加载: pip install PyYAML"
                ) from exc
        
        try:
            with path.open("r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ConfigParseError(str(path), e)
        except Exception as e:
            raise ConfigParseError(str(path), e)
        
        if data is None:
            return {}
        
        if not isinstance(data, dict):
            raise ConfigParseError(
                str(path),
                ValueError(f"配置必须是字典类型，得到 {type(data).__name__}")
            )
        
        logger.debug(f"已加载 YAML 配置: {path}")
        return data
    
    @staticmethod
    def _load_json(path: Path) -> Dict[str, Any]:
        """
        加载 JSON 配置文件
        
        Args:
            path: JSON 文件路径
            
        Returns:
            Dict[str, Any]: 加载的配置字典
            
        Raises:
            ConfigParseError: JSON 文件解析失败
        """
        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise ConfigParseError(str(path), e)
        except Exception as e:
            raise ConfigParseError(str(path), e)
        
        if not isinstance(data, dict):
            raise ConfigParseError(
                str(path),
                ValueError(f"配置必须是字典类型，得到 {type(data).__name__}")
            )
        
        logger.debug(f"已加载 JSON 配置: {path}")
        return data
    
    @staticmethod
    def merge_configs(
        base: Dict[str, Any],
        override: Dict[str, Any],
        deep: bool = True,
    ) -> Dict[str, Any]:
        """
        合并两个配置字典
        
        Args:
            base: 基础配置字典
            override: 覆盖配置字典（优先级更高）
            deep: 是否对嵌套字典进行深度合并
            
        Returns:
            Dict[str, Any]: 合并后的配置字典
            
        Note:
            - 列表会被完全替换，不会合并
            - override 中的 None 值会替换 base 中的值
            - 合并过程会记录调试日志
            
        Example:
            >>> base = {"a": 1, "b": {"x": 1, "y": 2}}
            >>> override = {"b": {"x": 10}, "c": 3}
            >>> merged = ConfigLoader.merge_configs(base, override)
            >>> # 结果: {"a": 1, "b": {"x": 10, "y": 2}, "c": 3}
        """
        result = deepcopy(base)
        
        for key, override_value in override.items():
            if key not in result:
                # 来自 override 的新键
                result[key] = deepcopy(override_value)
                logger.debug(f"配置合并: 添加新键 '{key}'")
            elif (deep and 
                  isinstance(result[key], dict) and 
                  isinstance(override_value, dict)):
                # 深度合并嵌套字典
                result[key] = ConfigLoader.merge_configs(
                    result[key],
                    override_value,
                    deep=True,
                )
            else:
                # 覆盖值
                old_value = result[key]
                result[key] = deepcopy(override_value)
                logger.debug(
                    f"配置合并: 键 '{key}' 被覆盖 "
                    f"({type(old_value).__name__} -> {type(override_value).__name__})"
                )
        
        return result
    
    @staticmethod
    def get_nested_value(
        config: Dict[str, Any],
        path: str,
        default: Optional[Any] = None,
    ) -> Any:
        """
        使用点号分隔的路径获取嵌套配置值
        
        Args:
            config: 配置字典
            path: 点号分隔的路径 (例如: "model.hyperparams.learning_rate")
            default: 路径不存在时返回的默认值
            
        Returns:
            Any: 指定路径的值，如果不存在则返回默认值
            
        Example:
            >>> config = {"model": {"lr": 0.01, "batch_size": 32}}
            >>> lr = ConfigLoader.get_nested_value(config, "model.lr")
            >>> # 结果: 0.01
        """
        current = config
        for part in path.split("."):
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return default
        return current
    
    @staticmethod
    def set_nested_value(
        config: Dict[str, Any],
        path: str,
        value: Any,
    ) -> Dict[str, Any]:
        """
        使用点号分隔的路径设置嵌套配置值
        
        Args:
            config: 配置字典（会被就地修改）
            path: 点号分隔的路径 (例如: "model.hyperparams.learning_rate")
            value: 要设置的值
            
        Returns:
            Dict[str, Any]: 修改后的配置字典
            
        Example:
            >>> config = {"model": {}}
            >>> ConfigLoader.set_nested_value(config, "model.lr", 0.01)
            >>> # config 变为: {"model": {"lr": 0.01}}
        """
        parts = path.split(".")
        current = config
        
        for part in parts[:-1]:
            if part not in current:
                current[part] = {}
            elif not isinstance(current[part], dict):
                current[part] = {}
            current = current[part]
        
        current[parts[-1]] = value
        return config


# 便捷函数
def load_config(
    config_path: Union[str, Path],
    config_type: str = "auto",
) -> Dict[str, Any]:
    """
    加载配置文件的便捷函数
    
    Args:
        config_path: 配置文件路径
        config_type: 配置文件类型 ('yaml', 'json', 'auto')
        
    Returns:
        Dict[str, Any]: 加载的配置字典
        
    Example:
        >>> config = load_config("configs/default.yaml")
    """
    return ConfigLoader.load_config(config_path, config_type)


def merge_configs(
    base: Dict[str, Any],
    override: Dict[str, Any],
    deep: bool = True,
) -> Dict[str, Any]:
    """
    合并配置字典的便捷函数
    
    Args:
        base: 基础配置字典
        override: 覆盖配置字典
        deep: 是否深度合并
        
    Returns:
        Dict[str, Any]: 合并后的配置字典
        
    Example:
        >>> merged = merge_configs(base_config, override_config)
    """
    return ConfigLoader.merge_configs(base, override, deep)


def get_nested_value(
    config: Dict[str, Any],
    path: str,
    default: Optional[Any] = None,
) -> Any:
    """
    获取嵌套配置值的便捷函数
    
    Args:
        config: 配置字典
        path: 点号分隔的路径
        default: 默认值
        
    Returns:
        Any: 配置值或默认值
        
    Example:
        >>> value = get_nested_value(config, "model.lr", 0.01)
    """
    return ConfigLoader.get_nested_value(config, path, default)


def set_nested_value(
    config: Dict[str, Any],
    path: str,
    value: Any,
) -> Dict[str, Any]:
    """
    设置嵌套配置值的便捷函数
    
    Args:
        config: 配置字典
        path: 点号分隔的路径
        value: 要设置的值
        
    Returns:
        Dict[str, Any]: 修改后的配置字典
        
    Example:
        >>> set_nested_value(config, "model.lr", 0.001)
    """
    return ConfigLoader.set_nested_value(config, path, value)