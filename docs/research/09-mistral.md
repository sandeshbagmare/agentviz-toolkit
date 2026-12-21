# Mistral Le Chat / Vibe: data analysis and chart artifacts

Research date: **2026-11-26**. Scope: official Mistral documentation and help pages only; documentation review, not a logged-in product test or private implementation analysis.

## Product naming and evidence boundaries

Mistral's help notice dated **2026-08-12** says Le Chat became **Vibe**, carrying over accounts, plans, conversations, and saved content. Its modes include Work, Code, and the legacy conversational Chat experience. This report retains “Le Chat” for discoverability and distinguishes current Work documentation from legacy Chat and developer APIs. [S1]

The legacy interpreter page says the Chat tab is being retired progressively, with an Enterprise migration window, and points users to the native Work interpreter. It describes Python/TypeScript execution, Matplotlib visuals, and inline results. Treat those legacy UI activation instructions as migration context, not guaranteed current navigation. [S2]

## Documented execution and artifact capabilities

| Surface | Confirmed public behavior | What the evidence establishes |
| --- | --- | --- |
| Work Code Interpreter | Natural-language requests run Python/TypeScript in an isolated sandbox and return inline tables, figures, or downloadable files. pandas, NumPy, Matplotlib, and unnamed TypeScript chart libraries are preinstalled. [S3] | Computation is documented. A package being available does not establish that every chart uses it. |
| Dataset analysis workflow | The quickstart documents file preview, schema interpretation from headers, summaries, monthly line charts, top-product bars, and correlation analysis. Work shows executed code beside results, preserves dataset context for follow-ups, and supports requests to change labels, width, filters, or comparison periods. Canvas exports tables as CSV/Excel and charts as image files. [S4] | Inspectable computation, iterative requests, and saved chart images are explicit product behaviors. The page does not promise a Plotly JSON export or universal interactive chart format. |
| Files and Canvas | Canvas supports editable text/code/data, tabs for multiple outputs, version navigation, and previews of HTML, React, Mermaid, and Marp. Uploaded files stay in chat context for follow-ups; table export examples include CSV/Excel. [S5] | Canvas is an authoring/preview surface with several content types. HTML/React support does not establish which library renders a Code Interpreter figure. |
| Spreadsheet artifact | Paid Work spreadsheet generation supports multiple sheets, formulas, formatted data, cell edits, and `.xlsx` export. Opening in Google Sheets creates an independently edited copy; changes there do not sync to Canvas. [S6] | A spreadsheet deliverable exists separately from chart image generation. Do not infer arbitrary Excel-feature parity or embedded editable charts from this page. |
| Interactive mini app artifact | Work can generate a React app rendered live in Canvas, expose its source, accept edits and follow-ups, and export the source as ZIP. A public link can expose the interactive app without exposing chat messages. [S7] | Interactive app generation is documented. It is a different surface from an analysis figure; a chart could be placed in an app, but the page does not document an automatic chart-to-app conversion. |

## Restrictions and uncertain limits

- **Current interpreter restrictions:** paid plans and plan-dependent rate limits; no internet, local-system access, or external-service access. Uploaded files are conversation-scoped. It cannot fetch a URL directly; upload the downloaded file or use separate web search first. [S3]
- **Availability conflict:** the dataset quickstart says a Free account is sufficient to try the workflow, whereas Files/Canvas identifies analysis execution as paid. Record this discrepancy rather than promising free code execution; confirm entitlement in the current product before depending on it. [S4][S5]
- **Uploads are broader than tabular analysis:** Files/Canvas lists office documents, images, text, JSON/JSONL, XML/YAML, source files, and email among accepted uploads. This is not a guarantee that each format becomes a complete, lossless table for numerical charting. [S5]
- **Scale is not established here:** the legacy interpreter page suggests prototyping with a smaller sample when limits occur. It gives no general maximum row count, RAM allocation, execution timeout, or ten-million-row analysis evidence. Conversation availability does not specify backend deletion or retention policy. [S2]

## Developer API evidence: keep separate from the chat product

The documented `code_interpreter` tool executes in an isolated container. The developer guide shows the tool being offered to an agent and invoked during a conversation; the model can decide whether to use it. Execution records include `tool.execution` entries with IDs/timestamps and an `info` object containing executed `code` and `code_output`. This is public API observability, not evidence that Le Chat exposes exactly the same protocol internally. [S8]

The Tools overview says this built-in tool works through Conversations (`/v1/conversations`) and Agents, not Chat Completions (`/v1/chat/completions`). It also warns that Agents API v1 is approaching deprecation and recommends the Agents SDK for new agent development. Preserve the API version context when citing examples. [S9]

The official handoffs example includes a generated `plot_0.png` as a `ToolFileChunk` with `file_id`, `file_name`, and `file_type`, then downloads it using `client.files.download`. This establishes one documented image-artifact route and an artifact handle separate from conversational text. It does not prove that PNG is the only output, or that all user-facing charts are static images. [S10]

