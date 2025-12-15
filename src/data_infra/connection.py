"""
数据库连接管理模块

提供连接池管理和上下文管理器支持。
支持从环境变量安全加载敏感凭证。
"""

from __future__ import annotations

import logging
import os
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple
from urllib.parse import urlparse

import pandas as pd

try:
    import psycopg2
    from psycopg2 import pool
    from psycopg2.extras import RealDictCursor
    from psycopg2.extensions import parse_dsn
    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False
    parse_dsn = None

logger = logging.getLogger(__name__)
if logger.level == logging.NOTSET:
    logger.setLevel(logging.INFO)


class DatabaseConnectionError(Exception):
    """数据库连接异常"""
    pass


class DatabaseQueryError(Exception):
    """数据库查询异常"""
    pass


# 安全的默认数据库配置（不包含密码）
DEFAULT_CONFIG = {
    "host": "127.0.0.1",
    "port": 5432,
    "user": "postgres",
    "password": None,  # 必须从环境变量提供
    "database": "alphadb",
    "min_connections": 1,
    "max_connections": 10,
}


def _find_dotenv_path() -> Optional[Path]:
    """在常见位置查找 .env 文件（不依赖当前工作目录）。"""

    def _search(start: Path) -> Optional[Path]:
        current = start.resolve()
        for parent in [current, *current.parents]:
            candidate = parent / ".env"
            if os.path.exists(str(candidate)):
                return candidate
            if os.path.exists(str(parent / "pyproject.toml")) or os.path.exists(str(parent / ".git")):
                break
        return None

    return _search(Path.cwd()) or _search(Path(__file__).resolve().parent)


def _load_db_config() -> Dict[str, Any]:
    """从环境变量和配置文件加载数据库配置
    
    配置优先级：
    1. ALPHADB_URL 环境变量（PostgreSQL 连接字符串）
    2. 分离的环境变量（ALPHADB_HOST, ALPHADB_PORT 等）
    3. .env 文件
    4. 安全默认值（仅非敏感信息）
    
    Returns
    -------
    dict
        数据库配置字典
        
    Raises
    ------
    ValueError
        如果缺少必需的配置或配置格式错误
    """
    # 尝试从 .env 文件加载环境变量
    # 注：为保证测试可重复性，pytest 运行时默认不自动加载 .env
    env_path = None if "pytest" in sys.modules else _find_dotenv_path()
    if env_path and os.path.exists(str(env_path)):
        try:
            from dotenv import load_dotenv
            load_dotenv(str(env_path))
        except ImportError:
            logger.debug("python-dotenv not installed, skipping .env file loading")
    
    # 优先级 1：从 ALPHADB_URL 环境变量读取连接字符串
    db_url = os.getenv('ALPHADB_URL')
    if db_url:
        return _parse_db_url(db_url)
    
    # 优先级 2：从分离的环境变量读取
    config = {**DEFAULT_CONFIG}
    
    if os.getenv('ALPHADB_HOST'):
        config['host'] = os.getenv('ALPHADB_HOST')
    if os.getenv('ALPHADB_PORT'):
        try:
            config['port'] = int(os.getenv('ALPHADB_PORT'))
        except ValueError:
            raise ValueError(f"Invalid ALPHADB_PORT: {os.getenv('ALPHADB_PORT')}")
    if os.getenv('ALPHADB_USER'):
        config['user'] = os.getenv('ALPHADB_USER')
    if os.getenv('ALPHADB_PASSWORD'):
        config['password'] = os.getenv('ALPHADB_PASSWORD')
    if os.getenv('ALPHADB_DATABASE'):
        config['database'] = os.getenv('ALPHADB_DATABASE')
    
    return config


