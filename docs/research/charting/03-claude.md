---
title: "Claude charting: visuals, files, and Claude Data"
description: "A detailed guide to Claude custom visuals, code execution, artifacts, Claude Data dashboards, and a pinned public charting plugin."
layout: charting-article
permalink: /charting/claude/
---

# Claude charting: visuals, files, and Claude Data

**A chart can be an inline visual, a generated file, or a connected-data dashboard. Here is how to tell the difference.**

Provider deep dive · Evidence checked 21 December 2026 · About 7 minutes

> Ask “What should I inspect?” before asking “Which renderer does Claude use?” The public docs expose useful user contracts, but do not establish one universal Claude chart pipeline.

## In a minute

- **Custom visuals:** HTML-based visuals in Claude web/desktop chat can be interacted with and revised. They are ephemeral by default; users can copy an image, download SVG/HTML, or save an artifact.
- **Code execution and file creation:** app help documents Python analysis of uploaded files and PNG visualizations, plus office/document outputs.
- **Claude Data:** a connected-source dashboard path. Each chart exposes its query and last-refresh information; refresh happens when a dashboard is opened and the data is due.
- **API:** Files API plus server-side code execution is a separate developer flow with its own file IDs and sandbox limits.
- **Unknown:** private routing, one shared renderer, universal reduction rules, or a guaranteed row/performance budget.

## Three jobs, several artifact lifecycles

| Reader’s job | Publicly documented route | Result and lifecycle |
|---|---|---|
| Think through a question with a chart in chat | Custom visual in Claude web or desktop | Inline, interactive where supported, ephemeral until copied, downloaded, or saved as an artifact |
| Analyze a file and deliver something portable | Create and edit files / code execution in Claude apps | Analysis plus generated PNG, spreadsheet, report, or other file, subject to app settings and limits |
| Explore shared metrics from company sources | Claude Data template | Persistent Data artifact with per-chart query and refresh details |
| Build a developer-managed analysis workflow | Claude API Files API and code execution | Server-executed code and downloadable generated-file IDs |

