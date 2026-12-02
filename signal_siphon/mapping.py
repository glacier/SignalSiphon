"""Declarative mappings between canonical scalar fields and physical sources."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


Name = Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_]*$")]
FieldPath = Annotated[
    str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)*$")
]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class Scope(Model):
    """Trusted request context supplied by the host application."""

    tenant_id: Annotated[str, Field(min_length=1)]
    customer_id: Annotated[str, Field(min_length=1)]


class FieldSpec(Model):
    """Define the type and nullability shared by all sources."""

    kind: Literal["string", "integer", "boolean", "number"] = "string"
    nullable: bool = False


class Catalog(Model):
    entity: Name
    fields: dict[Name, FieldSpec] = Field(min_length=1)


class Keys(Model):
    """Source column or argument names that scope each entity lookup."""

    id: Name
    tenant: Name
    customer: Name

    @model_validator(mode="after")
    def distinct(self) -> Keys:
        if len({self.id, self.tenant, self.customer}) != 3:
            raise ValueError("Entity, tenant and customer keys must be distinct")
        return self


class DuckMapping(Model):
    kind: Literal["duckdb"]
    database: str
    table: Name
    keys: Keys
    fields: dict[Name, Name]


class GraphMapping(Model):
    kind: Literal["graphql"]
    endpoint: str
    schema_sdl: str
    root: Name
    keys: Keys
    fields: dict[Name, FieldPath]


class MappingConfig(Model):
    catalog: Catalog
    source: Annotated[DuckMapping | GraphMapping, Field(discriminator="kind")]

    @model_validator(mode="after")
    def complete(self) -> MappingConfig:
        if self.catalog.fields.keys() != self.source.fields.keys():
            raise ValueError("Source fields must match the canonical catalog")
        return self
