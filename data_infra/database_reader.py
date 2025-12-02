"""
PostgreSQL 数据库读取器

提供简单的连接池封装，支持 schema.table_name 形式的表查询。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor


class DatabaseConnectionError(Exception):
    """数据库连接异常"""
    pass


class DatabaseQueryError(Exception):
    """数据库查询异常"""
    pass


class DatabaseReader:
    """
    PostgreSQL 数据库读取器。

    支持连接池管理及 schema.table_name 形式的表查询。
    """

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 5432,
        user: str = "postgres",
        password: str = "wuhao123",
        database: str = "alphadb",
        min_connections: int = 1,
        max_connections: int = 10,
    ):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.database = database
        self.min_connections = min_connections
        self.max_connections = max_connections

        self.logger = logging.getLogger(__name__)

        self.connection_pool = None
        self._initialize_connection_pool()

    def _initialize_connection_pool(self) -> None:
        """初始化数据库连接池"""
        try:
            self.connection_pool = pool.SimpleConnectionPool(
                self.min_connections,
                self.max_connections,
                host=self.host,
                port=self.port,
                user=self.user,
                password=self.password,
                database=self.database,
            )
            self.logger.info(f"数据库连接池初始化成功: {self.host}:{self.port}/{self.database}")
        except Exception as e:
            self.logger.error(f"数据库连接池初始化失败: {e}")
            raise DatabaseConnectionError(f"无法连接数据库: {e}")

    def _get_connection(self):
        """从连接池获取连接"""
        try:
            return self.connection_pool.getconn()
        except Exception as e:
            self.logger.error(f"获取数据库连接失败: {e}")
            raise DatabaseConnectionError(f"无法获取数据库连接: {e}")

    def _return_connection(self, conn) -> None:
        """将连接归还连接池"""
        if self.connection_pool:
            self.connection_pool.putconn(conn)

    def execute_query(self, query: str, params: Optional[Tuple] = None) -> List[Dict[str, Any]]:
        """
        执行 SQL 查询，返回字典列表。
        """
        conn = None
        try:
            conn = self._get_connection()
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, params)
                results = cursor.fetchall()
                return [dict(row) for row in results]
        except Exception as e:
            self.logger.error(f"查询执行失败: {query}, 错误: {e}")
            raise DatabaseQueryError(f"查询执行失败: {e}")
        finally:
            if conn:
                self._return_connection(conn)

    def query_to_dataframe(self, sql: str, params: Optional[Tuple] = None) -> pd.DataFrame:
        """执行查询并返回 DataFrame。"""
        rows = self.execute_query(sql, params)
        return pd.DataFrame(rows)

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
        """
        table_name = f"{schema}.{table}"
        columns_str = ", ".join([f'"{col}"' for col in columns]) if columns else "*"
        query = f'SELECT {columns_str} FROM "{table_name}"'
        if where_clause:
            query += f" WHERE {where_clause}"
        if limit:
            query += f" LIMIT {limit}"

        self.logger.info(f"执行表查询: {query}")
        return self.execute_query(query)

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
        """
        获取表结构与行数信息。
        """
        table_name = f"{schema}.{table}"
        # 检查表存在
        check_query = """
        SELECT EXISTS (
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = %s AND table_name = %s
        )
        """
        exists_result = self.execute_query(check_query, (schema, table))
        if not exists_result or not exists_result[0].get("exists"):
            raise DatabaseQueryError(f"表 {table_name} 不存在")

        columns_query = """
        SELECT column_name, data_type, is_nullable, column_default
        FROM information_schema.columns
        WHERE table_schema = %s AND table_name = %s
        ORDER BY ordinal_position
        """
        columns = self.execute_query(columns_query, (schema, table))

        count_query = f'SELECT COUNT(*) as row_count FROM "{table_name}"'
        count_result = self.execute_query(count_query)

        return {
            "table_name": table_name,
            "schema": schema,
            "table": table,
            "columns": columns,
            "row_count": count_result[0]["row_count"] if count_result else 0,
        }

    def execute_batch_queries(self, queries: List[Tuple[str, Optional[Tuple]]]) -> List[List[Dict[str, Any]]]:
        """
        批量执行多条查询，出错时记录并返回空结果。
        """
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
        if self.connection_pool:
            self.connection_pool.closeall()
            self.logger.info("数据库连接池已关闭")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


def create_database_reader() -> DatabaseReader:
    """便捷工厂方法"""
    return DatabaseReader()


__all__ = [
    "DatabaseReader",
    "DatabaseConnectionError",
    "DatabaseQueryError",
    "create_database_reader",
]
