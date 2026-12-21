# Anthropic Claude: charts, artifacts, and generated files

Accessed: **2026-11-26**. Scope: public Anthropic product/help/API documentation; documentation research only, with no authenticated product or API experiment. Sources below are primary sources. Product behavior and API behavior are kept separate.

## Documented capabilities

| Surface | Supported public description | Evidence |
| --- | --- | --- |
| Inline custom visuals | Claude builds contextual, interactive visuals using HTML/SVG. The custom-visuals guide describes buttons/sliders, follow-up revisions, SVG/HTML downloads, static image copying, and conversion to an artifact. They are ephemeral by default. | [S1], [S2] |
| Artifacts | Persistent, editable, shareable work opened beside the conversation, including dashboards and interactive tools. The current guide labels artifacts created before **September 16, 2026** as legacy; they continue working, but new legacy artifacts cannot be created. Artifacts require the cloud code/file capability. | [S3] |
| Claude app code execution and files | A sandbox can execute code, analyze uploaded CSV/TSV data, produce PNG visualizations, and create downloadable XLSX, PPTX, DOCX, and PDF files. The help page explicitly mentions Python analysis scripts. | [S4] |
| API code execution | A server-side Python/Bash container can analyze data and produce files. Its documented preinstalled visualization libraries include matplotlib and seaborn; this is evidence of available libraries, not proof that all Claude charts use either. | [S5] |
| Claude Data | Connected-data dashboards and other data outputs: Claude writes and runs a query for each chart, exposes the query and last-refresh time, and saves work in Artifacts. Sources include warehouses and connected apps. Refresh is triggered when opened and due, rather than a scheduled background refresh. | [S6] |
| Document Skills | Anthropic provides `pptx`, `xlsx`, `docx`, and `pdf` API Skills. Skills run within code execution; their documented workflow selects Skills through the request's `container` configuration and retrieves generated files. | [S8], [S9] |

**Historical qualification:** the October 24, 2024 analysis-tool announcement described JavaScript execution. Its **November 5, 2025** update says code execution is replacing that tool. Describing today's entire Claude analysis stack as the original JavaScript analysis tool is therefore outdated. [S7]

These surfaces support different output lifecycles and execution paths. HTML/SVG inline output, Python-generated image files, document files, and connected-data artifacts should not be described as one renderer. The cited documents do not establish a universal chart library. [S1] through [S9]

## Limits and operational distinctions

| Scope | Documented boundary | Evidence |
| --- | --- | --- |
| Inline custom visuals | Beta; web/desktop, not iOS/Android rendering. Quality and complexity vary. Cowork visuals have no share-link rendering or click-to-follow-up shortcut. | [S2] |
| App file generation | The help page states **30 MB per uploaded/downloaded file** for this feature; connected apps have separate limits. Network access depends on egress settings and can permit approved package sources. This is not the API sandbox's network policy. | [S4] |
| API execution container | Python 3.11, Linux x86-64, **5 GiB RAM**, **5 GiB workspace**, **1 CPU**, no outbound network or runtime package downloads; container expiry after 30 days. Programmatic Python cells have a 90-second wall-clock limit. | [S5] |
| Files API | **500 MB/file**, **1 TB/organization**. Uploaded files are referenced using IDs and cannot themselves be downloaded through the API; generated files can. Storage acceptance does not guarantee that an entire file fits a Messages context. | [S10] |
| Claude Data | The guide positions dashboards for exploratory questions and recommends another tool for deeper analysis. Live sharing can expose results using the owner's data access; review sharing deliberately. | [S6] |

The app help page's network-default descriptions are internally inconsistent for Team organizations: its Availability section says network access is disabled by default, while its getting-started section describes package-manager egress as on. This report therefore records configurability, not a universal Team default. [S4]

## Replicable public workflow

The API docs provide a reproducible protocol: upload an input with the Files API, reference its ID in a `container_upload` block, enable code execution, and retrieve generated output IDs. Each Bash call captures top-level files placed in its fresh `$OUTPUT_DIR`; files elsewhere remain in the container. [S5], [S10]

