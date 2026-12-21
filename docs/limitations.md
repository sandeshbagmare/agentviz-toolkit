# Limits and interpretation

AgentViz v0.1 turns supported **local tabular files** into a restricted set of
interactive charts. It is not a universal file interpreter, autonomous analysis
environment, or production shared data service. The
[security and privacy guide](../SECURITY.md) explains the trust boundary. This
page describes behavior and limits observed in the current implementation;
recommendations are labeled as such.

## Supported inputs

| Input | Current reader behavior |
| --- | --- |
| `.csv` | Comma-delimited, header row, quoted fields; DuckDB infers types. |
| `.tsv` | Tab-delimited, header row; otherwise the CSV reader's restrictions. |
| `.parquet` | One local Parquet file through DuckDB. |
| `.json` | A JSON array of object records; not an arbitrary JSON document. |
| `.jsonl`, `.ndjson` | Newline-delimited object records; not arrays/scalars per line. |
| `.xlsx` | Optional `excel` extra; first worksheet, first row as nonempty unique column names, streamed conversion to local temporary JSONL. |

The supplied suffix is part of format selection. Files must exist and be regular
local files. URLs, cloud/object-store paths, UNC/device namespace inputs,
directories, and globs are not dataset inputs. ZIP archives, compressed CSV
suffixes, XLS/XLSM, databases/SQL connections, PDFs, images, audio, documents,
and other arbitrary files have no reader. There is no reader-plugin discovery
or automatic extension installation during dataset ingestion. Convert other
sources into one supported tabular format outside this toolkit.

CSV/TSV use strict parsing rather than silently skipping bad rows. JSON records
are checked for object shape and malformed/nonstandard numeric values. Empty or
whitespace-only `.json` files are rejected; use `[]` for a valid empty JSON
dataset. Valid empty input can be profiled but cannot produce a chart.

Type inference follows the parser, not a business schema supplied by the user.
Dates represented as strings can remain categorical. Mixed columns may become
text or fail parsing; this is not automatic data cleaning. Nested JSON objects
and arrays can appear in profiles as `other`; the planner does not flatten them
or accept them as ordinary scalar axes. A file being readable does not mean it
contains a meaningful chart. Empty and non-plottable datasets cannot be
automatically charted.

XLSX is not an Excel calculation engine: formulas are not evaluated. It reads
cached values with `data_only=True`; an uncached formula may appear null. Other
worksheets, formatting, merged-cell layout, charts, and workbook interaction
are not reproduced. Read-only streaming reduces Python-side worksheet loading
but is not a decompression, memory, or time budget for a hostile workbook.

## Profiles and source changes

Profiles contain exact source-row and null counts, approximate distinct counts
that exclude SQL nulls, and at most five preview rows. The approximate distinct
counts are labeled in warnings. Public profiles reject more than 200 columns;
this is a metadata limit, not a limit on work needed to open/inspect a file.
Preview strings are truncated at 200 characters. Dates use ISO strings,
decimals retain precision as strings in previews, and nonfinite numbers become
JSON null with a warning. Nested containers and long column names mean these
row/column/string limits are **not a total byte or token budget**.

Registration caches a profile and stores a source path; it does not freeze or
copy a library caller's input. Charts reopen the current file. If it changes,
the cached profile and new query can disagree, including schema/type failures.
Re-register the changed file under a new ID, and use stable input files for
reproducible work. The server stores its own upload copy, but another process
with filesystem access could still alter it. There is no content hashing,
versioned registry, or automatic refresh.

## What each chart means

Every chart result reports source, filtered, and plotted row counts plus a
strategy and warnings. `source_rows` is before request filters;
`filtered_rows` is after those filters and before removal of unsuitable
axis/measure values. `plotted_rows` counts returned query rows, not the number
of source observations those rows represent, visual marks, or a heatmap's full
rendered grid. Inspect warnings for null/nonfinite exclusions as well as data
reduction.

| Chart | Reduction and interpretation |
| --- | --- |
| Bar / pie | Group by x and optional color, aggregate/count, retain the largest groups. `top_k` limits output groups across color series, with `max_points` also enforced. Omitted groups are not an automatic Other category; pie shares describe retained groups. |
| Line | Aggregate repeated x within each color series. When needed, use equal-width numeric/temporal x bins and recompute aggregates from original rows. Excess color series can also be dropped with a warning. Binning can hide short spikes or irregular timing. |
| Scatter | Keep actual eligible x/y points up to the row cap using deterministic value-hash order and stable value tie-breaks. |
| Histogram | Exact SQL counts in equal-width bins, drawn as bars. Constant values use one bin. Boundaries use double precision, including the maximum in the last bin. |
| Heatmap | **Counts only** for x/y pairs in v0.1. Other aggregations and color are ignored with a warning. Keep highest-count cells if the cap is exceeded; omitted cells are not known zeroes. |
| Box | Plot eligible observations, with the same bounded value-hash selection when needed. Quartiles/whiskers summarize retained observations, not necessarily the full source distribution. |