Mistral also hosts a **third-party E2B/Codestral cookbook** using an E2B SDK sandbox, Jupyter, and Firecracker. Its example prompt permits network access and package installation. Those are properties of that integration example; they must not be transferred to Work, whose interpreter page explicitly says no internet. The cookbook is not evidence that E2B powers production Le Chat/Vibe. [S11][S3]

## Renderer internals not established by these sources

The reviewed sources do **not** identify:

- A single default plotting renderer for all Le Chat/Vibe outputs, or exact frontend chart-library versions. Matplotlib is named as an available Python package; TypeScript libraries are not named. [S3]
- A public universal chart-spec schema, chart-selection algorithm, internal prompt, automatic sampling policy, or renderer execution graph. HTML/React previews and downloadable images are capabilities, not a disclosed architecture. [S4][S5][S7]
- A guarantee that ordinary chart images expose hover/zoom, underlying plotted data, reproducible source data, or editable vector/Plotly exports. The documented analysis export is image-based; API examples expose PNG artifacts. [S4][S10]
- DuckDB, Parquet pushdown, out-of-core aggregation, GPU execution, unlimited file support, or ten-million-row performance in this product path. Those implementation/performance claims are unsupported by the reviewed evidence.

These are limits of this review, not assertions that Mistral lacks undocumented capabilities.

## Replication ideas for AgentViz (design inference)

These recommendations apply the existing AgentViz contract; they are not claims about Mistral internals.

1. **Copy the workflow:** dataset registration and bounded schema preview, then a requested chart, then follow-up specification edits. Keep the opaque dataset ID stable so a later request reuses the chosen source. This gives AgentViz an upload/analyze/refine loop without needing a general notebook runtime.
2. **Make the computation inspectable:** show the validated `ChartRequest`, aggregation/filter strategy, warnings, and source/filtered/plotted row counts alongside the chart. Expose AgentViz's safe query plan rather than execute model-authored Python or SQL.
3. **Separate narration from artifacts:** return concise metadata plus artifact IDs/URLs to tools; keep complete figure payloads in the browser/artifact store. Save self-contained offline HTML and companion Plotly JSON as the contract requires. The API's file-handle pattern is relevant precedent, but AgentViz's formats are its own design choice. [S10]
4. **Define interactivity explicitly:** use the contracted Plotly renderer for hover/zoom and bounded chart data. Do not describe a chart as interactive merely because its container can render React. Defer general React app execution, spreadsheets, and arbitrary uploaded code: they expand scope without helping the core bounded chart pipeline. [S6][S7]
5. **Publish measured limits:** disclose sampling/top-k/binning and show exact source and result counts. Test the required ten-million-row local workload and publish machine-specific results. No Mistral performance comparison is justified by this review.

## Official source inventory

All sources accessed **2026-11-26**. Dates are access dates unless otherwise stated.

| ID | Official source | Use |
| --- | --- | --- |
| S1 | [Le Chat is now Vibe](https://help.mistral.ai/en/articles/682992-le-chat-is-now-vibe) — notice dated 2026-08-12 | Current name and migration scope |
| S2 | [Chat legacy: Code Interpreter](https://docs.mistral.ai/vibe/chat-legacy/code-interpreter) | Historical feature and migration warning |
| S3 | [Work: Code Interpreter](https://docs.mistral.ai/vibe/work/web/code-interpreter) | Languages, sandbox restrictions, outputs, entitlement |
| S4 | [Analyze a dataset](https://docs.mistral.ai/getting-started/quickstarts/vibe-work/analyze-data) | Preview, analysis, inspection, iteration, export; conflicting Free guidance |
| S5 | [Work with Files and Canvas](https://docs.mistral.ai/vibe/work/web/files-and-canvas) | Uploads, editable outputs and preview surfaces |
| S6 | [Spreadsheets](https://docs.mistral.ai/vibe/work/web/spreadsheets) | Spreadsheet artifact capabilities and export |
| S7 | [Mini apps](https://docs.mistral.ai/vibe/work/web/mini-apps) | React preview, source ZIP and app sharing |
| S8 | [Studio: Code Interpreter](https://docs.mistral.ai/studio/agents/agent-tools/code-interpreter) | Developer tool and execution record example |
| S9 | [Studio: Tools](https://docs.mistral.ai/studio/agents/agent-tools) | Endpoint restrictions and API deprecation warning |
| S10 | [Studio: Handoffs](https://docs.mistral.ai/studio/agents/handoffs) | PNG `ToolFileChunk` and file-download example |
| S11 | [Codestral with code interpreting and analyzing dataset](https://docs.mistral.ai/resources/cookbooks/third_party-e2b_code_interpreting-codestral-code-interpreter-python-codestral_code_interpreter) | Explicit third-party E2B example; boundary against backend inference |
