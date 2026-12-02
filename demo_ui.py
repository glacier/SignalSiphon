"""Streamlit playground for the same canonical field mappings as the CLI demo."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

import httpx
import streamlit as st

from demo import configuration, fixture_api, seed
from signal_siphon import FieldResolver, Scope
from signal_siphon.exceptions import SignalHydratorError
from jinja2 import TemplateSyntaxError


async def preview(kind: str, template: str) -> str:
    """Render the template against a local synthetic source."""
    with tempfile.TemporaryDirectory() as directory:
        database = Path(directory) / "orders.duckdb"
        config = configuration(kind, database)
        source = config.source
        if source.kind == "duckdb":
            seed(database)
            transport = None
        else:
            transport = fixture_api(source.schema_sdl)
        async with httpx.AsyncClient(transport=transport) as client:
            resolver = FieldResolver(config, client=client)
            return await resolver.render(
                template,
                entity_id="42",
                scope=Scope(tenant_id="north", customer_id="sam"),
            )


st.title("SignalSiphon field explorer")
source_kind = st.radio("Data source", ["duckdb", "graphql"], horizontal=True)
prompt = st.text_area(
    "Order template", "Order {{ order.id }}: {{ order.failure_reason }}"
)
if st.button("Render"):
    try:
        st.text(asyncio.run(preview(source_kind, prompt)))
    except (SignalHydratorError, TemplateSyntaxError) as exc:
        st.error(str(exc))
