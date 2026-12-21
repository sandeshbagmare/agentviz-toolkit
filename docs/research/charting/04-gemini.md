---
title: "Gemini charting: Apps, Sheets Canvas, and API"
description: "A detailed comparison of Gemini Apps charts, editable Sheets charts, Sheets Canvas, Gemini API code execution, and function calling."
layout: charting-article
permalink: /charting/gemini/
---

# Gemini charting: Apps, Sheets Canvas, and API

**Three ways to connect Gemini to a chart—and why the returned artifact changes the promise.**

Provider deep dive · Evidence checked 21 December 2026 · About 7 minutes

> A chart in Gemini chat, a native chart in Google Sheets, a Canvas dashboard, and an API function call can all start with “make me a chart.” They do not leave the user with the same thing.

## In a minute

- **Gemini Apps:** Google documents charts from response data and charts from attached spreadsheets, including zoom and edits to chart type or labels. The cited consumer help does not name a renderer or chart export format.
- **Gemini in Sheets:** a separate documented workflow can insert a fully editable chart with its own data tab. The chart does not follow the original range, except for the documented BigQuery Connected Sheets case.
- **Sheets Canvas:** prompt-built interactive layouts/apps over spreadsheet data, with editing and sharing controls. Publishing sends underlying data to the browser; combined source tabs over one million cells are unsupported.
- **Gemini API:** code execution can return inline Matplotlib graph images; function calling returns arguments for a developer-defined function whose rendering the application owns.
- **Unknown:** a universal Gemini chart renderer, row budget, browser point ceiling, or comparable 10M-row guarantee.

## Choose by the thing you need after the chart appears

| If you need… | Start with… | The public evidence says… |
|---|---|---|
| A chart as part of a conversational answer | Gemini Apps | Web app can chart attached spreadsheets and lets users zoom/edit some chart details; general Apps help also demonstrates a chart from response data. |
| A chart stored with a spreadsheet | Gemini in Google Sheets | Preview, copy, inspect analysis steps, export to Docs, or insert an editable chart with underlying data in a new tab. |
| A small interactive data app or dashboard | Sheets Canvas | Prompt-created and revised Canvas connected to Sheets data, with sharing/publishing behavior of its own. |
| Python analysis and a graph image | Gemini API code execution | Generated Python runs in the API tool; graph output is returned as inline image data. |
| Your own validated and rendered chart operation | Gemini API function calling | Gemini supplies structured arguments; your application executes the function and owns the renderer. |

