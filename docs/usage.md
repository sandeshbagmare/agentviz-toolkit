# AgentViz usage guide

AgentViz turns an explicitly registered local table into a bounded, interactive
Plotly chart. Use it directly from Python, from the CLI, or through the local
browser workbench. A chart request is validated data; it contains column names
and allowlisted options, never executable Python or SQL. No model provider,
account, API key, or paid API call is needed for these workflows.

## Install from this repository

Requirements: Python **3.11 or newer** and a local checkout of this repository.
Run the following commands from the repository root. Installation may need
internet access to download packages; chart creation and viewing are local after
the required dependencies are installed.

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m agentviz --help
```

If PowerShell does not allow the activation script, use
`.\.venv\Scripts\python.exe` in place of `python` in subsequent commands.

On macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m agentviz --help
```

Choose the optional features you need:

| Install command, after activating the environment | Adds |
| --- | --- |
| `python -m pip install -e ".[web]"` | FastAPI browser workbench and server |
| `python -m pip install -e ".[excel]"` | XLSX input through openpyxl |
| `python -m pip install -e ".[agents]"` | LangChain tools and LangGraph integration |
| `python -m pip install -e ".[web,excel,agents]"` | All three optional features |

The base install includes DuckDB, Plotly, and Pydantic. The `agentviz` console
command and `python -m agentviz` invoke the same CLI. These instructions install
the checked-out source; they do not depend on a published PyPI release.

## Make a small example file

Save this as `sales.csv` in your working directory. The examples below use its
exact column names.

```csv
day,region,sales,cost,status
2026-01-01,North,120,80,complete
2026-01-01,South,90,60,complete
2026-01-02,North,150,95,complete
2026-01-02,South,110,70,pending
2026-01-03,North,130,85,complete
2026-01-03,South,100,65,complete
```

Dates and numbers are inferred from the file. Inspect the resulting profile if
an axis is classified differently from what you expected.

## Python workflow

Register the file, inspect its metadata, and request a chart:

```python
from pathlib import Path

from agentviz import ChartRequest, Filter, Visualizer

viz = Visualizer(
    output_dir="artifacts",
    allowed_roots=[Path.cwd()],
    memory_limit="512MB",
    threads=2,
)
profile = viz.register("sales.csv", dataset_id="sales")
print(profile.row_count)
print([(column.name, column.kind) for column in profile.columns])

result = viz.chart(
    "sales",
    ChartRequest(
        chart_type="bar",
        x="region",
        y="sales",
        aggregation="sum",
        filters=[Filter(column="status", op="eq", value="complete")],
        title="Completed sales by region",
        top_k=10,
        max_points=2000,
    ),
)
print(result.html_path)
print(result.json_path)
print(result.tool_payload())
assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (6, 5, 2)
```

Open the printed HTML path in a browser. The sums in this example are North=400
and South=190. `viz.chart("sales")` uses an automatic chart request; a dictionary
with the same keys as `ChartRequest` is also accepted.

`viz.profile("sales")` returns the cached profile;
`viz.datasets()` lists the registered profiles. The profile contains an exact
row count, column types/kinds, exact null counts, approximate distinct counts,
and up to five preview rows. Preview strings are limited to 200 characters.
The source path is absent from profile metadata. Profiling supports at most
200 columns; wider inputs raise an error.

Dataset registration lasts for the lifetime of this `Visualizer`. Dataset IDs
are lookup keys rather than paths, and duplicate IDs are rejected. Keep a
registered source unchanged: each chart rereads the file, while planning uses
the profile cached at registration. Register a changed file under a new ID, or
create a new `Visualizer`, to refresh the profile.

`allowed_roots=None`, the default, allows registration of any otherwise
supported local file. A list restricts resolved source paths to those roots,
including symlink resolution; an empty list allows no files. This restriction
applies to inputs, not the artifact output directory. It does not turn arbitrary
Python code into a sandbox.

## CLI workflow

With the environment active, run:

```bash
python -m agentviz profile sales.csv
python -m agentviz chart sales.csv --type bar --x region --y sales --aggregation sum --top-k 10 --max-points 2000 --title "Sales by region" --output artifacts
python -m agentviz chart sales.csv --type line --x day --y sales --aggregation sum --color region --output artifacts
python -m agentviz chart sales.csv --type histogram --x sales --bins 10 --output artifacts
```

`profile` prints JSON metadata. `chart` prints one JSON metadata object including
the absolute HTML/JSON paths, row counts, reduction strategy, and warnings. It
does not dump the figure into the terminal. The first CLI bar includes all six
rows, so its totals differ from the filtered Python example: North=400,
South=300.

