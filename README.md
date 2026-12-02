# SignalSiphon

Reference a field such as `order.failure_reason` in Python or Jinja and bind it to a data source with configuration. The included connectors look up one entity by ID, tenant and customer and return the requested scalar fields under their canonical names.

## Try the two-source example

From a checkout, using Python 3.12 or later:

```sh
uv run --extra duckdb python demo.py
```

Both lines should read `Order 42: Payment declined`, prefixed by the source name. The example creates a temporary DuckDB database and executes GraphQL against an in-process fixture through HTTPX. No server or credentials are required.

[The field catalog](examples/catalog.json) defines field names, scalar types and nullability. [The DuckDB mapping](examples/duckdb.json) maps the failure reason to a column; [the GraphQL mapping](examples/graphql.json) maps it to a nested selection. Both configurations specify the entity key and the tenant and customer keys.

To explore the same fixture interactively, run `uv run --extra ui streamlit run demo_ui.py`. Change the data source and render the same template again.

## Use a mapping

```python
import json
from pathlib import Path
from signal_siphon import FieldResolver, MappingConfig, Scope

config = MappingConfig.model_validate({
    "catalog": json.loads(Path("examples/catalog.json").read_text()),
    "source": json.loads(Path("examples/duckdb.json").read_text()),
})
resolver = FieldResolver(config)
scope = Scope(tenant_id="north", customer_id="sam")  # From authenticated host context.

# Inside an async function, with an existing database at the configured path:
data = await resolver.resolve(["order.failure_reason"], entity_id="42", scope=scope)
message = await resolver.render("Reason: {{ order.failure_reason }}", entity_id="42", scope=scope)
```

Configure a read-only DuckDB table or view with one row per scoped ID. Use a curated view for derived fields. For GraphQL, configure a root lookup that enforces all three arguments on the server. Pass an application-owned authenticated `httpx.AsyncClient` via `FieldResolver(config, client=client)` if needed. Scope values must come from the application. Data sources remain responsible for their access controls.

A nullable field returns Python `None`; an invisible or missing entity raises `EntityNotFound` from `signal_siphon.exceptions`. An unknown canonical field raises `SchemaError`. The mapped renderer accepts literal text and static `entity.field` expressions. Each request targets one entity on one source. The original Jinja hydrator, proxy and direct adapters remain available; the legacy SQL adapter is a query-text prototype.

## Development

Run `uv run --extra duckdb pytest`. Install the optional `langchain` extra for legacy LangChain entry points. See [the roadmap](ROADMAP.md).

## Upgrading from 0.1

Version 0.2 requires Python 3.12 or newer. Existing direct adapters and proxy imports remain available. Legacy Jinja rendering now uses an immutable sandbox. REST entity IDs must fit in one URL-safe segment. The SQL preview returns a query with a positional placeholder plus a separate `parameters` list. For scoped entity reads use `FieldResolver` and migrate each field using the example mappings.

## License and security

The Apache License applies to this project's code and examples. Dependencies retain their own licenses. See the [security policy](SECURITY.md) for deployment boundaries and private reporting.

Copyright 2026 Grace Li. Distributed under [Apache-2.0](LICENSE).