These are documented surfaces, not a reconstruction of Google’s shared backend. [Gemini Apps file analysis](https://support.google.com/gemini/answer/14903178?hl=en) · [Gemini in Sheets](https://support.google.com/docs/answer/14356410?hl=en) · [Sheets Canvas](https://support.google.com/docs/answer/17035851?hl=en) · [API code execution](https://ai.google.dev/gemini-api/docs/code-execution) · [API function calling](https://ai.google.dev/gemini-api/docs/function-calling#chart)

## Path 1: Gemini Apps makes a chart in a conversation

The Gemini web app help says users can attach a spreadsheet and ask Gemini to chart it. The chart can be zoomed, and its chart type and labels can be edited before updating. General Gemini Apps help also includes a request for a chart from data already present in a response. The product documentation establishes that these user-facing actions exist on the named surface; it does not identify a JavaScript library, chart schema, or private renderer. [Attach & analyze files](https://support.google.com/gemini/answer/14903178?hl=en) · [Use Gemini Apps](https://support.google.com/gemini/answer/13275745?hl=en)

**Prompting example (editorial, not a Google guarantee):**

```text
Using the attached monthly sales spreadsheet, chart revenue by month.
Label the units, identify missing months, and tell me what the chart summarizes.
```

After generation, check the input range, date grain, units, missing values, and aggregation. The cited Gemini Apps help does not establish that a chart response exports as HTML, SVG, Plotly JSON, or a native workbook object. Do not attribute Matplotlib, Plotly, or Google Charts to this consumer path without direct evidence.

The file help describes up to ten supported attachments per prompt and up to 100 MB for a supported non-video file, subject to availability, and warns large inputs may lead to missed details or connections. Context length and rolling usage limits are plan/account-sensitive. These are not row counts and do not guarantee every cell was considered. [Gemini Apps file limits and caveats](https://support.google.com/gemini/answer/14903178?hl=en) · [Account limits and availability](https://support.google.com/gemini/answer/16275805?hl=en)

## Path 2: Gemini in Sheets inserts a native chart

This path is easy to confuse with Gemini Apps, but it is a separate workflow inside Google Sheets. The documented sequence can include prompting Gemini, previewing or copying the result, checking analysis steps, exporting to Docs, or inserting the chart into the spreadsheet. Insertion creates a new tab with the chart’s underlying data; the resulting chart is fully editable. It does not follow changes to the original source range. Google documents an exception for BigQuery Connected Sheets, where the chart remains connected and updates on refresh. [Collaborate with Gemini in Google Sheets](https://support.google.com/docs/answer/14356410?hl=en)

Once a chart is a native Sheets object, standard Sheets chart behavior applies. Google documents chart download as SVG, PNG, or PDF, along with publishing/embedding options. Those exports are evidence about the inserted Sheets chart, not the standalone chart displayed in Gemini Apps chat. [Save or publish a chart](https://support.google.com/docs/answer/1047436?hl=en)

This difference matters for provenance. “Editable” here means the object is a Sheets chart with its own underlying data tab. It does not mean it necessarily remains linked to the exact original range that prompted Gemini.

## Path 3: Sheets Canvas builds an interactive layout or app

Canvas is more than one chart. Google describes it as a way to create interactive visual layouts and no-code web apps from spreadsheet data, including dashboards, heat maps, and custom visualizations. Users can prompt for changes and inspect the underlying data. For editors, the Canvas interface can read and write spreadsheet data. Sharing and publishing controls are distinct from a single chart response. [Create a Sheets canvas](https://support.google.com/docs/answer/17035851?hl=en)

There are two important boundaries to make visible before sharing:

- **Source-size condition:** Canvas is unavailable when combined source-tab data exceeds one million cells. This is a Canvas-specific eligibility condition—not a Gemini Apps cap, API row limit, or general browser capacity guarantee.
- **Browser data access:** Google says underlying data is sent directly to the browser, where viewers may be able to access it. Review sharing and data sensitivity before publishing.

The reviewed Canvas guide does not establish source-code download, a standalone HTML package, or the same rendering stack as the Gemini Apps chart. Eligibility can also depend on plan, account type, experiment/rollout, and administrator settings.

## Path 4: Gemini API code execution returns graph images

Google’s developer API documentation describes iterative Python generation and execution. For the documented CSV/text file input path, Gemini can create a graph and return it as an inline image; the guide specifically says only Matplotlib is supported for graph rendering. The image can be displayed by a client or saved by that client, but it is not automatically an editable chart model or a self-contained interactive HTML artifact. [Gemini API Code Execution](https://ai.google.dev/gemini-api/docs/code-execution)

The guide gives a maximum 30-second environment runtime, up to five code regenerations after errors, and input bounded by the selected model’s context window. Package lists and graph-output support are different claims: a library appearing in an environment inventory does not mean its HTML/interactive output is returned as a supported chart artifact.

Google’s cookbook contains a concrete pinned developer example. At commit [`4236ed1d47fba0f47971193eeaf76c24cf31543e`](https://github.com/google-gemini/cookbook/commit/4236ed1d47fba0f47971193eeaf76c24cf31543e), the notebook imports Matplotlib, creates a scatter plot, labels it, and saves/displays a PNG. [Pinned `Code_Execution.ipynb` plotting section](https://github.com/google-gemini/cookbook/blob/4236ed1d47fba0f47971193eeaf76c24cf31543e/quickstarts/Code_Execution.ipynb#L618-L668)

This source is a Google-maintained developer example. It is not Gemini Apps code and does not reveal how consumer charts are drawn.

## Path 5: function calling returns arguments; the app renders

Google’s “Create Chart” function-calling example defines a developer-supplied `create_bar_chart` function with a title, labels, and numeric values. Gemini can return the function name and structured arguments. The API’s contract is a handoff: the application implements and executes the function. It chooses validation, data processing, renderer, interaction, persistence, and export. The function call itself is not a chart image. [Gemini API function calling: Create Chart](https://ai.google.dev/gemini-api/docs/function-calling#chart)

Conceptually, the flow is:

```text
question → model returns function name + arguments
         → application validates arguments
         → application computes and renders
         → application stores or returns its chosen artifact
```

The schema is application-authored. The chart example does not promise a particular renderer, output format, data scale, or correctness guarantee.

## Scale notes: input, execution, and display are separate

| Surface | Dated public limit/evidence | What it does not mean |
|---|---|---|
| Gemini Apps files | Up to 10 supported attachments per prompt; up to 100 MB per supported non-video file, subject to availability | A spreadsheet row ceiling or guarantee of complete analysis. |
| Sheets Canvas | Combined source tabs over 1 million cells are not supported | A general Gemini or API cap, or a promise about browser memory. |
| Gemini API code execution | Up to 30 seconds; up to five code regenerations after errors; file input bounded by model context | A universal input row count, throughput, or browser point budget. |
| Gemini API function calling | Example defines chart arguments but no point/row ceiling | A built-in renderer or execution resource policy. |
| Browser rendering | No general point, memory, or payload guarantee found in reviewed sources | Nothing about how many source rows a backend processed. |

Token windows, file bytes, sheet cells, rows read, and points rendered are not interchangeable units. The sources reviewed do not document comparable 10-million-row performance across Gemini surfaces.

## What the evidence establishes—and what remains unknown

**Documented:** Gemini Apps can show and edit a chart from an attached spreadsheet; Gemini in Sheets can insert an editable chart with its own underlying data; Canvas can create and revise spreadsheet-linked interactive layouts/apps; API code execution can return inline Matplotlib graph images; function calling can return structured arguments for caller-owned code.

**Not established:** one shared renderer, one common chart schema, a universal row limit, chart-point budget, consumer chart export contract, full-table correctness, or a 10M-row performance guarantee. No signed-in Gemini or Sheets Canvas session and no Gemini API call was run for this research. Google docs and availability change; this is a dated documentation snapshot, not a product reliability test.

## Sources and evidence scope

- Google Help: [Gemini Apps file analysis](https://support.google.com/gemini/answer/14903178?hl=en), [Use Gemini Apps](https://support.google.com/gemini/answer/13275745?hl=en), [Gemini Apps limits](https://support.google.com/gemini/answer/16275805?hl=en).
- Google Sheets Help: [Gemini in Sheets](https://support.google.com/docs/answer/14356410?hl=en), [Create a Sheets canvas](https://support.google.com/docs/answer/17035851?hl=en), [Save or publish a chart](https://support.google.com/docs/answer/1047436?hl=en).
- Gemini API: [Code execution](https://ai.google.dev/gemini-api/docs/code-execution), [Files API](https://ai.google.dev/gemini-api/docs/files), and [Function calling chart example](https://ai.google.dev/gemini-api/docs/function-calling#chart).
- Pinned code: [Google Gemini cookbook Code Execution notebook at `4236ed1`](https://github.com/google-gemini/cookbook/blob/4236ed1d47fba0f47971193eeaf76c24cf31543e/quickstarts/Code_Execution.ipynb#L618-L668).

**← Previous:** [Claude charting](03-claude.md) · **Next →** [Microsoft Copilot charting](05-microsoft-copilot.md)
