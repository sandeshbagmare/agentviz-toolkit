# Security and privacy

AgentViz is a **single-operator local toolkit**, not an authenticated service for
untrusted users. Its Python process, installed dependencies, dataset directory,
and artifact directory are part of the trust boundary. Keep the workbench on the
CLI's default `127.0.0.1` binding and run it with only the filesystem privileges
it needs. See [limitations](docs/limitations.md) before using sensitive or
adversarial data.

This document describes the current source implementation. The
[implementation contract](docs/CONTRACT.md) describes intended behavior; a
contract requirement alone is not evidence that a control works. Targeted test
results and remaining verification gaps are recorded in the
[security documentation report](docs/team/52-security-docs.md).

## Model and query boundary

The public chart interface accepts a dataset ID and a validated `ChartRequest`.
Chart types, aggregations, and filter operators come from finite lists; unknown
fields such as `sql`, `python`, `code`, and `path` are rejected. The application
checks selected columns against the source schema, quotes SQL identifiers, and
binds filter values as parameters. Dataset labels remain data, including labels
that look like instructions or SQL.

The optional LangChain integration exposes only `list_datasets`,
`inspect_dataset`, and `visualize_dataset`. The host must register files first.
These tools cannot register files, execute arbitrary Python or SQL, choose a
template, or supply a complete Plotly figure. Tool inspection omits preview
values and returns at most 50 column profiles. Chart tool results omit the
figure and rows, but include counts, strategy, warnings, and **local artifact
paths**. Column names, counts, warnings, and those paths may themselves be
sensitive. Prompt-injection defenses depend on restricted tool authority; no
claim is made that an LLM will ignore every hostile label.

`DataSource.fetch(sql, parameters)` and `DataSource.scalar(...)` are trusted
Python APIs that execute the caller's SQL. **They are not a SQL sandbox.** Do not
wrap them in an agent tool or expose them to browser input. Python library
callers already have the process's authority. DuckDB automatic extension
installation is disabled on dataset connections, but this is not an OS sandbox,
a general SQL permission system, or a network egress policy.

## Files and uploads

- Readers accept existing regular local CSV, TSV, Parquet, JSON-array,
  JSONL/NDJSON, and optionally XLSX files. URLs, UNC/device namespace inputs,
  glob patterns, directories, and unsupported suffixes are rejected at the
  dataset boundary. See the format details and validation caveats in
  [limitations](docs/limitations.md#supported-inputs).
- `Visualizer(allowed_roots=[...])` resolves paths and checks containment using
  path relationships, including resolved symlink targets. The engine checks
  again when opening a registered dataset for a chart. `allowed_roots=None`,
  the library default, allows any otherwise supported local file; an empty list
  allows none. Set roots explicitly in applications with narrower authority.
- The browser accepts one multipart `file`, not an arbitrary server-side path.
  It keeps only an allowed extension and uses a generated UUID filename under
  its internal uploads directory. Extension and declared MIME checks are input
  filters, not proof that a file is benign. Parsers still process untrusted
  bytes with the operator's privileges.
- `create_app(max_upload_mb=1024)` defaults to a 1,024 MiB file limit. A receive
  wrapper also caps the complete upload request at that limit plus 64 KiB of
  multipart overhead, including requests without `Content-Length`. Copying
  enforces the exact file limit in 64 KiB chunks. Empty uploads and failed
  registrations are rejected, and the destination upload is removed on those
  failure paths. Framework multipart spooling can also use temporary disk.

Resolved path checks cannot prevent every concurrent file or symlink replacement
between validation and opening. The toolkit does not isolate other local
processes running as the operator. Use private, operator-controlled directories
and do not allow another principal to replace files in them.

## Local browser boundary

The server accepts one `Host` header naming `localhost`, `127.0.0.1`, or `::1`.
Mutating requests with an `Origin` must match the request's scheme, local host,
and effective port. If `Origin` is absent, a supplied `Referer` must match; a
cross-site `Sec-Fetch-Site` is rejected. Duplicate `Host`/`Origin` headers and
malformed values used by these checks are rejected. There is no permissive CORS
middleware. Headerless command-line clients can still make local requests:
these checks are browser protections, **not authentication**.

There are no accounts, authorization rules, tenant boundaries, or application
TLS setup. Dataset IDs and chart UUIDs are lookup keys, not credentials. The
guards do not verify the peer's IP address; a non-browser client can send local
`Host` headers. Changing `--host` to expose the listener, forwarding its port,
or placing it behind a proxy does not create a safe shared service. A production
deployment requires a separately designed and reviewed security boundary.

Artifacts are served only through the process-local chart registry, with
validated IDs/kinds and an internal-directory check. Creating a file on disk
does not register it. Server chart responses replace library paths with artifact
URLs. HTTP and tool execution errors use fixed messages rather than exception
text or tracebacks. This does not redact sensitive content that is legitimately
present in dataset labels, previews, or chart values, and third-party host/log
configuration can create its own records.

The renderer escapes displayed strings, the UI uses text sinks for untrusted
content, and chart HTML is generated by the application. The workbench serves
Plotly JavaScript from the installed package, while exported HTML embeds it.
These controls do not constitute a browser or dependency vulnerability audit;
keep dependencies current and review exports before sharing them.

## Privacy, retention, and resources

The normal chart pipeline makes no external model request and requires no
provider API key. AgentViz has no built-in telemetry sender in this source tree.
The local workbench and generated charts do not require a CDN. Installing
packages, connecting an optional external model, browser extensions, and other
host software are separate network/privacy decisions. If you connect a model,
assess what your graph sends to that provider, including metadata and artifact
paths returned by tools.

Local does not mean ephemeral or redacted:

- The server retains uploaded files in `<data_dir>/uploads` and exports in
  `<data_dir>/artifacts`; the default directory is `.agentviz-data`. Python and
  CLI charts use the chosen output directory, defaulting to `artifacts`.
- Profiles include up to five preview rows. HTML and JSON artifacts contain
  plotted values/labels and disclosures; HTML includes executable Plotly
  JavaScript. An exported sample or aggregate can still reveal private data.
- Registries live in process memory and are lost on restart; files remain.
  There is no expiry, delete endpoint, retention policy enforcement, encryption
  layer, or secure erasure feature. Stop the workbench before manually removing
  unneeded files. Browser downloads and backups need their own cleanup.
- XLSX conversion uses a temporary JSONL file cleaned up when its `DataSource`
  closes. This normal cleanup is not a guarantee after abrupt process/OS failure
  and does not cover every dependency's scratch storage.
- Row caps and DuckDB's `memory_limit` do not bound total process RSS, serialized
  bytes, expanded input size, disk use, concurrency, or elapsed time. There is no
  enforced per-job timeout or total storage quota. See
  [resource limits](docs/limitations.md#resource-bounds-are-not-resource-isolation).

For stronger isolation, an operator can add OS-level resource/egress controls,
restricted directories, and a low-privilege worker. These are deployment
recommendations, not controls supplied by this package.

## Reporting a vulnerability

Do not include real datasets, credentials, absolute private paths, or exploitable
details in a public issue. Check the repository's Security tab for an enabled
private reporting channel. If none is available, ask the maintainers for a
private contact route without disclosing the exploit publicly. Include the
affected version, platform, minimal synthetic input, reproduction steps,
expected/observed behavior, and impact. No response-time or historical-version
support guarantee is stated here.
