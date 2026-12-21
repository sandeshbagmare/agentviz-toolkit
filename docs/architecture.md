# Architecture

AgentViz turns explicitly registered local tabular files into interactive Plotly charts. The model-facing interface is a small chart language: the host validates a `ChartRequest`, DuckDB scans and reduces the source, and Plotly renders the bounded result. The application does not execute model-written Python or SQL.

This page describes the source inspected on **2026-11-26**. The [implementation contract](CONTRACT.md) defines the shared interfaces; source links below show where each responsibility lives. Architectural limits are deliberate disclosures, not claims that every input or workload succeeds. Provider research under [research/](research/) uses public sources and makes no claim to recover proprietary assistant implementations.

## Pipeline and ownership

```mermaid
flowchart TD
    Host[Trusted Python host or CLI] -->|register a local file| Engine[Visualizer registry]
    Browser[Local browser] --> Web[FastAPI workbench]
    Web -->|one upload; random stored name| Upload[Managed upload directory]
    Upload -->|register| Engine
    Model[Optional LLM / LangGraph caller] --> Tools[Three LangChain tools]
    Tools -->|registered ID and ChartRequest| Engine
    Web -->|registered ID and ChartRequest| Engine
    Engine -->|open per operation| Source[Fresh DataSource and DuckDB connection]
    Engine -->|registration| Profile[Profile exact counts and bounded preview]
    Engine -->|chart request and cached profile| Planner[Planner validates axes and resolves auto]
    Planner --> Query[Generated schema-bound SQL]
    Source --> Profile
    Source --> Query
    Files[Validated local source file] --> Source
    Query --> Result[QueryResult: bounded rows and disclosures]
    Result --> Renderer[Pure Plotly renderer]
    Renderer --> Writer[Engine writes HTML and JSON]
    Writer --> Local[Library result with absolute artifact paths]
    Local -->|metadata; no figure or rows| Tools
    Local -->|strip paths; add registered URLs and figure| Web
    Web --> Browser
```

Registration and chart creation are separate operations. `Visualizer.register()` resolves the file, checks optional allowed roots, opens a source, creates a profile and stores an ID-to-path/profile entry. Failed registration does not create a registry entry. Explicit IDs must be nonempty and unused; otherwise the engine generates a UUID hex ID.

`Visualizer.chart()` retrieves the entry, validates the request, plans it against the cached profile, rechecks the resolved path and opens a fresh source. The query layer revalidates column names against the live schema, creates a bounded `QueryResult`, and closes the connection before rendering. The same planned request reaches the query and renderer. The engine then writes UUID-named HTML and Plotly JSON and returns `ChartResult`.

| Module | Responsibility and important boundary |
| --- | --- |
| [`models.py`](../src/agentviz/models.py) | Pydantic v2 request/result models; unknown fields forbidden; enum choices and numeric/list limits validated. |
| [`source.py`](../src/agentviz/source.py) | Local file validation, format readers, identifier quoting and one owned DuckDB connection exposing view `data`. `fetch()` and `scalar()` accept trusted application SQL. |
| [`profile.py`](../src/agentviz/profile.py) | Exact row/null counts, labelled approximate distinct counts, type kinds and JSON-safe preview. Rejects more than 200 columns. |
| [`planner.py`](../src/agentviz/planner.py) | Resolves `auto`, fills compatible missing axes and checks explicit axes/filter columns. Returns a copy of the request. |
| [`query.py`](../src/agentviz/query.py) | Builds allowlisted SQL, binds filter values, excludes unusable values, performs reductions and enforces the final output row cap. |
| [`renderer.py`](../src/agentviz/renderer.py) | Converts standard row aliases into a Plotly `Figure`; escapes display strings, uses a restrained theme and shows counts/strategy/warnings. No file I/O. |
| [`engine.py`](../src/agentviz/engine.py) | Registry, path authorization, orchestration and artifact persistence. Profiles are copied when returned; connections are not stored in the registry. |
| [`integrations/langchain.py`](../src/agentviz/integrations/langchain.py) | Optional tools over an existing registry; concise JSON responses and sanitized errors; no file-registration tool. |
| [`cli.py`](../src/agentviz/cli.py), [`__main__.py`](../src/agentviz/__main__.py) | `profile`, `chart`, `serve` and `benchmark` adapters; readable error messages and nonzero failure exits. |
| [`server.py`](../src/agentviz/server.py), [`static/`](../src/agentviz/static/) | Optional local HTTP adapter and browser UI; managed uploads, registered artifacts and local Plotly JavaScript. |
| [`benchmark.py`](../src/agentviz/benchmark.py) | Deterministic synthetic workload and machine-specific measurement. See [benchmark notes](../benchmarks/README.md) for evidence and interpretation. |

