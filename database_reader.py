"""Compatibility shim for DatabaseReader.

Implementation moved to data_infra.database_reader. This file re-exports the
same symbols to avoid breaking legacy imports.
"""
from data_infra.database_reader import (
    DatabaseReader,
    DatabaseConnectionError,
    DatabaseQueryError,
    create_database_reader,
)

__all__ = [
    "DatabaseReader",
    "DatabaseConnectionError",
    "DatabaseQueryError",
    "create_database_reader",
]
