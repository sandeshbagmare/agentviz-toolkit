# Datashader: raster aggregation for huge point clouds

Research/access date: **2026-11-26**. Scope: public HoloViz/Datashader documentation and the original Abstract Rendering literature. Documentation observed: Datashader v0.19.1 and HoloViews v1.23.2. These are the versions displayed by the consulted sites, not locally benchmarked installations. Facts, analytical implications and proposed AgentViz work are separated below.

## Decision for AgentViz

Keep the agreed v0.1 DuckDB-to-bounded-Plotly pipeline. Treat Datashader as a **possible future density-view backend**, useful when the question concerns the distribution of millions of overlapping points rather than inspection of selected observations. Raster aggregation is a different representation, with different interaction and disclosure requirements; it is not a synonym for faster scatter plotting. The official introduction describes regular-grid aggregation, while the FAQ distinguishes this use from conventional plots that retain individual points. [S1], [S2]

**Integration status:** this research implements no Datashader support. The [AgentViz contract](../CONTRACT.md) specifies deterministic bounded scatter sampling, bounded box samples, SQL aggregation/binning for other applicable charts, and Plotly rendering. At review time, `pyproject.toml` declared no Datashader, HoloViews, Panel, Dask or GPU extra. Contract requirements are not runtime test evidence; implementation and benchmark acceptance remain the integrator's responsibility.

## What aggregation to pixels means

**Documented mechanism.** Choose the x/y variables, viewport ranges, axis transforms and a canvas width/height. `Canvas.points` maps a point to one grid cell; a reduction combines the points assigned to that cell. `count()` records occupancy, while reductions such as `sum`, `mean`, `min` and `max` answer different questions. `summary` can compute multiple reductions in one pass. The result is a numerical array, ordinarily an xarray object, with coordinate/range information. Transformation and color mapping turn that aggregate into a displayed image. Only aggregation needs the original records; later stages operate on the bounded grid. [S3]

**Analytical size example, not a benchmark.** A 1,000 by 600 grid contains 600,000 cells whether the eligible input contains one million or one billion points. A single four-byte-per-cell array has 2,400,000 bytes of element storage; coordinates, temporary accumulators, extra reductions/categories, image encoding and application overhead add more. This arithmetic explains a bounded display representation, not constant end-to-end memory or latency.

The grids guide defines rasterization as producing a regular numerical array and optionally an image with one pixel per array element. This distinction matters: a numerical count grid can support a count lookup, whereas its rendered colors are a presentation of those counts. [S4]

For points, a count grid can incorporate every valid observation inside the chosen ranges without a preliminary sample. That claim is conditional on the glyph, reduction, coordinate validity, range and arithmetic representation. The API distinguishes `count()` from `count(column)`, which excludes `NaN` values in that column. It documents ordinary count output as `uint32`, so counter capacity also matters for extreme concentrations. [S14]

A count is not automatically a normalized probability density or a count per square kilometre. Those require explicit normalization and coordinate/unit decisions. These are analytical consequences of binning, not additional Datashader features claimed here.

## What the representation loses or changes

| Layer | Information retained | Information unavailable without additional state or a new query |
| --- | --- | --- |
| Per-pixel count | Number of contributing observations in each bin | Exact coordinates and identities of all contributors; within-bin arrangement |
| Per-pixel mean or sum | The requested statistic for that bin | Individual values and other unrequested statistics; a mean alone does not give count or spread |
| Per-category aggregate stack | A separate aggregate for each retained category | Individual records; memory is no longer just one scalar per pixel |
| RGB/RGBA image | The chosen visual encoding | A general inverse mapping back to aggregate values or original records |

The table is an analytical description of the retained representation, supported by the API's reduction definitions and the FAQ's distinction between numerical arrays and final RGB values. The API describes `by` as adding a category dimension; a fixed canvas alone therefore does not bound every possible category-heavy representation. [S2], [S14]