Omit axis/type options to use automatic planning. For profiling and charting,
`--memory-limit 512MB` and `--threads 2` configure the DuckDB connection. For
charts, the other options are `--type`, `--x`, `--y`, `--color`, `--aggregation`,
`--title`, `--max-points`, `--top-k`, `--bins`, and `--output`. For profiling,
`--dataset-id` changes the ID printed in the profile. Use `chart --help` or
`profile --help` for the complete command syntax.

The CLI currently has no filter or request-file flag. Use the Python API or a
web API request for filters. Exit codes are 0 for success, 2 for invalid command
syntax/options, 1 for runtime failures, and 130 for interruption. Runtime errors
are deliberately brief and do not print raw exceptions or dataset values.

For the deterministic local benchmark, see [the benchmark guide](../benchmarks/README.md).
The CLI accepts `python -m agentviz benchmark --rows 10000000 --output benchmarks/results.json`.
That command generates and processes ten million rows and needs time and disk
space; its measurements describe the machine and versions that ran it.

## Local browser workbench

Install the `web` extra, then start:

```bash
python -m agentviz serve --host 127.0.0.1 --port 8000 --data-dir .agentviz-data --max-upload-mb 1024
```

Open `http://127.0.0.1:8000` in a browser on the same machine.

1. Drop one supported file into the dataset area or browse to select it. The
   server copies it into its upload directory and profiles it.
2. Inspect the preview and schema, then choose Auto or a chart type, axes,
   aggregation, and optional color grouping.
3. Open the fine-tuning controls for the plotted-row bound, top groups,
   histogram bins, and title. Create the chart; update it after changing settings.
4. Read the source/filtered/plotted counts, strategy, and warnings. Hover, zoom,
   or use the legend as appropriate for the chart. Download HTML or JSON.

The current form sends an empty filter list. Filters are available through the
web API below, or through Python. The browser form disables controls that do not
apply to its selected chart type.

The upload limit defaults to 1024 MiB per file; multipart request overhead has
a small additional allowance. `--max-upload-mb` changes the file limit. The
server also checks the extension and supplied content type. Installing the web
extra alone does not enable XLSX: add `excel` when needed.

### Web API

These routes are served by the same local process:

| Method and route | Body/result |
| --- | --- |
| `GET /api/health` | `{"status":"ok"}` |
| `GET /api/datasets` | JSON list of registered profiles |
| `POST /api/datasets` | Multipart body containing exactly one `file`; returns a profile, status 201 |
| `GET /api/datasets/{dataset_id}` | Registered dataset profile |
| `POST /api/charts` | JSON `{ "dataset_id": "...", "request": { ... } }`; returns a chart, status 201 |
| `GET /api/artifacts/{chart_id}/html` | Registered HTML artifact |
| `GET /api/artifacts/{chart_id}/json` | Registered Plotly JSON artifact |

For example, in a POSIX shell:

```bash
curl -sS http://127.0.0.1:8000/api/health
curl -sS -F "file=@sales.csv" http://127.0.0.1:8000/api/datasets
```

On Windows PowerShell, use `curl.exe` for these curl commands. Copy the
`dataset_id` from the upload response. Save this body as `chart-request.json`,
replacing `REPLACE_WITH_UPLOADED_DATASET_ID` with that returned ID:

```json
{
  "dataset_id": "REPLACE_WITH_UPLOADED_DATASET_ID",
  "request": {
    "chart_type": "bar",
    "x": "region",
    "y": "sales",
    "aggregation": "sum",
    "max_points": 2000,
    "top_k": 10,
    "filters": [{"column": "status", "op": "eq", "value": "complete"}]
  }
}
```

```bash
curl -sS -H "Content-Type: application/json" --data-binary @chart-request.json http://127.0.0.1:8000/api/charts
```

Web-generated dataset/chart IDs are 32 lowercase hexadecimal characters. Chart
responses contain `figure`, the counts/strategy/warnings, and relative
`html_url`/`json_url` values. They do not expose local `html_path` or `json_path`
values. Combine the returned URL with the same local server origin to fetch an
artifact. File-path registration is available to trusted Python code, not through
the web API. Interactive OpenAPI/Swagger routes are disabled.

### Hosting and persistence limits

