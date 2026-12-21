# Microsoft: Copilot, Excel, Python, and Power BI

Research date and source access date: **2026-11-26**. Scope: official Microsoft product documentation and Microsoft-authored engineering announcements. This is a public-source reconstruction of documented behavior, not access to private implementations. **Fact** means Microsoft explicitly documents it; **inference/recommendation** means a conclusion for AgentViz.

## Different surfaces have different computation and chart paths

| Surface | Documented behavior | Boundary to preserve |
| --- | --- | --- |
| Copilot Chat | Grounding and available capabilities depend on license, tenant, and experience. The current overview distinguishes explicitly supplied organizational content from broader work-data grounding. [S01] | Chat is an entry point; its name does not identify one chart renderer or execution engine. |
| Microsoft 365 declarative agents with code interpreter | A reasoning model writes and executes Python in a sandbox; the capability returns results and generated code, and can create downloadable images/files. [S02] | This is a documented agent capability, not evidence that every Copilot response executes Python. |
| Analyst agent | Users supply files to a dedicated analysis agent; its output can include charts and tables. Microsoft's March 25, 2025 launch post explicitly describes iterative reasoning and Python execution. [S03][S04] | The launch post names o3-mini; that is historical evidence, not a promise of the current model or universal Copilot architecture. |
| Copilot in Excel, editing mode | Uses Excel's built-in tables, charts, PivotTables, and formulas, with editable links to source data. Current guidance distinguishes edit, chat, and plan modes. [S05] | Native workbook objects and refreshable formulas differ from a rendered image or chat-only answer. |
| Python in Excel / Python-based analysis | Python in Excel has a separate cloud execution boundary; its documented Matplotlib/seaborn examples return image objects. Excel's direct-answer analysis can also return static tables or images. [S07][S08][S09] | A Python chart inserted into a sheet is not necessarily a native editable Excel chart. |
| Copilot in Power BI | Different experiences use model/report grounding and return report pages, DAX, summaries, or visuals. [S10] | Power BI's semantic-model query path must not be described as the same Python workflow as Analyst or Python in Excel. |

## Power BI: documented semantic model, query, and rendering boundaries

### Model-grounded data questions

**Fact.** Microsoft describes schema reduction before asking data questions. Grounding can include current-page report metadata, conversation context, semantic and linguistic schemas, relationships, measures, descriptions, types, and formats. Relevant report metadata can answer a question instead of the model. This experience excludes hidden pages/fields and private tables. Its output includes a Power BI visual; a natural-language summary is produced by sending the semantic query result, including data points, to Azure OpenAI. [S11]

**Fact.** Grounding varies by experience. Report summaries can use report metadata and visual data points. Report-page creation combines the model response with a Copilot theme, report metadata, and other information. In the **DAX query view**, generated DAX is parsed, and an invalid response can trigger another model request. [S10] **Inference:** parser validation alone does not establish analytical correctness.

**Fact.** DAX authoring has a different visibility boundary: its context includes hidden objects except with shared-model live connections, and can include column minimum/maximum statistics; private tables remain excluded. Users normally choose to run and keep generated code. Copilot context is therefore not limited to visible metadata. [S11]

### Newer report-viewing experience with Fabric IQ

**Fact.** The current report data-questions guide describes an optional Fabric IQ experience in Power BI service **viewing mode**, using a multistep approach over the semantic model. It exposes analysis steps, generated DAX, and query results, with visual/table/DAX display choices. Supported outputs include bar/column, line, area, pie/donut, and scatter visuals. It uses model measures, relationships, and business definitions. The page says Fabric IQ does not apply to report editing and does not return verified answers when enabled. It still lists Q&A enablement as a prerequisite. [S12]

**Inference.** For replication, isolate context selection, query computation, and result rendering. That boundary is useful even when individual product modes use different internal steps.

### Model preparation and changing entry points

**Fact.** An AI data schema is an author-selected subset of semantic-model fields that Copilot prioritizes for data questions. Microsoft recommends choosing clear fields and removing ambiguity. This is semantic context curation, not evidence of retraining a model on the dataset. [S13]

