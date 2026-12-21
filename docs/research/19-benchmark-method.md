# Reproducible large-data visualization measurements

Research date: **2026-11-26**. Status: methodology only. This note reports no measured runtime, memory use, speedup, browser performance, or completed 10-million-row run. The required local run belongs in the benchmark results, with its actual environment and raw measurements. The numbered recommendations below are project methodology, not claims that the upstream projects prescribe this exact protocol.

## Evidence and scope

AgentViz's contract requires a deterministic 10,000,000-row CSV run and bounded chart results. Its default settings are `memory_limit='512MB'`, `threads=2`, and `max_points=2000`; these are configuration choices, not measured resource ceilings or performance promises. A successful run demonstrates only the recorded dataset, chart request, implementation, settings, and machine.

DuckDB explicitly warns that fair benchmarking is difficult and distinguishes its example workloads from official TPC/LDBC results. Do not describe this synthetic visualization benchmark as TPC, a vendor comparison, or proof of performance for arbitrary datasets. [D1]

## 1. Make the input reproducible

Generate the input once, outside the chart timing and preferably in a separate process. Record requested and independently checked row counts, schema, generator revision, formulas or pseudorandom algorithm and seed, CSV dialect, encoding, line endings, null distribution, category cardinalities, date range, and actual file bytes. A seed alone does not specify a generator. Record a content digest for identity; hashing reads the file, so disclose when that happened relative to measured runs.

Keep raw CSVs, temporary databases, spill directories, environment folders, and large chart artifacts out of source control. A publishable result should contain sanitized metadata, requests, raw measurements, validation outcomes, and the reproduction command. The full absolute input path, user name, and host name are unnecessary. Use a neutral dataset label.

Use a frozen input for repeats. Do not regenerate data between chart repeats or silently replace the input. A change of input format, compression, schema inference options, generator, or digest starts a different experiment.

## 2. Name timing boundaries honestly

Use elapsed wall time from differences of `time.perf_counter_ns()` values; convert to seconds for display without implying nanosecond accuracy. Python documents this counter for short-duration elapsed measurements and separately defines `process_time()` as process CPU time. Record clock implementation/resolution when available and keep CPU time, if collected, in a separate field. [P1]

| Stage | Start and completion boundary | Interpretation |
| --- | --- | --- |
| Generation | Before the generator starts until its output file is closed | Input creation cost; excludes subsequent chart measurements. State whether durable flush is included. |
| Registration/profile | Before `Visualizer.register` until the complete returned profile is available | Includes whatever schema discovery, counts, previews, and profiling the public call actually performs. It is not merely a path-registration cost. |
| Planning | Before validation/planning until the planned request is ready | Separate only if directly instrumented. Otherwise included in the enclosing API duration. |
| Query and fetch | Before `query_chart` until its entire bounded `QueryResult` is materialized | Includes count queries, scans, aggregation/sampling, and conversion to Python rows performed by that call. Timing submission alone is insufficient. |
| Figure construction | Before `render_chart` until the Python figure is returned | Python object construction; does not establish browser rendering time. |
| Artifact serialization/write | Before production JSON/HTML serialization until files are closed | Includes validation/encoding and file writes actually performed. Separate encoding from writes only when each is instrumented without double-counting. |
| Public chart call | Before `Visualizer.chart` until `ChartResult` and required artifacts are available | The primary application API duration; state that registration and browser work are excluded. |
| Browser plot, optional | Browser-side timestamp immediately before the plot call until the chosen post-plot completion signal | Browser-specific first plot or update, reported separately from Python. |

Record a separate overall wall interval if generation, registration, and chart creation are presented together. Nested stage intervals must not be added to their enclosing total. If the benchmark measures only public registration and chart calls, publish exactly those two durations; use `null`/“not measured” for unavailable internals rather than inventing a breakdown. Imports and interpreter startup must be explicitly included or excluded.

