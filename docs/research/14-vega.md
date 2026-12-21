# Vega-Lite and Altair: declarative specifications with bounded execution

Research date: **2026-11-26**. Scope: public, official documentation only. Facts below describe the external projects; recommendations are explicitly labeled. The project contract selects a validated `ChartRequest`, DuckDB queries, and Plotly rendering. This note does **not** claim that AgentViz implements, installs, or accepts Vega, Vega-Lite, Altair, or VegaFusion. See [the implementation contract](../CONTRACT.md).

## Documented model

Vega-Lite describes visualizations as JSON objects. A single view specifies data, a mark, and encodings from fields to visual channels; the grammar also includes layered, faceted, concatenated, and repeated views. Axes, scales, and legends can be inferred from the specification. The top-level `$schema` identifies a JSON schema, enabling validation in supporting editors. [S1]

Altair provides Python authoring and serialization: `Chart.to_json()` produces a chart specification, and `Chart.save()` supports JSON and HTML output. Its HTML output loads the Vega, Vega-Lite, and Vega-Embed runtime stack. [S2] Vega-Lite specifications compile to Vega and execute in the Vega runtime; compilation and runtime behavior are separate debugging stages. [S3]

**Inference for LLM systems:** a small declarative request gives an application an inspectable boundary between proposed chart intent and execution. It can reject unknown columns or unsupported operations, record the accepted request, and regenerate output without asking a model to execute arbitrary Python or SQL. This is an architectural benefit, not evidence that an LLM always chooses a truthful chart. A valid specification can still request the wrong statistic or use an inappropriate visual encoding.

**Recommendation for AgentViz:** retain the narrower contract rather than exposing the full Vega-Lite grammar. The model proposes permitted chart type, columns, aggregation, filters, and bounds; deterministic application code validates them, executes generated queries, and renders the bounded result. Vega-Lite is a useful design reference, not an additional supported input format.

## Transforms: semantics matter before rendering

Vega-Lite supports view-level `transform` arrays and inline encoding transforms. Explicit array entries run in order, followed by inline `bin`, `timeUnit`, `aggregate`, `sort`, and `stack`, in that order. Supported transform families include filters, aggregation, binning, calculations, lookups, reshaping, regression, and sampling. [S4]

| Documented behavior | Consequence for a validated execution layer (recommendation) |
| --- | --- |
| Aggregation produces one record per group; unaggregated fields in an aggregated encoding become group-by fields. `count` counts input objects regardless of its field. [S5] | Make grouping explicit. Check the requested statistic and prevent accidental new groups from tooltip/detail fields. Distinguish row count from count of non-null values. |
| Binning creates numeric intervals. Vega-Lite can also consume already-binned data with start/end fields and a `"binned"` encoding. [S6] | Keep histogram binning in one execution stage. Render returned bin counts rather than silently binning them again. Record boundaries and count semantics. |
| Filters accept expression strings, field predicates, selection predicates, and logical composition. Calculations derive fields using expressions. [S7][S8] | Prefer a small typed predicate language. Do not accept raw expressions as an accidental extension of the contract. Track which derived fields exist after each approved step. |
| Vega's expression language is a restricted JavaScript subset; assignment, `new`, most control flow, and nested-property function calls are excluded. [S9] | Restricted expressions are not arbitrary Python, but their existence also means that JSON alone is not a complete application policy. Allow only the expression capabilities actually needed. |
| The sample transform uses reservoir sampling and limits output objects; sampled values can change as its input stream changes. [S10] | Do not advertise sampling as aggregation or automatic reproducibility. Record strategy and plotted rows; use the contract's deterministic sampling policy for reproducible output. |

Altair's **data transformer** API is distinct from Vega-Lite's chart `transform` array. It handles preparation such as serialization, limiting/sampling rows, and writing separate data files. Dataset consolidation avoids embedding duplicate copies when data is reused across chart layers. [S11]

## Large datasets: distinguish source rows, transferred rows, and marks

