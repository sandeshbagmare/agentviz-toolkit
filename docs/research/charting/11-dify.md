---
title: "Dify charting: ECharts options inside Markdown"
description: "How Dify's pinned Markdown renderer parses an echarts fence as JSON and how that differs from workflow code execution."
layout: charting-article
permalink: /charting/dify/
---

# Dify charting: ECharts options inside Markdown

**A fenced block carries a JSON option object to the browser chart component.**

Open-source project deep dive · Source checked 21 December 2026 · About 7 minutes

> In this Dify path, the code fence is presentation content. The inspected frontend does not execute the block as JavaScript.

## In a minute

- **Trigger:** the Markdown code fence is labeled `echarts`.
- **Parse:** the frontend waits for complete-looking content, calls `JSON.parse`, and accepts a non-null object/array as the option.
- **Render:** a React adapter passes the option to `echarts-for-react`, using a 350px-high canvas chart container.
- **Separate system:** workflow Code nodes execute through a configured sandbox path; that is not the Markdown chart renderer.
- **Limits:** the inspected chart component has no explicit point cap, aggregation, sampling, or chart export control.

## From Markdown to browser chart

The source is pinned to Dify commit [`94a84cd`](https://github.com/langgenius/dify/tree/94a84cd49933da8e2ba31e0d8a79e4a2055e2fe4). The Markdown wrapper maps fenced `code` elements to Dify’s custom `CodeBlock`. That component detects the language and takes the chart route only when it is `echarts`. [Markdown component mapping](https://github.com/langgenius/dify/blob/94a84cd49933da8e2ba31e0d8a79e4a2055e2fe4/web/app/components/base/markdown/streamdown-wrapper.tsx#L235-L240) · [Language dispatch and JSON parser](https://github.com/langgenius/dify/blob/94a84cd49933da8e2ba31e0d8a79e4a2055e2fe4/web/app/components/base/markdown-blocks/code-block.tsx#L175-L242)

The parser uses completeness heuristics while content streams, then uses `JSON.parse` as the syntax check. It rejects null/non-object values and stores the parsed value as an ECharts option. This is not a complete ECharts schema-validation pass. The code comment says JSON is required to avoid executing arbitrary code on this route; do not expand that into a claim that all option behavior or all external resources are safe.

On success, the component renders `ReactEcharts` with the parsed option, a canvas renderer, and a full-width container set to 350px high. It also passes theme and resize handling. This establishes a concrete frontend implementation at the pinned revision, not its performance or correctness for every browser and option. [Pinned ECharts rendering branch](https://github.com/langgenius/dify/blob/94a84cd49933da8e2ba31e0d8a79e4a2055e2fe4/web/app/components/base/markdown-blocks/code-block.tsx#L357-L460)

## A representative JSON option

This illustrates the shape a JSON parser can pass to ECharts. It is not a captured Dify response or a guarantee about a model prompt:

````markdown
```echarts
{
  "title": { "text": "Quarterly orders" },
  "tooltip": { "trigger": "axis" },
  "xAxis": { "type": "category", "data": ["Q1", "Q2", "Q3", "Q4"] },
  "yAxis": { "type": "value", "name": "Orders" },
  "series": [{ "name": "Orders", "type": "bar", "data": [120, 158, 141, 196] }]
}
```
````

The frontend passes the parsed object to ECharts. It does not show a Dify-owned typed chart schema, automatic binding to an uploaded table, or a server-side data aggregation contract. Ordinary JSON also cannot encode JavaScript callback functions such as a formatter callback.

## Workflow code is another route

Dify’s workflow code executor transforms declared Python/JavaScript or supported template code, sends work to a configured sandbox endpoint, and maps returned stdout into workflow values. Official Code-node documentation describes inputs and outputs for that workflow feature. [Pinned executor](https://github.com/langgenius/dify/blob/94a84cd49933da8e2ba31e0d8a79e4a2055e2fe4/api/core/helper/code_executor/code_executor.py#L54-L156) · [Code node documentation](https://docs.dify.ai/en/use-dify/nodes/code) · [Answer node documentation](https://docs.dify.ai/en/cloud/use-dify/nodes/answer)

These are distinct contracts:

| Chat presentation path | Workflow execution path |
|---|---|
| Markdown text contains an `echarts` fence. | A workflow Code node receives declared variables/code. |
| Browser parses JSON options. | Configured sandbox executes supported code. |
| `echarts-for-react` renders the option. | Executor returns stdout/values to workflow nodes. |
| No automatic link to a Code node is shown in the cited renderer. | No automatic ECharts rendering is shown in the cited executor. |

An application may connect data computation and a chat answer, but the cited source files do not establish that workflow stdout is automatically converted into the ECharts block or that the Code node paints this chart.

## Editing, saving, and export boundaries

The inspected code-block toolbar copies the fenced source text. The successful ECharts branch does not show a chart-specific image download, SVG export, standalone HTML artifact, or point-and-click option editor. The chart-rendering files show React state for the response content and parsed option, not an independent chart record or source-data refresh contract. This is a narrow finding about the inspected component; it does not prove no other Dify surface offers exports or persistence features. [Pinned chart toolbar and render](https://github.com/langgenius/dify/blob/94a84cd49933da8e2ba31e0d8a79e4a2055e2fe4/web/app/components/base/markdown-blocks/code-block.tsx#L427-L545) · [Chat message API](https://docs.dify.ai/en/api-reference/chat-messages/send-chat-message)

The Markdown wrapper has its own HTML sanitize/harden pipeline. That pipeline handles Markdown HTML; it is not evidence that each ECharts option field is sanitized or semantically validated. The separate Code executor request sets `enable_network: True` at the pinned revision. That is an executor request setting, not a statement about the ECharts block or proof of sandbox isolation. [Markdown wrapper sanitize/harden path](https://github.com/langgenius/dify/blob/94a84cd49933da8e2ba31e0d8a79e4a2055e2fe4/web/app/components/base/markdown/streamdown-wrapper.tsx#L32-L151) · [Executor request](https://github.com/langgenius/dify/blob/94a84cd49933da8e2ba31e0d8a79e4a2055e2fe4/api/core/helper/code_executor/code_executor.py#L54-L126)

## Scale: a 350px chart is not a point budget

The inspected `echarts` component declares no explicit byte, row, series, or point-count cap. It does not show pagination, server-side reduction, automatic sampling, or calls to ECharts’ incremental `appendData`. ECharts documents large-series capabilities for some configurations; those are library features and do not establish that Dify uses them or can carry millions of values through upstream workflow, response, and browser paths.

Cloud and self-hosted Code-node docs list different output constraints. Those limits apply to the documented workflow output types and configurations; neither translates into a universal chart-point maximum. No Dify end-to-end large-data benchmark was run. [Cloud Code nodes](https://docs.dify.ai/en/cloud/use-dify/nodes/code) · [Self-hosted Code nodes](https://docs.dify.ai/en/self-host/use-dify/nodes/code) · [ECharts features](https://echarts.apache.org/en/feature.html)

## Evidence boundary

**Source inspected:** one public repository revision for Markdown wiring, parser, ECharts adapter, and workflow executor. **Documented:** current Dify Code/Answer guides and API message reference. **Not observed:** no Dify Cloud account, local instance, sandbox run, browser session, export test, or scale benchmark. The sources do not establish private hosted behavior, every response route, full ECharts option validation, or a general row/performance guarantee.

**← Previous:** [AnythingLLM charting](10-anythingllm.md) · **Back to guide ↑** [How AI assistants make charts](index.md)
