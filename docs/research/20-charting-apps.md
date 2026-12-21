# How AI chat products create charts and dashboard-like views

**Research checked: 2026-12-21.** This is a comparison of five prominent assistant products and five selected open-source chat/workflow projects. The product set is an editorial comparison set, not a measured popularity ranking; the [2026 SPICE multi-product survey][product-survey] supports treating them as prominent, but it does not establish a universal rank. The open-source set is selected for reach and relevance to chart or artifact rendering; it is not a ranking of visualization quality.

## Evidence labels

- **Documented**: a current product/API document states the behavior.
- **Source inspected**: the pinned repository code contains the named mechanism. This describes that repository revision, not a hosted provider product.
- **Observed**: a recorded user-interface run. No signed-in consumer UI run is included in this edition.
- **Inference**: a design interpretation. It is not a recovered private implementation.

Public product documentation and open-source code cannot establish the private implementation of ChatGPT, Claude, Gemini, Copilot, or Perplexity. The useful comparison is the public contract at each surface: what the model returns, which code runs, how the result is rendered, and what can be saved or edited.

## Common chart delivery patterns

```mermaid
flowchart LR
  P[Prompt and data] --> M[Model selects or creates a result]
  M -->|Python code| X[Execution environment]
  X -->|PNG or other file| A[Artifact or download]
  M -->|Chart specification or values| R[Application renderer]
  M -->|HTML, SVG, or React| S[Preview or sandbox]
  R --> U[Interactive chart in chat]
  S --> U
  A --> E[Export, share, or save]
  U --> E
```

These paths retain different information. A PNG is a picture; a chart specification plus data can be rendered by the host; an HTML/React artifact can contain custom interactions; and a native workbook or BI chart can retain links to its data. Do not call them equivalent outputs.

## Five assistant products

| Product surface | Documented creation and rendering | Artifact and editing | Scale evidence and open questions |
|---|---|---|---|
| **ChatGPT Data Analysis** | For some tasks ChatGPT writes and runs Python in a stateful Jupyter environment. OpenAI lists chart types including bar, line, pie, scatter, histogram, box, heat map, area, radar, treemap, bubble, and waterfall. Bar, line, pie, and scatter charts are interactive in most cases; other types may be static images. Web charts can expose hover values and a chart/table view. | The chart menu can download PNG. The docs do not identify the consumer renderer or promise that every run exposes its code. The separate OpenAI Data plugin for Work/Codex has its own dashboard/HTML artifact runtime and must not be treated as ChatGPT Data Analysis internals. | Upload bytes, Jupyter availability, and API container limits are different measures. Public docs do not provide a comparable 10M-row accuracy or browser-memory guarantee. [Data Analysis][oai-da] · [Chart guide][oai-charts] · [Code Interpreter API][oai-api-code] |
| **Claude** | Claude.ai documents inline custom visuals built with HTML/SVG, separate from Python code execution and separate again from Claude Data dashboards backed by connected sources. | Inline visuals can be revised, expanded, copied, downloaded as SVG/HTML, or saved as artifacts. Artifacts include dashboards and apps. Claude Data exposes each chart's query and last refresh. The public Anthropic charting plugin demonstrates Matplotlib image and Recharts HTML output, but is not Claude.ai source. | Claude API code execution has its own sandbox and file-download contract. No universal row cap or common renderer for these app surfaces is documented. [Custom visuals][claude-visuals] · [Artifacts][claude-artifacts] · [Claude Data][claude-data] · [API execution][claude-api-code] · [public chart plugin][claude-plugin] |
| **Gemini** | Gemini Apps documents charts from response data and editable charts from attached spreadsheets. Google Sheets Canvas is another dashboard surface. Gemini API Code Execution can return Matplotlib graph images; function calling returns structured chart arguments for the caller's renderer. | Spreadsheet chart editing is documented, while a direct export for a response-generated Gemini chart is not. Canvas is an app authoring and preview flow, distinct from an API chart image. | Gemini API code execution has a documented 30-second runtime and library restrictions. The consumer chart renderer, a universal row budget, and equivalence between app and API are not established. [Gemini Apps][gemini-app] · [File analysis][gemini-files] · [Sheets Canvas][sheets-canvas] · [API code execution][gemini-code] · [Function calling][gemini-functions] |
| **Microsoft Copilot** | Copilot Chat documents chart creation from workbook data, but its cited help does not specify the chat chart's file format. Excel Copilot creates editable workbook charts linked to data. Python in Excel produces image objects. Power BI Copilot creates report visuals/pages; Power BI dashboards are a separate service artifact made from tiles. | Excel charts, Python image objects, Copilot Pages visuals, Power BI report visuals, and dashboard tiles are different artifact contracts. The standard Copilot Chat chart export contract is not specified in the cited source. | Excel cell ceilings and Power BI model/capacity limits apply to those surfaces and should not be compared as generic chat upload limits. [Copilot Chat][ms-chat] · [Excel charting][ms-excel-charts] · [Python plots][ms-python-plots] · [Power BI Copilot][ms-pbi-copilot] · [Dashboards][ms-pbi-dashboards] |
| **Perplexity** | Computer can generate HTML apps, preview and revise them, and publish a website to `pplx.app` or through Vercel. The Agent API sandbox can run Python/Bash and return files. Finance charts are another specialized product surface. | Computer app publishing has visibility controls and can update the same URL. The docs do not establish a direct GitHub Pages export. Agent API generated files are separate from Computer-hosted apps. | API sandbox stdout truncation and Computer usage credits are not chart point budgets. No general-purpose 10M-row chart guarantee is documented. [Assets][pplx-assets] · [Publishing][pplx-publish] · [Agent API sandbox][pplx-sandbox] · [Files][pplx-files] |