Plotly documents JSON serialization before a figure reaches a browser; browser work follows serialization. Consequently, a Python `render_chart` duration or an HTML export duration must not be labeled “interactive chart rendered in the browser.” [L1] For an optional browser experiment, Plotly documents `plotly_afterplot` and a `Plotly.newPlot(...).then(...)` post-plot handler. Install instrumentation before the plot operation, identify the initial plot, and record the exact completion signal. It is a plot-completion measurement, not a claim about all GPU work, frame presentation, or interaction latency. [L2]

## 3. Distinguish first use, process cold, and warm repeats

Use these explicit labels instead of a bare “cold”:

1. **Fresh-process application run, OS cache uncontrolled:** start a new Python process, register the frozen CSV, then chart it. Record registration and first chart separately. This captures the advertised public workflow. State that generation, digest checks, profiling, prior runs, and other software may already have affected the filesystem cache.
2. **Warm application repeats:** reuse the same application instance and frozen input, make one explicitly recorded untimed warm-up call, then execute five measured repeats of the identical request, serially. Preserve production connection behavior. If the engine opens a new DuckDB connection per chart, describe the runs as warm application/file-access repeats, not as reuse of a warm DuckDB connection.
3. **Fresh-connection query experiment, optional:** measure the lower-level query path on a new connection, clearly separate from the normal API path. Setting up the view and checking row counts may themselves read data; disclose that setup. This does not establish disk-cold input.

DuckDB documents connection setup overhead, caching of some data/metadata, and loss of that cache when the last connection closes. Reusing versus recreating connections is therefore an experimental variable, not an interchangeable implementation detail. [D2] The inference for this project is that a fresh process resets application state but cannot, by itself, prove the state of operating-system or storage caches. Do not claim an OS-cold run unless a separate documented platform procedure controlled those caches; report that procedure and its limitations. Cache clearing is not required for the default benchmark.

Store every measured sample and the warm-up count; report sample count, median, minimum, and maximum for the warm series. Keep the first application run separate. Do not discard the slowest run, report only a selected best run as typical, or claim a stable percentile from five samples. Record failures/timeouts alongside successes. With fewer repeats, report the actual count and limited evidence.

For comparisons, keep the input, request, output bounds, settings, timings, and environment fixed; serialize runs and use a declared alternating order to reduce order effects. Change one factor at a time. A CSV-to-Parquet conversion is a separate measured stage; faster Parquet queries alone do not repay conversion cost without a stated reuse scenario.

## 4. Measure memory rather than relabel a setting

DuckDB's documented `memory_limit` applies to its buffer manager; some vectors, results, and aggregate states allocate outside it. It is not a total Python-process resident-memory cap. Report the requested setting and, where available, its effective value separately from measured memory. Do not claim “uses only 512 MB” because the limit was configured to `512MB`. [D3]

| Observation | Required disclosure |
| --- | --- |
| Process RSS/current working set samples | Process or process-tree scope; measurement API; raw unit; normalized bytes; sampling interval and boundaries. A sampled maximum may miss short peaks. |
| Process lifetime peak | API and native metric name; process lifetime covered, including imports/warm-up if applicable. A peak is not the stage's incremental allocation. |
| DuckDB profiling metrics | Exact metric name and DuckDB version; query scope. Do not substitute an engine metric for total process memory. |
| Python allocation tracing | Label as Python-traced allocation data, separate from resident memory. |
| Browser memory | Separate browser/process-tree scope and method; absence must be explicit. |

Python's `resource` module is Unix-only and exposes `ru_maxrss` as maximum resident set size. Do not import it unconditionally on Windows or assume that Python normalizes its units across systems. Retain the raw value, platform, and validated unit conversion; otherwise leave normalized bytes unavailable. [P2] On Windows, the native `PROCESS_MEMORY_COUNTERS` fields `WorkingSetSize` and `PeakWorkingSetSize` are in bytes. Report them by their proper names, not as Unix `ru_maxrss`; Microsoft describes the working set as physically mapped process memory. [M1] [M2] A native high-water mark covers process lifetime, so subtracting two peaks does not reveal a stage's peak usage.

