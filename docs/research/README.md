# Public evidence for assistant charts and AgentViz's design

Research synthesis and source review date: **2026-12-21**. This index covers the eight provider reports **03-10**, nine technology/methodology reports **11-19**, and the new source-level comparison of five assistant products and five open-source chat/workflow apps in **20**. The provider and technology reports were previously checked on 2026-11-26; report-specific dates and source qualifications remain authoritative. Each report records its primary sources, access boundaries, and more detailed qualifications.

The useful common pattern is an inspectable workflow: supply data or context, compute a result, render it, refine it, and retain an appropriate artifact. That is a **design synthesis**, not evidence that providers share an implementation. AgentViz independently chooses a narrow, validated chart request, local DuckDB computation, bounded Plotly output, and offline artifacts under [the implementation contract](../CONTRACT.md).

For the focused 11-page series, start with [How AI assistants make charts](charting/index.md). It covers five assistant products and five open-source chat/workflow projects, with pinned source links for the project pages.

## How to read the evidence

- **Documented** means an official product document, API reference, public source file, or original paper supports the statement. It does not mean we independently tested a hosted service.
- **Inference / design choice** identifies our interpretation or a proposed/selected AgentViz policy. A plausible architecture is not a recovered proprietary architecture.
- **Unknown / not established** means the reviewed sources do not answer the question. It does not mean the capability is absent.
- **Source-observed implementation** means repository code contained the stated mechanism when inspected. It is weaker than a passing runtime test, security assessment, or benchmark.

Consumer apps, API tools, enterprise integrations, open-source reference code, and dated launch examples have different contracts. A library being installed does not prove that every chart uses it; a file being accepted does not prove that all records were analyzed. Likewise, a static image, an interactive web chart, a generated app, and a native workbook chart preserve different information and editing capabilities. The comparisons below retain those distinctions.

## Provider comparison: documented surfaces, not a ranking

The focused [five-product comparison][chart-apps] covers ChatGPT, Claude, Gemini, Microsoft Copilot, and Perplexity. It is an editorial comparison set of prominent products, not a popularity ranking. A separate [open-source comparison][chart-apps] selects five popular chart-relevant repositories by the GitHub star counts recorded on 2026-12-21; those counts are a dated signal of attention, not quality.

Limits are selected examples relevant to the named surface, checked on the access date. They are not comparable performance benchmarks, guaranteed row capacities, or a complete plan/region/model availability matrix. Follow each linked report before integrating.