**Documented visual risks.** The plotting-pitfalls guide shows that overplotting and alpha saturation can hide differences in dense point sets. It also shows that coarse bins merge structure and that weak opacity can make sparse structures disappear. Thus a full-input raster avoids sampling omissions but does not guarantee that every feature is perceptually obvious. [S5]

The HoloViews large-data guide explains that logarithmic and histogram-equalized color scales can expose a wide density range, but equalized colors are harder to interpret numerically. Visible-range color rescaling also changes the value represented by a color during zoom. Spreading/dynamic spreading enlarges isolated occupied cells for visibility. **Recommendation:** disclose color normalization and spreading, preserve the unspread numeric aggregate for quantitative hover, and fix the color range when cross-view comparisons require it. [S6]

## Interaction options and their limits

1. **Numeric pixel hover and colorbars.** HoloViews `rasterize` leaves color mapping to the plotting backend, preserving numerical aggregate values for supported hover/colorbar features. `datashade` also applies Datashader's color mapping, producing RGB data. An image-only layer does not inherently contain per-record hover data. [S7]
2. **Zoom/pan with a fresh aggregation.** A live HoloViews callback can reaggregate for the new viewport and resolution. A standalone static export containing only the initial raster cannot compute new detail; enlarging those pixels is not a new source-data query. A live Python notebook/server is required for the documented dynamic path. [S7]
3. **Representative-record hover.** Current HoloViews documents a separate `selector` mechanism for `rasterize` and `datashade`: choose a minimum, maximum, first or last contributor and use its row index for server-side hover lookup. The documented implementation requires Bokeh 3.7 or newer and a live Jupyter/Bokeh server. It exposes a selected contributor, not every row that shares the pixel, and should identify its selection policy. This is a HoloViews/Bokeh feature, not a promised capability of AgentViz's Plotly renderer. [S8]
4. **Explicit inspection reductions.** Datashader itself provides `first`/`last`, bounded `*_n` variants and `where(selector, lookup_column)`. These deliberately retain selected values or row information alongside the aggregate. They do not reverse an already flattened image; retaining more candidates adds state. [S9]
5. **Linked selection and detail overlays.** HoloViews documents selection against the original data followed by reaggregation of coordinated views, without transferring all raw observations to the browser. A bounded overlay/detail view is another way to retain selected original observations. These require explicit application logic and backend support, rather than being automatic properties of a raster. [S10], [S6]

## Comparison with bounded sampling

This comparison is an inference from the documented representations, not a measured comparison of AgentViz with Datashader. HoloViews explicitly notes that decimation discards most observations and can still suffer from overplotting. [S6]

| Question | Bounded sample of original points | Full-input pixel aggregation |
| --- | --- | --- |
| What reaches the renderer? | At most the chosen number of original observations | A bounded numerical grid or rendered image for a viewport |
| Can density be read directly? | Sample pattern only; may require a known sampling design/weights | Count per bin, if count was the requested reduction |
| Are rare observations guaranteed visible? | No: they may not be selected | No sampling omission for eligible inputs, but bins/color scales can hide their contrast |
| Can a displayed observation retain its actual coordinates? | Yes, for included observations | Only with separately retained records/selection state or a further query |
| What happens on offline zoom? | Existing sampled points remain inspectable; omitted points stay absent | Existing raster pixels can enlarge; finer aggregation needs additional precomputed data or computation |
| What bounds payload? | Sample size and retained columns | Width, height, channels/statistics/categories and encoding |

**Analytical illustration.** A uniform random sample of 2,000 from 10,000,000 rows has an approximately 81.9% chance of missing a particular 1,000-row group: the exact without-replacement probability is `C(N-m,k) / C(N,k)`, approximated here by `(1-m/N)^k`. This illustrates why low-frequency structures can vanish from a small random sample. It is not a probability claim about AgentViz's deterministic sampling algorithm. A full count raster would include the group's valid in-range points, but may merge them with a much denser population in the same pixels.

