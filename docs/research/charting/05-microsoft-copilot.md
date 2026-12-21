---
title: "Microsoft Copilot charting: Excel, Python, and Power BI"
description: "A detailed comparison of Copilot Chat charts, editable Excel charts, Python image objects, Power BI report visuals, and dashboard tiles."
layout: charting-article
permalink: /charting/microsoft-copilot/
---

# Microsoft Copilot charting: Excel, Python, and Power BI

**The word “chart” covers several artifacts. The data relationship tells you which one you have.**

Provider deep dive · Evidence checked 21 December 2026 · About 8 minutes

> In Microsoft’s product family, a chart may be an editable workbook object, a plotted image, a chart response in Copilot Chat, or a visual grounded in a Power BI semantic model. Those are different contracts.

## In a minute

- **Copilot Chat:** current Microsoft help documents asking for a chart from a referenced workbook, but does not specify the returned file format, renderer, editability, or export path.
- **Copilot in Excel:** its editing path can create native, editable workbook charts and PivotTables linked to data. Chat-only and plan modes have different behavior.
- **Python in Excel:** Matplotlib/seaborn plots can appear as image objects. An image in a sheet is not a native Excel chart with editable data series.
- **Power BI:** report visuals use report/semantic-model context. A dashboard is a separate service artifact assembled from tiles.
- **Scale:** Excel grid, Python-in-Excel calculation, Copilot, semantic-model capacity, and Power BI visual-point limits measure different things.

## Five surfaces, one familiar request

| Surface | “Show revenue by region” can produce… | Data relationship |
|---|---|---|
| Microsoft 365 Copilot Chat | A chart response to a prompt referencing a workbook | Output format and workbook linkage are not specified by the cited Chat guide. |
| Copilot in Excel, edit path | A native Excel chart or PivotTable | Chart remains editable and linked to workbook data, per current Excel help. |
| Python in Excel | A Matplotlib/seaborn plot | Image object produced from workbook values/Power Query through `xl()` and a Python cell. |
| Power BI Copilot report experience | A visual in a report or data-question result | Grounded in a Power BI report/semantic model, with experience-specific behavior. |
| Power BI dashboard | A pinned visual or live report-page tile | Separate one-page Power BI service canvas; not synonymous with a report page. |