This workbench is for one local operator. It has no accounts, authorization,
quotas per user, durable registry, or production multi-tenant boundary. Its Host
guard permits loopback hosts (`localhost`, `127.0.0.1`, and `::1`), and mutating
browser requests must come from the same origin. Use one hostname consistently:
`localhost:8000` and `127.0.0.1:8000` are different origins. Command-line clients
without Origin/Referer headers can call the local API.

Although the CLI accepts `--host`, changing it to `0.0.0.0` does not create a
supported remote deployment: non-loopback Host headers are rejected. A public
hostname, permissive CORS, reverse-proxy deployment, or multiple worker
processes needs deliberate application/security work. Keep the supplied
workbench on loopback.

Uploads and artifacts are stored under the selected data directory. Dataset and
artifact registries exist only in memory. After restarting the server, the files
can remain on disk while the API lists no datasets and old artifact URLs return
404; re-upload to start a new session. There is no automatic retention/deletion
policy. Stop the server before manually removing an unneeded data directory.

## Chart request and filter schemas

`ChartRequest` and `Filter` reject unknown fields. Python models validate the
same request shape used inside the web API's `request` object.

| ChartRequest field | Default | Accepted values/meaning |
| --- | --- | --- |
| `chart_type` | `"auto"` | `auto`, `bar`, `line`, `scatter`, `histogram`, `heatmap`, `box`, `pie` |
| `x`, `y`, `color` | `null` | Exact column names from the profile; optional until planning determines requirements |
| `aggregation` | `"mean"` | `count`, `sum`, `mean`, `min`, `max`, `median` |
| `max_points` | `2000` | Integer 20–50,000; maximum query-result rows sent to the renderer |
| `top_k` | `20` | Integer 1–200; bar/pie aggregate-group limit |
| `bins` | `40` | Integer 2–200; requested histogram bins, further bounded by `max_points` |
| `title` | `null` | String up to 200 characters |
| `filters` | `[]` | Up to 20 `Filter` objects, combined with AND |

A filter is `{"column": "sales", "op": "gte", "value": 100}`. Column names are
validated against the registered schema. Values are SQL parameters, not SQL
fragments. Nested field paths, expressions, SQL functions, regex filters, OR
groups, and arbitrary SQL are not part of this schema.

| `op` | Meaning | Example value |
| --- | --- | --- |
| `eq`, `ne` | Equal / not equal | `"complete"` |
| `gt`, `gte`, `lt`, `lte` | Greater / greater-or-equal / less / less-or-equal | `100` |
| `in` | Member of a list; at most 1000 items | `["North", "South"]` |
| `is_null`, `not_null` | SQL NULL / non-NULL test; value unused | Omit `value` |

`eq`/`ne` with `value: null` become `IS NULL`/`IS NOT NULL`. An empty `in` list
matches no rows. Use `is_null` to match missing values: SQL `IN` and ordinary
comparisons do not treat NULL as a regular value. In Python an `in` value can
also be a tuple; JSON clients use arrays. Use values compatible with the
inferred column type, such as an ISO date string for a date comparison.

## Choose a chart

With no explicit axes, Auto prefers temporal + numeric → line, category +
numeric → bar, two numeric columns → scatter, one numeric column → histogram,
and a category alone → count bar. Booleans behave as categories. The planner
uses source column order and honors explicit selections where compatible;
Auto is a starting point, not an interpretation of a natural-language question.
Nested/other and all-null columns cannot be plotted as axes. Empty datasets
cannot be charted.

| Type | Use and axis requirements | How values are prepared |
| --- | --- | --- |
| `bar` | Compare groups. `x` is a plottable column; `y` is numeric for non-count aggregation. | Aggregate by x and optional color; no y means count. Retain the highest-valued groups. |
| `line` | Trends over ordered numeric or temporal x; numeric y unless counting. | Aggregate repeated x within each color series. If too large, aggregate original rows into equal-width x bins. |
| `scatter` | Relationship between numeric x and numeric y. | Preserve actual point values; take a deterministic sample when over the bound. Aggregation is unused. |
| `histogram` | Distribution of numeric x. | Exact SQL counts per equal-width bin. y/aggregation do not select a measure; color is ignored. |
| `heatmap` | Frequency of x/y pairs; explicitly select both axes. | Version 0.1 counts rows per pair only. Other aggregation choices and color are ignored. |
| `box` | Distribution of numeric y, optionally by categorical/boolean x and color. | Use all eligible observations or a bounded deterministic sample. Displayed distribution statistics then describe that input. |
| `pie` | Composition with a few nonnegative group values, preferably counts or sums. | Same aggregation/top-group reduction as bar; shown as a donut. Percentages describe retained groups only. |