The Altair large-dataset guide documents three different situations. [S12]

- Its default direct-embedding safeguard raises `MaxRowsError` above **5,000 rows**. Disabling that check removes a guard; it does not optimize execution.
- Enabling the optional VegaFusion transformer pre-evaluates supported transforms and removes unused columns. Its documented **100,000-row limit applies after supported transformations**, not to every source dataset's size. When exporting its processed result with `to_dict`/`to_json`, use `format="vega"`.
- Interactive selection filtering in ordinary HTML may still include all participating data. VegaFusion combined with `JupyterChart` or the `jupyter` renderer can instead evaluate transforms dynamically in Python; that approach requires a live Python kernel and widget support.

Those are documented defaults and execution modes, **not a universal browser capacity guarantee**. URL-backed data is supported by Vega-Lite [S13]; Altair's separate JSON/CSV transformers reduce notebook embedding but introduce companion-file dependencies. [S11] **Inference:** moving the same raw data into a URL changes packaging, not the number of records a browser must eventually process.

**Recommendation for AgentViz's 10-million-row workload:** keep scans, filters, aggregation, binning, and sampling near the registered dataset. Transfer only the bounded query result, disclose `source_rows`, `filtered_rows`, `plotted_rows`, and strategy, and enforce `plotted_rows <= max_points`. Do not send ten million rows to an LLM or browser. This follows the project contract; it is not a Vega/Altair benchmark result. Establish real timing and memory limits with the project's own local benchmark.

## What to validate

The following is an application checklist, not a claim that upstream schema validation supplies every check.

1. **Structure and version:** parse bounded JSON; reject extra keys and unsupported values in the application request. If adding a future Vega adapter, validate the complete generated spec against a locally pinned schema compatible with the compiler/runtime. A `$schema` string enables tooling; it is not evidence that validation ran. [S1][S3]
2. **Data authority:** resolve dataset IDs through the registry and check all fields against the schema, including color, filters, sorting, grouping, and derived-field dependencies. Treat labels and cells as data. Reject model-supplied file paths, data URLs, and executable queries under the current contract. Vega-Lite itself supports inline and URL data, so merely accepting its upstream schema would permit a broader surface. [S13]
3. **Meaning:** require appropriate types for axes and statistics; define null/nonfinite behavior, temporal parsing/timezones, aggregation order, grouping, and bin boundaries. Check empty/all-null/constant input and whether a visual implies a different statistic from the executed query. These checks require data/profile context beyond JSON shape.
4. **Resources:** bound filter lists, categories, grouped results, samples, dimensions, payload bytes, and execution time/memory. For any future full-grammar adapter, also limit layers/facets, transform count, lookups, and expansive reshape operations. A row limit alone cannot bound all work or every encoded string.
5. **Execution evidence:** retain compiler warnings, catch runtime errors, and inspect the resulting chart and returned row counts. Vega-Lite supports custom compilation loggers; its debugging guide recommends checking schema validity and logs. [S14][S3] Validate after any adapter rewrites, not only before them.
6. **Display and access policy:** escape labels and tooltips; keep renderer/embed options application-controlled. Vega-Embed options can include loaders, patches, source actions, and an external editor action. [S15] For a future direct Vega view, configure the restricted loader **in the constructor**: the View documentation warns that external data loading begins at construction. [S16] Do not mistake ordinary browser origin rules for this toolkit's offline/no-remote-IO policy.
7. **Disclosure:** check strategy/count metadata against actual query output, show sampling/top-k/aggregation warnings, and avoid titles implying completeness when results are reduced. Rendering successfully is only one check on the result.

## Rendering and deployment alternatives

These are external alternatives and design tradeoffs; only Plotly is selected by the current contract.