**Fact, current lifecycle caveat.** The standalone Power BI Copilot page now warns that standalone Copilot and app-scoped Copilot in workspace apps are retiring; in-report Copilot is unaffected. The page still describes the preview's cross-report/model discovery behavior. Treat that as a documented surface with a retirement warning, not the stable default for a new integration. The linked November 2026 announcement returned an incomplete body during this research, so no precise retirement date is asserted here. [S14]

## Excel: two documented execution patterns

### Native workbook editing

**Fact, engineering disclosure dated September 29, 2025, updated October 23, 2025.** The Excel team describes a model-agnostic planning/execution/reflection loop. A context producer pushes a compact workbook blueprint, including layout, values, objects, and formula dependencies; complex objects use JSON and tables use Markdown. The agent pulls more context when necessary and has a distilled reference for Excel functions, objects, and tools. It generates lightweight expected-outcome checks before actions, computes on the grid, and checks results. The article says its **testing environment** executes workbook modifications through Excel APIs in a JavaScript runtime; it does not establish every production runtime detail. [S06]

**Fact.** Current support guidance says editing mode works directly in the workbook, reviews its results, and evaluates the requested outcome. Its Excel charts remain editable and linked to data. That supports native-object editing as a distinct surface from file generation or static Python plots. [S05]

### Python-based direct answers and Python cells

**Fact.** Excel's direct-answer guide describes Python-based computation over tables or table-like ranges, including multiple ranges. Unstructured data is unsupported. Users can inspect generated code; returned tables or image visualizations can be inserted but are static. The page also describes an advanced-analysis transition that opens a sheet and can insert refreshable Python cells. [S07]

**Fact.** Python in Excel runs in a workbook-specific, hypervisor-isolated Microsoft Cloud container with no network, computer/device, or user-token access. Data is supplied through `xl()` references to workbook values or Power Query connections; output returns through `=PY()`. Python cannot directly access workbook charts, PivotTables, macros, or formulas as objects. These are Python-in-Excel guarantees, not established guarantees for every Copilot sandbox. [S08]

**Fact.** Microsoft's plotting examples explicitly use seaborn and Matplotlib and return image objects that can be displayed over or inside cells. This is positive evidence for those libraries on this surface; it does not identify the renderer used by Power BI or every Analyst chart. [S09]

**Availability caution.** The Excel team announced App Skills consolidation on February 24, 2026, saying legacy Python advanced analysis was not yet supported in its successors at that time. The direct-answer support page describes a Python path, but does not resolve exact tenant rollout timing. These sources should not be combined into a guarantee that every user currently has the legacy advanced-analysis entry point. [S15][S07]

## Replication lessons for AgentViz

These are **recommendations**, not claims that Microsoft uses DuckDB, Plotly, Pydantic, LangChain, LangGraph, or AgentViz's specific policies.

| Lesson from the documented boundary | Practical AgentViz implementation |
| --- | --- |
| Focus context before analysis. [S06][S13] | Give the model a bounded profile and selected columns; retain full data in the local query layer. Add descriptions or an explicit semantic mapping when business meaning matters. |
| Separate intent from execution and rendering. [S10][S12] | Validate a `ChartRequest`; generate allowlisted SQL locally; render a bounded `QueryResult`. Do not accept arbitrary model-supplied Python or SQL. This is a stricter project choice than Microsoft's code-writing surfaces. |
| Expose the evidence behind a visual. [S12] | Return the chosen fields, filters, aggregation, strategy, and source/filtered/plotted counts. Keep table results inspectable alongside the figure. |
| Verification is more than syntax. [S06][S10] | Validate columns/types and result invariants, then test nulls, filter semantics, grouping, and mark counts. A valid query can still answer the wrong business question. |
| The artifact type changes what users can edit. [S05][S09] | Label self-contained Plotly HTML and companion figure JSON as interactive chart artifacts; do not imply that a static image preserves source-data links or native spreadsheet editing. |
| Grounding and permissions are surface-specific. [S01][S11] | Resolve opaque dataset IDs inside allowed roots. Treat metadata and result values as potentially sensitive, and make tool responses concise rather than sending raw files or figure blobs to the model. |