The base package requires Python >=3.11, DuckDB, Plotly and Pydantic. Web, agent-framework and Excel dependencies are optional extras in [`pyproject.toml`](../pyproject.toml). Core chart generation requires no provider API key. A connected model is a caller of the chart API, not part of the file reader or renderer.

## Files, profiles and lifetime

The source adapter accepts existing regular local CSV, TSV, Parquet, JSON-array, JSONL and NDJSON files. XLSX uses the optional `excel` extra. URLs, UNC paths, glob patterns, directories and unsupported suffixes are rejected. CSV/TSV readers use strict parsing without silently ignoring malformed records. JSON inputs must contain object records; validation checks records incrementally before constructing the DuckDB view. Nested fields can appear in metadata but are classified separately from plottable scalar types.

XLSX reads the first worksheet with its first row as unique nonempty headers. `openpyxl` runs in read-only/data-only mode with external links disabled; cached values are converted row by row to temporary JSONL. AgentViz does not calculate spreadsheet formulas. The temporary conversion is cleaned when the source closes. This is conversion, not native querying of every spreadsheet feature.

Profiling performs an aggregate scan for row/null/distinct statistics and fetches at most five preview rows. Distinct counts are approximate and warnings say so. Preview strings are clipped to 200 characters; dates/times become ISO strings, finite decimals remain strings to preserve precision, binary values become bounded hex, and nonfinite values become JSON null. Nested preview structures are converted recursively; five rows do not imply a small byte payload.

Profiles are cached at registration. Registry entries and the web artifact index live only in the current process; files/artifacts on disk are not automatically rediscovered after restart. Keep a registered source stable. A changed file can make the cached count/type profile stale even though query-time identifiers are checked against the reopened source. Re-register changed content under a new ID for a fresh profile. There is no snapshot isolation, file fingerprint cache invalidation or persistent catalog.

Each operation owns and closes its own `DataSource`; its connection must remain on its creating thread. Registry locks protect lookup/update structures, not a shared analytical connection. Separate concurrent operations can each consume their configured DuckDB memory budget.

## Chart language and row aliases

`ChartRequest` permits `auto`, `bar`, `line`, `scatter`, `histogram`, `heatmap`, `box` and `pie`. Aggregations are `count`, `sum`, `mean`, `min`, `max` and `median`; `mean` maps to SQL `AVG`. Defaults are `max_points=2000`, `top_k=20` and `bins=40`. Valid ranges are 20..50,000 points, 1..200 top groups, 2..200 bins, a 200-character title, at most 20 filters, and at most 1,000 values per `in` filter. The [models](../src/agentviz/models.py) are the definitive schema.

Auto selection prefers temporal + numeric -> line; categorical/boolean + numeric -> bar; two numeric -> scatter; one numeric -> histogram; category-only -> count bar. Explicit selections are validated and respected where compatible. Empty sources, missing columns, unsupported axes and all-null selected axes fail with a usable error. Heatmaps require both axes and normalize aggregation to `count` in v0.1.

The query/renderer contract uses aliases, never original column names as dictionary keys:

| Chart | Query row | Reduction and meaning |
| --- | --- | --- |
| Bar / pie | `x`, `y`, optional `color` | Group by `x` and optional `color`; `y` is the requested aggregate, or row count when aggregation is `count`/no measure is selected. Sort by descending aggregate with value tie-breaks; keep at most `min(top_k, max_points)` output groups and warn on truncation. |
| Line | `x`, `y`, optional `color` | Aggregate repeated `x` within each color series. If the grouped output exceeds the global point budget, use numeric/temporal equal-width x bins and recompute the requested aggregate from original eligible rows. |
| Scatter | Actual `x`, actual `y`, optional `color` | Return all eligible observations when they fit; otherwise take the deterministic value-hash sample described below. No synthetic point coordinates. |
| Histogram | `x` = bin center, `y` = exact bin count | SQL computes at most `min(bins, max_points)` equal-width bins, including empty bins. Constant eligible data yields one bin. Renderer uses bar marks and does not re-bin. Color is not part of the histogram query contract. |
| Heatmap | `x`, `y`, `count` | Count-only observed axis pairs. Keep at most `max_points` highest-count cells with a warning when truncated. `y` is an axis, never the aggregate measure. Color/other aggregation choices are ignored with a query warning. |
| Box | Actual `y`, optional `x`/`color` | Bound original observations using the same deterministic sample policy as scatter. Plotly computes distribution summaries from the returned observations; a sampled box plot does not promise exact full-source quartiles/outliers. |

