# Tabular ingestion: supported formats and honest boundaries

Accessed: **2026-11-26**. Scope: official DuckDB, Apache Arrow, and openpyxl documentation, interpreted against `docs/CONTRACT.md`. This is documentation research, not a runtime compatibility test or throughput benchmark.

At access time DuckDB's `stable` links redirected to **2.0 LTS** pages, Arrow's Python pages identified **26.0.1**, and openpyxl's stable pages identified **3.1.3**. These identify the documentation inspected, not the versions installed by AgentViz. Options and defaults must be checked against the project's tested dependency versions. [D1], [A1], [X1]

## AgentViz acceptance contract

The following is **our scope**, rather than the complete capabilities of the underlying libraries:

| Input | Contract boundary | Important qualification |
| --- | --- | --- |
| `.csv` | One existing local delimited text file | Inferred dialect/schema can be wrong; text that looks numeric or temporal may be converted. |
| `.tsv` | One existing local tab-delimited text file | Treat the delimiter as a tab explicitly; quoting, nulls, and schema issues still apply. |
| `.parquet` | One existing local Parquet file | File schema does not make every column suitable as a chart axis. |
| `.json` | A top-level array of object records | Arbitrary JSON documents, scalar arrays, and concatenated unstructured values are outside this contract. |
| `.jsonl`, `.ndjson` | One object record per line | A filename does not establish valid JSON or consistent column types. |
| `.xlsx` | Optional openpyxl conversion into a tabular scan source | A workbook needs a documented sheet/header/value policy; this is not general spreadsheet rendering. |

The contract also excludes URLs, glob expansion, directories, runtime extension downloads, and unrecognized extensions. It caps public column metadata at 200 columns, permits profiling nested values, and requires bounded chart results and reduction disclosures. These are project decisions, not library limitations. Registration support must be described as implemented and tested only after its tests pass.

## Documented behavior by format

### CSV and TSV

DuckDB detects delimiter/quoting, types, and headers. Its documented default type-inference sample is **20,480 rows**; `sample_size=-1` samples the complete file. Explicit reader options override inferred choices. An all-text file is ambiguous: DuckDB assumes a header unless told otherwise, so an unheaded text-only file can lose its first record to a mistaken header interpretation. [D1]

The CSV reader exposes explicit delimiter, names, types, null, decimal, encoding, and date/time settings. `all_varchar` disables type inference, while `columns` supplies a schema. Defaults include UTF-8, `ignore_errors=false`, `null_padding=false`, and `strict_mode=true`. `normalize_names` is optional and defaults to false. [D2]

**Implication for AgentViz:** inferred types are a convenience, not a semantic contract. Numeric-looking identifiers such as postal codes need attention because leading zeroes can matter; ambiguous day/month strings need an explicit interpretation. Do not claim configurable overrides in the public API unless the implementation exposes them. If the current `DataSource` interface cannot express a necessary setting, report the limitation and require a corrected input file rather than silently guessing again.

### Parquet

Arrow's `ParquetFile` exposes the stored Parquet schema and its Arrow conversion. Its `iter_batches` reads record batches and can restrict columns and row groups. A batch-size setting bounds records per yielded batch, not the number of bytes held by arbitrarily wide or large values. [A4]

DuckDB pushes required-column selection and filters into Parquet scans; statistics/zonemaps can allow skipping irrelevant regions when present. Its documentation says the Parquet extension is bundled with almost all clients, not every possible client. AgentViz must fail clearly if its packaged runtime lacks support rather than perform a network installation. [D5]

**Inference:** Parquet is a good recommendation for repeatedly queried large tables because its schema and selective column scans avoid repeated text interpretation. This is a format/design recommendation, not a universal speed ranking or proof that a particular file will fit available resources.

### JSON arrays and JSON Lines

DuckDB distinguishes `array`, `newline_delimited`, and `unstructured` layouts. Those are reader formats, not interchangeable descriptions of a valid AgentViz input. Select the expected layout deliberately for each accepted extension; object-record validation remains a separate project requirement. [D3]

DuckDB's JSON reader has explicit schema controls; defaults include **20,480 sampled objects**, **16,777,216 bytes maximum object size**, and full nested inference depth (`maximum_depth=-1`). Missing object keys become `NULL`. Arrays can become `LIST`, and wide/sparse objects can infer `MAP` rather than `STRUCT` through reader thresholds. `ignore_errors` defaults to false and is available only for newline-delimited input. [D4]

Do not confuse the JSON reader's **200-subfield MAP inference threshold** with AgentViz's **200 public columns** limit: these are different rules applied at different boundaries. [D4]; project contract

Arrow's JSON reader supports **line-delimited object records only**; it is not a drop-in JSON-array reader. Its inference recursively maps arrays to lists and objects to structs. `open_json` supports incremental batches, but inferred types are frozen after the first block; an explicit schema or suitable block size is needed to control this behavior. [A2]

