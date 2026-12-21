---
title: "AnythingLLM charting: structured data into a chat card"
description: "Trace AnythingLLM's create-chart JSON payload into the Chartable renderer, chat history, and JPEG download."
layout: charting-article
permalink: /charting/anythingllm/
---

# AnythingLLM charting: structured data into a chat card

**The agent sends chart-ready JSON. The chat UI chooses how to draw it.**

Open-source project deep dive · Source checked 21 December 2026 · About 7 minutes

> This is a compact chart contract: type, title, and rows cross from a tool into a dedicated chat renderer.

## In a minute

- **Input:** the `create-chart` tool accepts a chart type, title, and JSON dataset.
- **Handoff:** it sends `rechartVisualize` with the chart type, serialized rows, and title.
- **Rendering:** chat history dispatches that typed result to `Chartable`, which selects a Recharts/Tremor component.
- **Takeaway:** the inspected chart card can download a JPEG; it does not expose chart-data editing or source-data export controls.
- **Limits:** the cited handler shows JSON parsing but no row, byte, shape, aggregation, or sampling contract.

## The chart path in four steps

The source is pinned to AnythingLLM commit [`e08c4e9`](https://github.com/Mintplex-Labs/anything-llm/tree/e08c4e94ba8898acc8b4b42f429b448ffe6c83b1). The plugin registers `create-chart` with a chart type, title, and dataset argument. Its chart-type list includes area, bar, line, composed, scatter, pie, radar, radial bar, treemap, and funnel. Dataset documentation describes JSON rows with a `name` field and a consistent metric field, but it does not define nested row validation or a maximum dataset length. [Pinned tool schema](https://github.com/Mintplex-Labs/anything-llm/blob/e08c4e94ba8898acc8b4b42f429b448ffe6c83b1/server/utils/agents/aibitat/plugins/rechart.js#L14-L60)

The handler parses string input with `safeJsonParse` or accepts an object value. It rejects a `null` result, serializes the parsed data, and emits a `rechartVisualize` event:

```js
this.super.socket.send("rechartVisualize", {
  type,
  dataset: JSON.stringify(data),
  title,
});
```

[Pinned event emission](https://github.com/Mintplex-Labs/anything-llm/blob/e08c4e94ba8898acc8b4b42f429b448ffe6c83b1/server/utils/agents/aibitat/plugins/rechart.js#L61-L109)

The chat-history component recognizes the `rechartVisualize` type and creates a `Chartable` entry. `Chartable` parses the payload and selects a rendering branch based on chart type, passing data into Recharts or Tremor components. [Chat-history dispatch](https://github.com/Mintplex-Labs/anything-llm/blob/e08c4e94ba8898acc8b4b42f429b448ffe6c83b1/frontend/src/components/WorkspaceChat/ChatContainer/ChatHistory/index.jsx#L300-L320) · [Chart parser and renderer](https://github.com/Mintplex-Labs/anything-llm/blob/e08c4e94ba8898acc8b4b42f429b448ffe6c83b1/frontend/src/components/WorkspaceChat/ChatContainer/ChatHistory/Chartable/index.jsx#L44-L128)

The plugin sets a special stored response shape containing the type, serialized dataset, title, and optional caption. This supports a chart-history rendering route, but it is not by itself a complete statement about database retention, backup, or portability. [Pinned stored response](https://github.com/Mintplex-Labs/anything-llm/blob/e08c4e94ba8898acc8b4b42f429b448ffe6c83b1/server/utils/agents/aibitat/plugins/rechart.js#L90-L100)

## What the chart card gives the user

The inspected `Chartable` component has a JPEG download action. It captures the rendered chart and saves a generated `chart-….jpg` file. That is a static image download: the cited route does not show CSV/source-row export, editable vector output, or a portable chart specification. [Pinned JPEG capture and save](https://github.com/Mintplex-Labs/anything-llm/blob/e08c4e94ba8898acc8b4b42f429b448ffe6c83b1/frontend/src/components/WorkspaceChat/ChatContainer/ChatHistory/Chartable/index.jsx#L28-L56)

The official Chart Generation guide describes generating charts from a prompt and data, including a workspace CSV example. The cited guide does not specify that `create-chart` directly reads CSV bytes, nor does it define the exact JSON schema and scale policy of the implementation. [AnythingLLM Chart Generation](https://docs.anythingllm.com/agent/usage/chart-generation)

## JSON parsing is not data validation

The public handler’s check is narrow: it confirms the parse result is not `null`, then serializes the value. The shown code does not validate that the dataset is an array of objects, that all rows share keys, that values are finite numbers, or that the payload fits a particular byte/row cap. The renderer infers a metric key from the data shape and chart branches may expect specific fields. That makes the documented argument description useful guidance, not a full runtime schema guarantee.

This is an input robustness boundary, not a claim that a vulnerability was demonstrated. Large or malformed JSON could fail or consume resources in a browser, but the inspected path does not measure that behavior. Provider/tool validation, chat transport, application limits, and browser resources may impose other constraints that these source locations do not establish.

## Persistence is a chat payload; export is an image

The source prepares chart payload and caption as a special chat response, and the chat renderer can dispatch history items of that type. This differs from a standalone dashboard object with an independent data source and refresh lifecycle. The chart card itself does not expose controls for changing axes, aggregation, filters, palette, or chart type. Generic chat editing elsewhere does not prove a chart-specific editor.

| Artifact | What the inspected path shows |
|---|---|
| Chat item | Structured chart type/title/dataset payload with optional caption. |
| Browser view | One chart card rendered by a dedicated component. |
| Download | JPEG image generated from the rendered chart. |
| Source data/spec | No chart-specific download/edit control shown in the inspected component. |
| Dashboard | No multi-chart dashboard schema or refresh contract shown in these files. |

## Scale: keep the missing limit visible

The plugin schema and handler show no row-count, serialized-byte, series-count, aggregation, or sampling limit. No chart capacity guarantee should be inferred from the chart-type enum or from an example in the user guide. The chart UI receives the payload supplied through this path; no server-side reduction step is visible in the cited handler.

**Source inspected:** plugin schema and JSON handling, event payload, chat-history dispatch, chart rendering, and JPEG download at the pinned revision. **Documented:** the public chart-generation guide. **Not observed:** no instance, account, UI session, adversarial payload, or large-data benchmark was run. These sources do not establish private AnythingLLM behavior, chart correctness, or performance at a named scale.

**← Previous:** [LobeHub charting](09-lobehub.md) · **Next →** [Dify charting](11-dify.md)