`top_k` currently applies to bar/pie output groups. With color, these are `(x, color)` groups across all series, not a promise to retain every series for each selected x category. Heatmap uses `max_points`; `bins` controls histograms. Line bin counts are allocated from `max_points`, not from the histogram `bins` setting.

### Reduction details that affect interpretation

- **Filtering:** operators come from fixed maps; values are SQL bind parameters. Filters are ANDed. `eq`/`ne` with `None` map to `IS NULL`/`IS NOT NULL`; `is_null`/`not_null` are explicit alternatives; an empty `in` list matches no rows. `count` counts eligible records and ignores a selected y measure.
- **Eligibility:** user-filtered rows may still have null/nonfinite required axes/measures or nonfinite numeric color values. Query warnings disclose their exclusion. Null color labels are retained. No eligible rows yields an empty result and an explicit warning rather than fabricated observations.
- **Lines:** x bin centers use double precision; temporal centers are expressed in UTC with a warning. Means and medians are recomputed from original eligible observations, not averages/medians of intermediate group summaries. When color-series count itself exceeds the global point budget, the query retains the most frequent series by source row count and warns before allocating bins across them.
- **Histogram precision:** SQL counts are exact for the implemented double-precision bin boundaries. The maximum value belongs to the final bin. Exact counts do not imply arbitrary-precision bin-edge placement.
- **Sampling:** scatter/box order projected values by DuckDB `hash(...)` and then their values, taking at most `max_points`. This is deterministic value-hash selection for a fixed DuckDB version and unchanged data, not a uniform random sample. Duplicates share a hash and can cluster in the selected set. It does not guarantee group representation, preserved outliers or version-independent sample membership.
- **Output conversion:** plotted decimals convert to double precision with a warning; nonfinite aggregate results become null with a warning. Preview decimal strings and plotted numeric decimals therefore have different precision policies.

The renderer receives these reduced rows rather than the complete file. It uses SVG scatter up to 1,000 returned points and WebGL scatter above that threshold, limits visible legends, and includes the strategy/count/warnings in layout metadata and visible disclosure text. Browser zoom/pan manipulates that returned figure; it does not rerun DuckDB at a finer resolution. A truncated pie's percentages describe the retained groups, not a guaranteed share of every source group.

## Counts, row bounds and resource limits

| Field | Definition |
| --- | --- |
| `source_rows` | Exact source record count before user filters for the chart query. |
| `filtered_rows` | Record count after user filters, before chart-specific null/nonfinite exclusions. |
| `plotted_rows` | `len(QueryResult.rows)` after reduction. It counts returned groups, bins, cells or observations as appropriate, not represented source records. |
| `strategy`, `warnings` | Human-readable explanation of aggregation, sampling, binning, truncation, precision conversions and exclusions. |

For example, a count bar can report 10,000,000 source rows, 2,000,000 filtered rows and 20 plotted rows. Those 20 rows are output groups, not evidence that only 20 source records were counted. A histogram can have more plotted bin rows than filtered records because empty bins are included. A sum of retained heatmap counts can be smaller than eligible rows after pair truncation. There is no separate public `eligible_rows` field; exclusions are disclosed through warnings.

The query layer checks its final `QueryResult` has `plotted_rows <= max_points`; the budget is global across series. Constructing a `QueryResult` directly is a trusted library operation, not a separate resource-enforcement boundary. Internal queries may fetch one additional candidate to detect truncation. The renderer can also form a heatmap matrix with missing cells: the query-row bound is not a bound on every serialized array length, cell slot or Plotly trace.

