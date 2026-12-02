"""Legacy SQL preview. Use FieldResolver with DuckDB for database access."""

from __future__ import annotations

import re
from typing import Any

from ..exceptions import SchemaError
from .base import SignalAdapter

_NAME = r"[A-Za-z][A-Za-z0-9_]*"
_FIELD = re.compile(rf"({_NAME})(?:\[\d+\])?(?:\.({_NAME}))?")


class SQLAdapter(SignalAdapter):
    """Preview a SELECT for simple fields or one relationship."""

    def __init__(self, connection_string: str, root_table: str) -> None:
        if not re.fullmatch(_NAME, root_table):
            raise SchemaError("Invalid root table")
        self.connection_string = connection_string
        self._root_table = root_table

    @property
    def root_type(self) -> str:
        return self._root_table.capitalize()

    def _build_query(self, paths: list[str]) -> str:
        fields: set[str] = set()
        joins: set[str] = set()
        for path in paths:
            match = _FIELD.fullmatch(path)
            if match is None:
                raise SchemaError("Expected a field or a relationship and field")
            first, second = match.groups()
            if second is None:
                fields.add(f"{self._root_table}.{first}")
            else:
                fields.add(f"{first}.{second}")
                joins.add(first)
        if not fields:
            raise SchemaError("Expected at least one field")
        root = self._root_table
        clauses = [f"SELECT {', '.join(sorted(fields))} FROM {root}"]
        clauses.extend(
            f"LEFT JOIN {table} ON {table}.{root}_id = {root}.id"
            for table in sorted(joins)
        )
        clauses.append(f"WHERE {root}.id = ?;")
        return " ".join(clauses)

    async def fetch(self, id: str, paths: list[str]) -> dict[str, Any]:
        """Return a SQL preview and separate positional parameters."""
        return {"mock_sql": self._build_query(paths), "parameters": [id]}