**Implication for AgentViz:** valid JSON can still be rejected because its top-level shape is outside scope or its late values cannot satisfy the inferred schema. A large single record can exceed reader limits even when the overall file is otherwise manageable. Accepting nested values does not promise automatic flattening or charting every field.

### Optional XLSX

openpyxl's read-only mode loads worksheets lazily and must be explicitly closed. Its optimized-mode guide describes near-constant memory use but warns that the reported worksheet dimensions can be incorrect; `calculate_dimension()` and, when appropriate, `reset_dimensions()` address that condition. This is not evidence that every workbook has negligible overhead. [X1]

`load_workbook(data_only=True)` returns values stored the last time Excel read formula cells, whereas its default exposes formula text. openpyxl does not evaluate formulae. Cached results are therefore not a fresh calculation guarantee. [X2], [X3]

Excel dates can be stored as serial numbers or ISO strings; openpyxl translates them to Python date/time representations. XLSX date/time precision is at most milliseconds and native Excel date/time representations have no timezone support. [X4]

**Required conversion policy (project recommendation):** document the selected sheet, header row, blank rows, merged/multirow headings, formulas, cached/missing values, and output type conversions. The current public constructor has no sheet selector, so any first-sheet convention must be stated and tested. Stream rows into a temporary tabular source instead of building a workbook-sized Python list; preserve dates/nulls deliberately and clean up temporary files. Do not claim preservation of workbook charts, formatting, macros, multiple tables, or Excel calculation semantics.

## Malformed rows, names, and nested columns

1. **Fail on errors encountered.** DuckDB reports conversion errors, missing/extra columns, invalid encoding, unterminated quoting, and oversized CSV lines. Error-skipping/reject-table features exist, but skipping would violate AgentViz's no-silent-row-loss contract. Do not quietly enable `ignore_errors`, `store_rejects`, `strict_mode=false`, or null padding as a repair. [D2], [D6]
2. **Do not overstate validation.** CSV projection pushdown can avoid parsing an unselected column and therefore avoid its conversion error. A successful schema lookup, preview, row count, or chart does not prove that every cell was validated. A full validation promise requires a deliberate all-column scan/conversion and targeted tests. [D6]
3. **Use the resulting schema's names.** DuckDB supports double-quoted identifiers with embedded quotes doubled. Its identifiers are ASCII case-insensitive even when quoted, and some operations deduplicate names using suffixes such as `_1`. Validate requested names against `source.schema()` and quote the entire name, including literal dots; never reinterpret a label as SQL. Avoid undocumented normalization, and disclose any naming transformation the implementation makes. [D7]
4. **Keep nested data explicit.** Profile list/struct/map fields conservatively as `other` unless a supported scalar interpretation exists. Do not invent an implicit explode/flatten rule: exploding arrays changes row counts and recursive flattening can create name collisions. Any future projection feature needs a validated path model, output naming rules, and new provenance counts. These are design recommendations informed by the documented nested types and deduplication behavior. [A2], [D4], [D7]

For malformed or corrupt Parquet/XLSX files, return a readable failure; there is no project authorization to salvage a partial table. An extension allowlist selects a reader, not a guarantee of valid content. Empty files, header-only files, and no-plottable-column datasets also need distinct, tested failures under the contract.

## Out-of-core suitability and resource claims

| Evidence | What AgentViz may infer or promise |
| --- | --- |
| DuckDB can spill larger-than-memory workloads to a temporary directory. Several blocking operators or some aggregate states can still cause out-of-memory errors. [D8] | Disk-backed scanning/aggregation is suitable architecture. Do not promise unlimited files, a hard total-process RAM ceiling, or completion of every query. Budget temporary disk and expose readable resource errors. |
| Arrow `open_csv` reads batches; its incremental CSV reader is single-threaded and freezes inferred types after the first block. [A1] | Streaming ingestion is possible but has throughput/schema tradeoffs. Do not describe every Arrow CSV call as streaming. |
| Arrow dataset scans can process batches; `to_table()` materializes selected data and may use substantial memory. [A3] | Retaining every batch or converting the complete dataset into a Python list/pandas table defeats bounded processing. Arrow is comparative evidence here, not a new required AgentViz dependency. |
| Parquet supports selected-column/row-group batch reads and DuckDB pushdown. [A4], [D5] | It is a strong large-table exchange format; pruning depends on file organization and metadata. |
| openpyxl offers lazy read-only worksheets. [X1] | Streamed XLSX conversion is plausible; it is an extra full conversion step with its own memory/disk/runtime costs. |

