# xAI Grok: visualization, code execution, and file analysis

Research checked **2026-11-26**. Scope: public official documentation on `docs.x.ai` only. These are documented interfaces and provider claims, not a reverse engineering of Grok, an independent capability benchmark, or evidence of private implementation access.

## What is documented

| Surface | Verified public support | Boundary |
| --- | --- | --- |
| xAI API built-in tools | The API executes provider-managed tools server side. Custom function calling instead returns a request for an application to execute. [S1] | A model's ability to request a chart is separate from the application's renderer. |
| API Python execution | Grok can generate and execute Python for calculations, statistics, data analysis, and code testing. Names differ: native xAI SDK `code_execution`, Responses API `code_interpreter`, Vercel SDK `xai.tools.codeExecution()`. [S2] | This is hosted computation, not an offline local feature. |
| API file analysis | Files can be attached by uploaded `file_id` or public `file_url`; attachments enable document search. The guide separately demonstrates attaching a CSV and enabling code execution for numerical analysis. [S3] | Document retrieval alone does not establish that a full table was scanned or an aggregate computed. |
| Consumer Grok | The website/apps FAQ describes spreadsheet analysis, chart understanding, code execution, and visualization from CSV/XLSX uploads. [S4] | The FAQ does not disclose which plotting library or chart specification the consumer UI uses. |

### Files and limits must be scoped to the product

The API Files guide lists text, Markdown, code, CSV, JSON, PDF, and other text-based formats; its maximum is **512 MB per file**. It requires models supporting agentic tool calling and excludes `n > 1` for document-search attachments. Multiple file support and conversation file context are documented. [S5]

The consumer FAQ separately lists CSV, XLSX, PDF, DOCX, TXT, JSON, presentations, code, and multimedia. It gives **150 MB for most files**, approximately 100 attachments on web, and 20 on Android, with platform/subscription variation. It warns that long content may be summarized or handled in sections and that images embedded in non-PDF documents may not be visually processed. These consumer limits must not be copied into an API integration. [S4]

The same FAQ says **Grok Studio is no longer supported** and directs users to Grok Build. It identifies Grok Bot as a separate product. Old descriptions of Studio and the API's Python sandbox should not be presented as a single current consumer product. [S4]

### Execution and observability

The code tool page lists sandboxed Python with NumPy, pandas, Matplotlib, and SciPy. It warns about time/memory/filesystem constraints without numerical quotas or a package/version inventory. It says execution has no external network/filesystem access and no context persistence between requests. These are provider claims, not an independent security audit. [S2]

File context persisting across conversation turns [S5] is therefore not a promise of a persistent Python kernel [S2]. Reusing a response or conversation should not be assumed to preserve variables or temporary computed files.

Tool outputs are omitted by default because they may be large. The streaming guide documents opt-in outputs using `include=["code_execution_call_output"]` for the native SDK, or `include=["code_interpreter_call.outputs"]` for Responses. Streaming exposes tool activity; applications should retain computed results and failures rather than merely displaying the model's final prose. [S6]

## A public visualization pattern, not hidden consumer internals

The official **CSV to Answers** cookbook uploads CSV as `input_file`, enables code execution, and requests schema-constrained findings/chart data. Its application renders that data; terminal mode saves Markdown/JSON and prints a text chart. [S7]

It describes the full attached file on sandbox disk, partial text in model context, and no disk file when CSV is pasted into a prompt. After an inaccurate answer without execution, it sets `tool_choice: "required"` and asks for computed, printed numbers. Its own upload cap is **2 MB**. These are example observations/configuration, not scale guarantees. [S7]

The general Files guide and cookbook describe different aspects of ingestion [S5][S7], not an exhaustive internal contract. The sample's chart representation does not establish Grok.com's implementation.

The Structured Outputs guide supports schema-shaped results and combining structured output with tools on supported Grok 4 family models. It documents a JSON Schema subset: some keywords remain best effort, and `minItems`/`maxItems` structural guarantees apply only through 256. Schema conformity is about structure; it does not establish numerical correctness or replace application-side validation. [S8]

## Practical patterns for AgentViz

The following are project recommendations derived from the documented separation of models, tools, and rendering, and from [the AgentViz contract](../CONTRACT.md). They are not claims about xAI's internal architecture.

