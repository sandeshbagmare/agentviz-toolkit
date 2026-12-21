# Plotly rendering for bounded large-data charts

Access date: **2026-11-26**. Scope: public, official Plotly documentation. This is documentation research, not a measured browser benchmark or a claim about private implementation details.

## Recommendation for AgentViz

Keep the architecture in [the implementation contract](../CONTRACT.md): DuckDB scans and summarizes the registered source; Plotly receives only the bounded result. The current `max_points=2000` default and `50000` maximum are **project policies**, not limits guaranteed by Plotly. A ten-million-row input must not become ten million browser marks or an LLM payload. Choose SVG or WebGL after reducing the data, and disclose the reduction.

## Documented rendering behavior

The [official performance guide](https://plotly.com/python/performance/) documents these distinctions:

- SVG provides vector rendering; WebGL provides GPU-accelerated raster rendering. WebGL requires compatible browser/hardware support. WebGL content stays raster when embedded in an SVG/PDF export.
- Accelerated trace types are not fully interchangeable with their SVG counterparts; time-axis range breaks are one documented difference.
- Supported Plotly Express functions switch `render_mode="auto"` to WebGL above 1,000 input rows. This is a renderer selection rule, not a point-budget guarantee.
- The guide includes a one-million-point `Scattergl` example. It also qualifies WebGL figure dimensions as hardware-dependent and reports typical browser limits of 8-16 WebGL contexts per page. Figures can consume multiple contexts; roughly 4-8 simultaneous WebGL figures is guidance, not a promise.
- Plotly.py 6 added base64 typed-array transfer for supported NumPy/convertible numeric arrays. Python-list inputs do not obtain the same transfer-path benefit.

**Inference:** a successful million-point example is not evidence that every laptop, browser, trace configuration, or dashboard can handle that payload. WebGL can improve the drawing stage without making source loading, serialization, labels, hover arrays, or excessive trace counts free.

The [display/renderers guide](https://plotly.com/python/renderers/#performance) describes figure serialization to JSON before transfer to the browser or HTML file, and identifies point, trace, and subplot counts as rendering-cost factors. **Recommendation:** benchmark the complete pipeline rather than timing only the source query or figure construction.

## When summaries beat raw scatter

Plotly's [2D histogram guide](https://plotly.com/python/2D-Histogram/) explains that overlapping scatter points can hide patterns and describes binned counts/sums as an alternative; it recommends precomputing large-data aggregations with Datashader. AgentViz can apply the same upstream-reduction principle through its contracted SQL operations without adding a Datashader dependency.

The following are **AgentViz design recommendations and analytical tradeoffs**, not vendor capacity claims:

| Analytical question | Bounded browser input | What must be disclosed or checked |
| --- | --- | --- |
| Which categories dominate? | Grouped totals/counts, then top-k bars | Metric, ordering, omitted categories, and truncation; selected bars do not represent every category. |
| How does a measure change over time? | Sorted, repeated-x aggregates; coarser x bins when needed | Bin resolution and aggregation; means can hide short spikes. |
| What is the numeric distribution? | Exact upstream bin counts rendered as bars | Bin boundaries, null/nonfinite handling, and counts; bars represent bins, not observations. |
| What relationships exist between two numeric columns? | Deterministic sample of actual points | Sample size/method; a bounded sample can miss rare observations. |
| Where is density concentrated? | Precomputed bounded density grid/heatmap, if added explicitly to the planner | Cell boundaries, aggregate, and represented count; cell hover describes aggregates, not individual records. |

The density-grid suggestion is a future option, not a silent replacement for an explicit scatter request. The current contract requires scatter sampling that preserves actual points. Where individual records or anomalies matter, offer filtering and a disclosed sample; where density or totals matter, a summary often answers the question more directly than overlapping marks. Use aggregation and top-k warnings rather than claiming every source point is visible.

### Histogram and heatmap traps

The [histogram tutorial](https://plotly.com/python/histograms/#accessing-the-counts-y-axis-values) states that JavaScript computes histogram counts in the browser and demonstrates manually calculated counts plotted as bars. **Implementation consequence:** a raw `Histogram` trace with a small `nbins` value is not an upstream payload bound. AgentViz should send its already-computed SQL bin counts to a bar trace.

The [heatmap tutorial](https://plotly.com/python/heatmaps/) distinguishes matrix heatmaps, which accept precomputed arrays, from density heatmaps, which accept observations and aggregate them. **Recommendation:** keep the distinction in the renderer. Also bound the materialized matrix: pivoting a small set of sparse category-pair rows into every possible x-by-y combination can create far more cells than the query result contains. Query-row bounds alone do not prove a bound on that expansion.

## Offline HTML

The [`write_html` API reference](https://plotly.com/python-api-reference/generated/plotly.io.write_html.html) documents these options:

- `include_plotlyjs=True` embeds the JavaScript library for a self-contained offline artifact.
- `include_plotlyjs="cdn"` requires internet access and therefore does not satisfy the offline artifact contract.
- `include_plotlyjs="directory"` can work offline with a neighboring bundle, but is not a single-file artifact.
- `include_plotlyjs=False` expects the surrounding page to load Plotly already.
- `include_mathjax="cdn"` introduces another network dependency.

The [interactive HTML export guide](https://plotly.com/python/interactive-html-export/) notes the file-size overhead of embedding Plotly.js. **Recommendation:** use `full_html=True` and `include_plotlyjs=True` for downloadable standalone artifacts; keep plain labels or locally supplied dependencies. The workbench can serve the installed bundle locally as the contract specifies. Do not advertise a fixed bundle size: measure the exported artifact from the installed version. Audit any added map tiles, images, fonts, or scripts separately before calling a chart offline.

## Browser memory and validation

**Inference and measurement guidance:** WebGL is not an out-of-core browser data engine. Serialized JSON/HTML size is useful evidence of transfer/storage cost, but it is not a measurement of browser heap or graphics memory. Parsing, retained figure data, and graphics resources can add memory costs; no universal multiplier follows from the reviewed documentation. The reviewed pages provide no portable browser-heap budget, GPU-memory allowance, or guaranteed safe point count.

The [Plotly.js function reference](https://plotly.com/javascript/plotlyjs-function-reference/) recommends `Plotly.react` for efficient updates to an existing plot and documents `Plotly.purge` for removing plots from a div. **Recommendation:** reuse the workbench plot and clean up removed plots rather than accumulating charts. Neither function is a documented guarantee that a specific quantity of browser/GPU memory is immediately reclaimed.

Before making performance claims, record the following on the tested machine:

1. Dataset row count and schema; filtered row count; result rows/marks/cells; reduction strategy and its parameters.
2. Installed Python/Plotly version, browser/version, hardware, trace types/counts, subplots, and visible WebGL figures.
3. Source/query, figure construction, serialization/export, initial browser render, and representative pan/zoom/hover timings separately.
4. JSON and standalone HTML byte sizes; separately measured browser/process memory where available, with the tool and measurement boundary named.
5. An offline-open check with networking disabled, the upper configured point budget, and repeated updates/removals while watching for errors or context loss.

These are proposed validation criteria, not results obtained by this research task. The ten-million-row benchmark must report measured machine-specific results and the bounded browser result rather than extrapolating from a Plotly documentation example.

## Primary source index

All sources accessed **2026-11-26**:

- [High performance visualization](https://plotly.com/python/performance/): renderers, WebGL caveats, examples, typed-array input path.
- [Displaying figures: performance](https://plotly.com/python/renderers/#performance): serialization and rendering stages.
- [2D histograms](https://plotly.com/python/2D-Histogram/): overplotting and upstream aggregation.
- [Histograms: accessing counts](https://plotly.com/python/histograms/#accessing-the-counts-y-axis-values): browser-side histogram computation.
- [Heatmaps](https://plotly.com/python/heatmaps/): matrix versus density input semantics.
- [`plotly.io.write_html`](https://plotly.com/python-api-reference/generated/plotly.io.write_html.html): offline/dependency configuration.
- [Interactive HTML export](https://plotly.com/python/interactive-html-export/): standalone artifact size tradeoff.
- [Plotly.js function reference](https://plotly.com/javascript/plotlyjs-function-reference/): update and removal APIs.