Server tools are executed by Anthropic. Applications inspect server tool/result blocks rather than execute those calls themselves. A `pause_turn` continuation should preserve response history, tool configuration, and the returned container ID. [S11]

This protocol is documented; no paid execution was performed for this research. SDK and dated tool versions should be checked against the live docs when integrating.

## AgentViz architecture implications: our design, not claimed Claude internals

The following is an independent implementation aligned with `docs/CONTRACT.md`:

1. Register a local dataset and expose a bounded schema/profile to the assistant. Keep raw bulk data on disk.
2. Have the assistant return a validated `ChartRequest`; validate column/type references and generate allowlisted, parameterized DuckDB SQL. Do not run model-authored Python or SQL.
3. Aggregate, bin, sample, or take top-k before rendering. Enforce `max_points`; record source, filtered, and plotted row counts and the reduction strategy.
4. Render that bounded result with Plotly. Store offline HTML plus figure JSON, and give the assistant concise artifact metadata/paths. Treat inline presentation and durable artifact storage as separate concerns.
5. Preserve provenance in the chart's visible disclosure: request, aggregation/sampling/truncation warnings, and row counts. Add query/refresh provenance if a future connected-data mode is introduced; Claude Data's visible query/refresh information is a useful public example. [S6]

This reproduces useful user-facing properties with the project's own architecture. The cited pages do not establish DuckDB, Plotly, this validation policy, or this bounding strategy as Anthropic's implementation.

## Unknowns and evidence limits

The reviewed public documents do not disclose a universal renderer, private routing prompts, all artifact runtime internals, chart selection algorithms, backend scheduling, or exact sampling/aggregation policy for arbitrary large files. They provide no verified ten-million-row throughput result for this toolkit. File-size limits are not row-count or browser-payload guarantees. No claim is made about undocumented access, bypasses, private source code, or equivalence to Claude's proprietary product.

## Sources

Every source below was accessed **2026-11-26**. Links point to the exact public pages inspected; section names identify supporting passages.

- **[S1]** Anthropic Help, [Can Claude produce images?](https://support.claude.com/en/articles/9002504-can-claude-produce-images), March 16, 2026: HTML/SVG statement.
- **[S2]** Anthropic Help, [Custom visuals in chat and Cowork](https://support.claude.com/en/articles/13979539-custom-visuals-in-chat-and-cowork), April 22, 2026: How it works; Keep a visual; How are custom visuals built?; Limitations.
- **[S3]** Anthropic Help, [What are artifacts and how do I use them?](https://support.claude.com/en/articles/17153992-what-are-artifacts-and-how-do-i-use-them): opening description; What is an artifact?; capability requirement.
- **[S4]** Anthropic Help, [Create and edit files with Claude](https://support.claude.com/en/articles/12111783-create-and-edit-files-with-claude): Availability; How to get started; Supported file types; Advanced data analysis; Security and network access.
- **[S5]** Claude Platform Docs, [Code execution tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/code-execution-tool): Work with files; How generated files are captured; Containers; Resource limits; Networking and security; Pre-installed libraries.
- **[S6]** Anthropic Help, [Get started with Claude Data](https://support.claude.com/en/articles/17454700-get-started-with-claude-data): How Claude Data works; Connect your data; How data refreshes; Share live results with your organization.
- **[S7]** Anthropic, [Introducing the analysis tool in Claude.ai](https://claude.com/resources/articles/analysis-tool), October 24, 2024, updated November 5, 2025: JavaScript announcement and replacement notice.
- **[S8]** Claude Platform Docs, [Get started with Agent Skills in the API](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/quickstart): Agent Skills overview; Create a presentation; Download the created file.
- **[S9]** Claude Platform Docs, [Using Agent Skills with the API](https://platform.claude.com/docs/en/build-with-claude/skills-guide): Environment constraints; Skill request/container examples.
- **[S10]** Claude Platform Docs, [Files API](https://platform.claude.com/docs/en/build-with-claude/files): Usage differs by product; Downloading a file; File storage and limits; Common errors.
- **[S11]** Claude Platform Docs, [Server tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/server-tools): The server_tool_use block; The server-side loop and pause_turn.
