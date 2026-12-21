---
title: "ChatGPT charting: analysis, chart controls, and files"
description: "A detailed guide to ChatGPT Data Analysis, chart refinement, upload limits, and the separate OpenAI API Code Interpreter contract."
layout: charting-article
permalink: /charting/chatgpt/
---

# ChatGPT charting: analysis, chart controls, and files

**A practical guide to what OpenAI documents, what a chart lets you inspect, and what the public sources leave unknown.**

Provider deep dive · Evidence checked 21 December 2026 · About 6 minutes

> The useful starting point is not “Which library made this chart?” OpenAI’s public help describes a conversational analysis workflow and visible chart controls. It does not identify ChatGPT’s private chart renderer.

## In a minute

- **Documented:** for some data-analysis tasks ChatGPT writes and runs Python in a stateful Jupyter environment. It can use files made available to that session and may show pandas DataFrames as interactive tables.
- **Documented:** the chart guide lists twelve chart families. Bar, line, pie, and scatter charts are interactive in most cases; other types may be static images. Controls vary by chart and context.
- **Practical:** ask for the field, measure, grouping, chart type, filters, and missing-value treatment. Review code, values, units, and assumptions.
- **Unknown:** the consumer chart library, internal conversion path, automatic reduction method, fixed row capacity, and maximum plotted-point count.
- **Separate API contract:** Code Interpreter has its own container memory choices, inactivity expiry, and file-retrieval mechanism. Those are API facts, not ChatGPT web-app settings.

## The public workflow, from file to review

### 1. Prepare the table and the question