**Recommendation:** retain sampling when actual point values and compact self-contained artifacts are the priority. Offer a clearly labeled density mode later if preserving the global distribution is the priority. A hybrid overview plus bounded detail query would be useful, but is future application design, not an implemented AgentViz workflow.

## Scaling qualifications

Datashader's performance guide distinguishes in-memory Pandas from out-of-core Dask-backed data, and documents supported CPU/GPU containers by glyph. Inputs exceeding memory need out-of-core execution or explicit chunked processing; merely calling Datashader on a fully materialized Pandas table does not remove that table's memory cost. GPU support is an optional supported execution path, not an automatic consequence of installation. [S11]

The points guide warns that ordinary unsorted point inputs generally require traversing the entire dataset for each aggregation, including when viewing a small region. It identifies spatial indexing as an option for avoiding unnecessary spatial work. Therefore a small browser image does not establish low source-I/O or fast interactive refresh. [S12]

**Recommendation:** measure file access, coordinate preparation, aggregation, image/JSON encoding and viewport refresh separately. Do not transplant a documentation example's timing into an AgentViz performance claim. No Datashader benchmark, memory measurement or browser interaction experiment was run for this report.

## Future extension requirements, not v0.1 behavior

Any proposal should first obtain an explicit contract revision and then:

- Define a validated density strategy with x/y bounds, axis transforms, pixel dimensions and an independent pixel/byte budget. Do not silently reinterpret `max_points`: 600,000 cells exceed the current 50,000-row upper bound, and `plotted_rows` currently means result rows, not represented source observations.
- Preserve distinct source, filtered, eligible and viewport-contributor counts. Label reduction, resolution, bounds, excluded/null coordinates, category policy and color normalization. A caption must not imply that 600,000 pixels are 600,000 source records.
- Keep filtering/query generation inside the existing allowlist and parameterization boundary. Avoid loading the full DuckDB result into Pandas simply to rasterize it. A SQL two-dimensional bin aggregation could be a separate density implementation; it should not be called Datashader unless it actually uses Datashader.
- Decide between a standalone fixed raster/numeric grid and a live viewport service. A service additionally needs validated viewport requests, debouncing/cancellation, cache/data-version rules and bounded responses. The contracted offline HTML export does not supply that service.
- Define representative-row/region-detail access separately from aggregate hover, with bounded responses. Keep raw record payloads out of LLM tool responses.
- Test conservation of eligible count, range boundaries, degenerate axes, invalid coordinates, aggregation precision, byte/pixel bounds and truthful metadata on small independently checkable fixtures. Benchmark cold/warm refresh with actual large data before advertising a scale or latency limit.

These are recommendations derived from this research and the current AgentViz contract. No dependency, request enum, query interface or browser protocol was changed.

## Original literature and evidence boundaries

Datashader's own home page identifies the 2014 SPIE VDA paper **Abstract Rendering: out-of-core rendering for information visualization**, by Joseph A. Cottam, Andrew Lumsdaine and Peter Wang, as an origin of some of its ideas. The official conference abstract associates source data with pixels, supporting the historical bin-oriented framing. The publisher DOI is included below, but the full paper could not be retrieved through the research browser. No detailed algorithm or performance result from its full text is asserted here. [S13], [P1], [P1a]

The earlier **Overplotting: Unified solutions under Abstract Rendering** (2013 IEEE Big Data) is a related original-paper lead. Its primary publisher page returned a JavaScript verification screen; it is listed for follow-up rather than used as substantive evidence. Third-party mirrors and later summaries were not used to establish product behavior. [P2]

This report describes public open-source documentation. It does not infer any assistant vendor's private implementation or claim that a future AgentViz density mode would reproduce a proprietary system.

## Primary source register

Every URL below was checked or attempted on **2026-11-26**. Dynamic documentation can change; the versions above record the observed documentation, not a package lock. Publisher access limitations are stated explicitly.

