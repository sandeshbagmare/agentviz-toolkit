---
title: "Open WebUI charting: four routes from answer to visual"
description: "A source-level guide to Open WebUI Vega, HTML and SVG previews, visualization tools, and Python image output."
layout: charting-article
permalink: /charting/open-webui/
---

# Open WebUI charting: four routes from answer to visual

**One chat can host four different chart paths. Follow the input to learn what the picture means.**

Open-source project deep dive · Source checked 21 December 2026 · About 8 minutes

> “A chart appeared in Open WebUI” does not tell you whether the browser rendered a Vega specification, previewed authored HTML, ran an isolated visualization tool, or displayed a Python image.

## In a minute

- **Vega / Vega-Lite:** a code fence carries a JSON specification; the frontend compiles/renders it to SVG.
- **HTML / SVG preview:** authored content opens through a preview route, with HTML in an iframe and SVG sanitized before host insertion.
- **`render_visualization`:** a tool validates a short HTML fragment and returns `accepted`; a separate client iframe then renders it when embeds are enabled.
- **Python:** code execution can return PNG image output. That is an image result, not a shared interactive chart model.
- **Scale:** the visualization tool’s 256 KiB source limit is not a point budget; the inspected paths publish no general row or chart-point guarantee.

## First identify the route

| Route | What crosses the boundary? | Who draws the result? | What the source supports |
|---|---|---|---|
| Vega / Vega-Lite fence | JSON chart specification | Open WebUI frontend’s Vega stack; output is SVG | Specification-to-SVG rendering and SVG view controls. |
| HTML / SVG preview | Model-authored markup | HTML iframe or SVG viewer | Preview, source copy/download, and optional save of HTML as an artifact. |
| `render_visualization` tool | HTML/SVG/CSS/JavaScript fragment | Separate client iframe/runtime after validation | Accepted status followed by a gated embed. |
| Python / code interpreter | Executed code and its outputs | Python engine computes; chat UI displays image output | In the inspected handling, PNG data URLs become image files/URLs. |

The inspected public source is pinned to Open WebUI commit [`8f8ff29`](https://github.com/open-webui/open-webui/tree/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4). These statements describe that repository revision. They do not say which path a connected model will choose, what it will generate, or how a hosted deployment is configured.

## 1. A Vega block is a specification, not executable JavaScript

When a completed code block is labeled `vega` or `vega-lite`, `CodeBlock.svelte` calls `renderVegaVisualization`. The utility parses the JSON, compiles Vega-Lite when appropriate, and uses Vega to create SVG. The component displays that result through `SvgPanZoom`. The Vega loader rejects external data loads and filters generated image references; the SVG display sanitizes the resulting markup before inserting it into the page. [Pinned dispatch](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/src/lib/components/chat/Messages/CodeBlock.svelte#L414-L424) · [Pinned parser/compiler/renderer](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/src/lib/utils/index.ts#L1014-L1070) · [SVG viewer](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/src/lib/components/common/SVGPanZoom.svelte#L1-L65)

This is a host-client specification route. It does not prove that the model can produce a valid specification, that all source data is represented, or that a Vega fence is backed by an Open WebUI dataset query. The source shows a chart renderer, not a general ingestion or aggregation contract.

## 2. HTML and SVG previews have their own controls

`ContentRenderer.svelte` recognizes completed HTML/SVG fences and can open a preview when content, settings, and viewport conditions allow. `Preview.svelte` displays HTML with an iframe `srcdoc`; SVG uses the SVG viewer. The HTML iframe’s scripts, downloads, and forms settings default to enabled in this component, while same-origin defaults to disabled. Users and administrators can change settings, including an additional iframe CSP. The HTML route is sandboxed preview, not inert text. [Fence detection](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/src/lib/components/chat/Messages/ContentRenderer.svelte#L146-L181) · [Preview controls and sandbox](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/src/lib/components/chat/Preview.svelte#L116-L250)

For this Preview route, the source has copy and download controls and can save selected HTML as an Artifact when that capability is available. Those actions should not be transferred automatically to the separate visualization-tool route. The SVG route has sanitizer hooks that filter active content and external resource references; the exact behavior remains tied to this implementation and its configuration. [SVG sanitation](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/src/lib/utils/index.ts#L2381-L2550)

## 3. The visualization tool has a two-stage handoff

The backend `render_visualization(title, html, libraries)` validates the title, nonempty HTML, UTF-8 source size, and optional library declaration. It allows up to **256 KiB of input HTML** and recognizes an optional Chart.js library declaration. On success it returns `accepted`; that response is not the rendered chart. The client component then checks the accepted result and whether embeds are enabled before creating its iframe/runtime. [Validator](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/backend/open_webui/tools/visualizations.py#L8-L71) · [Client iframe flow](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/src/lib/components/chat/Messages/VisualizationToolCall.svelte#L36-L309)

Read it as **validate → accepted → context/settings gate → iframe initialization → rendered content**. Validation is not a server-side render, and `accepted` does not establish chart correctness. The isolated frame has its own CSP and runtime sanitation behavior. Its permissions and controls are not the Preview toolbar’s controls. The tool path also has a bounded parent-message bridge that asks the user to confirm a follow-up request. [Frame CSP](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/src/lib/utils/visualizations/frame.ts#L1-L33) · [Runtime filtering](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/src/lib/utils/visualizations/runtime.ts#L112-L164)

## 4. Python output can be a picture

Open WebUI exposes code execution paths that can use configured Jupyter or a Pyodide worker. The inspected handling extracts PNG data URLs and displays them as image files; middleware also converts code-interpreter image output into image URLs. That is a useful chart result, but a PNG does not carry an editable chart specification or source rows. Different execution engines have different storage and file behavior. [Python UI handling](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/src/lib/components/chat/Messages/CodeBlock.svelte#L252-L367) · [Code interpreter image conversion](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/backend/open_webui/utils/middleware.py#L6967-L6998)

Official Code Execution & Artifacts documentation describes the available engines and the HTML/SVG Preview workflow, including copy/download and Save to Artifact for that preview. It also documents Pyodide file persistence as a configurable behavior. These product docs describe current guidance, while source links above remain tied to the cited commit. [Code Execution & Artifacts](https://docs.openwebui.com/features/chat/code-execution) · [Artifacts](https://docs.openwebui.com/features/artifacts) · [Chat files and export](https://docs.openwebui.com/features/chat/files-import-export)

## A practical artifact checklist

Before relying on a result, ask:

1. Is it a specification rendered by the host, authored HTML/SVG, a tool iframe, or an image?
2. Where did the data come from, and did the relevant rows or aggregation actually reach the result?
3. Does the visible control download source, rendered pixels, a saved artifact, or underlying data?
4. Does the deployment enable the model tool, code execution engine, and preview settings used by this route?

No cited path establishes a common chart data model, automatic aggregation policy, sampling policy, chart-point cap, or large-dataset performance guarantee. The 256 KiB input limit applies to the visualization tool’s HTML source and says nothing about rendered points. Pyodide documentation warns that large or CPU-heavy work can hit browser memory limits, but the reviewed material does not set a universal row threshold.

## Evidence boundary

**Source inspected:** route dispatch, parser/renderer ownership, iframe and image handling at the pinned commit. **Documented:** current Open WebUI product guides for execution and artifacts. **Not observed:** no signed-in UI run or benchmark was performed. **Inference not supported:** private hosted behavior, correctness for a specific model, shared chart pipeline across the four routes, or a universal scale guarantee.

**← Previous:** [Perplexity charting](06-perplexity.md) · **Next →** [LibreChat charting](08-librechat.md)