| Provider / report | Documented execution | Documented rendering | Artifacts / delivery | Selected limits and qualifications | Unknown or unsupported inference |
| --- | --- | --- | --- | --- | --- |
| [03 OpenAI](03-openai.md) | ChatGPT uses stateful Jupyter/Python for **some** analyses; API Code Interpreter uses a separate sandboxed container. | ChatGPT documents interactive bar/line/pie/scatter and image charts; the current app help does not name its chart library. | The 2024 app announcement describes chart downloads; API generated files use container-file citations and retrieval. | App spreadsheet/CSV uploads are approximately 50 MB; API container expiry is 20 minutes of inactivity. These belong to different products. | Universal frontend renderer, private display helpers, automatic reduction policy, and app RAM/timeout are not established. [App analysis][openai-analysis], [2024 announcement][openai-launch], [uploads][openai-uploads], [API interpreter][openai-code]. |
| [04 Anthropic](04-anthropic.md) | App code/file analysis and API Python/Bash execution are distinct from inline custom visuals. API docs list Matplotlib/seaborn among available libraries. | Inline custom visuals use HTML; SVG/HTML downloads are documented. Python-produced PNGs and connected-data dashboards are separate paths. | Ephemeral inline visuals can be saved as artifacts; generated files have their own API retrieval flow. | Inline visuals are beta and render on web/desktop; app and API network/resource policies differ. | No universal renderer, all-chart library, or large-file sampling policy is disclosed. [Custom visuals][claude-visuals], [API execution][claude-code]. |
| [05 Google Gemini](05-gemini.md) | Gemini Apps analyzes attachments; developer code execution generates/runs Python. Cloud and Developer API transports have distinct rules. | Apps documents spreadsheet charts with zoom/edit; developer tools document Matplotlib graph images. | Developer graph images return inline bytes; an application can save them. Arbitrary interactive chart bundles are not established. | Apps non-video files: 100 MB each, up to ten attachments subject to availability; developer execution: 30-second runtime. | Consumer renderer, universal row capacity, chart export schema, and API/app equivalence are unknown. [Apps][gemini-app], [developer execution][gemini-code]. |
| [06 Microsoft](06-microsoft.md) | Excel editing computes in the workbook; Python in Excel executes separately in the cloud; Power BI grounds questions in semantic models/queries. | Native editable Excel charts differ from Matplotlib/seaborn image objects and Power BI report visuals. | Workbook-linked objects, Python image outputs, and Power BI reports retain different editing/provenance properties. | Licensing/tenant/mode matter. Python in Excel has no network and cannot directly manipulate workbook chart objects; this is not every Copilot sandbox's policy. | A single Copilot renderer, shared execution engine, or common point budget is not established. [Excel][ms-excel], [Python plots][ms-plots], [Python security][ms-python], [Power BI][ms-powerbi]. |
| [07 Perplexity](07-perplexity.md) | Computer documents inline interactive visualizations, including CSV-to-chart; paid Pro Search separately documents code-assisted analysis and chart creation. | General renderer remains undisclosed; TradingView Lightweight Charts is named for a specific Computer financial-chart use case. | Asset previews, edits/history, downloads/sharing, and Computer app publishing are distinct from Agent API generated files. | As checked 2026-12-21, upload help lists 25 MB/file on Free, 50 MB on Pro/Max, and up to 200 MB for paid Computer attachments; long files may have relevant portions extracted. These are not row guarantees. | Full-table processing, general chart-point budget, universal export contract, and common renderer are not established. [Uploads][perplexity-files], [assets][perplexity-assets], [inline visuals][perplexity-inline]. |
| [08 xAI Grok](08-xai.md) | API tools run provider-side Python; the official CSV example separates computed chart data from application rendering. Consumer Grok is a separate surface. | API execution lists Matplotlib; consumer charts do not identify a general frontend library. | Tool execution output is opt-in; the CSV example emits structured findings/chart data and local Markdown/JSON. This is not a general chart-export guarantee. | API file limit: 512 MB. Execution documentation says no request-to-request Python context persistence; conversation file context is a different concept. | General chart artifact protocol, numeric execution budgets, and consumer renderer are unknown. [Execution][xai-code], [files][xai-files], [CSV example][xai-csv]. |
| [09 Mistral Le Chat / Vibe](09-mistral.md) | Current Work interpreter supports Python/TypeScript in an isolated sandbox; developer Agents/Conversations tools are separate interfaces. | Matplotlib is available; dataset workflow exports chart images. React mini apps are another Canvas output. | Canvas table/chart export, spreadsheet files, mini-app source ZIP, and API file handles have different lifecycles. | Work interpreter documents no internet/local-system access and paid access; another quickstart's Free guidance conflicts. No general numeric resource/row limit is established. | A universal renderer, chart-to-app conversion, and third-party E2B powering production are unsupported. [Work execution][mistral-code], [dataset workflow][mistral-data], [mini apps][mistral-app]. |
| [10 Alibaba Qwen](10-qwen.md) | Hosted Qwen documents Code Interpreter; pinned open-source Qwen-Agent code exposes a Docker/IPython implementation. Model Studio tools have separate restrictions. | The inspected Qwen-Agent path uses inline Matplotlib and collects PNG output; that does not identify hosted Qwen Chat's renderer. | Reference code saves PNGs and returns Markdown image references. Separate Qwen Code HTML artifacts are not Qwen Chat chart evidence. | Reference interpreter default timeout: 30 seconds; its Docker flags are not a complete security policy. Hosted quotas/deployment versions remain unknown. | Public source is not proof of the hosted commit, dependency inventory, isolation, or upload limits. [Hosted announcement][qwen-hosted], [pinned interpreter][qwen-source], [Model Studio][qwen-cloud]. |

