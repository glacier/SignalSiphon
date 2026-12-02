"""Resolve canonical entity fields from Python or simple Jinja templates."""

from __future__ import annotations

from collections.abc import Iterable
from types import SimpleNamespace
from typing import Any

import httpx
from jinja2 import StrictUndefined, nodes
from jinja2.sandbox import SandboxedEnvironment

from .exceptions import SchemaError
from .mapped_sources import DuckSource, GraphSource
from .mapping import DuckMapping, MappingConfig, Scope


class FieldResolver:
    """Bind one canonical entity catalog to a configured data source."""

    def __init__(
        self, config: MappingConfig, *, client: httpx.AsyncClient | None = None
    ) -> None:
        self.catalog = config.catalog.model_copy(deep=True)
        source = config.source.model_copy(deep=True)
        self.source = (
            DuckSource(source)
            if isinstance(source, DuckMapping)
            else GraphSource(source, client)
        )
        self.env = SandboxedEnvironment(undefined=StrictUndefined, autoescape=False)

    async def resolve(
        self, fields: Iterable[str], *, entity_id: str, scope: Scope
    ) -> dict[str, Any]:
        """Return requested canonical fields nested under the entity name."""
        names = []
        for path in dict.fromkeys(fields):
            entity, _, field = path.partition(".")
            if entity != self.catalog.entity or field not in self.catalog.fields:
                raise SchemaError(f"Unknown canonical field: {path}")
            names.append(field)
        data = await self.source.read(names, entity_id, scope) if names else {}
        types = {
            "string": (str,),
            "integer": (int,),
            "boolean": (bool,),
            "number": (float, int),
        }
        for name in names:
            spec = self.catalog.fields[name]
            value = data[name]
            if value is None and spec.nullable:
                continue
            if type(value) not in types[spec.kind]:
                raise SchemaError(f"Unexpected type for {self.catalog.entity}.{name}")
        return {self.catalog.entity: data}

    async def render(self, template: str, *, entity_id: str, scope: Scope) -> str:
        """Render trusted literal text and static entity.field expressions."""
        fields = []
        for statement in self.env.parse(template).body:
            if not isinstance(statement, nodes.Output):
                raise SchemaError(
                    "Mapped templates support static field references only"
                )
            for expr in statement.nodes:
                if isinstance(expr, nodes.TemplateData):
                    continue
                if not isinstance(expr, nodes.Getattr) or not isinstance(
                    expr.node, nodes.Name
                ):
                    raise SchemaError("Expected a static entity.field reference")
                fields.append(f"{expr.node.name}.{expr.attr}")
        context = await self.resolve(fields, entity_id=entity_id, scope=scope)
        entity = self.catalog.entity
        # Attribute lookup must preserve canonical keys such as "items" or "values".
        return self.env.from_string(template).render(
            {entity: SimpleNamespace(**context[entity])}
        )
