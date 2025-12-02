"""
数据库连接管理模块

提供连接池管理和上下文管理器支持。
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional, Tuple

import pandas as pd

try:
    import psycopg2
    from psycopg2 import pool
    from psycopg2.extras import RealDictCursor
    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False

logger = logging.getLogger(__name__)


class DatabaseConnectionError(Exception):
    """数据库连接异常"""
    pass


class DatabaseQueryError(Exception):
    """数据库查询异常"""
    pass


# 默认数据库配置
DEFAULT_CONFIG = {
    "host": "127.0.0.1",
    "port": 5432,
    "user": "postgres",
    "password": "wuhao123",
    "database": "alphadb",
    "min_connections": 1,
    "max_connections": 10,
}


class ConnectionManager:
    """数据库连接池管理器（单例模式）"""
    
    _instance: Optional[ConnectionManager] = None
    _pool: Optional[Any] = None
    
    def __new__(cls, config: Optional[Dict[str, Any]] = None) -> ConnectionManager:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        if self._initialized:
            return
        
        if not HAS_PSYCOPG2:
            logger.warning("psycopg2 not installed, database features disabled")
            self._initialized = True
            return
        
        self.config = {**DEFAULT_CONFIG, **(config or {})}
        self._initialize_pool()
        self._initialized = True
    
    def _initialize_pool(self) -> None:
        """初始化连接池"""
        try:
            self._pool = pool.SimpleConnectionPool(
                self.config["min_connections"],
                self.config["max_connections"],
                host=self.config["host"],
                port=self.config["port"],
                user=self.config["user"],
                password=self.config["password"],
                database=self.config["database"],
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


def get_connection_manager(config: Optional[Dict[str, Any]] = None) -> ConnectionManager:
    """获取连接管理器实例"""
    return ConnectionManager(config)