`tracemalloc` tracks memory blocks allocated by Python. It is useful for Python allocation diagnosis but does not establish complete native DuckDB, Plotly, or browser resident memory. Tracing configuration can affect the experiment; record it or use a separate diagnostic run. [P3]

Use a separate generation process if reporting chart-process peak memory; otherwise label the peak as including generation. For phase-specific memory, use isolated workers or sampled phase windows and state the limitation. Do not sum independent phase peaks into a fictitious simultaneous peak. Missing instrumentation is `null` with a reason, never zero.

DuckDB supports spilling larger-than-memory work to a temporary directory, with documented operator limitations. Record spill location class (sanitized), available disk space, configured limits, and any observed disk metric. An empty directory after completion does not prove that no temporary space was used; without peak monitoring, spill peak is not measured. Success at ten million rows also does not prove a larger-than-RAM workload: input bytes, process measurements, and machine RAM must support that claim. [D4]

## 5. Report rows and bytes for each boundary

Record `source_rows`, `filtered_rows`, `plotted_rows`, the actual returned row count, requested `max_points`, strategy, aggregation, top-k/binning/sampling details, and warnings for every chart. Check `plotted_rows == len(QueryResult.rows)` and `plotted_rows <= max_points`. Source rows represented by an aggregate are not browser points. Record trace count and total mark/data-array count separately when the figure structure makes that meaningful; a heatmap grid and category labels require explicit counting rules.

Measure actual byte lengths rather than estimating from row count:

- Input file bytes, with format/compression.
- Compact UTF-8 bounded query-result JSON bytes, with its encoding/options.
- Actual production figure JSON file bytes and HTML file bytes, including metadata and dependencies.
- Tool-result JSON bytes for `ChartResult.tool_payload()`, separate from figure bytes.
- API response bytes, if the web endpoint is measured; distinguish uncompressed body from compressed transfer size.

Plotly's `to_json` exposes validation, formatting, UID removal, and encoding-engine choices; the `auto` engine depends on whether `orjson` is available. Record actual production choices and installed versions, because different serializers are different experiments. [L3] Plotly documents `include_plotlyjs=True` as self-contained offline HTML. Use the contract's offline artifact mode for the main result and measure its actual bytes; do not compare an HTML artifact containing its JavaScript bundle with a CDN-dependent artifact without disclosing that difference. [L4] A bounded row count alone is not a byte-size guarantee: long labels, metadata, trace duplication, and templates can increase payload size.

## 6. Minimum result record and checks

Record UTC timestamp, local date/time-zone offset if used, toolkit revision/release, dirty-state disclosure, Python implementation/version/architecture, DuckDB and Plotly versions, serializer/dependency versions, OS/version/architecture, CPU model and logical cores, physical RAM, storage class and filesystem, power mode if known, virtualization/container constraints if known, and background-load notes. Unknown fields stay unknown. Exclude private identifiers. Python's `platform` module exposes several of these identifiers, but it can return empty strings when values cannot be determined. [P4]

Include dataset identity, generation duration, cache-state label, process/connection lifetime, exact request, effective DuckDB settings, all timing samples, memory method/scope/units, row/byte metrics, artifact options, correctness checks, failures, and whether browser work was measured. Keep machine-specific results labeled as such; do not generalize a Windows laptop run to every CPU, filesystem, browser, or GPU.

Use the contractual CLI form `agentviz benchmark --rows 10000000 --output benchmarks/results.json` once implemented. This document has not executed that command. The run record must state the command actually used and exit status, and must independently confirm that the produced CSV contains exactly 10,000,000 data rows. A smaller smoke run is useful but does not satisfy the ten-million-row requirement.