The browser and assistant should receive bounded query results/profile metadata, never ten million raw points. A ten-million-row benchmark must report the actual format, schema, machine, elapsed time, memory measurement method, and reduction strategy. This research supplies no such measurement and establishes no maximum supported row count. The contract's `max_points`, source/filtered/plotted counts, sampling/aggregation warnings, and no-network policy remain independent acceptance requirements.

Suggested public wording **after implementation verification**: "Reads supported local tabular CSV/TSV, Parquet, JSON arrays of objects, and JSON Lines object records, with optional XLSX conversion. Charts use bounded results with disclosed aggregation, sampling, or truncation. Layout, type, and machine resource limits apply."

## Suggested targeted compatibility checks (not executed here)

- CSV/TSV: headerless all-text input; quoted delimiters/newlines; UTF-8 names; leading-zero identifiers; late schema drift; bad quotes; short/long rows; explicit nulls; failure in a column outside the chart projection.
- JSON: array versus object-per-line layout; reject scalar/nonobject records; absent keys; mixed scalar types; nested lists/maps/structs; late keys/type changes; malformed lines; one object over the configured size limit.
- Parquet: stored scalar/nested schemas; unusual/duplicate-like names; corrupt input; large filtered scan with bounded output.
- XLSX: missing optional dependency; selected-sheet/header convention; empty/merged headers; incorrect dimensions; formulas with and without cached values; date/time values; cleanup after conversion failure.
- Across readers: empty/no-plottable data; names containing quotes, dots, spaces, Unicode, or SQL-looking text; 201 public columns; unsupported extensions; local-only restrictions; no undocumented row loss.

## Sources

All sources accessed **2026-11-26**. Exact inspected URLs are recorded below. Statements about AgentViz policy refer to `docs/CONTRACT.md`; proposed behavior above is labeled separately from documented library behavior.

- **[D1]** DuckDB 2.0, [CSV Auto Detection](https://duckdb.org/docs/2.0/data/csv/auto_detection): Sample Size; Type Detection; Header Detection; Dates and Timestamps.
- **[D2]** DuckDB 2.0, [CSV Import](https://duckdb.org/docs/2.0/data/csv/overview): reader parameters, defaults, explicit schemas, encoding, and names.
- **[D3]** DuckDB 2.0, [JSON Format Settings](https://duckdb.org/docs/2.0/data/json/format_settings): array, newline-delimited, and unstructured layouts.
- **[D4]** DuckDB 2.0, [Loading JSON](https://duckdb.org/docs/2.0/data/json/loading_json): object/table readers; parameters; missing keys; nested inference.
- **[D5]** DuckDB 2.0, [Reading and Writing Parquet Files](https://duckdb.org/docs/2.0/data/parquet/overview): Partial Reading; Installing and Loading the Parquet Extension.
- **[D6]** DuckDB 2.0, [Reading Faulty CSV Files](https://duckdb.org/docs/2.0/data/csv/reading_faulty_csv_files): Structural Errors; Using the `ignore_errors` Option; projection-pushdown example.
- **[D7]** DuckDB 2.0, [Keywords and Identifiers](https://duckdb.org/docs/2.0/sql/dialect/keywords_and_identifiers): Identifiers; Deduplicating Identifiers; Case-Sensitivity of Identifiers.
- **[D8]** DuckDB 2.0, [Tuning Workloads](https://duckdb.org/docs/2.0/guides/performance/how_to_tune_workloads): Larger-than-Memory Workloads; Spilling to Disk; Limitations.
- **[A1]** Apache Arrow, [Reading and Writing CSV files](https://arrow.apache.org/docs/python/csv.html): Incremental reading; Character encoding.
- **[A2]** Apache Arrow, [Reading JSON files](https://arrow.apache.org/docs/python/json.html): supported line-delimited layout; Automatic Type Inference; Incremental reading.
- **[A3]** Apache Arrow, [Tabular Datasets](https://arrow.apache.org/docs/python/dataset.html): materialization with `to_table`; Filtering data; Iterative (out of core or streaming) reads.
- **[A4]** Apache Arrow, [pyarrow.parquet.ParquetFile](https://arrow.apache.org/docs/python/generated/pyarrow.parquet.ParquetFile.html): schema/schema_arrow; `iter_batches` parameters.
- **[X1]** openpyxl, [Optimised Modes](https://openpyxl.readthedocs.io/en/stable/optimized.html): Read-only mode; Worksheet dimensions.
- **[X2]** openpyxl, [openpyxl.reader.excel](https://openpyxl.readthedocs.io/en/stable/api/openpyxl.reader.excel.html): `load_workbook` and `data_only` semantics.
- **[X3]** openpyxl, [Simple Formulae](https://openpyxl.readthedocs.io/en/stable/simple_formulae.html): no formula evaluation.
- **[X4]** openpyxl, [Dates and Times](https://openpyxl.readthedocs.io/en/stable/datetime.html): storage representations, precision, and timezone restrictions.
