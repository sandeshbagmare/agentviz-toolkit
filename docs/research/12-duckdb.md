# DuckDB: disk-backed analytics for bounded charts

Research date: **2026-11-26**. Scope: official public DuckDB documentation; no claim of private implementation access. `AGENTS.md` and `docs/CONTRACT.md` govern project requirements. **Documented** means supported by a cited source; **Recommendation** is an AgentViz design inference, not a DuckDB guarantee.

## Version and decision

**Documented.** On the research date, DuckDB's `/docs/stable/` entry points redirected to `/docs/2.0/`, and the Python documentation advertised client **2.0.1**, requiring Python >=3.11. These are documentation observations, not evidence of the installed project version. [S13]

**Recommendation.** DuckDB fits the contract's local file -> SQL scan/aggregation -> bounded Plotly result pipeline. Keep ten million input rows inside the engine; fetch only chart rows and small scalar/profile results. Record `duckdb.__version__`, effective settings, and machine details in the real benchmark. Check behavior against the actual installed wheel before depending on a setting or 2.0-only feature.

## Out-of-core support is useful, not an unlimited-memory promise

**Documented.** DuckDB can spill grouping, joins, sorting, and window operators to disk, including for an in-memory database. Multiple blocking operators in one query and some complex aggregate states can still exhaust memory. `string_agg` is one documented non-spilling example. Default spill locations depend on database mode: a database-specific `.tmp` directory for a persistent database, or `.tmp` for an in-memory database. `temp_directory` selects another location. `EXPLAIN ANALYZE` executes and profiles a query; `EXPLAIN` does not execute it. [S01, S04]

**Documented.** Some allocations bypass the buffer manager. Consequently, `memory_limit` does **not** impose a hard process-RSS ceiling. DuckDB's OOM guide suggests fewer threads, a lower memory setting when necessary, and `preserve_insertion_order=false` for large file reads/writes. Its environment guide gives approximate aggregation guidance of 1-2 GB per thread for ideal performance, well above this project's conservative 512 MB/two-thread defaults. [S02, S04]

**Recommendation.** Treat `512MB` as a starting database budget and test it, rather than advertising that the entire application uses <=512 MB. Plotly, Python objects, input buffers, and concurrent datasets also need headroom. Use a private, writable, application-owned spill directory with sufficient free disk; close connections and clean only owned temporary storage. A final `LIMIT 20` bounds output, not necessarily the number of groups/states built before selecting those rows. Test high-cardinality categories and exact median as well as low-cardinality mean/count charts.

## Configuration decisions

**Documented.** Settings are inspectable through `current_setting(...)` or `duckdb_settings()`. The reference lists `memory_limit` (default 80% of RAM), `threads`, `temp_directory`, and `max_temp_directory_size` (default 90% of available disk space). `lock_configuration` prevents subsequent configuration changes, except explicitly allowed settings. These settings include database-global values, so per-query assumptions need care. [S03, S13]

**Recommendation.** Configure and verify settings before exposing a `DataSource`. Set an explicit spill-disk budget rather than inheriting nearly all available disk, and return a clear resource error when it is exhausted. The contract exposes memory and worker-thread controls but no public spill-budget argument; coordinate any interface expansion with the lead instead of independently renaming the API. Consider `preserve_insertion_order=false` only where row-order assumptions are absent; chart ordering and sampling must be explicit. Do not use a newer configuration option merely because it appears in the moving stable docs.

## CSV/TSV ingestion and correctness

**Documented.** `read_csv` supports explicit delimiters, column types, and header configuration. Its strict parsing default is `strict_mode=true`; `ignore_errors=false` and `store_rejects=false` do not opt into skipping bad records. Conversely, `store_rejects=true` skips erroneous lines while recording them. `null_padding` changes short-row interpretation. `union_by_name` has extra memory cost. [S05]

**Documented.** Automatic detection examines dialect, types, and header presence. Its default sample is 20,480 rows; `sample_size=-1` examines the whole file for inference. Seekable local files may be sampled at different offsets. All-string files have ambiguous header detection, and values such as quoted numbers may still be inferred numerically. Explicit `types`, `header`, and date/time options override relevant inference. [S06]