OpenAI’s current Data Analysis help describes attaching supported files and asking for a summary, calculation, trend, outlier review, or chart. It recommends a clean table: descriptive headers in the first row, one record per row, and few unrelated blocks, blank separators, or values trapped inside images. A connected Google Drive, OneDrive, or SharePoint source may be available when enabled. Exact file and tool availability depends on model, client, plan, account, and workspace configuration. [Data analysis with ChatGPT](https://help.openai.com/en/articles/8437071-data-analysis-with-chatgpt) · [Uploading files, audio, and videos](https://help.openai.com/en/articles/8555545-uploading-files-audio-and-videos-to-chatgpt)

On the web, a CSV can expose a preview. The documented workflow lets a user select a row, column, or cell range and ask about that selection; if selection is unavailable, the help recommends naming a column in the prompt. This visible selection behavior tells the user what they asked about. It does not disclose how the file is represented inside the service. [Extracting insights with ChatGPT data analysis](https://help.openai.com/en/articles/9213685-extracting-insights-with-chatgpt-data-analysis)

### 2. Ask for analysis and a chart

OpenAI says **some** tasks use generated Python in a stateful Jupyter notebook environment. A pandas DataFrame may appear as an interactive table, but that does not establish that every calculation uses pandas. The help also warns that a successful upload is not a guarantee of complete analysis: file size, structure, image-heavy layouts, and spreadsheet formula complexity can matter. It tells users to review code, outputs, and assumptions. [Data analysis with ChatGPT](https://help.openai.com/en/articles/8437071-data-analysis-with-chatgpt)

The chart guide lists line, bar, pie, histogram, scatter, box-and-whisker, heat map, area, radar, treemap, bubble, and waterfall. A user can leave type selection to ChatGPT or request a specific type. The documented web controls can include hover values, **Chart options → View as table**, **View as chart**, and a choice to switch between interactive and static output. The guide describes interactivity for bar, line, pie, and scatter “in most cases”; don’t present those controls as universal. [Chart guide](https://help.openai.com/en/articles/9213685-extracting-insights-with-chatgpt-data-analysis)

### 3. Refine, then save the right artifact

The conversational workflow supports follow-up requests: change the grouping or columns, use a different method or chart type, adjust labels or colors, or ask for static output. OpenAI cautions that the first method or chart choice can miss the user’s intent. Ask specifically and inspect the result. [Chart guide](https://help.openai.com/en/articles/9213685-extracting-insights-with-chatgpt-data-analysis)

The documented outputs have different meanings:

| Output/action | What the documentation supports | What it does not establish |
|---|---|---|
| **View as table / Copy table** | Inspect or copy values shown in a response, when the control is available. | A complete copy of every source row. |
| **Download as image / PNG** | Save a chart image where its chart options include the action. | An editable source chart or its original computation. |
| **Download CSV preview** | Download the original CSV from the preview when the action is present. | That the chart was computed from every row. |
| **Library / Space file** | Some uploaded or generated files can be separately saved and reused. | That file retention equals Python-session retention. |

File deletion and saved-file retention are separate. Current help describes an eligible-file checkbox in some chat-deletion flows; workspace policies also apply. Don’t promise that deleting a conversation always removes every saved copy, or infer how long analysis state persists from a file appearing in Library. [Chat and file retention](https://help.openai.com/en/articles/8983778-chat-and-file-retention-in-chatgpt) · [Using Library](https://help.openai.com/en/articles/20001052-using-library-to-manage-files-in-chatgpt)

## A request pattern that makes the chart reviewable

This is a prompting recommendation, not a special ChatGPT syntax or a guarantee that the answer will be correct:

```text
Use [file or sheet] and columns [x, measure, optional grouping].
Show [question] as a [chart type]. Aggregate [measure] by [time interval/group].
State filters, missing-value handling, exclusions, and any sampling or binning.
Show the plotted values in a table and explain the assumptions.
```

Before relying on the visual, check the axis units and grain, date parsing, filters, group totals, null handling, and whether the view summarizes or omits categories. Compare a few values with the source table. A chart looking plausible is not proof that the intended rows or measure were used.

## Keep upload size separate from analysis capacity

As checked on 21 December 2026, OpenAI’s upload guidance gives CSV files and spreadsheets an approximate **50 MB** limit depending on row size. It lists a **512 MB** cap for documents and presentations, and a two-million-token limit for text/document files that does not apply to spreadsheets. These are input-policy figures, not a row ceiling, complete-processing guarantee, RAM budget, latency target, or maximum chart-point count. [Uploading files, audio, and videos to ChatGPT](https://help.openai.com/en/articles/8555545-uploading-files-audio-and-videos-to-chatgpt)

| Surface | Documented scale fact | Do not infer |
|---|---|---|
| ChatGPT Data Analysis | About 50 MB for CSV/spreadsheets, depending on row size; some tasks use Python/Jupyter. | A fixed row count, memory budget, full-file processing, or point limit. |
| Responses API `input_file` | Separate API guide: under 50 MB per file and 50 MB combined; spreadsheet augmentation parses up to the first 1,000 rows per sheet for model context. | A ChatGPT consumer cap or the maximum data reachable by separately configured Code Interpreter. |
| API Code Interpreter | API container memory tiers of 1, 4, 16, or 64 GB; expires after 20 minutes without use. | A per-call runtime, throughput, consumer setting, or chart-point budget. |
| Files API | Generic individual upload ceiling up to 512 MB. | That this larger storage upload overrides the smaller API `input_file` request limit. |

The API distinctions above come from the [File inputs guide](https://developers.openai.com/api/docs/guides/file-inputs), [Code Interpreter guide](https://developers.openai.com/api/docs/guides/tools-code-interpreter), and [Files API reference](https://developers.openai.com/api/reference/resources/files/methods/create). They are useful for developers and must not be substituted for the ChatGPT app’s contract.

## What the public evidence does—and does not—show

| Publicly documented | Not established by those sources |
|---|---|
| Some analyses use Python/Jupyter; charts can be interactive or static; users can refine and inspect results. | A universal frontend library, table virtualization framework, or private helper names. |
| The API Code Interpreter runs Python in a documented sandbox/container and returns file references. | That ChatGPT Data Analysis uses the same runtime, RAM tiers, timeout, or artifact route. |
| OpenAI warns that uploads may be incompletely analyzed and asks users to review results. | That every accepted file’s every row was processed or that the output is numerically correct. |
| A public OpenAI engineering Cookbook contains an API example using Matplotlib. | That Matplotlib powers ChatGPT charts, or that an API image is converted to the consumer interactive chart. |

The current ChatGPT Help Center pages do not name the consumer renderer. No first-party, pinned GitHub implementation inspected in this research proves how ChatGPT’s private UI draws a chart. A screenshot or downloaded PNG cannot fill that gap. The correct wording is **“OpenAI documents…”**, followed by the specific public behavior.

## How this compares with AgentViz

AgentViz adopts the useful idea of making data analysis inspectable, but implements a different local contract: register a dataset, expose a bounded profile, validate a chart request, run allowlisted DuckDB queries, render a bounded result in Plotly, and save HTML plus JSON with counts and reduction disclosures. This is a project design from the [implementation contract](../../CONTRACT.md), not a description of ChatGPT.

The repository's large-data experiment is a local synthetic benchmark, not an OpenAI comparison. It measured query/chart work and artifacts, not browser rendering. See the [large-data experiment plan](../20-charting-apps.md#large-data-experiment-plan) and [benchmark methodology](../19-benchmark-method.md).

## Sources and evidence scope

- OpenAI Help: [Data analysis with ChatGPT](https://help.openai.com/en/articles/8437071-data-analysis-with-chatgpt).
- OpenAI Help: [Extracting insights with ChatGPT data analysis](https://help.openai.com/en/articles/9213685-extracting-insights-with-chatgpt-data-analysis).
- OpenAI Help: [Uploading files, audio, and videos to ChatGPT](https://help.openai.com/en/articles/8555545-uploading-files-audio-and-videos-to-chatgpt).
- OpenAI Help: [Chat and file retention](https://help.openai.com/en/articles/8983778-chat-and-file-retention-in-chatgpt) and [Using Library](https://help.openai.com/en/articles/20001052-using-library-to-manage-files-in-chatgpt).
- OpenAI API: [File inputs](https://developers.openai.com/api/docs/guides/file-inputs), [Code Interpreter](https://developers.openai.com/api/docs/guides/tools-code-interpreter), and [Files API](https://developers.openai.com/api/reference/resources/files/methods/create).
- Historical context only: [May 2024 data-analysis improvements](https://openai.com/index/improvements-to-data-analysis-in-chatgpt/). It is not a current availability matrix.

**No logged-in product observation or API run is included.** Help and API pages are living sources; recheck limits and availability before using them as operational guidance.

**← Previous:** [Series guide](index.md) · **Next →** [Claude charting](03-claude.md)