1. **Keep the local engine authoritative.** An optional Grok adapter can request the existing `list_datasets`, `inspect_dataset`, and `visualize_dataset` tools. xAI function calling allows an application to execute its own functions and return results [S9]. Accept only the validated `ChartRequest`, opaque dataset IDs, and allowed columns; never execute model-written Python or SQL in the toolkit.
2. **Send bounded context.** Offer schema, row counts, a small preview, and warnings to the model. Scan/aggregate with local DuckDB and render the bounded result with Plotly. Keep the full dataset out of model messages and browser point payloads. A hosted upload path, if ever added, must be explicit and optional; it is outside normal offline operation.
3. **Separate intent from evidence.** A valid schema can select an unsuitable column or aggregation. Validate the request locally, compute the answer through the engine, then report `source_rows`, `filtered_rows`, `plotted_rows`, strategy, and warnings. Preserve sampling, binning, top-k, and aggregation disclosures in the chart and exported artifacts.
4. **Make work inspectable.** Return concise tool metadata and artifact paths, not HTML/figure blobs in model context. Show a compact execution/result summary in the workbench. The API's optional tool-output visibility [S6] and the cookbook's computation-first approach [S7] are useful design precedents; the local implementation supplies its own verifiable evidence.
5. **Keep provider behavior optional.** The toolkit's renderer, local CLI, and deterministic examples must work without an xAI key. Pin/test any adapter separately because tool names, SDKs, and supported model combinations are version-sensitive.

## No evidence found in the reviewed sources

- No disclosed consumer charting engine, browser rendering stack, universal chart grammar, or commitment that Grok uses Plotly, Vega, D3, Matplotlib, DuckDB, or pandas internally for every chart. API package availability does not prove consumer implementation. [S2][S4]
- No documented guarantee that the API or consumer UI computes exact statistics over **10 million rows**, fits a specified dataset in RAM, or automatically uses out-of-core scans, sampling, or aggregation. Byte upload limits are not row-processing guarantees. [S2][S4][S5]
- No universal file-format support, exact handling guarantee for every spreadsheet feature, or complete visual processing of every document. API attachment formats, collection ingestion, and consumer uploads must not be treated as interchangeable. [S4][S5]
- No complete chart artifact/export contract in these reviewed pages establishing a persistent downloadable interactive HTML chart for every API analysis request. Download behavior needs separate verification.

These are evidence gaps, not assertions that an undocumented capability is impossible. No authenticated API request, consumer UI session, or xAI performance/correctness test was run for this report.

## Official sources

Every source below was opened and reviewed on **2026-11-26**. Page update dates, where shown, can differ from the research access date.

| ID | Official page and URL | Relevant scope |
| --- | --- | --- |
| S1 | [Tools Overview](https://docs.x.ai/developers/tools/overview) | Provider tools versus custom function calls |
| S2 | [Code Execution Tool](https://docs.x.ai/developers/tools/code-execution) | Python tool, SDK names, sandbox limits; page states updated 2026-02-05 |
| S3 | [Chat with Files](https://docs.x.ai/developers/model-capabilities/files/chat-with-files) | File attachment syntax and combined execution |
| S4 | [Grok Website / Apps FAQ](https://docs.x.ai/grok/faq) | Consumer file support/limits, Studio retirement; updated 2026-11-13 |
| S5 | [Files Overview](https://docs.x.ai/developers/files) | API document search, formats, size and conversation context; updated 2026-10-10 |
| S6 | [Streaming & Synchronous Requests](https://docs.x.ai/developers/tools/streaming-and-sync) | Tool-output opt-in and execution visibility; updated 2026-10-10 |
| S7 | [CSV to Answers](https://docs.x.ai/cookbook/examples/csv-to-answers) | Official sample application, computation and chart-data workflow |
| S8 | [Structured Outputs](https://docs.x.ai/developers/model-capabilities/text/structured-outputs) | Schema support, constraints, and tools combination |
| S9 | [Function Calling](https://docs.x.ai/developers/tools/function-calling) | Application-executed custom tools |

[S1]: https://docs.x.ai/developers/tools/overview
[S2]: https://docs.x.ai/developers/tools/code-execution
[S3]: https://docs.x.ai/developers/model-capabilities/files/chat-with-files
[S4]: https://docs.x.ai/grok/faq
[S5]: https://docs.x.ai/developers/files
[S6]: https://docs.x.ai/developers/tools/streaming-and-sync
[S7]: https://docs.x.ai/cookbook/examples/csv-to-answers
[S8]: https://docs.x.ai/developers/model-capabilities/text/structured-outputs
[S9]: https://docs.x.ai/developers/tools/function-calling
