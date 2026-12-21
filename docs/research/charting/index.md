---
title: "How AI assistants make charts"
description: "A source-led field guide to charting, dashboards, and generated artifacts across five AI assistants and five open-source projects."
layout: charting-article
---

# How AI assistants make charts

**A source-led field guide to charting, dashboards, and generated artifacts**

Research series · 11 articles · checked 21 December 2026

> A chart in a chat window is the visible end of a longer chain. The model may write code, return data, compose HTML, call a host renderer, or edit a workbook. To understand the chart, follow the chain and keep each product surface separate.

This series maps the public evidence for five widely discussed assistant products and five popular open-source chat/workflow projects. It is written for product leaders, engineers, data teams, and anyone assessing how an AI-generated chart is created, bounded, displayed, and kept.

## The series at a glance

| Page | Approach | Central question |
|---|---|---|
| **01 · This guide** | Cross-product field guide | Which charting paths exist, and what can public evidence establish? |
| **02 · ChatGPT** | Data Analysis and API Code Interpreter | How do Python analysis, interactive charts, and downloadable artifacts differ? |
| **03 · Claude** | Custom visuals, Artifacts, Claude Data, and code execution | When is a visual HTML/SVG, a generated file, or a connected-data dashboard? |
| **04 · Gemini** | Gemini Apps, Sheets Canvas, and developer tools | How do editable spreadsheet charts differ from API-generated graph images? |
| **05 · Microsoft Copilot** | Copilot Chat, Excel, Python in Excel, and Power BI | What changes when the artifact is a workbook object, image, report visual, or dashboard tile? |
| **06 · Perplexity** | Computer, Create files and apps, Finance, and Agent API | How do inline visualizations, hosted apps, and generated files fit together? |
| **07 · Open WebUI** | Multiple model-output renderers | How can one chat host support Vega, HTML/SVG previews, tool output, and Python images? |
| **08 · LibreChat** | Model-authored artifacts and Sandpack | What happens between an artifact block and a React/HTML preview? |
| **09 · LobeHub** | Multi-file Artboards | What does a persistent visual board provide, and what does it not prove about analytics? |
| **10 · AnythingLLM** | Structured chart results in chat | How does a chart tool hand a dataset to the chat renderer? |
| **11 · Dify** | ECharts options inside Markdown | How does a fenced JSON block become an inline ECharts view? |

## The useful mental model

Treat “make me a chart” as a pipeline with several independent decisions:

```mermaid
flowchart LR
  A[Question and data] --> B[Model chooses an approach]
  B --> C{What crosses the boundary?}
  C -->|Python| D[Execution environment]
  C -->|Values or chart spec| E[Host renderer]
  C -->|HTML / SVG / React| F[Artifact preview]
  C -->|Workbook or semantic query| G[Native data product]
  D --> H[Image or file]
  E --> I[Interactive chart]
  F --> I
  G --> J[Editable report or workbook]
```

The output type matters. A **PNG** preserves a picture. A **chart specification** can preserve encodings and values for a host renderer. **HTML/SVG/React** may carry a custom interaction and its own code. A **workbook chart** can retain links to sheet data. A **Power BI visual** is grounded in a semantic model and report context. Those are different contracts even when the screenshot looks similar.

## A five-question reading checklist

1. **Where does computation happen?** In a product-side Python environment, a separate API sandbox, a local application, a workbook, or a semantic-model query path?
2. **What crosses into the renderer?** Pixels, bounded values, an ECharts/Vega-style specification, or executable HTML/React?
3. **What can the user change?** Styling, chart type, source data, app code, workbook objects, or only the prompt?
4. **What persists?** A download, an artifact revision, a workbook object, a report, or a transient preview?
5. **What does scale evidence measure?** Upload bytes, context size, rows processed, rows plotted, browser payload, or time and memory at a named stage?

## Evidence rules

Every article uses four labels. **Documented** means an official product or API source states the behavior. **Source inspected** means a pinned public source tree contains the named mechanism. **Observed** means a dated, described user-interface run; this edition has no authenticated consumer UI observations. **Inference** means an interpretation or recommendation, never recovered private implementation.

The provider set is an editorial comparison of prominent products, not a measured popularity ranking. The open-source set was selected using dated GitHub stars among chart-relevant chat/workflow candidates; stars are a signal of attention, not quality. Open-source source inspection describes the pinned revision only. It does not show that a hosted provider copied that project or runs the same code.

## Comparison table