def _parse_db_url(url: str) -> Dict[str, Any]:
    """解析 PostgreSQL 连接字符串
    
    支持格式：
    - postgresql://[user[:password]@][host][:port][/database]
    - postgres://[user[:password]@][host][:port][/database]
    
    示例：
    - postgresql://postgres:mypass@localhost:5432/alphadb
    - postgresql://postgres@localhost/alphadb
    - postgresql://localhost/alphadb
    
    Parameters
    ----------
    url : str
        PostgreSQL 连接字符串
        
    Returns
    -------
    dict
        解析后的数据库配置
        
    Raises
    ------
    ValueError
        如果 URL 格式错误
    """
    # 支持 postgres:// 和 postgresql:// 两种格式
    if url.startswith('postgres://'):
        url = url.replace('postgres://', 'postgresql://', 1)
    
    try:
        # 使用 psycopg2 的 parse_dsn 进行准确的 URL 解析
        if HAS_PSYCOPG2 and parse_dsn:
            try:
                # parse_dsn 返回字典，包含所有连接参数
                dsn_dict = parse_dsn(url)
                
                config = {
                    'host': dsn_dict.get('host') or 'localhost',
                    'port': int(dsn_dict.get('port', 5432)),
                    'database': dsn_dict.get('dbname') or 'alphadb',
                    'user': dsn_dict.get('user') or 'postgres',
                    'password': dsn_dict.get('password'),  # 可能为 None
                    'min_connections': DEFAULT_CONFIG['min_connections'],
                    'max_connections': DEFAULT_CONFIG['max_connections'],
                }
                
                return config
            except Exception as e:
                # 如果 parse_dsn 失败，回退到 urlparse
                logger.debug(f"parse_dsn failed: {e}, falling back to urlparse")
        
        # 回退方案：使用 urlparse
        parsed = urlparse(url)
        
        if parsed.scheme not in ('postgresql', 'postgres'):
            raise ValueError(f"Invalid database URL scheme: {parsed.scheme}")
        
        config = {
            'host': parsed.hostname or 'localhost',
            'port': parsed.port or 5432,
            'database': parsed.path.lstrip('/') or 'alphadb',
            'user': parsed.username or 'postgres',
            'password': parsed.password,  # 可能为 None
            'min_connections': DEFAULT_CONFIG['min_connections'],
            'max_connections': DEFAULT_CONFIG['max_connections'],
        }
        
        return config
    except Exception as e:
        raise ValueError(
            f"Failed to parse ALPHADB_URL: {e}. "
            f"Expected format: postgresql://[user[:password]@][host][:port][/database]"
        )


def _validate_config(config: Dict[str, Any]) -> None:
    """验证数据库配置完整性
    
    Parameters
    ----------
    config : dict
        数据库配置
        
    Raises
    ------
    ValueError
        如果缺少必需字段或配置无效
    """
    required_fields = ['host', 'port', 'database', 'user']
    missing = [f for f in required_fields if not config.get(f)]
    
    if missing:
        raise ValueError(
            f"Missing required database config fields: {missing}. "
            f"Please set via ALPHADB_URL environment variable or separate ALPHADB_* variables."
        )
    
    # 验证端口是整数
    if not isinstance(config.get('port'), int):
        raise ValueError(f"Invalid port: {config.get('port')}, must be integer")
    
    # 密码验证（开发模式可选）
    if not config.get('password'):
        if os.getenv('QUANTLAB_DEV_MODE') == 'true':
            logger.warning(
                "Database password not set. Running in DEV mode with empty password. "
                "This is INSECURE and should only be used for local development."
            )
        else:
            raise ValueError(
                "Database password not set. Please set via:\n"
                "  1. ALPHADB_URL=postgresql://user:password@host:port/database\n"
                "  2. ALPHADB_PASSWORD environment variable\n"
                "  3. .env file with ALPHADB_PASSWORD\n"
                "For local development only, set QUANTLAB_DEV_MODE=true to allow empty password."
            )


def _log_connection_info(config: Dict[str, Any]) -> None:
    """记录连接信息（不包含密码）
    
    Parameters
    ----------
    config : dict
        数据库配置
    """
    safe_config = {
        'host': config.get('host'),
        'port': config.get('port'),
        'database': config.get('database'),
        'user': config.get('user'),
        'password': '***' if config.get('password') else None
    }
    logger.info(f"Connecting to database: {safe_config}")