Value-hash selection is repeatable for a fixed DuckDB version and fixed data;
it is **not a uniform random sample**. Duplicate projected values share a hash
and can dominate the retained subset. Rare points/outliers can be absent.
Neither exact population quantiles nor sampling-error guarantees are provided.

The query excludes null/nonfinite required axes/measures and nonfinite numeric
colors, reporting omissions. Null categorical color labels are retained.
Decimals plotted as numbers are converted to double precision. Binning can
lose precision for very large/close values, and timezone-aware labels are
normalized to UTC. Histograms ignore color. Read disclosures rather than
assuming every requested setting affected the result.

`auto` is a type-based starting point, not statistical reasoning about a
question, units, causation, uncertainty, bias, or the best chart. Explicit
columns and compatible types still require validation. Arbitrary SQL,
calculated expressions, custom transforms, unrestricted Plotly specifications,
and executable analysis code are outside `ChartRequest`.

## Resource bounds are not resource isolation

The current request limits are 2,000 output rows by default, 20-50,000 allowed
`max_points`, 1-200 `top_k`, 2-200 histogram bins, at most 20 filters, at most
1,000 values per `in` filter, and a title of at most 200 characters. Tool
inspection returns the first 50 column profiles with truncation disclosure.

These limits protect particular output dimensions. They do not provide a hard
bound on:

- Python, DuckDB, Plotly, or browser memory. DuckDB's default `512MB` memory
  setting is not a total process RSS limit; native parsers, conversions,
  strings, nested values, Plotly figures, and serialization have other costs.
- Input scan/query time. Exact counts/profiling and aggregation/sorting can scan
  all rows even for a small final chart. There is no enforced job timeout,
  cancellation API, rate limit, admission control, or concurrency quota.
- Serialized chart/profile/tool bytes or tokens. Large strings and many
  registered datasets can produce large responses. The browser receives a
  figure on chart creation; tool results omit it. Standalone HTML also embeds
  the Plotly JavaScript bundle in each file.
- Expanded XLSX/JSON input, dependency scratch space, or accumulated storage.
  The upload limit controls received bytes, not decompressed content. There is
  no aggregate upload/artifact quota or automatic retention cleanup. Chart JSON
  request bodies have no separate application-level total-byte cap.

The browser upload cap defaults to 1,024 MiB per file and is configurable via
`--max-upload-mb` or `create_app`. The complete multipart request has an
additional 64 KiB allowance for overhead. Python API/CLI local files have no
matching upload cap. A file smaller than any cap can still be expensive or
malformed. For untrusted workloads, OS resource isolation, time limits,
network-egress restrictions, and a private scratch/storage quota are
**operator recommendations**, not included guarantees.

A benchmark is evidence for its recorded machine, dependency versions,
dataset shape, and requests. It is not a promise that every ten-million-row
dataset fits memory, finishes in a fixed time, or preserves browser
responsiveness. High-cardinality labels and many traces can be costly despite
the row cap. WebGL scatter also depends on browser/GPU availability.

## Deployment and privacy limits

The web workbench has one operator and process-local registries. It has no
authentication, user authorization, multitenancy, tenant storage isolation,
application TLS provisioning, or persistent registry recovery. UUIDs and local
Host/Origin checks are not credentials. Keep the default loopback listener;
`--host` is an operator-controlled bind override, not a supported secure remote
deployment mode.

The normal pipeline and optional tools do not require an external model or API
key. If an application adds a provider, its prompts and tool replies may leave
the machine. Even metadata can reveal private column names, counts, warnings,
and local artifact paths. Tool responses omit raw preview rows and figures;
library/HTTP profiles do contain previews, and HTTP chart responses contain
plotted values in figure JSON. There is no built-in redaction, differential
privacy, encryption-at-rest, or policy decision about safe sharing.

Uploaded files and exported charts remain on local disk until the operator
removes them. Restarting loses their registry entries but does not delete them.
Exports and browser downloads can outlive the server, and backups can retain
copies. See [retention details](../SECURITY.md#privacy-retention-and-resources).

## Public research boundary

The [research notes](research/README.md) compare what providers and tool
projects publicly document. They do not establish access to a private provider's
source code, system prompts, data pipeline, or proprietary chart renderer.
AgentViz is an independent implementation built with DuckDB, Pydantic, and
Plotly; it does not claim to clone a private assistant's implementation or
support every format a hosted assistant may accept. Provider feature descriptions
can change and are distinct from this toolkit's tested capabilities.