| Product / project | Main documented or inspected route | Artifact that matters | Strongest evidence here | Key unknown |
|---|---|---|---|---|
| ChatGPT | Some analyses run generated Python in a stateful Jupyter environment; API Code Interpreter is a separate surface. | Interactive chart in many cases; PNG download; API files use container references. | Current Help Center and API docs. | Consumer chart library and automatic reduction policy. |
| Claude | HTML/SVG custom visuals, Python/file execution, and connected Claude Data are distinct. | SVG/HTML visual, generated file, or saved dashboard artifact. | Anthropic Help and Platform docs. | One universal renderer or large-file sampling policy. |
| Gemini | Spreadsheet charts in Gemini Apps; API code execution returns graph images; function calling can return structured arguments to an app. | Editable spreadsheet chart, inline image bytes, or caller-owned chart. | Google Help, API docs, and cookbook. | Consumer renderer and equivalent row budget across surfaces. |
| Microsoft | Excel-native editing, Python images, Copilot Chat, and Power BI report/query paths differ. | Workbook chart, image object, report visual, or dashboard tile. | Microsoft product and engineering docs. | A shared Copilot renderer or common point budget. |
| Perplexity | Computer visualizations/apps and Agent API code/files are separate. | Inline visualization, HTML app, or downloaded generated file. | Perplexity Help, changelog, and API docs. | General chart schema, reduction policy, and row guarantee. |
| Open WebUI | Vega/Vega-Lite, HTML/SVG previews, visualization-tool output, and Python image output. | Multiple chat-rendered formats. | Pinned public source. | Which path a given model chooses in a live deployment. |
| LibreChat | Artifact blocks are parsed and previewed with Sandpack. | Model-authored HTML/React/SVG artifact. | Pinned prompt and client source. | Guaranteed correctness or a universal server-side chart pipeline. |
| LobeHub | Artboard agents create files and board operations; a viewer renders board files in an iframe. | Persistent multi-file board revisions. | Pinned tool and viewer source. | A general analytics or metrics-refresh data model. |
| AnythingLLM | A chart plugin sends structured data and the chat dispatches it to a renderer. | In-chat chart with a JPEG download action. | Pinned plugin and renderer source. | Dashboard, aggregation, or large-data contract. |
| Dify | Markdown recognizes fenced `echarts` JSON and passes parsed options to a React adapter. | Inline ECharts chart. | Pinned Markdown/rendering source. | A standalone arbitrary HTML/React export path. |

## Scale: do not collapse the units

The articles distinguish these stages because the number attached to one does not answer questions about another:

| Stage | Example measurement | What it does not establish |
|---|---|---|
| Input acceptance | File bytes, file count, plan quota | Number of rows parsed or analyzed correctly |
| Model/API work | Tokens, tool calls, code retries, billed execution | Browser memory or chart mark count |
| Data processing | Rows scanned, filter/aggregate time, peak process memory | Number of observations visible in a chart |
| Artifact generation | Figure JSON and HTML bytes | Completion time in a browser |
| Browser display | Parse/render time, device, viewport, memory | Whether the underlying aggregate is analytically correct |

The broader repository comparison describes the large-data experiment protocol and keeps model/API work, data processing, and browser rendering as separate measurements. This article series does not include a provider benchmark. See the [large-data experiment plan](../20-charting-apps.md#large-data-experiment-plan) and [benchmark methodology](../19-benchmark-method.md).

## What this guide does not claim

- A visible chart reveals the private tools or source code that produced it.
- An upload-size cap is a row-count, runtime, memory, or correctness guarantee.
- A model choosing Python means every product surface uses Python.
- A chart image is equivalent to an editable chart specification or native workbook object.
- A public sample, SDK, or open-source renderer is the implementation of a proprietary consumer product.
- A local synthetic benchmark ranks providers or predicts performance on another dataset, machine, browser, plan, or concurrent workload.

## Continue reading

**Provider approaches:** [ChatGPT →](02-chatgpt.md) · [Claude →](03-claude.md) · [Gemini →](04-gemini.md) · [Microsoft Copilot →](05-microsoft-copilot.md) · [Perplexity →](06-perplexity.md)

**Open-source approaches:** [Open WebUI →](07-open-webui.md) · [LibreChat →](08-librechat.md) · [LobeHub →](09-lobehub.md) · [AnythingLLM →](10-anythingllm.md) · [Dify →](11-dify.md)

For the broader evidence index, see the [research library](../README.md). The [original comparison](../20-charting-apps.md) remains available as a compact audit trail and includes the experimental method and browser-observation protocol.

---

**Research desk · AgentViz**

Evidence checked 21 December 2026 · Public documentation and pinned source only · No private implementation access claimed
