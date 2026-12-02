from __future__ import annotations

from unittest.mock import patch

import pytest
from jinja2.sandbox import ImmutableSandboxedEnvironment

from signal_siphon import GraphQLAdapter, JinjaHydrator, RESTAdapter, SQLAdapter
from signal_siphon.exceptions import SchemaError


def test_legacy_templates_use_immutable_sandbox() -> None:
    assert isinstance(JinjaHydrator().env, ImmutableSandboxedEnvironment)


@pytest.mark.asyncio
async def test_rest_rejects_multiple_segments_before_http() -> None:
    adapter = RESTAdapter("https://example.invalid", "orders")
    with patch("httpx.AsyncClient") as client, pytest.raises(SchemaError):
        await adapter.fetch("group/subgroup", ["status"])
    client.assert_not_called()


def test_legacy_fields_reject_query_syntax() -> None:
    gql = GraphQLAdapter(
        "https://example.invalid",
        "type Query { order(id: ID!): Order } type Order { id: ID }",
        "Order",
    )
    with pytest.raises(SchemaError):
        gql.build_query(["id name"])
    with pytest.raises(SchemaError):
        SQLAdapter("unused", "orders")._build_query(["two words"])