**Documented.** CSV projection pushdown can avoid casting a column that is not selected, so a conversion error in that column may remain undiscovered. The faulty-CSV documentation demonstrates this behavior. [S07]

**Recommendations.** Use an explicit tab delimiter for `.tsv`. Keep strict parsing and never retry with skipped rows, padding, or a VARCHAR-only schema without an explicit product decision. Do not describe `DESCRIBE`, `COUNT(*)`, or a five-row preview as full all-column type validation. If registration promises that every value is valid under the inferred schema, require an all-column validation scan and test that it forces conversions; a lazy view is insufficient evidence. Full-file inference/validation costs I/O on a 10M-row CSV, so report registration separately from chart latency. Avoid executing the sniffer's returned SQL `Prompt`; treat it as diagnostic data.

## Parquet ingestion and repeated queries

**Documented.** A view over `read_parquet` queries the original file without copying it into a DuckDB table. The reader performs column projection and predicate pushdown; metadata ranges can permit row-group skipping. Effectiveness depends on file statistics/layout. DuckDB also accepts lists, globs, remote URLs, and, in the consulted version, directory paths; these capabilities exceed AgentViz's single-local-file contract. Parquet support is an extension bundled with most, not necessarily all, clients. [S08]

**Documented.** Parquet row groups trade off compression, memory, parallelism, and metadata overhead. DuckDB's writing default is 122,880 rows per group; having at least as many groups as query threads is a useful rule of thumb. Sorting frequently filtered columns before writing can improve range pruning. [S09]

**Recommendations.** Prefer a file-backed `data` view and generated queries that select only needed columns. Preserve predicates in a form the reader can push down; inspect a representative plan. Do not claim every filter skips data. For repeated CSV exploration, optional conversion to an owned Parquet cache could amortize parsing, but it adds disk usage, invalidation, and security responsibilities beyond the present contract. Reject URLs, directories, globs, and unsupported extensions before invoking any reader, even if DuckDB supports them. Validate resolved local paths and symlink containment at registration.

## Aggregation, sampling, and disclosure

**Documented.** Ordinary aggregates mostly ignore NULL input; `count(*)` counts rows while `count(column)` excludes NULLs. Most aggregates other than count return NULL for an empty group. Exact median is related to the 0.5 continuous quantile; approximate quantile and approximate distinct functions are separately named operations. Floating-point sums can be sensitive to evaluation order. [S14]

**Recommendation.** Keep exact source/filtered counts separate from plotted result counts. Label approximate distinct profiles. Do not silently replace contract median with an approximate quantile after an OOM. For top-k grouped charts, include a deterministic secondary ordering for ties. For time/numeric line charts, bin the x domain when group cardinality exceeds the payload budget; an arbitrary `LIMIT` can hide part of the trend. Exact histogram counts belong in SQL, with explicit handling for all-NULL and constant inputs. Never aggregate after fetching ten million Python rows.

**Documented.** `USING SAMPLE` is logically applied before `WHERE` and aggregation, even though it is written later. To sample the filtered population, place filtering inside a subquery. Fixed-row reservoir samples provide a bounded sample; percentage sampling does not guarantee a fixed result size. A fixed seed guarantees repeated samples only with `threads=1`; multithreaded execution may change the sample despite the seed. Reservoir memory grows with sample size. [S15, S16]

**Recommendation.** The default two-thread connection plus a seed alone does not satisfy deterministic scatter/box sampling. Use a tested stable selection/order strategy or an isolated single-threaded sampling connection. Preserve actual point values, enforce `max_points` at the SQL boundary and after fetch, and disclose the sample method. Do not change global thread settings on a connection another request is using.

## Security and connection lifecycle

**Documented.** DuckDB treats untrusted SQL as code running with process privileges. Parameter binding protects values when the application controls SQL structure; it does not make arbitrary user SQL safe. `enable_external_access=false` blocks external readers unless appropriate `allowed_paths`/`allowed_directories` were configured first. Allowlisted locations are writable as well as readable. Configure allowlists before lockdown; then configuration can be locked. These controls are defense in depth, not a sandbox. [S10]