The reviewed sources do not establish a controlled, comparable ten-million-row charting result across these providers; this review ran no such comparison. None justifies claiming that a model context window, upload-byte limit, or attractive chart proves exhaustive and correct processing of every row.

## Technology and methodology synthesis

These are documented mechanisms plus **AgentViz design assessments**. Plotly and DuckDB are selected dependencies; the other visualization backends are comparative research, not installed or supported features by implication.

| Report / mechanism | Documented evidence | AgentViz lesson and explicit boundary |
| --- | --- | --- |
| [11 Plotly](11-plotly.md) | SVG/WebGL tradeoffs, browser-context constraints, JSON serialization, and self-contained HTML options. [Performance][plotly-performance], [HTML export][plotly-html]. | Reduce before rendering. WebGL accelerates supported drawing; it does not eliminate transfer/memory costs. `include_plotlyjs=True` supports offline artifacts, with real bundle overhead. |
| [12 DuckDB](12-duckdb.md) | Scans/aggregations can spill to disk, but some states/operators can exhaust memory; some allocations bypass the buffer manager. [Workloads][duckdb-workloads], [OOM][duckdb-oom]. | Query near the local file; fetch bounded summaries. `memory_limit='512MB'` is configuration, not a process-RSS ceiling. A final `LIMIT` does not cap scan/grouping work. |
| [13 Datashader](13-datashader.md) | Point reductions create numerical pixel grids; dynamic viewport reaggregation requires computation beyond a fixed exported raster. [Pipeline][datashader-pipeline], [interactivity][datashader-interaction]. | A possible future density view, not implemented support. Count-per-pixel can retain global population contributions while losing record identity; a sampled scatter preserves selected actual points instead. |
| [14 Vega-Lite / Altair](14-vega.md) | Declarative specs separate marks/encodings/transforms; Altair's default 5,000-row embedding guard and optional transformation modes have different limits. [Specs][vegalite-spec], [large datasets][altair-large]. | Learn from declarative intent, while retaining the narrower `ChartRequest`. Disabling a guard or moving raw data behind a URL is not data reduction. No Vega adapter is claimed. |
| [15 Reduction](15-reduction.md) | LTTB/extrema selection, reservoir sampling, hash ranking, and bin aggregation preserve different information. DuckDB hash behavior can change across versions. [MinMaxLTTB paper][minmax-paper], [sampling][duckdb-sampling], [hash caveat][duckdb-hash]. | State the actual method. Source-observed scatter/box uses deterministic value-hash selection, **not uniform random sampling**. Line bin means must remain observation-weighted; medians cannot be combined as medians of medians. |
| [16 Security](16-security.md) | Untrusted SQL has process privileges; bound values and allowlisted structure differ. Uploads and browser sinks need independent controls. [DuckDB security][duckdb-security], [OWASP SQL][owasp-sql], [OWASP XSS][owasp-xss]. | Give models chart authority, not execution/filesystem authority. Generated SQL, input parsers, HTML serialization, Host/Origin checks, and artifact lookup require their own tests. This research is not a security certification. |
| [17 LangChain / LangGraph](17-langchain.md) | Tools have explicit schemas; ToolNode executes tools; message content, artifact fields, and call correlation are distinct. [Tools][lc-tools], [ToolNode][lg-toolnode], [ToolMessage][lc-message]. | Keep the three optional tools concise and registry-bound. A no-key graph demonstrates real orchestration; it does not measure model chart selection, provider compatibility, or reasoning quality. |
| [18 Formats](18-formats.md) | CSV/JSON inference can miss later type issues; Parquet supports selective reads; openpyxl read-only mode is lazy and does not calculate formulas. [CSV][duckdb-csv], [Parquet][duckdb-parquet], [openpyxl][openpyxl-read]. | Support a stated tabular subset, not every file. Reject malformed data encountered; successful count/preview/projection does not establish all-cell validation. Optional XLSX conversion needs an explicit sheet/header/cache policy. |
| [19 Benchmark method](19-benchmark-method.md) | Elapsed wall clocks, process memory, serialization, and browser completion measure different boundaries. [Python clock][python-time], [Plotly rendering][plotly-renderers]. | Publish actual machine-specific results, raw repeated samples, source/plotted rows, payload/artifact bytes, cache-state labels, and missing metrics. Methodology is not a completed ten-million-row run. |