**Unresolved publicly:** the cited pages do not establish a shared proprietary orchestrator, exact production chart-library stack across Copilot products, universal context/token budget, or a common sampling/max-mark policy. They provide no comparable 10-million-row benchmark for this toolkit. AgentViz must publish its own local benchmark and disclose its own aggregation, top-k, binning, and sampling decisions.

## Official source register

All URLs below were accessed on **2026-11-26**. Microsoft Community Hub citations refer to the Microsoft-authored articles, not user replies. Search snippets were used for discovery; substantive claims rely on opened article text. Some Learn pages show an authorization banner while still exposing their article body. Product pages can change after this access date.

| ID | Official title and context |
| --- | --- |
| [S01] | Microsoft Copilot overview; current product and grounding distinctions. |
| [S02] | Add the code interpreter capability to your agent; current canonical URL after redirect. |
| [S03] | Get started with Analyst in Microsoft Copilot. |
| [S04] | Introducing Researcher and Analyst in Microsoft 365 Copilot; March 25, 2025 launch description. |
| [S05] | Get started with Copilot in Excel; current modes and editable workbook behavior. |
| [S06] | Building Agent Mode in Excel; September 29, 2025, updated October 23, 2025. |
| [S07] | Get direct answers to your data analysis questions; Python-based answer behavior. |
| [S08] | Data security and Python in Excel; execution and workbook-access boundary. |
| [S09] | Create plots and charts with Python in Excel; libraries and image-object outputs. |
| [S10] | Copilot in Power BI: Integration Overview and Benefits; experience-specific grounding and postprocessing. |
| [S11] | Use Copilot with Semantic Models in Power BI; data questions versus DAX query view. |
| [S12] | Ask data questions with Copilot and Fabric IQ; current report-viewing mode. |
| [S13] | Prepare your data for AI: AI data schemas. |
| [S14] | Standalone Copilot experience in Power BI (preview); retirement warning observed. |
| [S15] | App Skills is evolving with Copilot in Excel; February 24, 2026 migration announcement. |

[S01]: https://learn.microsoft.com/en-us/copilot/plan/copilot-overview
[S02]: https://learn.microsoft.com/en-us/plugins/code-interpreter
[S03]: https://support.microsoft.com/en-us/microsoft-365-copilot/get-started-with-analyst-in-microsoft-365-copilot
[S04]: https://www.microsoft.com/en-us/copilot/blog/2025/03/25/introducing-researcher-and-analyst-in-microsoft-365-copilot/
[S05]: https://support.microsoft.com/en-us/excel/copilot/get-started-with-copilot-in-excel
[S06]: https://techcommunity.microsoft.com/blog/excelblog/building-agent-mode-in-excel/4457320
[S07]: https://support.microsoft.com/en-us/excel/get-direct-answers-to-your-data-analysis-questions
[S08]: https://support.microsoft.com/en-us/excel/python/data-security-and-python-in-excel
[S09]: https://support.microsoft.com/en-us/excel/python/create-plots-and-charts-with-python-in-excel
[S10]: https://learn.microsoft.com/en-us/power-bi/create-reports/copilot-integration
[S11]: https://learn.microsoft.com/en-us/power-bi/create-reports/copilot-semantic-models
[S12]: https://learn.microsoft.com/en-us/power-bi/create-reports/copilot-ask-data-question
[S13]: https://learn.microsoft.com/en-us/power-bi/create-reports/copilot-prepare-data-ai-data-schema
[S14]: https://learn.microsoft.com/en-us/power-bi/explore-reports/copilot-chat-with-data-standalone
[S15]: https://techcommunity.microsoft.com/blog/ExcelBlog/app-skills-is-evolving-with-copilot-in-excel/4496577