Before accepting a successful run, verify input row count/schema, output bound, plausible aggregate totals against a known fixture invariant, matching count/strategy disclosures, nonempty readable JSON/HTML artifacts, and absence of raw-source arrays in the tool payload. For optional browser results, record browser/version, viewport, device scale, renderer (`scatter`/`scattergl`, etc.), GPU/hardware-acceleration status, initial versus update call, cache policy, console errors, and the completion signal. A browser check not executed is “not measured.”

Use DuckDB `EXPLAIN ANALYZE`/profiling for a separate diagnostic reproduction when needed; it executes the query and records operator behavior. Operator timings in a parallel query must not be summed and presented as elapsed wall time. Mark diagnostic runs explicitly so that an extra execution is not mistaken for an unrecorded warm-up or a directly comparable uninstrumented API timing. [D4] [D5]

## Primary sources

All sources below were accessed **2026-11-26**. DuckDB 1.4 and Python 3.11 links are deliberately versioned for stable definitions, not evidence of the project's installed versions. The moving DuckDB benchmark guide resolved to the 2.0 documentation during this research; record installed package versions independently. Plotly API pages displayed version 7.1.0 at access time.

- **[D1]** DuckDB, “Benchmarks,” especially benchmark fairness and disclaimer.
- **[D2]** DuckDB 1.4, “Tuning Workloads,” “Best Practices for Using Connections.”
- **[D3]** DuckDB 1.4, “Pragmas,” “Memory Limit” and `current_setting`.
- **[D4]** DuckDB 1.4, “Tuning Workloads,” “Larger-than-Memory Workloads.”
- **[D5]** DuckDB 1.4, “Profiling,” `EXPLAIN ANALYZE` and profiling configuration.
- **[P1]** Python 3.11, `time`, `perf_counter_ns`, `process_time`, and `get_clock_info`.
- **[P2]** Python 3.11, `resource`, availability and `getrusage`.
- **[P3]** Python 3.11, `tracemalloc`, scope of traced allocations.
- **[P4]** Python 3.11, `platform`, platform identifiers and missing values.
- **[L1]** Plotly, “Displaying Figures,” serialization and browser-rendering separation.
- **[L2]** Plotly.js, “Event Handlers,” “Afterplot Event.”
- **[L3]** Plotly, `plotly.io.to_json`, serializer/options reference.
- **[L4]** Plotly, `plotly.io.write_html`, dependency-inclusion modes.
- **[M1]** Microsoft, `PROCESS_MEMORY_COUNTERS`, member names and byte units.
- **[M2]** Microsoft, “Process Memory Usage Information,” working-set definition.

[D1]: https://duckdb.org/docs/2.0/guides/performance/benchmarks
[D2]: https://duckdb.org/docs/1.4/guides/performance/how_to_tune_workloads#best-practices-for-using-connections
[D3]: https://duckdb.org/docs/1.4/configuration/pragmas#memory-limit
[D4]: https://duckdb.org/docs/1.4/guides/performance/how_to_tune_workloads#larger-than-memory-workloads-out-of-core-processing
[D5]: https://duckdb.org/docs/1.4/dev/profiling
[P1]: https://docs.python.org/3.11/library/time.html
[P2]: https://docs.python.org/3.11/library/resource.html
[P3]: https://docs.python.org/3.11/library/tracemalloc.html
[P4]: https://docs.python.org/3.11/library/platform.html
[L1]: https://plotly.com/python/renderers/#performance
[L2]: https://plotly.com/javascript/plotlyjs-events/#afterplot-event
[L3]: https://plotly.com/python-api-reference/generated/plotly.io.to_json.html
[L4]: https://plotly.com/python-api-reference/generated/plotly.io.write_html.html
[M1]: https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-process_memory_counters
[M2]: https://learn.microsoft.com/en-us/windows/win32/psapi/process-memory-usage-information