Living docs may describe newer versions than the repository uses. At synthesis inspection, `pyproject.toml` constrained DuckDB to `>=1.4,<2` and Plotly to `>=6,<7`; several research sources resolve to newer documentation. Record installed versions and test relevant behavior rather than treating a moving documentation version as the installed runtime.

## Architecture lessons present in AgentViz

The following table connects the research to **source-observed mechanisms**, inspected on 2026-11-26. It does not substitute for the owners' targeted tests, integration checks, browser checks, or benchmark evidence. The [contract](../CONTRACT.md) remains the authority for intended interfaces.

| Research lesson / inference | Repository implementation observed | Remaining qualification |
| --- | --- | --- |
| Separate proposed intent from computation; declarative grammars make that boundary inspectable. [Vega-Lite][vegalite-spec]. | [`models.py`](../../src/agentviz/models.py) forbids extra fields and bounds request options; [`planner.py`](../../src/agentviz/planner.py) resolves columns/types before execution. | Structural validity does not prove the selected statistic or chart answers the user's question. |
| Keep bulk computation outside model/browser context. [DuckDB workloads][duckdb-workloads], [Plotly performance][plotly-performance]. | [`query.py`](../../src/agentviz/query.py) generates allowlisted aggregates/operators, binds filter values, checks live schema names, and bounds returned rows. | Query work can still scale with the full dataset. Value-hash samples are version-scoped and not statistically uniform; aggregates/top-k lose different information. |
| Disclose the difference between source observations and displayed marks. [Reduction research](15-reduction.md). | Query results carry source/filtered/plotted counts, strategy, warnings; [`renderer.py`](../../src/agentviz/renderer.py) and [`engine.py`](../../src/agentviz/engine.py) present disclosures. | `plotted_rows` counts query rows, not source records represented or every cell in a dense heatmap. Null/nonfinite exclusions need warnings. |
| Make durable artifacts independent of the conversation. [OpenAI API][openai-code], [Claude visuals][claude-visuals], [Plotly HTML][plotly-html]. | The engine uses UUID chart names, embeds Plotly.js into HTML, writes companion figure JSON, and includes visible counts/strategy/warnings. | HTML contains active JavaScript. Offline packaging is not a general guarantee about arbitrary additions such as map tiles, remote images, or fonts. |
| Keep tool narration small and artifact references explicit. [ToolMessage][lc-message]. | `ChartResult.tool_payload()` excludes the figure; [`integrations/langchain.py`](../../src/agentviz/integrations/langchain.py) exposes exactly three tools and no file-registration tool. Inspection currently returns the first 50 column profiles and no preview values. | Local artifact paths do not automatically become provider attachments or web URLs. External model use can still transmit metadata; host registry access remains the host's responsibility. |
| Bound local file authority rather than copying a hosted code sandbox. [DuckDB security][duckdb-security]. | The engine resolves configured allowed roots, reopens a source per chart, and keeps dataset IDs separate from paths; [`source.py`](../../src/agentviz/source.py) dispatches supported local formats. | `allowed_roots=None` is intentionally unrestricted for a trusted library caller. These controls are not OS isolation, tenant authorization, or protection from a hostile local process. |