| Option | Documented capability | Assessment for this project |
| --- | --- | --- |
| Vega runtime with Canvas or SVG | Vega View and Vega-Embed expose both renderers. [S15][S16] | A possible future backend; choose the renderer explicitly and benchmark the intended charts. Changing drawing backend does not replace query bounds. |
| Altair HTML with Vega-Embed | HTML can remain interactive. Ordinary saved HTML loads JavaScript from a CDN; `inline=True` embeds dependencies and requires `vl-convert-python`. [S2] | Offline export would also have to eliminate remote data/image references. Inline JavaScript dependencies alone do not prove the whole artifact is offline. |
| Static PNG/SVG/PDF through Altair | The saving guide supports these formats with `vl-convert-python`. [S2] | Useful for reports and previews; static images do not provide the live interaction of the browser view. Treat as a distinct output mode. |
| Altair Jupyter renderer with offline dependencies | The documented `jupyter` renderer supports `offline=True`, loading JavaScript through `vl-convert-python`. [S17] | A notebook deployment option. Live Python-backed data interaction has a different operating model from a portable standalone HTML artifact. |
| Plotly | Official documentation distinguishes SVG and WebGL trace rendering and documents GPU, rasterization, and browser-context tradeoffs. [S18] | Preserve the contracted backend. Feed it a bounded result; WebGL is an optional drawing choice, not permission to ship the source table. A Vega-Lite spec is not a Plotly figure. |

**Recommendation:** use declarative intent plus deterministic, validated execution as the reusable pattern. Compare backends only after defining required interaction, offline packaging, accessibility, export quality, and payload limits. No source reviewed here establishes a universal fastest renderer or shows that this toolkit implements any Vega adapter.

## Source ledger

All sources were accessed on **2026-11-26**. These are moving public documentation pages, not pinned release snapshots; examples/defaults should be rechecked when dependencies change. Exact URLs:

- **[S1]** Vega-Lite, View Specification: <https://vega.github.io/vega-lite/docs/spec.html>
- **[S2]** Altair, Saving Charts: <https://altair-viz.github.io/user_guide/saving_charts.html>
- **[S3]** Vega-Lite, Debugging Guide: <https://vega.github.io/vega-lite/usage/debugging.html>
- **[S4]** Vega-Lite, Transformation: <https://vega.github.io/vega-lite/docs/transform.html>
- **[S5]** Vega-Lite, Aggregation: <https://vega.github.io/vega-lite/docs/aggregate.html>
- **[S6]** Vega-Lite, Binning: <https://vega.github.io/vega-lite/docs/bin.html>
- **[S7]** Vega-Lite, Filter Transform: <https://vega.github.io/vega-lite/docs/filter.html>
- **[S8]** Vega-Lite, Calculate Transform: <https://vega.github.io/vega-lite/docs/calculate.html>
- **[S9]** Vega, Expressions: <https://vega.github.io/vega/docs/expressions/>
- **[S10]** Vega-Lite, Sample: <https://vega.github.io/vega-lite/docs/sample.html>
- **[S11]** Altair, Data Transformers: <https://altair-viz.github.io/user_guide/data_transformers.html>
- **[S12]** Altair, Large Datasets: <https://altair-viz.github.io/user_guide/large_datasets.html>
- **[S13]** Vega-Lite, Data: <https://vega.github.io/vega-lite/docs/data.html>
- **[S14]** Vega-Lite, Compiling Vega-Lite to Vega: <https://vega.github.io/vega-lite/usage/compile.html>
- **[S15]** Vega-Embed, API Reference: <https://vega.github.io/vega-embed/>
- **[S16]** Vega, View API: <https://vega.github.io/vega/docs/api/view/>
- **[S17]** Altair, Displaying Charts: <https://altair-viz.github.io/user_guide/display_frontends.html>
- **[S18]** Plotly, High Performance Visualization: <https://plotly.com/python/performance/>

## Limits of this research

No Vega/Altair dependencies were installed, no code was changed, and no rendering or performance experiment was run for this note. Claims concern documented public behavior, not private assistant implementations or AgentViz implementation status. The Altair and Vega-Embed pages describe defaults in different integration contexts; this note intentionally recommends explicit renderer selection rather than deriving a single cross-library default.