Microsoft documents these surfaces separately. Their shared brand name does not establish one chart backend or common renderer. [Copilot Chat content creation](https://support.microsoft.com/en-us/microsoft-365-copilot/create-content-using-microsoft-365-copilot-chat) · [Copilot in Excel](https://support.microsoft.com/en-us/excel/copilot/get-started-with-copilot-in-excel) · [Python plots](https://support.microsoft.com/en-us/excel/python/create-plots-and-charts-with-python-in-excel) · [Copilot in Power BI](https://learn.microsoft.com/en-us/power-bi/create-reports/copilot-integration)

## 1. Copilot Chat: chart creation is documented; packaging is not

Microsoft’s current Copilot Chat content guide lists charts among the things users can create and gives a prompt example that references an `.xlsx` file. The page says file reference through `/` requires a Copilot subscription. That supports the limited claim that Copilot Chat can be asked to create chart content from a referenced workbook. It does not describe whether the response is an image, HTML visualization, native Excel chart, or another object. It also does not specify a chart-specific edit-in-place or export workflow. [Create content using Microsoft Copilot Chat](https://support.microsoft.com/en-us/microsoft-365-copilot/create-content-using-microsoft-365-copilot-chat)

This is a useful case where the visible word is broader than the evidence. Do not infer a workbook chart just because the user referenced a workbook; do not transfer Excel Copilot or Analyst behavior to every Copilot Chat answer.

## 2. Copilot in Excel: the workbook owns the chart

Excel Copilot’s documented editing path works with built-in workbook features such as charts, PivotTables, and formulas. Microsoft describes created charts as editable and linked to source data. Users can ask for charts or PivotTables and refine the result with another prompt. [Get started with Copilot in Excel](https://support.microsoft.com/en-us/excel/copilot/get-started-with-copilot-in-excel) · [Visualize your data with Copilot in Excel](https://support.microsoft.com/en-us/excel/copilot/visualize-your-data-with-copilot-in-excel)

The current getting-started guide distinguishes **edit**, **plan**, and **chat-only** modes. Edit mode can act on the workbook; plan mode presents a plan; chat-only can analyze without changing workbook content. So “Copilot in Excel made a chart” needs its mode and artifact context if editability matters. Availability, platform support, and rollouts can vary by license, tenant, and client.

Microsoft’s Excel engineering account describes an agent loop around workbook context, planning, execution, and reflection. Its JavaScript/Excel API details refer to the article’s testing environment; they should not be stated as a universal production-runtime disclosure. [Building Agent Mode in Excel](https://techcommunity.microsoft.com/blog/excelblog/building-agent-mode-in-excel/4457320)

### A pinned open-source chart project is adjacent evidence—not Copilot source

Microsoft’s public [`flint-chart`](https://github.com/microsoft/flint-chart/commit/9d795c4aa9eb05796b392ae4af8fbdc12b072788) project describes a semantics-driven chart compiler that can emit several chart formats, including native Excel chart artifacts. Its pinned Office.js code generator prepares worksheet data and adds a chart: [Excel generator source, exact lines](https://github.com/microsoft/flint-chart/blob/9d795c4aa9eb05796b392ae4af8fbdc12b072788/packages/flint-js/src/excel/codegen.ts#L58-L94).

```ts
const dataRange = sheet.getRange(...);
dataRange.values = values;
const chart = sheet.charts.add(...);
```

That is a public charting project’s Office.js code generation, not Copilot in Excel implementation evidence. It illustrates that an application can deliberately target a native workbook chart artifact.

## 3. Python in Excel: the output is a plot image

Python in Excel is a separate execution feature. Python cells read workbook values or Power Query data through `xl()` and return results through `=PY()`. Microsoft’s documented plotting examples use Matplotlib and seaborn and return image objects that can be displayed over or inside cells. The chart is an image object; it is not a native Excel chart with editable series and source links. [Create plots and charts with Python in Excel](https://support.microsoft.com/en-us/excel/python/create-plots-and-charts-with-python-in-excel)

Its security boundary also belongs specifically to Python in Excel. Microsoft describes an isolated cloud container without network, device, or user-token access; Python does not directly access workbook charts, PivotTables, macros, or formulas as objects. Data is provided through supported workbook references. Do not transfer these rules to every Copilot or Analyst execution environment. [Data security and Python in Excel](https://support.microsoft.com/en-us/excel/python/data-security-and-python-in-excel)

Direct-answer workflows and refreshable Python cells are also separate. Microsoft’s direct-answer guidance describes static tables or images that can be inserted, and a distinct advanced-analysis path that can open a sheet with refreshable Python cells. Feature migration and tenant rollout mean this entry point should not be promised universally. [Get direct answers to your data analysis questions](https://support.microsoft.com/en-us/excel/get-direct-answers-to-your-data-analysis-questions)

### A public Microsoft sample, scoped to its actual source

The Microsoft `cat-agent-skills` repository includes a public chart-builder submission. At pinned commit [`245ea745b771fce2da3e6816b2c75459706f2957`](https://github.com/microsoft/cat-agent-skills/commit/245ea745b771fce2da3e6816b2c75459706f2957), its Python toolkit documents loading a file and saving a Matplotlib chart as PNG. [Pinned implementation, charting lines](https://github.com/microsoft/cat-agent-skills/blob/245ea745b771fce2da3e6816b2c75459706f2957/submissions/chart-builder/scripts/charts.py#L137-L166)

```python
from charts import bar
bar("sales.csv", x="region", y="revenue", out="revenue.png",
    title="Revenue by region")
```

This is a repository submission’s tool, not proof of Copilot Chat’s renderer, Python-in-Excel’s internals, or a universal Microsoft chart path. The [public `python-in-excel` README](https://github.com/microsoft/python-in-excel/blob/e9628989e22b8920d5b0ece286d57cec550364d2/README.md#L1-L7) corroborates that plots can be returned to a worksheet, but that repository tree does not provide a runnable chart implementation.

## 4. Power BI: report visual and dashboard tile are different

Power BI Copilot’s report and semantic-model experiences use Power BI model/report context. Depending on the named experience, the documented result may be a report visual, page, summary, table, or DAX-related result. The pages describe different grounding and post-processing; do not merge them into one Python workflow. [Copilot integration overview](https://learn.microsoft.com/en-us/power-bi/create-reports/copilot-integration) · [Create and edit reports with Copilot](https://learn.microsoft.com/en-us/power-bi/create-reports/copilot-create-reports) · [Use Copilot with semantic models](https://learn.microsoft.com/en-us/power-bi/create-reports/copilot-semantic-models)

The current Fabric IQ report-viewing guide describes analysis steps, generated DAX and query results, and visual/table/DAX display choices. Its support and availability conditions are surface-specific; it applies to the documented report-viewing scenario, not every Power BI editing flow. [Ask data questions with Copilot and Fabric IQ](https://learn.microsoft.com/en-us/power-bi/create-reports/copilot-ask-data-question)

A **Power BI dashboard** is a separate service artifact: a single-page canvas assembled from tiles. A tile may be pinned from a report visual or be a live report-page tile. It is not the same thing as a Copilot-created report page, and the dashboard guide does not establish that Copilot creates dashboards or tiles. [Intro to dashboards](https://learn.microsoft.com/en-us/power-bi/create-reports/service-dashboards) · [Create a dashboard from a report](https://learn.microsoft.com/en-us/power-bi/create-reports/service-dashboard-create) · [Pin a live report page](https://learn.microsoft.com/en-us/power-bi/create-reports/service-dashboard-pin-live-tile-from-report)

## Scale: a row limit in one product does not answer another question

| Scope | Current public evidence checked 21 Dec 2026 | Interpretation boundary |
|---|---|---|
| Excel worksheet | Up to 1,048,576 rows × 16,384 columns per worksheet; Excel chart points are limited by available memory. | Grid dimensions are not Copilot context or chart payload size. Chart points have no fixed number in that specification. |
| Python in Excel | Up to 100 MB of data per calculation; calculation timeout is adjustable. | Not workbook byte size, Python heap/RAM, or row capacity. |
| Microsoft 365 Copilot | License/workload-specific access and fair-use limits. | No universal Copilot Chat/Excel token, row, serialized chart, or point budget found. |
| Power BI semantic model | Pro/shared capacity, Premium/Fabric capacity and large-model settings have their own compressed-model limits. | Model bytes/capacity are not source rows or rendered points. |
| Power BI visual | Visual-specific point reduction; examples include common 3,500-point cases, custom visuals up to 30,000 requested points, scatter up to 10,000, and 150,000 rows for R/Python visuals. | Describes named Power BI visual contracts, not universal Copilot output or source rows processed. |

Sources: [Excel specifications](https://support.microsoft.com/en-us/excel/excel-specifications-and-limits), [Python in Excel troubleshooting](https://support.microsoft.com/en-us/excel/python/troubleshoot-python-in-excel-errors), [Python availability](https://support.microsoft.com/en-us/excel/python/python-in-excel-availability), [Copilot overview](https://learn.microsoft.com/en-us/copilot/plan/copilot-overview), [Power BI service license limits](https://learn.microsoft.com/en-us/power-bi/fundamentals/service-features-license-type), [large semantic models](https://learn.microsoft.com/en-us/fabric/enterprise/powerbi/service-premium-large-models), and [data points by visual type](https://learn.microsoft.com/en-us/power-bi/visuals/power-bi-data-points). These are surface-specific values, not a Microsoft-wide 10M-row guarantee.

## Route picker: what should the user keep?

- Need an **editable chart linked to workbook data**? Use the documented Copilot in Excel edit/chart path and verify the workbook object.
- Need a **Python plot**? Python in Excel can return an image object; it will not gain native chart-series behavior just by living in a sheet.
- Need a **Copilot Chat response**? Chat help documents chart creation from a workbook reference, but check the actual result format and linkage; the cited docs do not define them.
- Need a **visual grounded in business definitions and model measures**? Use a suitable Power BI report/semantic-model experience and verify its prerequisites and result.
- Need a **one-page canvas of tiles**? That is a Power BI dashboard, a distinct service destination from a report.

## What this evidence does not establish

Public sources reviewed here do not establish one Microsoft chart renderer/library shared across Copilot, Excel, Python in Excel, and Power BI. They do not give a universal Copilot chart payload or source-row guarantee. The `flint-chart` project and `cat-agent-skills` example are public code, not evidence of private product implementation. No signed-in Microsoft tenant, workbook, or Power BI session was tested.

## Sources and evidence scope

- Microsoft Support: [Copilot Chat content](https://support.microsoft.com/en-us/microsoft-365-copilot/create-content-using-microsoft-365-copilot-chat), [Copilot in Excel](https://support.microsoft.com/en-us/excel/copilot/get-started-with-copilot-in-excel), [Excel chart creation](https://support.microsoft.com/en-us/excel/copilot/visualize-your-data-with-copilot-in-excel), [direct answers](https://support.microsoft.com/en-us/excel/get-direct-answers-to-your-data-analysis-questions), [Python security](https://support.microsoft.com/en-us/excel/python/data-security-and-python-in-excel), and [Python plotting](https://support.microsoft.com/en-us/excel/python/create-plots-and-charts-with-python-in-excel).
- Microsoft Learn: [Power BI Copilot integration](https://learn.microsoft.com/en-us/power-bi/create-reports/copilot-integration), [create/edit reports](https://learn.microsoft.com/en-us/power-bi/create-reports/copilot-create-reports), [semantic models](https://learn.microsoft.com/en-us/power-bi/create-reports/copilot-semantic-models), [Fabric IQ questions](https://learn.microsoft.com/en-us/power-bi/create-reports/copilot-ask-data-question), [dashboards](https://learn.microsoft.com/en-us/power-bi/create-reports/service-dashboards), [visual data points](https://learn.microsoft.com/en-us/power-bi/visuals/power-bi-data-points).
- Pinned public GitHub examples: [Microsoft `flint-chart` Excel code generator](https://github.com/microsoft/flint-chart/blob/9d795c4aa9eb05796b392ae4af8fbdc12b072788/packages/flint-js/src/excel/codegen.ts#L58-L94), [Microsoft chart-builder submission](https://github.com/microsoft/cat-agent-skills/blob/245ea745b771fce2da3e6816b2c75459706f2957/submissions/chart-builder/scripts/charts.py#L137-L166), and [Python in Excel README](https://github.com/microsoft/python-in-excel/blob/e9628989e22b8920d5b0ece286d57cec550364d2/README.md#L1-L7). Each illustrates only its named public project.

**← Previous:** [Gemini charting](04-gemini.md) · **Next →** [Perplexity charting](06-perplexity.md)
