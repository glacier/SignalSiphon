"""Run both built-in sources offline with one catalog and one prompt."""

from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path
from typing import Any

import duckdb
import httpx
from graphql import build_schema, graphql_sync

from signal_siphon import FieldResolver, MappingConfig, Scope

EXAMPLES = Path(__file__).parent / "examples"
ROWS = [
    ("42", "north", "sam", "failed", "Payment declined"),
    ("42", "south", "sam", "failed", "Card expired"),
    ("42", "north", "lee", "paid", None),
]


def seed(database: Path) -> None:
    """Create a fresh synthetic dataset for the example."""
    with duckdb.connect(str(database)) as conn:
        conn.execute(
            "CREATE TABLE purchases(order_no VARCHAR, merchant VARCHAR, buyer VARCHAR, state VARCHAR, decline_reason VARCHAR)"
        )
        conn.executemany("INSERT INTO purchases VALUES (?, ?, ?, ?, ?)", ROWS)


def fixture_api(schema_sdl: str) -> httpx.MockTransport:
    """Execute each request with graphql-core's parser, validator and executor."""
    schema = build_schema(schema_sdl)

    def purchase(
        info: Any, number: str, merchant: str, buyer: str
    ) -> dict[str, Any] | None:
        for order, tenant, customer, status, reason in ROWS:
            if (number, merchant, buyer) == (order, tenant, customer):
                return {
                    "number": order,
                    "state": status,
                    "payment": {"failureReason": reason},
                }
        return None

    def handle(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        result = graphql_sync(
            schema,
            payload["query"],
            variable_values=payload["variables"],
            root_value={"purchase": purchase},
        )
        return httpx.Response(200, json=result.formatted)

    return httpx.MockTransport(handle)


def configuration(kind: str, database: Path) -> MappingConfig:
    """Load one source mapping and the shared catalog."""
    source = json.loads((EXAMPLES / f"{kind}.json").read_text())
    if kind == "duckdb":
        source["database"] = str(database)
    return MappingConfig.model_validate(
        {
            "catalog": json.loads((EXAMPLES / "catalog.json").read_text()),
            "source": source,
        }
    )


async def main() -> None:
    """Render the same prompt with each configured source."""
    template = "Order {{ order.id }}: {{ order.failure_reason }}"
    scope = Scope(tenant_id="north", customer_id="sam")
    with tempfile.TemporaryDirectory() as directory:
        database = Path(directory) / "orders.duckdb"
        seed(database)
        for kind in ("duckdb", "graphql"):
            config = configuration(kind, database)
            source = config.source
            transport = (
                fixture_api(source.schema_sdl) if source.kind == "graphql" else None
            )
            async with httpx.AsyncClient(transport=transport) as client:
                resolver = FieldResolver(config, client=client)
                print(
                    kind, await resolver.render(template, entity_id="42", scope=scope)
                )


if __name__ == "__main__":
    asyncio.run(main())
