---
title: "Perplexity charting: Computer, assets, Finance, and API"
description: "A detailed guide to Perplexity Computer visualizations, generated apps, research files, Finance charts, and Agent API outputs."
layout: charting-article
permalink: /charting/perplexity/
---

# Perplexity charting: Computer, assets, Finance, and API

**Interactive visuals are now documented in Computer. The important next question is which artifact contract you mean.**

Provider deep dive · Evidence checked 21 December 2026 · About 7 minutes

> A chart in a Computer thread, an HTML app, an XLSX file, a Finance market chart, and an Agent API file are not one interchangeable result.

## In a minute

- **Computer:** Perplexity’s 5 October 2026 changelog documents inline interactive visualizations, including turning a CSV into a chart.
- **Named renderer disclosure:** TradingView Lightweight Charts is named for a specific financial use case—candlesticks, volume, and moving averages. Do not generalize that library to every Perplexity chart.
- **Create files and apps:** consumer assets can be previewed, edited, versioned, downloaded, and shared. Documents, spreadsheets, presentations, and HTML apps are distinct types.
- **Agent API:** sandbox code can create files, but a file must be shared and retrieved through response-file endpoints. `finance_search` returns structured data; it is not a documented chart renderer.
- **Scale unknown:** current upload limits vary by plan and surface; no general row or chart-point budget is published in the reviewed sources.

## Start with the product surface

| Surface | What the public evidence describes | Result |
|---|---|---|
| Search / Pro Search | Cited answers; paid Pro Search documents code-assisted data analysis and chart creation. | Answer in a research conversation; renderer/export contract is not specified by this statement. |
| Deep Research | Research workflow that produces a report; advanced research can analyze data with a code sandbox. | Report/document output, not automatically an interactive chart artifact. |
| Computer | Tool-using consumer agent with inline interactive visualizations and app/website creation. | In-thread visualization or a separately previewed/published app. |
| Create files and apps | Current asset workflow, previously called Labs. | DOCX/PDF documents, XLSX spreadsheets, PPTX presentations, HTML apps, with editing/version/download/share actions. |
| Perplexity Finance | Specialized market-data pages and charts. | Finance-specific data and chart interactions, not a generic CSV-analysis interface. |
| Agent API | Developer tools: web search, finance search, sandbox code and response files. | Structured data or downloadable API artifacts; no consumer-style chart UI contract. |