class ConnectionManager:
    """数据库连接池管理器（单例模式）
    
    支持从环境变量安全加载敏感凭证。
    
    配置优先级：
    1. ALPHADB_URL 环境变量（PostgreSQL 连接字符串）
    2. 分离的环境变量（ALPHADB_HOST, ALPHADB_PORT 等）
    3. .env 文件
    4. 显式传入的 config 参数
    5. 安全默认值（仅非敏感信息）
    
    Attributes
    ----------
    max_connections : int
        连接池最大连接数，用于与并行配置做一致性检查
    """
    
    _instance: Optional[ConnectionManager] = None
    _pool: Optional[Any] = None
    
    def __new__(cls, config: Optional[Dict[str, Any]] = None) -> ConnectionManager:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        # 如果已初始化且传入了新配置，发出警告
        if self._initialized and config is not None:
            new_config = {**self.config, **config}
            if new_config != self.config:
                logger.warning(
                    "ConnectionManager already initialized with different config. "
                    "Call ConnectionManager.reset() first to reinitialize with new config."
                )
            return
        
        if self._initialized:
            return
        
        if not HAS_PSYCOPG2:
            logger.warning("psycopg2 not installed, database features disabled")
            self._initialized = True
            # 从环境变量加载配置
            env_config = _load_db_config()
            self.config = {**env_config, **(config or {})}
            return
        
        # 从环境变量加载配置，然后与显式参数合并
        env_config = _load_db_config()
        self.config = {**env_config, **(config or {})}
        
        # 验证配置
        _validate_config(self.config)
        
        # 记录连接信息（不包含密码）
        _log_connection_info(self.config)

        # 默认不在 pytest 环境中进行真实连接（避免单元测试依赖本机 alphadb）
        # 如需在集成测试中启用真实连接，设置：QUANTLAB_ENABLE_DB_CONNECT_IN_TESTS=true
        is_pytest = "pytest" in sys.modules
        enable_in_tests = os.getenv("QUANTLAB_ENABLE_DB_CONNECT_IN_TESTS") == "true"
        if (is_pytest and not enable_in_tests) or os.getenv("QUANTLAB_SKIP_DB_CONNECT") == "true":
            self._initialized = True
            return

        self._initialize_pool()
        self._initialized = True
    
    @property
    def max_connections(self) -> int:
        """返回连接池最大连接数"""
        return self.config.get("max_connections", DEFAULT_CONFIG["max_connections"])
    
    def _initialize_pool(self) -> None:
        """初始化连接池
        
        使用 ThreadedConnectionPool 以支持多线程并行访问。
        """
        try:
            # 使用 ThreadedConnectionPool 替代 SimpleConnectionPool
            # ThreadedConnectionPool 是线程安全的，支持 Pipeline 的并行模式
            pool_kwargs = {
                'host': self.config["host"],
                'port': self.config["port"],
                'user': self.config["user"],
                'database': self.config["database"],
            }
            
            # 只在密码不为 None 时添加
            if self.config.get("password"):
                pool_kwargs['password'] = self.config["password"]
            
            self._pool = pool.ThreadedConnectionPool(
                self.config["min_connections"],
                self.config["max_connections"],
                **pool_kwargs
            )
            logger.info(
                f"数据库连接池初始化成功: {self.config['host']}:{self.config['port']}/{self.config['database']}"
            )
        except Exception as e:
            logger.error(f"数据库连接池初始化失败: {e}")
            raise DatabaseConnectionError(f"无法连接到数据库: {e}")
    
    @contextmanager
    def get_connection(self) -> Iterator[Any]:
        """获取数据库连接（上下文管理器）"""
        if self._pool is None:
            raise DatabaseConnectionError("连接池未初始化")
        
        conn = None
        try:
            conn = self._pool.getconn()
            yield conn
        finally:
            if conn:
                self._pool.putconn(conn)
    
    def execute_query(self, query: str, params: Optional[Tuple] = None) -> List[Dict[str, Any]]:
        """执行 SQL 查询并返回字典列表"""
        with self.get_connection() as conn:
            try:
                with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                    cursor.execute(query, params)
                    return [dict(row) for row in cursor.fetchall()]
            except Exception as e:
                logger.error(f"查询执行失败: {query[:100]}..., 错误: {e}")
                raise DatabaseQueryError(f"查询执行失败: {e}")
    
    def query_to_dataframe(self, query: str, params: Optional[Tuple] = None) -> pd.DataFrame:
        """执行 SQL 查询并返回 DataFrame"""
        data = self.execute_query(query, params)
        return pd.DataFrame(data) if data else pd.DataFrame()
    
    def close(self) -> None:
        """关闭连接池"""
        if self._pool:
            self._pool.closeall()
            logger.info("数据库连接池已关闭")
            self._pool = None
    
    @classmethod
    def reset(cls) -> None:
        """重置单例（用于测试）"""
        if cls._instance and cls._instance._pool:
            cls._instance._pool.closeall()
        cls._instance = None


def get_connection_manager(
    config: Optional[Dict[str, Any]] = None,
    reset_if_different: bool = False,
) -> ConnectionManager:
    """获取连接管理器实例
    
    Parameters
    ----------
    config : dict, optional
        数据库配置
    reset_if_different : bool, default False
        如果已初始化且配置不同，是否自动重置并重建
    
    Returns
    -------
    ConnectionManager
        连接管理器实例
    """
    if reset_if_different and config is not None:
        existing = ConnectionManager._instance
        if existing and existing._initialized:
            new_config = {**DEFAULT_CONFIG, **config}
            if new_config != existing.config:
                logger.info("Resetting ConnectionManager with new config")
                ConnectionManager.reset()
    
    return ConnectionManager(config)