The default DuckDB connection uses `memory_limit='512MB'` and two threads. An in-memory DuckDB connection can scan files and spill supported work to temporary disk. DuckDB documents both out-of-core support and cases that can still exhaust memory, especially complex blocking/aggregate workloads. Its memory limit is not a hard process-RSS limit. See [workload tuning](https://duckdb.org/docs/1.4/guides/performance/how_to_tune_workloads) and [memory-limit scope](https://duckdb.org/docs/1.4/configuration/pragmas#memory-limit).

No hard total byte/token/RSS/CPU/runtime bound follows from these settings. Long labels, nested preview values, many registered datasets, multiple concurrent jobs, JSON validation, XLSX expansion, native parsers, Plotly serialization and the embedded JavaScript bundle consume additional resources. The implementation does not provide a general query deadline/cancellation service, scratch/artifact quota, archive-expansion budget, model-token quota or global concurrency scheduler. A final `LIMIT` bounds fetched rows, not necessarily the scan, sort or aggregate work required to find them. Benchmark results are machine/workload evidence, not universal capacity claims.

## Safe model boundary

The host registers files before exposing [`create_visualization_tools()`](../src/agentviz/integrations/langchain.py). Tools are limited to:

| Tool | Model-visible result |
| --- | --- |
| `list_datasets` | Registered dataset IDs plus row/column counts; no preview values. |
| `inspect_dataset` | Metadata for at most the first 50 columns plus counts/warnings; a truncation warning for wider schemas; no preview values. |
| `visualize_dataset` | Validated `ChartRequest` execution; chart ID/type, counts, strategy, warnings and local artifact paths. No figure, HTML or query rows. |

`ChartResult.tool_payload()` excludes the potentially large figure. It intentionally retains absolute local artifact paths for the local host; web responses have a separate serializer. This bounds returned content by shape and row/column policy, not a strict byte/token maximum.

Unknown request fields are rejected. Column names must match the live schema and are quoted with `quote_identifier()`. Operators, aggregate names and query shapes are application-owned; filter values remain parameters. A hostile column name is an identifier to look up, never a SQL fragment or instruction. This boundary reduces model authority; it does not claim to make a model immune to prompt injection or guarantee analytically appropriate chart choices.

`DataSource.fetch()` and `.scalar()` remain trusted developer APIs. They are not an SQL sandbox and must not be wrapped as tools accepting arbitrary model SQL. DuckDB warns that untrusted SQL executes with the host user's privileges and requires appropriate isolation; its configuration is defense in depth rather than an OS sandbox. See [DuckDB's security model](https://duckdb.org/docs/1.4/operations_manual/securing_duckdb/overview).

AgentViz has no built-in provider call. Wiring a real external model into a LangGraph/LangChain application can send metadata, names and tool results to that provider according to the host's choices. Model-free/offline chart execution does not establish that an externally connected agent is offline. Hosts handling sensitive schema names or artifact paths must decide what to disclose and redact.

## Local web security and artifacts

The CLI binds `127.0.0.1` by default. The app is for one trusted local operator, with no accounts or tenant isolation. Its HTTP policy is implemented in [`server.py`](../src/agentviz/server.py):

- Accept exactly one multipart file with a supported suffix and compatible declared content type; keep only the validated suffix when generating the internal UUID filename. A declared MIME type is not proof of file safety; registration still parses it.
- Count ingress upload-body bytes, allowing the configured file limit plus 64 KiB multipart overhead; check declared `Content-Length` when present. The save loop separately enforces the actual file-byte limit in 64 KiB chunks. Framework upload handling can spool to temporary storage before this copy; this is not a claim that bytes stream directly from the socket to their final file. See [FastAPI's upload-file behavior](https://fastapi.tiangolo.com/tutorial/request-files/).
- Constrain the server's `Visualizer` to its managed upload directory. HTTP callers supply IDs or uploaded bytes, never local source paths. Failed saves/registrations remove their managed partial file.
- Require a single local Host (`localhost`, `127.0.0.1` or `::1`). For mutations, validate a supplied Origin against the request's exact scheme/host/port, otherwise validate a supplied Referer; reject cross-site Fetch Metadata. No permissive CORS middleware is installed. Requests with neither Origin nor Referer are allowed for local nonbrowser clients. These checks are not authentication. Origin/Referer and Fetch Metadata are defense-in-depth signals; see [OWASP's CSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
- Serve artifacts only by a registered 32-character lowercase hex chart ID and `html`/`json` kind, validating the resolved parent and expected filename. No generic dataset/artifact-directory file mount is exposed.
- Return chart metadata, figure JSON and `html_url`/`json_url`; remove `html_path` and `json_path`. Error handlers use fixed messages rather than raw exceptions/tracebacks. Responses add `nosniff` and `no-referrer` headers.

The browser renders the returned figure with `Plotly.react`, assigns untrusted labels/preview text through text DOM APIs, and accepts only expected same-origin artifact URLs. Plotly JavaScript comes from `/static/plotly.min.js` in the installed package rather than a CDN. Exported HTML embeds that library using `include_plotlyjs=True`, which Plotly documents as self-contained/offline output. The engine adds an escaped, readable summary alongside the interactive figure; the companion JSON includes figure metadata. See [Plotly's HTML exporter](https://plotly.com/python-api-reference/generated/plotly.io.to_html.html).

### What this boundary does not protect

| Boundary | Remaining trust or limitation |
| --- | --- |
| Local Python API | `allowed_roots=None` permits any supported local file accessible to the process; an empty root list permits none. Trusted Python callers also have direct process/filesystem authority. |
| File containment | Resolved root checks include symlinks at check time and run again before charting. They do not remove a malicious local check/open race or provide an immutable snapshot of a changing file. |
| Native readers / DuckDB | Parsers run in the application's process. The source disables known-extension automatic installation, but does not impose OS network denial, disable all external-access capabilities, or establish a hostile-file sandbox. |
| Local HTTP | A UUID is a lookup key, not a credential. Local processes can call the app; loopback and browser guards do not supply authorization, TLS or production multitenant isolation. Binding beyond loopback needs a separately designed deployment/security model. |
| Generated HTML | Interactive artifacts contain executable application/Plotly JavaScript and chart data. Labels are escaped, but there is no separate sandboxed artifact origin or restrictive CSP boundary. Anyone receiving an artifact can read its embedded data. |
| Availability / persistence | Size and point limits are partial controls. There is no job queue, hard resource sandbox, persistent registry, automatic storage cleanup policy or multiworker shared catalog. |

Broader hostile-data service deployment would require explicit process isolation, resource/time/storage quotas, authentication/authorization and artifact-origin policy. Those are future engineering work, not properties supplied by choosing a declarative chart request.

## Extension points and future backends

Keep extensions at the existing boundaries rather than introducing an execution escape hatch:

1. **A file format** adds an explicit local source adapter, suffix/dependency handling, parser/resource policies and real format tests. It does not imply support for arbitrary archives, pickles, remote URLs or every possible file type.
2. **A chart/reduction** updates the request enum, planner compatibility, query aliases/reduction/disclosures, renderer and shared fixtures together. Preserve a global output bound and count definitions; fail clearly if a reduction cannot preserve the promised meaning.
3. **An agent framework/provider** wraps an existing `Visualizer` and validated chart language. Preserve registration authority in the host; do not grant model SQL, executable callbacks or arbitrary figure dictionaries.
4. **A persistent/multiuser service** needs a new catalog, ownership/authentication model, immutable storage strategy and job/resource lifecycle. The in-process registry should not be mistaken for those services.

**Datashader is future work, not a current dependency or backend.** Its documented pipeline aggregates data to a fixed-size representation before transformation, colormapping and embedding. That could support dense full-population pixel aggregation where sampled scatter loses density detail. It changes the visible unit from retained observations to pixel aggregates and requires explicit dimensions, bounds, count/measure semantics and interaction policy. It is not equivalent to the existing value-hash sample or Plotly WebGL switch. See the [official Datashader pipeline](https://datashader.org/getting_started/Pipeline.html) and [project research](research/13-datashader.md).

**Vega/Vega-Lite are future rendering/grammar options, not the current `ChartRequest` syntax.** Vega defines interactive visualizations using JSON specifications of data, scales, marks and related components; Vega-Lite provides higher-level mark/encoding and composition specifications. AgentViz currently accepts neither arbitrary grammar nor their data loaders/transforms. A future controlled compiler could emit a restricted specification from validated requests and bounded query rows, with local assets and the same disclosures. Accepting arbitrary model-generated Vega JSON would create a broader surface needing its own data-loading/expression/security review. See the [Vega specification](https://vega.github.io/vega/docs/specification/), [Vega-Lite view specification](https://vega.github.io/vega-lite/docs/spec.html) and [project research](research/14-vega.md).

External sources explain technology capabilities and tradeoffs; they do not prove that AgentViz implements every capability. Runtime, browser, adversarial and benchmark evidence belongs in the project tests/reports and recorded benchmark results.