The browser/API controls and optional examples need their own release evidence; the source table above does not certify all adapter behavior. Datashader, Vega/Altair, LTTB, arbitrary notebook/code execution, remote datasets, and native Office editing are not implied by their appearance in the research.

## Limits that must survive into release claims

1. **A bounded chart is a representation.** Top-k omits groups, line bins can hide spikes, sampled scatter/box can miss rare observations, and a pixel aggregate loses individual identities. Follow-up filtering can help, but none of these encodings silently restores discarded information.
2. **Rows are not bytes or compute.** The contract's default 2,000 rows and maximum 50,000 rows, 200 public columns, five profile-preview rows, and request/filter bounds are project policy. Large strings, many traces, parser costs, grouping state, exact median, scratch disk, and concurrency need separate resource evidence.
3. **Offline is scoped.** The local visualization pipeline and standalone artifacts require no paid model key. An operator who adds a hosted model/connector chooses a separate data-egress and credentials boundary. The local workbench is for one operator, not a production multitenant service.
4. **Formats are finite.** The contract covers local CSV/TSV, Parquet, JSON arrays of objects, JSONL/NDJSON object records, and optional streamed XLSX conversion. It does not promise arbitrary documents, automatic nested-data flattening, spreadsheet recalculation, universal encodings, or unlimited file size.
5. **Measurement is independent evidence.** A real ten-million-row synthetic CSV run must record its actual machine, versions, request, row/byte metrics, timings and memory method. A Python figure/export time is not browser render time; a configured memory limit is not measured RSS; a synthetic run is not a vendor ranking or a guarantee for every dataset. See [benchmark methodology](19-benchmark-method.md) and [benchmark records](../../benchmarks/README.md).

## Full report index

| Provider reports | Technology / methodology reports |
| --- | --- |
| [03 OpenAI](03-openai.md) | [11 Plotly rendering and offline HTML](11-plotly.md) |
| [04 Anthropic Claude](04-anthropic.md) | [12 DuckDB execution and limits](12-duckdb.md) |
| [05 Google Gemini](05-gemini.md) | [13 Datashader density representation](13-datashader.md) |
| [06 Microsoft Copilot / Excel / Power BI](06-microsoft.md) | [14 Vega-Lite / Altair declarative design](14-vega.md) |
| [07 Perplexity](07-perplexity.md) | [15 Reduction and sampling semantics](15-reduction.md) |
| [08 xAI Grok](08-xai.md) | [16 Security boundaries](16-security.md) |
| [09 Mistral Le Chat / Vibe](09-mistral.md) | [17 LangChain / LangGraph tools](17-langchain.md) |
| [10 Alibaba Qwen](10-qwen.md) | [18 Tabular format boundaries](18-formats.md) |
| | [19 Reproducible benchmark method](19-benchmark-method.md) |

The app-level chart and dashboard study is [20 Charting in AI chat products and open-source apps](20-charting-apps.md). It contains source-pinned code paths, short attributed excerpts, product surface boundaries, and a controlled large-data experiment plan.

Research validation: all seventeen reports were checked for presence and read; selected overview sources were independently opened for this synthesis. Detailed source-specific access failures and documentation conflicts remain recorded in the individual reports. No authenticated provider experiment, paid API call, private implementation inspection, provider benchmark, or runtime security certification was performed by the synthesis task.