The central lesson is that “Perplexity made a chart” needs a surface name before a technical claim can be made. [Computer](https://www.perplexity.ai/help-center/en/articles/13837784-what-is-computer) · [Assets](https://www.perplexity.ai/help-center/en/articles/12528830-creating-assets-with-perplexity-overview) · [Deep Research](https://www.perplexity.ai/help-center/en/articles/10738684-what-is-research-mode) · [Agent API overview](https://docs.perplexity.ai/docs/agent-api/overview)

## Computer route: an interactive chart in a thread

The October 2026 changelog says Computer can create interactive visualizations directly in a thread and gives “turn this CSV into an interactive chart” as an example. Computer also has a Chart skill that can activate for a request such as a chart of monthly revenue. This is a product capability statement from Perplexity, not an independently observed UI run in this research. [October 5, 2026 changelog](https://www.perplexity.ai/changelog/automations-inline-visualizations-and-gpt-6-1-sol) · [What is Computer?](https://www.perplexity.ai/help-center/en/articles/13837784-what-is-computer)

The user-facing path is simple: ask Computer to inspect data or explain a concept, receive a visualization in the thread, and continue the task with a follow-up. That description does not establish what data was included, whether the chart summarizes all rows, or which library drew a general CSV chart. Inspect visible labels, units, source range, and any accompanying explanation before treating the result as a complete analysis.

## Asset route: preview and revise an app or file

The current **Create files and apps** asset workflow can begin from Search, Research, or the asset-creation experience. The overview documents a side-panel preview, follow-up edits, version history, download, and sharing. It lists documents as PDF/DOCX, spreadsheets as XLSX, presentations as PPTX, and apps as HTML. It does not say every generated chart is an editable spreadsheet object, or that every inline chart has a direct conversion/export action into every listed asset type. [Creating assets with Perplexity](https://www.perplexity.ai/help-center/en/articles/12528830-creating-assets-with-perplexity-overview)

Computer can also build a website or app, show a preview, and publish a Computer-built website to a `pplx.app` URL or via the Vercel connector. A Perplexity-hosted site can be republished to its same URL. Vercel hosting and access control then belong to Vercel. The cited publishing help does not establish direct GitHub Pages export. [Publishing your website](https://www.perplexity.ai/help-center/en/articles/20260711-publishing-your-website-to-the-web)

Keep these nouns separate:

- **Inline chart:** a visualization in a Computer thread.
- **HTML app:** a separate app/website asset that can be previewed and, in the documented flow, published.
- **XLSX:** a spreadsheet deliverable; its format alone does not prove that a generated chart is a native editable chart linked to source rows.
- **Image:** a static picture, not an interactive chart model.
- **Agent API file:** a developer-produced response artifact, not a Computer-hosted app.

## Finance route: a specialized market view

The Perplexity Finance product has market instrument pages with range/interval controls, candlestick or area views, volume, hover details, comparisons, and moving averages in documented examples. It is a specialized financial data surface, not evidence that general file-to-chart requests use the same controls or sources. The October 2026 changelog names TradingView Lightweight Charts specifically for Computer financial candlesticks, volume, and moving averages. [Perplexity Finance](https://www.perplexity.ai/finance/AMZN) · [Computer visualization changelog](https://www.perplexity.ai/changelog/automations-inline-visualizations-and-gpt-6-1-sol)

That named library claim is the exception to the broader renderer unknown. It should stay attached to the cited financial use case and should not be rephrased as “Perplexity charts use TradingView.”

## Developer route: Agent API sandbox and response files

The Agent API documents model-authored Python or Bash in a sandbox. To make an output file downloadable, the run writes it and delivers it using `share_file`. The caller then lists response files by response ID and downloads a selected file by file ID. Large stdout/stderr text is subject to capture truncation; generated files are the documented route for substantial output. [Sandbox](https://docs.perplexity.ai/docs/agent-api/tools/sandbox) · [Working with files](https://docs.perplexity.ai/docs/agent-api/working-with-files)

The API’s `finance_search` tool returns structured finance data in `finance_results`. This is data retrieval for an integrating application, not a built-in chart renderer. The application decides whether to aggregate, validate, render, store, or show those values. [Finance Search](https://docs.perplexity.ai/docs/agent-api/tools/finance-search)

### A Perplexity-owned GitHub chart example—API client only

Perplexity’s public API cookbook has a pinned [Finance Chart (Sandbox) example](https://github.com/perplexityai/api-cookbook/tree/eb1a3988fe56e9e1b2d72580fecf402dd8f6c0e2/docs/examples/finance-chart-sandbox) at commit `eb1a3988fe56e9e1b2d72580fecf402dd8f6c0e2`. Its Python client enables the Agent API sandbox, requests a background response, and later retrieves generated files. [Pinned client request](https://github.com/perplexityai/api-cookbook/blob/eb1a3988fe56e9e1b2d72580fecf402dd8f6c0e2/docs/examples/finance-chart-sandbox/finance_chart_sandbox.py)

The prompted sandbox code uses Matplotlib to render a PNG and writes a CSV. The sample FastAPI app serves that already-rendered image and data through its own routes: [pinned sample web app](https://github.com/perplexityai/api-cookbook/blob/eb1a3988fe56e9e1b2d72580fecf402dd8f6c0e2/docs/examples/finance-chart-sandbox/webapp/app.py) · [sample README and stated scope](https://github.com/perplexityai/api-cookbook/blob/eb1a3988fe56e9e1b2d72580fecf402dd8f6c0e2/docs/examples/finance-chart-sandbox/README.mdx)

This is useful exact code for a developer workflow. It is not source for Perplexity’s hosted Computer application or evidence that the consumer interface uses Matplotlib. The public Perplexity CLI repository is documentation/issue tracking, not the hosted frontend source.

## Limits: file bytes are not rows

The official File Uploads page checked on **21 December 2026** lists plan- and surface-specific limits: **25 MB per file on Free**, **50 MB on Pro/Max**, and Computer attachments up to **200 MB on paid plans**. It also says long files may be reduced to the most relevant portions for a question rather than guaranteeing a full-file pass. Enterprise has separate limits. Treat these as a dated policy snapshot, not as row counts. [File Uploads](https://www.perplexity.ai/help-center/en/articles/10354807-file-uploads)

| Limit type | Officially documented | It is not… |
|---|---|---|
| Search upload bytes | 25 MB Free; 50 MB Pro/Max | A row count or complete-analysis promise. |
| Computer attachment bytes | Up to 200 MB on paid plans in the checked help | A guarantee that every spreadsheet cell feeds a chart. |
| Agent API document request | Document-part and combined byte/body limits; provider/model/context constraints can be lower | A chart-point budget. |
| Sandbox text output | Approx. 1 MiB stdout/stderr capture behavior for large streams | A general generated-file size limit or dataset capacity. |
| Batch API files | JSONL request and combined output constraints | An inline request limit or complete-table guarantee. |
| Chart points/rows | No general point cap or row guarantee found in reviewed sources | Unlimited capacity. “Not published” means unknown. |

No official source reviewed establishes a general 10-million-row Perplexity chart guarantee, sampling/downsampling policy, complete-table processing, or browser memory budget. Do not infer any of those from a file-size limit, API sandbox runtime, or account credit balance.

## What public evidence shows—and cannot show

**Documented:** Computer inline visualizations include a CSV-to-chart example; asset workflows preview/revise/version/download/share; Finance has specialized market charts; API sandbox code can create retrievable files; and API finance search returns structured data.

**Not established:** a universal renderer, shared data pipeline, chart schema, aggregation or sampling policy, common export contract, source-row lineage guarantee, numerical correctness, or comparable large-file performance. Search and Deep Research answers/reports are not automatically interactive chart artifacts. The hosted Computer implementation is not available in the public GitHub sources reviewed.

## Sources and evidence scope

- Perplexity Help: [Computer](https://www.perplexity.ai/help-center/en/articles/13837784-what-is-computer), [Create files and apps / assets](https://www.perplexity.ai/help-center/en/articles/12528830-creating-assets-with-perplexity-overview), [website publishing](https://www.perplexity.ai/help-center/en/articles/20260711-publishing-your-website-to-the-web), [uploads](https://www.perplexity.ai/help-center/en/articles/10354807-file-uploads), [Pro Search](https://www.perplexity.ai/help-center/en/articles/10352903-what-is-pro-search), [Research Mode](https://www.perplexity.ai/help-center/en/articles/10738684-what-is-research-mode).
- Perplexity changelog: [inline visualizations in Computer, 5 October 2026](https://www.perplexity.ai/changelog/automations-inline-visualizations-and-gpt-6-1-sol).
- Perplexity Agent API: [sandbox](https://docs.perplexity.ai/docs/agent-api/tools/sandbox), [files](https://docs.perplexity.ai/docs/agent-api/working-with-files), [finance search](https://docs.perplexity.ai/docs/agent-api/tools/finance-search).
- Pinned Perplexity-owned developer example: [`api-cookbook` Finance Chart Sandbox at `eb1a398`](https://github.com/perplexityai/api-cookbook/tree/eb1a3988fe56e9e1b2d72580fecf402dd8f6c0e2/docs/examples/finance-chart-sandbox).

**No authenticated Computer run, API request, or scale benchmark is included.** The changelog is documented behavior, not an independently observed session. Product names, limits, and plan availability can change.

**← Previous:** [Microsoft Copilot charting](05-microsoft-copilot.md) · **Next →** [Open WebUI charting](07-open-webui.md)
