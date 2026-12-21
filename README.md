# AgentViz Toolkit

**Turn local tabular data into interactive charts your agents can explain.**

AgentViz separates a model's chart request from the work of reading, reducing, and
rendering data. Register a file, submit a validated `ChartRequest`, and get an
interactive Plotly chart with offline HTML, figure JSON, and an explicit account
of what was aggregated, sampled, or omitted. Use it from Python, the CLI, a local
browser workbench, or LangChain/LangGraph tools.

No provider API key is required for the local pipeline or the example graph.
Python **3.11+**. [Public repository](https://github.com/sandeshbagmare/agentviz-toolkit)
· [Usage guide](docs/usage.md) · [Research](docs/research/README.md)
· [Benchmark method](benchmarks/README.md)
· [Implementation contract](docs/CONTRACT.md)

## Why reduce ten million rows?

A ten-million-row dataset does not need a ten-million-point browser payload.
AgentViz uses DuckDB to scan and compute near the local file, then gives Plotly a
bounded result: **2,000 plotted rows by default**, configurable from 20 to 50,000.
The model receives concise metadata and artifact references through the tools,
rather than a figure or raw dataset.

Every result reports `source_rows`, `filtered_rows`, `plotted_rows`, `strategy`,
and `warnings`. Twenty aggregate groups can represent millions of observations;
twenty sampled points cannot. `plotted_rows` counts returned query rows, not the
number of source observations represented or every rendered heatmap cell.

| Chart | What reaches the renderer |
| --- | --- |
| Bar | Aggregated groups, sorted by value and bounded by `top_k` and `max_points` |
| Line | Repeated x values aggregated within each series; equal-width x bins when needed |
| Scatter | Actual points, bounded by deterministic value-hash selection |
| Histogram | Exact SQL counts in equal-width bins, drawn as bars |
| Heatmap | Counts for x/y pairs; highest-count pairs retained when the limit is exceeded |
| Box | Actual observations, with a bounded sample when needed; distribution summaries describe that sample |
| Pie | Aggregated top groups; shares describe the retained groups |

`chart_type="auto"` chooses a starting chart from column types. Reduction has
tradeoffs: top-k omits groups, line bins can hide spikes, and samples can miss
rare observations. Scatter/box selection is repeatable for a fixed DuckDB version
but **is not a uniform random sample**; duplicate values share a hash. Read the
disclosures before drawing conclusions.

## Install from the repository

```console
git clone https://github.com/sandeshbagmare/agentviz-toolkit.git
cd agentviz-toolkit
python -m venv .venv
```

Activate with `.venv\Scripts\Activate.ps1` in PowerShell, or
`source .venv/bin/activate` on macOS/Linux. Choose the installation you need:

```console
python -m pip install -e .
```

| Optional features | Install instead of the base command |
| --- | --- |
| Browser workbench | `python -m pip install -e ".[web]"` |
| LangChain and LangGraph | `python -m pip install -e ".[agents]"` |
| XLSX files | `python -m pip install -e ".[excel]"` |
| All runtime extras | `python -m pip install -e ".[all]"` |

The base package uses DuckDB, Plotly, and Pydantic. Installation requires package
access; subsequent local chart creation and self-contained HTML use no CDN.

## Python quickstart

This complete example creates its own small CSV. Replace the path with a supported
local dataset for your own analysis.

```python
from pathlib import Path

from agentviz import ChartRequest, Filter, Visualizer

data_dir = Path("example-data")
data_dir.mkdir(exist_ok=True)
sales = data_dir / "sales.csv"
sales.write_text(
    "day,region,revenue,cost\n"
    "2026-11-20,North,120,70\n"
    "2026-11-20,South,80,50\n"
    "2026-11-21,North,90,60\n"
    "2026-11-21,South,160,100\n"
    "2026-11-22,North,140,85\n"
    "2026-11-22,South,100,65\n",
    encoding="utf-8",
)

viz = Visualizer(output_dir="artifacts", allowed_roots=[data_dir])
profile = viz.register(sales, dataset_id="sales")
result = viz.chart(
    profile.dataset_id,
    ChartRequest(
        chart_type="bar",
        x="region",
        y="revenue",
        aggregation="sum",
        filters=[Filter(column="revenue", op="gte", value=0)],
        title="Revenue by region",
        max_points=2000,
    ),
)
print(result.tool_payload())  # Counts, strategy, warnings, local artifact paths
print(Path(result.html_path).as_uri())  # Open this file URI in your browser
```

`result.figure` is the Plotly-compatible figure dictionary. `tool_payload()`
excludes it. The HTML embeds Plotly.js; the companion JSON preserves the figure
for programmatic reuse. `viz.chart("sales")` selects an automatic chart;
`viz.profile("sales")` and `viz.datasets()` inspect the registered sources.

Supported aggregates are `count`, `sum`, `mean`, `min`, `max`, and `median`.
`count` ignores y. Filters support `eq`, `ne`, `gt`, `gte`, `lt`, `lte`, `in`,
`is_null`, and `not_null`; combine up to 20 filters with AND, with at most 1,000
values per `in` filter. Heatmaps are count-only in v0.1; histogram color grouping
is ignored with a warning.

## CLI and browser

After the quickstart has created `example-data/sales.csv`:

```console
agentviz profile example-data/sales.csv
agentviz chart example-data/sales.csv --type bar --x region --y revenue --aggregation sum --output artifacts --max-points 2000
agentviz serve --host 127.0.0.1 --port 8000 --data-dir .agentviz-data
```

`python -m agentviz` is equivalent to `agentviz`. The `serve` command requires the
`web` extra. Open [the local workbench](http://127.0.0.1:8000), upload a file,
inspect its schema/preview, choose axes or Auto, then create and download HTML or
JSON. The browser shows source/filtered/plotted counts and reduction warnings.
The default upload limit is 1,024 MiB; set `--max-upload-mb` to change it.

The local HTTP API accepts multipart uploads at `POST /api/datasets` and chart
requests at `POST /api/charts`:

```json
{
  "dataset_id": "<dataset_id returned by the upload>",
  "request": {
    "chart_type": "bar",
    "x": "region",
    "y": "revenue",
    "aggregation": "sum"
  }
}
```

Chart responses include a figure plus `html_url` and `json_url`. Browser requests
use server-managed dataset IDs and artifact URLs; they do not accept local source
paths. Registries last for the server process. Uploaded files and generated
artifacts remain in the selected data directory after shutdown.

## LangChain tools

Install the `agents` extra. Continue with the registered `viz` from the Python
quickstart; the host application controls which datasets become available.

```python
from agentviz.integrations.langchain import create_visualization_tools

tools = create_visualization_tools(viz)
by_name = {tool.name: tool for tool in tools}
print(by_name["list_datasets"].invoke({}))
print(by_name["inspect_dataset"].invoke({"dataset_id": "sales"}))
print(by_name["visualize_dataset"].invoke({
    "dataset_id": "sales",
    "request": {
        "chart_type": "line", "x": "day", "y": "revenue", "aggregation": "sum"
    },
}))
```

The three tools return JSON strings. Inspection exposes up to 50 column profiles
and no preview values; visualization returns metadata and artifact paths without
the figure or HTML. Tools cannot register arbitrary files, run Python, or accept
model-written SQL. Column names and labels remain untrusted data, not instructions.

## LangGraph without a provider key

This compiled graph executes a real structured tool call with the `tools` above.
It demonstrates orchestration; the chart request is supplied explicitly rather
than chosen by a language model.

```python
from langchain_core.messages import AIMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

builder = StateGraph(MessagesState)
builder.add_node("tools", ToolNode(tools))
builder.add_edge(START, "tools")
builder.add_edge("tools", END)
graph = builder.compile()

state = graph.invoke({"messages": [AIMessage(
    content="",
    tool_calls=[{
        "name": "visualize_dataset",
        "args": {
            "dataset_id": "sales",
            "request": {"chart_type": "histogram", "x": "revenue", "bins": 10},
        },
        "id": "chart-1",
        "type": "tool_call",
    }],
)]})
print(state["messages"][-1].content)
```

For model-driven chart selection, configure a tool-calling chat model and its
provider package separately, call `chat_model.bind_tools(tools)`, and route model
tool calls to `ToolNode` and tool results back to the model. Keep file registration
in trusted host code. Provider credentials, costs, and metadata transmission
then follow that integration's settings; AgentViz does not supply a model.

Runnable equivalents are included:

```console
python examples/quickstart.py --output artifacts/quickstart
python examples/langgraph_tool.py --output artifacts/langgraph
```

See [`examples/provider_agent.py`](examples/provider_agent.py) for optional
model-driven setup; it requires additional LangChain/provider packages, and
invoking a hosted model can incur charges.

## Supported data and limits

- **CSV/TSV:** local header-based tables with strict parsing; malformed rows are
  not silently skipped.
- **Parquet:** local tabular files.
- **JSON:** an array of object records. **JSONL/NDJSON:** one object per record.
  Nested values may be profiled but are not automatically flattened into axes.
- **XLSX:** requires the `excel` extra; streams the first worksheet through a
  temporary conversion. The first row supplies unique, nonempty column names.
  Cached formula values are read; formulas are not calculated.

URLs, file globs, directories, databases, PDFs, and arbitrary documents are outside
the supported input interface. Profiles support at most 200 columns, preview at
most five rows, and label approximate distinct counts. Preview strings truncate
at 200 characters. Files are expected to remain unchanged after registration;
register a changed file under a new ID to refresh its cached profile.

`max_points` bounds query-result rows, **not bytes, process memory, scan work, or
latency**. Large labels, grouping state, exact medians, parser work, and heatmap
layout can still be expensive. `memory_limit="512MB"` configures DuckDB and is not
a hard process-RSS ceiling. Available disk and RAM still matter. Numeric plots
can lose Decimal precision; null/nonfinite exclusions and conversions are
reported in warnings. Review axis choices, units, and statistics for your data.

## Architecture and local security scope

```mermaid
flowchart LR
    P[Python or CLI] --> V[Visualizer registry]
    A[LangChain / LangGraph tools] --> V
    B[Local browser] --> W[FastAPI upload workbench]
    W --> V
    F[Registered local file] --> D[DuckDB scan and profile]
    V --> D
    S[Validated ChartRequest] --> Q[Schema-bound generated query]
    D --> Q
    Q --> R[Bounded rows and disclosures]
    R --> C[Plotly renderer]
    C --> O[Offline HTML and figure JSON]
    O --> V
    V --> M[Metadata and artifact references]
```

The agent-facing boundary is a validated chart specification. Column names are
checked against the schema, identifiers are quoted, and filter values are bound
parameters. `allowed_roots` constrains library registration to resolved local
roots, including symlink resolution; omitting it permits any supported local file
readable by the process. Low-level `DataSource.fetch()`/`.scalar()` accept trusted
developer SQL and **are not a sandbox**.

The workbench binds to loopback by default, checks local Host/Origin boundaries,
limits streamed uploads, uses generated filenames, and serves only registered
artifacts. It is for **one local operator**: no accounts, tenant isolation, or
production deployment guarantee. Keep it local. These controls are not operating
system isolation or a security certification.

The toolkit requires no external service for local charting. If you attach a
hosted model, decide what metadata you send to it. Artifacts contain chart values
and executable Plotly JavaScript; share them with the same care as their data.
Library/tool results contain local artifact paths; the web API rewrites these to
artifact URLs.

## Reproduce the large-data benchmark

```console
agentviz benchmark --rows 10000000 --output benchmarks/results.json
```

The benchmark generates a deterministic temporary CSV, registers/profiles it,
then creates a top-20 mean bar chart and a 2,000-point scatter sample through the
public API. It records machine/runtime versions, timings, source/plotted rows,
artifact sizes, and the method/scope of peak process-memory measurement. The
temporary input is removed. See [benchmark instructions](benchmarks/README.md)
for formulas, measurement boundaries, and reproduction details.

This is a synthetic workload, not a guarantee for every ten-million-row file.
Operating-system caches are uncontrolled; chart timings include query, rendering,
serialization, and file writes. Browser drawing and interaction are not measured.
The configured memory limit is distinct from measured process memory.

## What the provider research establishes

The [research index](docs/research/README.md) compares public product/API evidence
and records what remains unknown. Read the source-linked reports for
[OpenAI](docs/research/03-openai.md),
[Anthropic](docs/research/04-anthropic.md),
[Google Gemini](docs/research/05-gemini.md),
[Microsoft](docs/research/06-microsoft.md),
[Perplexity](docs/research/07-perplexity.md),
[xAI](docs/research/08-xai.md),
[Mistral](docs/research/09-mistral.md), and
[Qwen](docs/research/10-qwen.md).

These reports distinguish consumer apps, APIs, and public reference code. They
do not recover proprietary internals or establish one shared charting stack.
AgentViz independently uses DuckDB and Plotly; Datashader, Vega/Altair, and other
researched approaches are not additional supported renderers.

## Development

```console
python -m pip install -e ".[all,dev]"
python -m pytest
python -m ruff check .
```

See [AGENTS.md](AGENTS.md) and the [contract](docs/CONTRACT.md) before contributing.
MIT licensed; see [LICENSE](LICENSE).