For count bar/pie/line requests, `y` does not determine the measure; `COUNT(*)`
does. Non-count aggregates apply to original eligible numeric y values, with
`mean` meaning SQL average. No remainder/“Other” group is synthesized when
groups are truncated. For signed measures or precise comparisons, choose bar
instead of pie. The API does not enforce that a requested pie is analytically
appropriate for your measure.

`color` groups bar/line/box series; it also groups or colors scatter observations
and distinguishes pie slices. Excessive series can make a chart hard to read;
legends are suppressed for large group counts. Reduce categories through
filters or choose a simpler view. Histogram and heatmap do not use `color`.

## What reduction and row counts mean

DuckDB queries the source on disk; Python and the browser receive a bounded
result, not millions of source rows. Reduction changes the chart's granularity
or coverage, and the result discloses how:

| Result field | Meaning |
| --- | --- |
| `source_rows` | Exact source row count before request filters |
| `filtered_rows` | Rows satisfying all request filters, before chart-specific null/nonfinite exclusions |
| `plotted_rows` | Number of result rows passed to the renderer, at most `max_points`; not the number of source rows represented |
| `strategy` | Aggregation, binning, sampling, or empty-result strategy |
| `warnings` | Profiling/reduction/precision/exclusion notices |

For bar and pie, `top_k` limits output groups across all x/color combinations,
not x categories with every color series retained. The final bound is also
`max_points`. Line charts group repeated x values; if the groups still exceed
the bound, they use equal-width numeric/temporal x bins and recompute the
aggregate from original rows. Temporal bin centers are expressed in UTC. If
there are more color series than the row bound, some series are truncated with
a warning. Binning can hide short-lived peaks.

Scatter and box reduction uses value-hash ordering with stable value tie-breaks.
It is deterministic for a fixed source and DuckDB version, and **is not a
uniform random sample**: duplicates share a hash. It can miss rare groups or
outliers. A sampled box plot does not give exact whole-dataset quantiles.

Histogram counts are exact for the eligible rows and selected bins, including
the maximum value. Boundaries use double precision; constant numeric x yields
one bin, and requested bin count is capped by `max_points`. Heatmap cells have
exact pair counts, but only the highest-count cells are kept if the pair count
exceeds `max_points`. A missing heatmap cell is not proof of a zero count when
truncation occurred. `top_k` does not control heatmaps.

Required-axis/measure NULLs and nonfinite values are excluded with a warning;
nonfinite color values can also be excluded. Null color labels can remain as a
missing group. Decimal plot coordinates are converted to double precision;
nonfinite aggregate results become JSON null with notices. Check warnings
before treating the result as a complete or exact representation.

`max_points` is a row bound, not a file-size, JSON-byte, total-memory, or latency
guarantee. Long labels, many columns during profiling, high-cardinality groups,
histogram/line calculations, and the Plotly JavaScript bundle have costs.
DuckDB's memory setting is not a hard cap on the whole Python/browser process.
For repeated large-file analysis, prefer a typed columnar input such as Parquet,
filter early, keep labels short, and start with the default bound.

## Supported files and XLSX policy

Inputs must be existing regular local files. Paths are not expanded as globs;
URLs, UNC paths, directories, and unsupported extensions are rejected.
There is no download step, arbitrary connector, archive expansion, or extension
installation during ingestion. The extension selects the reader:

| Extension | Expected contents |
| --- | --- |
| `.csv` | Header row, comma-separated fields, ordinary double-quote escaping |
| `.tsv` | Header row, tab-separated fields, ordinary double-quote escaping |
| `.parquet` | One readable Parquet file; not a directory or partition/glob expression |
| `.json` | A JSON array of object records, such as `[{"region":"North","sales":120}]` |
| `.jsonl`, `.ndjson` | One JSON object record per line |
| `.xlsx` | First worksheet under the policy below; requires the `excel` extra |

Malformed records are errors; no skip-bad-rows mode is exposed. JSON records
must be objects, not scalar values, arrays, or null records. Nested JSON fields
may appear in previews as data, but are not automatically flattened into
chartable axes. Schema/type inference can differ between formats. Check the
profile's exact column names and types; a literal dot in a column name is part
of that name, not an instruction to traverse a nested object. See
[limits and interpretation](limitations.md) for input-validation and resource
edge cases found during verification.

XLSX support deliberately reads a table rather than reproducing Excel:

- Read the **first worksheet**; there is no worksheet/table/range selector.
- Treat its first row as headers. Names must be nonempty and unique ignoring
  case. Data beyond the header columns is rejected.
