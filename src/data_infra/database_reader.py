"""
PostgreSQL 数据库读取器 - 兼容层

本模块作为 connection.ConnectionManager 的兼容层存在。
新代码应直接使用 connection.ConnectionManager。

.. deprecated:: 1.0
    使用 `connection.ConnectionManager` 代替。
"""

from __future__ import annotations

import logging
import warnings
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

# 从 connection 模块统一导入实现
from .connection import (
    ConnectionManager,
    DatabaseConnectionError,
    DatabaseQueryError,
    get_connection_manager,
)

logger = logging.getLogger(__name__)


class DatabaseReader:
    """
    PostgreSQL 数据库读取器（兼容层）。

    .. deprecated:: 1.0
        请使用 `connection.ConnectionManager` 代替。
        此类现在只是对 ConnectionManager 的薄封装，保留用于向后兼容。
    
    支持连接池管理及 schema.table_name 形式的表查询。

    Examples
    --------
    >>> # 推荐方式
    >>> from data_infra.connection import get_connection_manager
    >>> conn = get_connection_manager()
    >>> df = conn.query_to_dataframe("SELECT * FROM tushare.stock_daily LIMIT 10")

    >>> # 旧方式（已弃用，但仍可用）
    >>> from data_infra.database_reader import DatabaseReader
    >>> reader = DatabaseReader()
    >>> df = reader.query_to_dataframe("SELECT * FROM tushare.stock_daily LIMIT 10")
    """

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 5432,
        user: str = "postgres",
        password: Optional[str] = None,
        database: str = "alphadb",
        min_connections: int = 1,
        max_connections: int = 10,
    ):
        warnings.warn(
            "DatabaseReader is deprecated. Use connection.ConnectionManager instead.",
            DeprecationWarning,
            stacklevel=2
        )
        
        self.logger = logging.getLogger(__name__)
        
        # 使用 ConnectionManager 作为底层实现
        # 注意：密码应从环境变量提供，不应硬编码
        config = {
            "host": host,
            "port": port,
            "user": user,
            "password": password,
            "database": database,
            "min_connections": min_connections,
            "max_connections": max_connections,
        }
        self._conn_manager = ConnectionManager(config)

    def execute_query(self, query: str, params: Optional[Tuple] = None) -> List[Dict[str, Any]]:
        """执行 SQL 查询，返回字典列表。"""
        return self._conn_manager.execute_query(query, params)

    def query_to_dataframe(self, sql: str, params: Optional[Tuple] = None) -> pd.DataFrame:
        """执行查询并返回 DataFrame。"""
        return self._conn_manager.query_to_dataframe(sql, params)

    def read_table(
        self,
        schema: str,
        table: str,
        columns: Optional[List[str]] = None,
        where_clause: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        读取表数据，支持指定列/条件/行数。
        
        注意：where_clause 应使用参数化查询以防止 SQL 注入。
        """
        columns_str = ", ".join([f'"{col}"' for col in columns]) if columns else "*"
        query = f'SELECT {columns_str} FROM {schema}.{table}'
        
        params = []
        if where_clause:
            query += f" WHERE {where_clause}"
        if limit:
            query += f" LIMIT %s"
            params.append(limit)

        self.logger.debug(f"执行表查询: {query}")
        return self.execute_query(query, tuple(params) if params else None)

    def read_table_to_dataframe(
        self,
        schema: str,
        table: str,
        columns: Optional[List[str]] = None,
        where_clause: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> pd.DataFrame:
        """读取表为 DataFrame。"""
        data = self.read_table(schema, table, columns, where_clause, limit)
        return pd.DataFrame(data)

    def get_table_info(self, schema: str, table: str) -> Dict[str, Any]:
        """获取表结构与行数信息。"""
        # 检查表存在（使用参数化查询）
        check_query = """
        SELECT EXISTS (
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = %s AND table_name = %s
        )
        """
        exists_result = self.execute_query(check_query, (schema, table))
        if not exists_result or not exists_result[0].get("exists"):
            raise DatabaseQueryError(f"表 {schema}.{table} 不存在")

        columns_query = """
        SELECT column_name, data_type, is_nullable, column_default
        FROM information_schema.columns
        WHERE table_schema = %s AND table_name = %s
        ORDER BY ordinal_position
        """
        columns = self.execute_query(columns_query, (schema, table))

        count_query = f'SELECT COUNT(*) as row_count FROM {schema}.{table}'
        count_result = self.execute_query(count_query)

        return {
            "table_name": f"{schema}.{table}",
            "schema": schema,
            "table": table,
            "columns": columns,
            "row_count": count_result[0]["row_count"] if count_result else 0,
        }

    def execute_batch_queries(self, queries: List[Tuple[str, Optional[Tuple]]]) -> List[List[Dict[str, Any]]]:
        """批量执行多条查询，出错时记录并返回空结果。"""
        results: List[List[Dict[str, Any]]] = []
        for query, params in queries:
            try:
                result = self.execute_query(query, params)
                results.append(result)
            except Exception as e:
                self.logger.error(f"批量查询失败: {query}, 错误: {e}")
                results.append([])
        return results

    def close(self) -> None:
        """关闭连接池"""
        # ConnectionManager 是单例，这里不真正关闭
        self.logger.info("DatabaseReader.close() called (no-op for singleton)")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


def create_database_reader() -> DatabaseReader:
    """便捷工厂方法（已弃用）"""
    warnings.warn(
        "create_database_reader is deprecated. Use get_connection_manager() instead.",
        DeprecationWarning,
        stacklevel=2
    )
    return DatabaseReader()


__all__ = [
    "DatabaseReader",
    "DatabaseConnectionError",
    "DatabaseQueryError",
    "create_database_reader",
]