[openai-analysis]: https://help.openai.com/en/articles/8437071-data-analysis-with-chatgpt
[openai-launch]: https://openai.com/index/improvements-to-data-analysis-in-chatgpt/
[openai-uploads]: https://help.openai.com/en/articles/8555545-file-uploads-faq
[openai-code]: https://developers.openai.com/api/docs/guides/tools-code-interpreter
[claude-visuals]: https://support.claude.com/en/articles/13979539-custom-visuals-in-chat-and-cowork
[claude-code]: https://platform.claude.com/docs/en/agents-and-tools/tool-use/code-execution-tool
[gemini-app]: https://support.google.com/gemini/answer/14903178?hl=en
[gemini-code]: https://ai.google.dev/gemini-api/docs/code-execution
[ms-excel]: https://support.microsoft.com/en-us/excel/copilot/get-started-with-copilot-in-excel
[ms-python]: https://support.microsoft.com/en-us/excel/python/data-security-and-python-in-excel
[ms-plots]: https://support.microsoft.com/en-us/excel/python/create-plots-and-charts-with-python-in-excel
[ms-powerbi]: https://learn.microsoft.com/en-us/power-bi/create-reports/copilot-ask-data-question
[perplexity-files]: https://www.perplexity.ai/help-center/en/articles/10354807-file-uploads
[perplexity-assets]: https://www.perplexity.ai/help-center/en/articles/12528830-creating-assets-with-perplexity-overview
[perplexity-inline]: https://www.perplexity.ai/changelog/automations-inline-visualizations-and-gpt-6-1-sol
[xai-code]: https://docs.x.ai/developers/tools/code-execution
[xai-files]: https://docs.x.ai/developers/files
[xai-csv]: https://docs.x.ai/cookbook/examples/csv-to-answers
[mistral-code]: https://docs.mistral.ai/vibe/work/web/code-interpreter
[mistral-data]: https://docs.mistral.ai/getting-started/quickstarts/vibe-work/analyze-data
[mistral-app]: https://docs.mistral.ai/vibe/work/web/mini-apps
[qwen-source]: https://github.com/QwenLM/Qwen-Agent/blob/31a4d36d123688581a9e9744427272b33ce940e0/qwen_agent/tools/code_interpreter.py
[qwen-hosted]: https://qwen.ai/blog?id=qwen3-max-thinking
[qwen-cloud]: https://help.aliyun.com/en/model-studio/qwen-code-interpreter
[plotly-performance]: https://plotly.com/python/performance/
[plotly-html]: https://plotly.com/python-api-reference/generated/plotly.io.write_html.html
[plotly-renderers]: https://plotly.com/python/renderers/#performance
[duckdb-workloads]: https://duckdb.org/docs/1.4/guides/performance/how_to_tune_workloads
[duckdb-oom]: https://duckdb.org/docs/1.4/guides/performance/oom
[duckdb-sampling]: https://duckdb.org/docs/1.4/sql/query_syntax/samples
[duckdb-hash]: https://duckdb.org/docs/2.0/sql/functions/utility#hashvalue
[duckdb-security]: https://duckdb.org/docs/1.4/operations_manual/securing_duckdb/overview
[duckdb-csv]: https://duckdb.org/docs/2.0/data/csv/reading_faulty_csv_files
[duckdb-parquet]: https://duckdb.org/docs/2.0/data/parquet/overview
[datashader-pipeline]: https://datashader.org/getting_started/Pipeline.html
[datashader-interaction]: https://datashader.org/getting_started/Interactivity.html
[vegalite-spec]: https://vega.github.io/vega-lite/docs/spec.html
[altair-large]: https://altair-viz.github.io/user_guide/large_datasets.html
[minmax-paper]: https://arxiv.org/html/2305.00332v1
[owasp-sql]: https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html
[owasp-xss]: https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html
[lc-tools]: https://docs.langchain.com/oss/python/langchain/tools
[lg-toolnode]: https://reference.langchain.com/python/langgraph.prebuilt/tool_node/ToolNode
[lc-message]: https://reference.langchain.com/python/langchain-core/messages/tool/ToolMessage
[openpyxl-read]: https://openpyxl.readthedocs.io/en/stable/optimized.html
[python-time]: https://docs.python.org/3.11/library/time.html
[chart-apps]: 20-charting-apps.md
