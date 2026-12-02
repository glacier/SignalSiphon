# Security

## Reporting a vulnerability

Use the [private vulnerability reporting page](https://github.com/glacier/SignalSiphon/security/advisories/new) if available. If GitHub does not offer private reporting, open an issue asking the maintainer for a private contact channel and leave out vulnerability details. Include the affected version, component, impact, and a minimal synthetic example in the private report. Keep customer records and credentials out of reports.

## Deploying a resolver

- Load catalogs, source mappings, GraphQL schemas, endpoints and database paths from application-controlled configuration. A mapping determines what the application can read.
- Supply tenant and customer IDs from an authenticated session. The host must authorize use of the catalog and entity; every mapped field is available to a caller of that resolver. Define different catalogs when callers need different field permissions.
- For DuckDB, use a trusted database file with filesystem permissions appropriate for its contents. Lookups open the database read-only and bind all three scope values. A read-only connection still has access to the records and views in that database.
- For GraphQL, use an HTTPS endpoint and a client with credentials scoped to that service. The server must enforce the tenant and customer arguments. The client validates the query shape but cannot establish whether a remote resolver enforces ownership.
- Use the static mapped renderer for field substitution. Legacy Jinja and LangChain templates are for trusted application authors. Keep secrets, callables and privileged service objects out of template context. Rendered text is plain text; escape it for any HTML destination.
- Direct adapters are low-level interfaces with their own data access behavior. The legacy REST adapter can return whole records. Apply application-level authorization before exposing any adapter through an agent tool.

## Dependency checks

CI runs the test suite and checks published advisories for the installed runtime dependencies. Review audit findings and dependency update pull requests before cutting a release. These checks cover known advisories and do not replace source or deployment review.