**Documented.** Extension installation downloads executable components, while loading makes them available to a database instance. Built-in extensions vary by distribution; inspect `duckdb_extensions()`. Known extensions can install/load automatically when a query needs them. [S12]

**Recommendations.** Keep the existing validated chart-spec boundary: allowlisted generated SQL, schema-validated/quoted identifiers, bound filter values, and opaque registered dataset IDs. `DataSource.fetch(sql, ...)` is an internal trusted primitive, not an LLM/server SQL endpoint. Disable automatic extension installation/loading and community extensions; fail clearly if the distributed wheel lacks a required reader. For the local-file use case, test an exact-file allowlist before disabling external access. Never enable HTTP/S3 extensions as a workaround for rejected paths. Because an allowlist is not read-only, SQL generation must also exclude writes/DDL. Preserve application-level root checks.

**Documented.** DuckDB recommends client libraries rather than embedding the CLI, which has additional shell-oriented features. Python packages should create explicit connection objects instead of using the shared module-level connection. Connections/cursors require care under concurrent calls, and database-global memory/thread settings apply across cursors. [S11, S13]

**Recommendation.** Use `duckdb.connect(...)` inside the context-managed source, with bounded lifetime and explicit close. Reuse a source connection within its owned operation but do not share it across server threads. Handle parser/OOM/disk-limit failures without returning raw file paths or query text to the model/browser.

## Implementation verification to assign

These are proposed checks, **not results from this research task**:

1. Run the actual deterministic 10M-row CSV benchmark with the contract defaults. Record generation, registration/profile, chart-query, and render times separately; record source/plotted counts, process peak RSS, DuckDB version, settings, and disk/spill measurements if available.
2. Compare low/high-cardinality groupings, one huge exact-median group, filtered line/binning, and bounded scatter samples. Confirm payload rows never exceed `max_points` and repeat samples across new connections and thread settings.
3. Test errors in unsampled late CSV rows and unused columns, inconsistent widths, duplicate/hostile identifiers, apostrophes in paths, empty/all-NULL/constant numeric input, and exhausted spill storage. Confirm no silent record loss.
4. With network unavailable and autoinstall disabled, read every supported file type. Test outside-root paths, symlinks, URLs, globs, directories, attempts to mutate locked settings, and malicious filter strings. Confirm failures are sanitized.

No production changes, benchmark execution, or runtime security validation are claimed here.

## Official source register

All sources accessed **2026-11-26**. Exact consulted versioned URLs follow; moving `/stable/` URLs were used only to establish the version redirect. No preview documentation was used for findings.

- [S01: Tuning Workloads](https://duckdb.org/docs/2.0/guides/performance/how_to_tune_workloads)
- [S02: Out-of-Memory Issues](https://duckdb.org/docs/2.0/guides/performance/oom)
- [S03: Configuration](https://duckdb.org/docs/2.0/configuration/overview)
- [S04: Environment](https://duckdb.org/docs/2.0/guides/performance/environment)
- [S05: CSV Import](https://duckdb.org/docs/2.0/data/csv/overview)
- [S06: CSV Auto Detection](https://duckdb.org/docs/2.0/data/csv/auto_detection)
- [S07: Reading Faulty CSV Files](https://duckdb.org/docs/2.0/data/csv/reading_faulty_csv_files)
- [S08: Reading and Writing Parquet Files](https://duckdb.org/docs/2.0/data/parquet/overview)
- [S09: Parquet Tips](https://duckdb.org/docs/2.0/data/parquet/tips)
- [S10: Securing DuckDB](https://duckdb.org/docs/2.0/operations_manual/securing_duckdb/overview)
- [S11: Embedding DuckDB](https://duckdb.org/docs/2.0/operations_manual/securing_duckdb/embedding_duckdb)
- [S12: Extensions](https://duckdb.org/docs/2.0/extensions/overview)
- [S13: Python API](https://duckdb.org/docs/2.0/clients/python/overview)
- [S14: Aggregate Functions](https://duckdb.org/docs/2.0/sql/functions/aggregates)
- [S15: SAMPLE Clause](https://duckdb.org/docs/2.0/sql/query_syntax/sample)
- [S16: Samples](https://duckdb.org/docs/2.0/sql/query_syntax/samples)