These are public product contracts. Their similar visual appearance does not prove that they use the same code path or library. [Custom visuals](https://support.claude.com/en/articles/13979539-custom-visuals-in-chat-and-cowork) · [Create and edit files](https://support.claude.com/en/articles/12111783-create-and-edit-files-with-claude) · [Claude Data](https://support.claude.com/en/articles/17454700-get-started-with-claude-data) · [API code execution](https://platform.claude.com/docs/en/agents-and-tools/tool-use/code-execution-tool)

## Route 1: custom visuals inside a conversation

Anthropic describes custom visuals as HTML-based charts, diagrams, and interactive content generated for the question. A user can ask directly—such as “chart this data”—or Claude may decide a visual would help. The documented CSV example asks what the data shows. In web and desktop chat, the visual can include controls or sliders, be expanded, and be revised through a typed follow-up or a click-to-follow-up interaction. This is documented behavior, not a live UI observation in this research. [Custom visuals in chat and Cowork](https://support.claude.com/en/articles/13979539-custom-visuals-in-chat-and-cowork)

### An inline visual is not automatically a saved artifact

The documented keep actions result in different things:

| Action | User gets | Important distinction |
|---|---|---|
| **Copy as image** | Static snapshot | Preserves appearance, not interaction or underlying data. |
| **Download** | `.svg` or `.html` file | The guide describes HTML-based visuals and these download formats; it does not say every view exposes editable source in the same way. |
| **Save as artifact** | Persistent artifact | Moves the work into a reusable artifact lifecycle with its own sharing and template behavior. |

Custom visuals are documented as beta and available on web/desktop; they do not render in Claude’s iOS or Android apps. Cowork has distinct behavior: a share link does not render its visual for other people, and clicking the visual does not trigger the chat follow-up shortcut, though a typed prompt remains possible. Do not transfer one surface’s mobile or sharing behavior to all artifacts. [Custom visuals](https://support.claude.com/en/articles/13979539-custom-visuals-in-chat-and-cowork)

**Practical prompt:** “Chart monthly signups by channel from this CSV. Label the unit, show missing months clearly, and explain what each mark represents.” Then verify date grain, aggregation, and missing-value handling. Asking for explanation is a review step, not a guarantee of correctness.

## Route 2: analyze a file and make a deliverable

The Claude app’s **Create and edit files** help describes uploaded CSV/TSV analysis, Python scripts, PNG visualizations, and creation of spreadsheets, slides, documents, and PDFs. A useful request names the question, data grain, output format, and checks: “Create a quarterly sales report from this CSV; show the monthly trend and state how duplicate rows were treated.” The help page lists a **30 MB per uploaded or downloaded file** limit for this app capability. Connector limits and organization network settings are separate. [Create and edit files with Claude](https://support.claude.com/en/articles/12111783-create-and-edit-files-with-claude)

This file-generation path should not be collapsed into the inline visual feature. A Python-produced PNG is a generated image file; an HTML/SVG custom visual is a chat presentation path; a spreadsheet is another output type. Anthropic does not say all interactive Claude visuals are produced by Python or Matplotlib.

## Route 3: create a persistent artifact

Artifacts are standalone work opened beside the conversation. Anthropic describes dashboards, small tools, and apps, among other forms. A user can request an artifact or choose a template; supported editing and export options vary by template. Current documentation also distinguishes legacy artifacts created before 16 September 2026 from newer template paths. That date is lifecycle context, not a single export contract for every chart or dashboard. [What are artifacts and how do I use them?](https://support.claude.com/en/articles/17153992-what-are-artifacts-and-how-do-i-use-them)

For charting, the clearest direct path is **custom visual → Save as artifact**. Once saved, persistence, sharing, editing, and export depend on artifact/template behavior. Avoid saying “all Claude charts are artifacts” or “all artifacts export as HTML.” The inline visual’s SVG/HTML download is a separate, explicit option.

## Route 4: Claude Data and query-visible dashboards

Claude Data is the most explicit connected-data chart contract in the reviewed help. It connects to a warehouse or app, creates a Data artifact such as a dashboard or visual story, and runs a query for each chart. Users can inspect and edit the query and see the last-refresh time. They can refine the dashboard in chat or edit chart titles, captions, and chart details directly. [Get started with Claude Data](https://support.claude.com/en/articles/17454700-get-started-with-claude-data)

The guide describes refresh when a dashboard is opened and its data is due, based on the configured interval and access pattern. It does not describe a guaranteed scheduled background job or “always live” refresh. Query visibility improves provenance, but does not certify that the query answers the intended business question.

Sharing is a real access decision. In live sharing, approved queries can use the sharer’s connector access, so viewers may see returned data they could not otherwise access at the source. Anthropic advises reviewing query behavior and permissions; read-only source roles are a useful safeguard. Certified-query badges and connector verification indicators are also distinct: a displayed connector mark is not itself the organization’s certified-query record. [Claude Data sharing and certified-query guidance](https://support.claude.com/en/articles/17454700-get-started-with-claude-data)

Claude Data’s public workflow concerns connected sources. It is not documented as a local CSV upload path with the same query-backed dashboard contract, nor does its guide establish one universal dashboard export format.

## Developer sidebar: API code execution is a separate surface

The documented API file workflow is:

1. Upload an input with the Files API and retain its `file_id` on the application server.
2. Reference it in a `container_upload` content block and enable the code-execution server tool in a Messages request.
3. Inspect the returned tool result for generated file IDs.
4. Retrieve generated outputs through the Files API while available.

The API docs describe Python/Bash execution, a sandbox with documented runtime resources, and preinstalled libraries including Matplotlib and seaborn. These statements establish library availability in that API environment—not that every Claude chart uses those libraries. Files API storage allows up to 500 MB per file, but storage acceptance does not establish what fits in model context or can be charted successfully. The app’s 30 MB file-creation limit and API Files API limit apply to different surfaces. [Code execution tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/code-execution-tool) · [Files API](https://platform.claude.com/docs/en/build-with-claude/files)

### A public GitHub example, with its boundary

Anthropic publishes a charting plugin for Claude Tag. At pinned commit [`a8dc06bd73402afc88572a8a280bfebf200228bc`](https://github.com/anthropics/claude-tag-plugins/commit/a8dc06bd73402afc88572a8a280bfebf200228bc), its graphing skill tells the caller to author the chart code and documents Matplotlib PNG/SVG output and offline interactive HTML using Recharts. [Graphing skill, output contract](https://github.com/anthropics/claude-tag-plugins/blob/a8dc06bd73402afc88572a8a280bfebf200228bc/claude-tag-data-viz/skills/graphing/SKILL.md#L8-L19) · [Static chart example](https://github.com/anthropics/claude-tag-plugins/blob/a8dc06bd73402afc88572a8a280bfebf200228bc/claude-tag-data-viz/skills/graphing/SKILL.md#L32-L47) · [Interactive chart example](https://github.com/anthropics/claude-tag-plugins/blob/a8dc06bd73402afc88572a8a280bfebf200228bc/claude-tag-data-viz/skills/graphing/SKILL.md#L50-L68)

This is source evidence for that public plugin revision only. It is not Claude.ai source and does not show that the plugin is enabled for any given user. A chartkit implementation detail shows how that plugin inlines data and JavaScript libraries in its HTML output: [pinned `chartkit.py` output lines](https://github.com/anthropics/claude-tag-plugins/blob/a8dc06bd73402afc88572a8a280bfebf200228bc/claude-tag-data-viz/skills/graphing/scripts/chartkit.py#L297-L320).

## Scale and reliability: keep the units apart

| Measure | Public evidence checked 21 Dec 2026 | Boundary |
|---|---|---|
| Claude app file capability | 30 MB per uploaded/downloaded file | Not rows, analysis completeness, or browser payload. |
| API Files API | Up to 500 MB per file; workspace storage policy applies | Not proof a file fits a Messages context. |
| API code-execution container | Published resource constraints and container lifecycle | API-only; not app capacity or a dataset row budget. |
| Claude Data | Per-chart query and refresh information | No general chart-point, row, or browser-memory guarantee. |

No reviewed Anthropic source provides a comparable 10-million-row charting result, universal sampling policy, or plotted-point ceiling. A missing public number does not mean unlimited capacity; it means the reviewed public contract does not establish that value. Help and API pages are living documents, so recheck current limits and plan availability before relying on them.

## What this means for a local chart workflow

AgentViz uses its own inspectable pipeline: local dataset registration, validated chart requests, DuckDB aggregation or sampling, bounded Plotly output, and explicit counts/strategy/warnings in standalone artifacts. That is a design decision documented in the [AgentViz contract](../../CONTRACT.md). It is not a reconstruction of Claude internals.

## Sources and evidence scope

- Anthropic Help: [Custom visuals in chat and Cowork](https://support.claude.com/en/articles/13979539-custom-visuals-in-chat-and-cowork), [Can Claude produce images?](https://support.claude.com/en/articles/9002504-can-claude-produce-images), [Create and edit files](https://support.claude.com/en/articles/12111783-create-and-edit-files-with-claude), [Artifacts](https://support.claude.com/en/articles/17153992-what-are-artifacts-and-how-do-i-use-them), and [Claude Data](https://support.claude.com/en/articles/17454700-get-started-with-claude-data).
- Claude Platform: [Code execution](https://platform.claude.com/docs/en/agents-and-tools/tool-use/code-execution-tool) and [Files API](https://platform.claude.com/docs/en/build-with-claude/files).
- Pinned public plugin source: [Anthropic `claude-tag-plugins`](https://github.com/anthropics/claude-tag-plugins/tree/a8dc06bd73402afc88572a8a280bfebf200228bc), with exact line citations above.
- Historical context only: [Introducing the analysis tool in Claude.ai](https://claude.com/resources/articles/analysis-tool), updated 5 November 2025 to say code execution is replacing the original JavaScript analysis tool.

**No authenticated Claude UI run, API request, or benchmark was performed.** The article records public documentation and pinned source, not product internals.

**← Previous:** [ChatGPT charting](02-chatgpt.md) · **Next →** [Gemini charting](04-gemini.md)
