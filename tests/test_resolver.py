from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from pydantic import ValidationError

from demo import configuration, fixture_api, seed
from signal_siphon import FieldResolver, Scope
from signal_siphon.exceptions import EntityNotFound, SchemaError
from signal_siphon.mapping import MappingConfig


@pytest_asyncio.fixture(params=["graphql", "duckdb"])
async def resolver(
    request: pytest.FixtureRequest, tmp_path: Path
) -> AsyncIterator[FieldResolver]:
    db = tmp_path / "order.duckdb"
    config = configuration(request.param, db)
    source = config.source
    if source.kind == "duckdb":
        seed(db)
        yield FieldResolver(config)
    else:
        async with httpx.AsyncClient(
            transport=fixture_api(source.schema_sdl)
        ) as client:
            yield FieldResolver(config, client=client)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("tenant", "customer", "status", "reason"),
    [
        ("north", "sam", "failed", "Payment declined"),
        ("south", "sam", "failed", "Card expired"),
        ("north", "lee", "paid", None),
    ],
)
async def test_scoped_contract(
    resolver: FieldResolver, tenant: str, customer: str, status: str, reason: str | None
) -> None:
    scope = Scope(tenant_id=tenant, customer_id=customer)
    fields = ["order.status", "order.failure_reason"]
    result = await resolver.resolve(fields, entity_id="42", scope=scope)
    assert result == {"order": {"status": status, "failure_reason": reason}}
    assert (
        await resolver.render(
            "{{ order.status }}: {{ order.failure_reason }}",
            entity_id="42",
            scope=scope,
        )
        == f"{status}: {reason}"
    )


@pytest.mark.asyncio
async def test_missing_scope(resolver: FieldResolver) -> None:
    with pytest.raises(EntityNotFound):
        await resolver.resolve(
            ["order.id"],
            entity_id="42",
            scope=Scope(tenant_id="north", customer_id="other"),
        )


@pytest.mark.asyncio
async def test_unmapped_reference(resolver: FieldResolver) -> None:
    with pytest.raises(SchemaError, match="Unknown canonical field"):
        await resolver.render(
            "{{ order.private_note }}",
            entity_id="42",
            scope=Scope(tenant_id="north", customer_id="sam"),
        )


def test_incomplete_mapping(tmp_path: Path) -> None:
    params = configuration("duckdb", tmp_path / "orders.db").model_dump()
    del params["source"]["fields"]["failure_reason"]
    with pytest.raises(ValidationError, match="must match"):
        MappingConfig.model_validate(params)


@pytest.mark.asyncio
async def test_field_named_like_dict_method(tmp_path: Path) -> None:
    path = tmp_path / "orders.db"
    seed(path)
    config = configuration("duckdb", path).model_dump()
    config["catalog"]["fields"]["items"] = {"kind": "string"}
    config["source"]["fields"]["items"] = "state"
    resolver = FieldResolver(MappingConfig.model_validate(config))
    result = await resolver.render(
        "{{ order.items }}",
        entity_id="42",
        scope=Scope(tenant_id="north", customer_id="sam"),
    )
    assert result == "failed"