### What “exact” means here

The reports above identify exact **documented surface contracts** and, for open-source projects, exact **public code paths**. A chart screenshot cannot reveal hidden tool calls or libraries. Even a downloaded artifact proves only what that artifact contains. Consumer app observations, when added, will be labeled with date, account surface, prompt, fixture, and visible controls; they will not be described as private-backend recovery.

## Five open-source implementations

The selection is the five highest-starred candidates among the popular open-source assistant/workflow projects screened for relevant chart or artifact paths. GitHub star counts were checked **2026-12-21**; stars measure attention, not quality. Counts change. The code links are pinned to the commit inspected on 2026-12-21 and point to implementation files and lines.

| Project | Stars on 2026-12-21 | Repository license at current repository head | Chart route found |
|---|---:|---|---|
| [Dify](https://github.com/langgenius/dify) | 163,447 | Modified Apache 2.0 | Fenced `echarts` JSON → `echarts-for-react` |
| [Open WebUI](https://github.com/open-webui/open-webui) | 161,641 | Open WebUI License (branding conditions; older files may retain earlier licenses) | Vega/Vega-Lite, HTML/SVG preview, visualization tool, Python PNG |
| [LobeHub](https://github.com/lobehub/lobehub) | 86,809 | LobeHub Community License (added conditions) | Multi-file HTML Artboard in iframe |
| [AnythingLLM](https://github.com/Mintplex-Labs/anything-llm) | 69,463 | MIT | Structured chart JSON → chat renderer |
| [LibreChat](https://github.com/LibreChat-AI/LibreChat) | 48,426 | MIT | Model-authored HTML/React/SVG artifact → Sandpack |

License names above were checked at repository heads, not necessarily at the older code commit being cited. Review the commit-pinned `LICENSE` file before reusing code. A public repository does not grant permission to copy its code; these short excerpts are attributed and linked only to make the mechanism easy to locate.

### 1. Open WebUI — render several kinds of model-authored output

**Source inspected.** The model-facing `render_visualization(title, html, libraries)` tool accepts HTML/SVG fragments and can request Chart.js. It validates and returns accepted status; the browser component does the rendering. Independently, the chat code-block renderer recognizes Vega/Vega-Lite blocks, HTML/SVG fences have a Preview path, and Python/Jupyter output can become PNG content. These are separate presentation paths, not one dashboard engine.

- Model-facing tool: [visualizations.py at the inspected revision][owui-tool].
- Markdown/code-block wiring: [CodeBlock.svelte at the inspected revision][owui-codeblock].
- HTML/SVG fence detection: [ContentRenderer.svelte][owui-content].
- HTML/SVG preview and sandbox: [Preview.svelte][owui-preview]. HTML uses `srcdoc`; scripts, downloads, and forms are enabled by default, while same-origin is disabled by default. SVG is passed through DOMPurify and blocks external resources. Settings can change iframe sandbox permissions.
- Visualization tool-call output: [VisualizationToolCall.svelte][owui-viz-tool].
- Python execution output paths: [middleware.py][owui-python] and [CodeBlock.svelte][owui-python-ui]. Backend display output is PNG-focused; the browser Pyodide path can keep PNG data locally.
- **Export boundary:** this tool's accepted HTML chart path does not establish an HTML download control. Other paths have their own controls, including SVG download and Python output file handling.
- **Boundary:** these files establish rendering paths. They do not establish that every connected model can produce them, or that a native dashboard data model exists.

Short source excerpt (the code-block component delegates Vega rendering):

```ts
renderHTML = await renderVegaVisualization(code, lang);
```

See [the pinned Vega renderer lines][owui-vega-snippet].

### 2. LibreChat — model-authored artifacts with a React preview

**Source inspected.** The artifact prompt names HTML, React, SVG, Mermaid, and Markdown. The client parses artifact blocks and previews React/HTML content with Sandpack. Tool-produced files can be converted to recognized artifact types. Recharts is allowed as a React artifact dependency in the prompt; that is not a dedicated dashboard builder.

- Artifact instructions and supported forms: [artifact prompt at the inspected revision][libre-prompt].
- Artifact block handling: [Artifact.tsx][libre-artifact].
- React/HTML preview: [ArtifactPreview.tsx][libre-preview].
- Tool-produced file classification: [artifact utilities][libre-utils].
- **Boundary:** the app renders model-authored content; it does not prove a universal server-side chart pipeline or native dashboard model.

Short excerpt from the model-facing artifact prompt:

```text
:::artifact{identifier="kebab-case-id" type="text/html" title="Short Title"}
complete content
:::
```

See [the pinned prompt lines][libre-prompt-snippet].

### 3. LobeHub / LobeChat — multi-file HTML Artboards

**Source inspected.** At the 2026-12-21 revision, the Artboard tool schema accepts HTML, CSS, JS, JSON, and SVG files; agents can add pages, boards, groups, and journey edges. The viewer displays board files in an iframe with scripts, popups, and forms allowed but without `allow-same-origin`. Artboards persist and update through revisions. A separate React artifact template includes Recharts, which is evidence for that template rather than proof that Artboard uses it.

- Artboard file schema and tools: [manifest.ts at the inspected revision][lobe-manifest].
- Agent screen instructions: [systemRole.ts][lobe-role].
- Iframe viewer and sandbox flags: [BoardFrame.tsx][lobe-frame].
- Artboard revision watching: [useArtboardRevisionWatch.ts][lobe-watch].
- Separate React artifact template: [artifact-template index][lobe-template].
- **Boundary:** artboards are persistent visual boards, not a verified analytics dashboard data model. The inspected source does not show general external dataset ingestion or a metrics refresh pipeline.

Short excerpt from the file contract:

```ts
description:
  'Files of the artboard, applied before the ops. Paths are relative ... HTML is any HTML you would write for a browser ...',
```

See [the pinned Artboard schema lines][lobe-snippet].

### 4. AnythingLLM — structured chart data rendered in chat

**Source inspected.** The `create-chart` plugin accepts a chart type, title, and JSON dataset and returns a `rechartVisualize` result. Chat history routes that result to `Chartable`, which implements chart components and a JPEG download action.

- Model-facing chart tool: [rechart.js at the inspected revision][anything-tool].
- Chat result dispatch: [ChatHistory/index.jsx][anything-dispatch].
- Chart types and renderer: [Chartable/index.jsx][anything-renderer].
- User documentation: [Chart Generation][anything-docs].
- **Boundary:** this is a structured chart result rendered inside chat. The inspected code does not establish multi-chart dashboards, arbitrary HTML output, or a large-data aggregation contract.

Short excerpt showing the structured result sent from the agent tool to the UI:

```js
this.super.socket.send("rechartVisualize", {
  type,
  dataset: JSON.stringify(data),
  title,
});
```

See [the pinned chart tool lines][anything-snippet].

### 5. Dify — ECharts JSON in Markdown

**Source inspected.** Dify's Markdown code-block component recognizes a fenced `echarts` block, parses its JSON as ECharts options, and passes those options to `echarts-for-react`. Dify workflow code nodes execute Python or JavaScript and return declared values; their existence does not mean the code node itself renders the chart.

- Markdown block wiring: [streamdown-wrapper.tsx at the inspected revision][dify-wrapper].
- ECharts option parsing/rendering: [code-block.tsx: parse and render][dify-codeblock-parse] · [ECharts component][dify-codeblock-render].
- Workflow execution: [code_executor.py][dify-executor].
- **Boundary:** source evidence supports inline ECharts chart rendering. The inspected code did not establish an arbitrary HTML/React artifact or standalone dashboard export path.

Short excerpt: Dify requires valid JSON options and hands the parsed object to the ECharts React adapter.

```ts
const parsed = JSON.parse(trimmedContent)
return { ...next, status: 'success', option: parsed, processed: true }
```

See [the pinned parser and renderer lines][dify-snippet].

### Source snippets and a reusable mental model

The implementations reduce to three inspectable contracts:

```text
structured chart result -> host validates/normalizes data -> chart component
model-authored HTML/SVG/React -> artifact parser -> preview/iframe
Python execution -> image/file artifact -> result panel or download
```

Follow the pinned links above for the original code. Keeping excerpts as short source-navigation links avoids copying more third-party code than is needed to identify the mechanism. For each repository, the full commit SHA is embedded in every code URL.

## Large-data experiment plan

### Keep three measurements separate

1. **Model/API selection:** with a real API key, hold the prompt, schema, model, and tool definitions fixed. Measure requested/returned tokens, tool calls, retries, latency, errors, and price at the dated rate card.
2. **Data processing:** separately measure parsing, profiling, aggregation or sampling, process peak RSS, temporary disk, and serialized output bytes. Validate source row counts and exact aggregate totals.
3. **Browser rendering:** feed the same bounded chart-ready payload to each renderer. Measure parse-to-ready time, render errors, transfer size, browser memory where measurable, and interaction checks.

Suggested deterministic fixtures are 1,000; 100,000; 1 million; and 10 million rows, with a fixed seed, schema, row-order rule, checksum, expected aggregates, nulls, repeated categories, long labels, and a skewed distribution. Generate fixtures before timing. Keep the same chart task and define correctness oracles before running. Record commit, runtime/library versions, machine, browser, viewport, and device-pixel ratio. Randomize renderer order and report raw timings, median and p95; use fresh processes and label cold/warm cache state.

Do not send ten million raw rows through the model context as a default. Prefer local or provider-supported computation followed by an explicitly bounded data transfer. If one product cannot accept a file or expose its result, record that as a product-surface constraint, not a failed renderer benchmark. Compare cost per **successful, correct** chart, not latency alone.

### Local AgentViz result, 2026-12-21

The public local `Visualizer` pipeline completed the repository's deterministic 10,000,000-row CSV workload. The generated input was **464,777,918 bytes**, with SHA-256 `328782aa058f0510958e62b29b617d2dd142ae8020a96fc8958f2154819b95c2`. The chart request and tool did not require an LLM API.

| Workload | Rows delivered to renderer | Strategy | Chart call wall time | Figure JSON | Standalone HTML |
|---|---:|---|---:|---:|---:|
| Mean bar by category | 20 | SQL mean aggregation, top 20 groups | 8.73 s | 9,434 bytes | 4,865,792 bytes |
| Scatter | 2,000 | Deterministic value-hash sample; not uniform random | 6.15 s | 38,171 bytes | 4,894,618 bytes |

The complete recorded run took **32.40 s** from generation through chart creation and cleanup; recorded process lifetime peak working set was **153,640,960 bytes**. These timings include one sample per chart, zero warmups, uncontrolled OS caches, and no browser run. The process-memory figure includes imports, CSV generation, and profiling; it is not chart-stage memory or a hard memory ceiling. The HTML embeds Plotly.js, so most of its size is the self-contained runtime. See the [raw run record][local-run] and [benchmark method](../../benchmarks/README.md).

The query bounds shown here do not prove the same throughput or memory use in another file shape, machine, browser, provider, or concurrent workload. This is a local pipeline result, not a hosted-provider comparison.

**API experiment status:** no provider API key was present in the current process or user/machine environment during this run. No paid API request or provider benchmark is claimed. The local AgentViz path and this benchmark plan do not depend on a model key.

## Browser observation record

No signed-in browser session was available in the automation profile at this check. The follow-up run should use synthetic, non-sensitive data in the product's normal interface. Record date/time, plan or workspace type when visible, product surface, model if shown, exact prompt, fixture checksum, chart controls, output type, and repeat-run differences. Redact account names and unrelated UI before any screenshot is published. Do not inspect private endpoints, cookies, credentials, or intercepted traffic. Label every result **observed**; one account/run cannot establish implementation internals, universal availability, or correctness at scale.

## Sources

[oai-da]: https://help.openai.com/en/articles/8437071-data-analysis-with-chatgpt
[oai-charts]: https://help.openai.com/en/articles/9213685-extracting-insights-with-chatgpt-data-analysis
[oai-api-code]: https://developers.openai.com/api/docs/guides/tools-code-interpreter
[product-survey]: https://ccianet.org/wp-content/uploads/securepdfs/2026/11/2026-SPICE-Report_Final.pdf
[claude-visuals]: https://support.claude.com/en/articles/13979539-custom-visuals-in-chat-and-cowork
[claude-artifacts]: https://support.claude.com/en/articles/9487310-what-are-artifacts-and-how-do-i-use-them
[claude-data]: https://support.claude.com/en/articles/17454700-get-started-with-claude-data
[claude-api-code]: https://platform.claude.com/docs/en/agents-and-tools/tool-use/code-execution-tool
[claude-plugin]: https://github.com/anthropics/claude-tag-plugins/tree/a8dc06bd73402afc88572a8a280bfebf200228bc/claude-tag-data-viz
[gemini-app]: https://support.google.com/gemini/answer/13275745
[gemini-files]: https://support.google.com/gemini/answer/14903178
[sheets-canvas]: https://support.google.com/docs/answer/17035851
[gemini-code]: https://ai.google.dev/gemini-api/docs/code-execution
[gemini-functions]: https://ai.google.dev/gemini-api/docs/function-calling#chart
[ms-chat]: https://support.microsoft.com/en-us/microsoft-365-copilot/create-content-using-microsoft-365-copilot-chat
[ms-excel-charts]: https://support.microsoft.com/en-us/excel/copilot/visualize-your-data-with-copilot-in-excel
[ms-python-plots]: https://support.microsoft.com/en-us/excel/python/create-plots-and-charts-with-python-in-excel
[ms-pbi-copilot]: https://learn.microsoft.com/en-us/power-bi/create-reports/copilot-create-reports
[ms-pbi-dashboards]: https://learn.microsoft.com/en-us/power-bi/create-reports/service-dashboards
[pplx-assets]: https://www.perplexity.ai/help-center/en/articles/12528830-creating-assets-with-perplexity-overview
[pplx-publish]: https://www.perplexity.ai/help-center/en/articles/20260711-publishing-your-website-to-the-web
[pplx-sandbox]: https://docs.perplexity.ai/docs/agent-api/tools/sandbox
[pplx-files]: https://docs.perplexity.ai/docs/agent-api/working-with-files
[owui-codeblock]: https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/src/lib/components/chat/Messages/CodeBlock.svelte#L414-L424
[owui-preview]: https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/src/lib/components/chat/Preview.svelte#L222-L250
[owui-viz-tool]: https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/src/lib/components/chat/Messages/VisualizationToolCall.svelte#L127-L148
[owui-tool]: https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/backend/open_webui/tools/visualizations.py#L8-L71
[owui-content]: https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/src/lib/components/chat/Messages/ContentRenderer.svelte#L146-L181
[owui-python]: https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/backend/open_webui/utils/middleware.py#L6967-L6998
[owui-python-ui]: https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/src/lib/components/chat/Messages/CodeBlock.svelte#L252-L367
[libre-prompt]: https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/packages/api/src/prompts/artifacts/index.ts#L7-L40
[libre-artifact]: https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/client/src/components/Artifacts/Artifact.tsx#L79-L125
[libre-preview]: https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/client/src/components/Artifacts/ArtifactPreview.tsx#L51-L63
[libre-utils]: https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/client/src/utils/artifacts.ts#L1091-L1159
[lobe-manifest]: https://github.com/lobehub/lobehub/blob/ed829178f39eed9ea69b341985169c49c9613626/packages/builtin-tool-artboard/src/manifest.ts#L23-L220
[lobe-role]: https://github.com/lobehub/lobehub/blob/ed829178f39eed9ea69b341985169c49c9613626/packages/builtin-tool-artboard/src/systemRole.ts#L1-L44
[lobe-frame]: https://github.com/lobehub/lobehub/blob/ed829178f39eed9ea69b341985169c49c9613626/src/features/Artboard/Canvas/BoardFrame.tsx#L19-L30
[lobe-watch]: https://github.com/lobehub/lobehub/blob/ed829178f39eed9ea69b341985169c49c9613626/src/features/Artboard/data/useArtboardRevisionWatch.ts
[lobe-template]: https://github.com/lobehub/lobehub/blob/ed829178f39eed9ea69b341985169c49c9613626/packages/artifact-template/src/index.ts#L42-L60
[anything-tool]: https://github.com/Mintplex-Labs/anything-llm/blob/e08c4e94ba8898acc8b4b42f429b448ffe6c83b1/server/utils/agents/aibitat/plugins/rechart.js#L5-L75
[anything-dispatch]: https://github.com/Mintplex-Labs/anything-llm/blob/e08c4e94ba8898acc8b4b42f429b448ffe6c83b1/frontend/src/components/WorkspaceChat/ChatContainer/ChatHistory/index.jsx#L312-L320
[anything-renderer]: https://github.com/Mintplex-Labs/anything-llm/blob/e08c4e94ba8898acc8b4b42f429b448ffe6c83b1/frontend/src/components/WorkspaceChat/ChatContainer/ChatHistory/Chartable/index.jsx#L44-L90
[anything-docs]: https://docs.anythingllm.com/agent/usage/chart-generation
[dify-wrapper]: https://github.com/langgenius/dify/blob/94a84cd49933da8e2ba31e0d8a79e4a2055e2fe4/web/app/components/base/markdown/streamdown-wrapper.tsx#L235-L267
[dify-codeblock-parse]: https://github.com/langgenius/dify/blob/94a84cd49933da8e2ba31e0d8a79e4a2055e2fe4/web/app/components/base/markdown-blocks/code-block.tsx#L175-L221
[dify-codeblock-render]: https://github.com/langgenius/dify/blob/94a84cd49933da8e2ba31e0d8a79e4a2055e2fe4/web/app/components/base/markdown-blocks/code-block.tsx#L427-L458
[dify-executor]: https://github.com/langgenius/dify/blob/94a84cd49933da8e2ba31e0d8a79e4a2055e2fe4/api/core/helper/code_executor/code_executor.py#L54-L89
[owui-vega-snippet]: https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/src/lib/components/chat/Messages/CodeBlock.svelte#L415-L420
[libre-prompt-snippet]: https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/packages/api/src/prompts/artifacts/index.ts#L7-L22
[lobe-snippet]: https://github.com/lobehub/lobehub/blob/ed829178f39eed9ea69b341985169c49c9613626/packages/builtin-tool-artboard/src/manifest.ts#L23-L60
[anything-snippet]: https://github.com/Mintplex-Labs/anything-llm/blob/e08c4e94ba8898acc8b4b42f429b448ffe6c83b1/server/utils/agents/aibitat/plugins/rechart.js#L61-L78
[dify-snippet]: https://github.com/langgenius/dify/blob/94a84cd49933da8e2ba31e0d8a79e4a2055e2fe4/web/app/components/base/markdown-blocks/code-block.tsx#L204-L221
[local-run]: ../../benchmarks/results-2026-12-21.json
