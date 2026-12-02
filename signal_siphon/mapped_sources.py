"""Built-in connectors for scoped scalar lookups."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from graphql import GraphQLSchema, build_schema, parse, validate

from .exceptions import AdapterFetchError, EntityNotFound, SchemaError
from .mapping import DuckMapping, GraphMapping, Scope


def _quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


class DuckSource:
    def __init__(self, config: DuckMapping) -> None:
        self.config = config

    async def read(
        self, fields: list[str], entity_id: str, scope: Scope
    ) -> dict[str, Any]:
        return await asyncio.to_thread(self._read, fields, entity_id, scope)

    def _read(self, fields: list[str], entity_id: str, scope: Scope) -> dict[str, Any]:
        try:
            import duckdb
        except ImportError as exc:
            raise AdapterFetchError("Install signal-siphon[duckdb]") from exc
        config = self.config
        columns = ", ".join(_quote(config.fields[f]) for f in fields)
        keys = config.keys
        predicates = " AND ".join(
            f"{_quote(k)} = ?" for k in (keys.id, keys.tenant, keys.customer)
        )
        query = (
            f"SELECT {columns} FROM {_quote(config.table)} WHERE {predicates} LIMIT 2"
        )
        try:
            with duckdb.connect(config.database, read_only=True) as connection:
                rows = connection.execute(
                    query, [entity_id, scope.tenant_id, scope.customer_id]
                ).fetchall()
        except duckdb.Error as exc:
            raise AdapterFetchError("DuckDB lookup failed") from exc
        if not rows:
            raise EntityNotFound("Entity unavailable in this scope")
        if len(rows) != 1:
            raise SchemaError("Scoped entity key is not unique")
        return dict(zip(fields, rows[0], strict=True))


class GraphSource:
    def __init__(self, config: GraphMapping, client: httpx.AsyncClient | None) -> None:
        self.config = config
        self.client = client
        self.schema: GraphQLSchema = build_schema(config.schema_sdl)

    def _query(self, fields: list[str]) -> str:
        cfg = self.config
        root = self.schema.query_type
        if root is None or cfg.root not in root.fields:
            raise SchemaError("Missing GraphQL root lookup")
        args = root.fields[cfg.root].args
        keys = (cfg.keys.id, cfg.keys.tenant, cfg.keys.customer)
        if any(k not in args for k in keys):
            raise SchemaError("Missing scoped GraphQL lookup arguments")
        definitions = ", ".join(f"${k}: {args[k].type}" for k in keys)
        bindings = ", ".join(f"{k}: ${k}" for k in keys)
        # Each alias has its own selection so overlapping physical paths can
        # map to different canonical fields without exposing extra data.
        selections = []
        for index, field in enumerate(fields):
            parts = cfg.fields[field].split(".")
            selection = parts[-1]
            for parent in reversed(parts[:-1]):
                selection = f"{parent} {{ {selection} }}"
            selections.append(f"f{index}: {selection}")
        query = f"query Lookup({definitions}) {{ {cfg.root}({bindings}) {{ {' '.join(selections)} }} }}"
        errors = validate(self.schema, parse(query))
        if errors:
            raise SchemaError(errors[0].message)
        return query

    async def read(
        self, fields: list[str], entity_id: str, scope: Scope
    ) -> dict[str, Any]:
        cfg = self.config
        keys = cfg.keys
        payload = {
            "query": self._query(fields),
            "variables": {
                keys.id: entity_id,
                keys.tenant: scope.tenant_id,
                keys.customer: scope.customer_id,
            },
        }
        try:
            if self.client is None:
                async with httpx.AsyncClient() as client:
                    response = await client.post(cfg.endpoint, json=payload)
            else:
                response = await self.client.post(cfg.endpoint, json=payload)
            response.raise_for_status()
            body = response.json()
            if body.get("errors"):
                raise AdapterFetchError("GraphQL lookup returned errors")
            row = body["data"][cfg.root]
            if row is None:
                raise EntityNotFound("Entity unavailable in this scope")
            result = {}
            for i, field in enumerate(fields):
                value = row[f"f{i}"]
                for part in cfg.fields[field].split(".")[1:]:
                    if value is None:
                        break
                    value = value[part]
                result[field] = value
            return result
        except (
            httpx.HTTPError,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
        ) as exc:
            raise AdapterFetchError("Invalid GraphQL lookup response") from exc