| ID | Primary source and exact URL | Evidence/status |
| --- | --- | --- |
| S1 | [Datashader introduction](https://datashader.org/getting_started/Introduction.html) | Regular-grid large-data representation; accessed |
| S2 | [Datashader FAQ](https://datashader.org/FAQ) | Individual-point versus numerical/RGB representations; accessed indexed official content |
| S3 | [Datashader pipeline](https://datashader.org/getting_started/Pipeline.html) | Stages, canvas, reductions, category stacks; accessed |
| S4 | [Datashader grids](https://datashader.org/user_guide/Grids.html) | Numerical raster versus image; accessed indexed official content |
| S5 | [Datashader plotting pitfalls](https://datashader.org/user_guide/Plotting_Pitfalls.html) | Occlusion, saturation, grid resolution and visibility; accessed |
| S6 | [HoloViews large-data guide](https://holoviews.org/user_guide/Large_Data.html) | Decimation comparison, normalization, spreading and overlays; accessed |
| S7 | [Datashader interactivity](https://datashader.org/getting_started/Interactivity.html) | Live viewport callbacks, static-export limits and numeric hover; accessed |
| S8 | [HoloViews interactive hover for big data](https://holoviews.org/user_guide/Interactive_Hover_for_Big_Data.html) | Server-side representative selectors and requirements; accessed |
| S9 | [Datashader inspection reductions](https://datashader.org/user_guide/Inspection_Reductions.html) | `first`, `last`, `*_n`, `where`; accessed |
| S10 | [HoloViews linked brushing](https://holoviews.org/user_guide/Linked_Brushing.html) | Reaggregate selected source data; accessed |
| S11 | [Datashader performance guide](https://datashader.org/user_guide/Performance.html) | Containers, memory model and execution support; accessed |
| S12 | [Datashader points](https://datashader.org/user_guide/Points.html) | Full-scan caveat and spatial indexing; accessed |
| S13 | [Datashader home/resources](https://datashader.org/) | Explicit link to Abstract Rendering origin paper; accessed |
| S14 | [Datashader API](https://datashader.org/api) | Reduction definitions, count dtype/validity and category dimension; accessed |
| P1 | [2014 SPIE original-paper DOI](https://doi.org/10.1117/12.2041200) | Identified through S13; publisher retrieval unavailable |
| P1a | [Official SPIE 2014 abstracts](https://spie.org/Documents/ConferencesExhibitions/EI14-Abstracts.pdf) | Conference abstract visible in indexed publisher content; direct retrieval met publisher protection |
| P2 | [2013 IEEE original-paper page](https://ieeexplore.ieee.org/document/6691712/) and [DOI](https://doi.org/10.1109/BigData.2013.6691712) | Primary page/DOI attempted; verification/access prevented full-text review |

[S1]: https://datashader.org/getting_started/Introduction.html
[S2]: https://datashader.org/FAQ
[S3]: https://datashader.org/getting_started/Pipeline.html
[S4]: https://datashader.org/user_guide/Grids.html
[S5]: https://datashader.org/user_guide/Plotting_Pitfalls.html
[S6]: https://holoviews.org/user_guide/Large_Data.html
[S7]: https://datashader.org/getting_started/Interactivity.html
[S8]: https://holoviews.org/user_guide/Interactive_Hover_for_Big_Data.html
[S9]: https://datashader.org/user_guide/Inspection_Reductions.html
[S10]: https://holoviews.org/user_guide/Linked_Brushing.html
[S11]: https://datashader.org/user_guide/Performance.html
[S12]: https://datashader.org/user_guide/Points.html
[S13]: https://datashader.org/
[S14]: https://datashader.org/api
[P1]: https://doi.org/10.1117/12.2041200
[P1a]: https://spie.org/Documents/ConferencesExhibitions/EI14-Abstracts.pdf
[P2]: https://ieeexplore.ieee.org/document/6691712/