- Read cached cell values in read-only mode and stream records to temporary
  JSONL for DuckDB. The temporary conversion is cleaned up when the source
  closes. Each new source operation can repeat the conversion.
- Do not calculate formulas. A formula without a saved cached result can read
  as missing. Recalculate and save in a spreadsheet application before import
  if you need fresh formula values.
- Ignore subsequent worksheets and workbook presentation. There is no support
  for `.xls`, `.xlsm`, `.xlsb`, macros, pivot execution, styles, merged-cell table
  reconstruction, or external-link calculation. For large recurring workloads,
  export the desired sheet to Parquet or CSV first.

## Offline artifacts and reuse

Each successful chart writes `<chart_id>.html` and `<chart_id>.json`, where the
ID is randomly generated. HTML embeds Plotly JavaScript and the reduced chart
data, so it can be opened from disk and shared without a running server or CDN.
The browser workbench itself also serves its Plotly bundle locally from the
installed package. JavaScript must be enabled for interactive chart controls;
the HTML includes a readable row-count/strategy/warnings summary as well.

The JSON file is a **Plotly figure**, not the source dataset, request, or
`ChartResult` wrapper. It includes the figure's disclosure metadata. Reopen one
in Python with Plotly:

```python
from pathlib import Path

import plotly.io as pio

figure = pio.from_json(Path(result.json_path).read_text(encoding="utf-8"))
assert figure.layout.meta["source_rows"] == result.source_rows
```

`ChartResult.figure` is the same figure as a dictionary. `tool_payload()` omits
it and returns only metadata and artifact paths, which keeps model-facing tool
responses smaller. It does not guarantee a fixed token count. See the
[compiled LangGraph tool example](../examples/langgraph_tool.py) and
[optional model integration example](../examples/provider_agent.py) for
LangChain/LangGraph use.

HTML and JSON contain plotted values, category labels, titles, and metadata.
Aggregation/sampling is not anonymization. Treat these files as data exports
and review them before sharing. The toolkit's persisted output formats are HTML
and Plotly JSON; static PNG/SVG/PDF export is not a built-in CLI workflow.

## Debugging and common errors

Start with `python -m agentviz profile sales.csv`, then a small explicit chart.
Use the Python API to inspect detailed exceptions locally; CLI/server errors are
intentionally sanitized. Do not paste sensitive previews, values, or local paths
into a public issue.

| Symptom | Check/action |
| --- | --- |
| `No module named agentviz` or command missing | Use the environment in which you installed the checkout; try `python -m agentviz --help`. |
| Workbench dependency error | Install the `web` extra with the same Python interpreter. |
| XLSX fails to import | Install `excel`; check the first sheet, headers, valid workbook, and formula caches. The web error may only say “Invalid request or dataset.” |
| File rejected or cannot be profiled | Confirm supported extension, regular local path, parseable contents, permissions, at most 200 columns, and sufficient temporary disk space. |
| Unknown column / incompatible axis | Read profile names and kinds. Use numeric scatter axes, numeric/temporal line x, numeric histogram x/box y; nested/all-null columns cannot be axes. |
| “No rows to display after filters” | Compare source and filtered counts; review filter values/types and null/nonfinite warnings. An empty filtered result is rendered as an empty chart. |
| Fewer groups/points than expected | Read strategy/warnings; check `top_k`, `max_points`, excluded values, aggregation, and active filters. |
| Server 400 / 422 | 400: invalid dataset/chart semantics or multipart body. 422: invalid request schema, unknown fields, bounds, or dataset-ID format. |
| Server 403 | Use the loopback address and same origin; avoid external hostnames, cross-origin browser requests, and mixed localhost/127.0.0.1 URLs. |
| Server 404 | Unknown dataset/artifact, invalid artifact kind, or a server restart that cleared the in-memory registry. |
| Server 413 / 415 | 413: upload exceeds configured size. 415: unsupported extension or supplied MIME type. |
| Server 500 | Operation failed; reproduce with the Python API locally and check source, output directory, resources, and installed versions. |
| Chart renderer unavailable | Check the server and `/static/plotly.min.js`, then refresh; the workbench needs no external CDN. |
| Large-file failure or slow chart | Reduce columns/groups/bound, filter before plotting, prefer Parquet, and check memory/disk. A row limit does not guarantee an arbitrary dataset will fit. |

For reproducible bug reports, include the command/request shape, Python and
package versions, chart counts/strategy/warnings, and a small synthetic file
that reproduces the behavior. Keep any real private data out of the report.
