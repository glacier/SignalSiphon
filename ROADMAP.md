# SignalSiphon roadmap

The 0.2 milestone is a stable field reference across DuckDB and GraphQL. Its acceptance test runs the same lookup and prompt against different physical schemas, including duplicate order IDs across tenants and explicit nulls.

Next, validate the mapping format against a second application dataset. Use that evidence to design bounded collection lookups and decide whether REST needs explicit route mappings. A follow-up release can expose the catalog to agent frameworks once the discovery and authorization requirements are demonstrated.
