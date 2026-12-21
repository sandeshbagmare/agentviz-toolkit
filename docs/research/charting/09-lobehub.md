---
title: "LobeHub charting: persistent visual Artboards"
description: "What LobeHub's pinned Artboard source shows about multi-file visual boards, revisions, iframe rendering, and analytics boundaries."
layout: charting-article
permalink: /charting/lobehub/
---

# LobeHub charting: persistent visual Artboards

**Artboard is a durable canvas for screens and journeys. That does not make it a data dashboard.**

Open-source project deep dive · Source checked 21 December 2026 · About 7 minutes

> The most useful question is not “does it show a chart?” but “what object is being revised, and what data contract sits behind it?”

## In a minute

- **Artboard:** a multi-file visual workspace for pages, groups, positioned boards, journey edges, choices, and checks.
- **Content:** boards can show HTML files or images; the agent instructions focus on product screens and user journeys.
- **Persistence:** app-managed revision-aware operations update board structure and files; a client watcher refreshes when revisions or file timestamps change.
- **Rendering:** board files appear in a sandboxed iframe with scripts, popups, and forms allowed; `allow-same-origin` is omitted.
- **Chart boundary:** this source path does not establish a general dataset query, aggregation, metric refresh, or analytics-dashboard model.

## Start with what an Artboard contains

At pinned LobeHub commit [`ed829178`](https://github.com/lobehub/lobehub/tree/ed829178f39eed9ea69b341985169c49c9613626), the Artboard manifest describes relative-path files and a structured board layout: pages, groups, positioned boards, edges, decision points, option rounds, and checks. A board source can refer to an HTML page or image, while a decision board can have no source. File operations include text writes and edits, deletion, image references, and copying a Canvas page. [Pinned file and board schema](https://github.com/lobehub/lobehub/blob/ed829178f39eed9ea69b341985169c49c9613626/packages/builtin-tool-artboard/src/manifest.ts#L23-L143)

The tool instructions tell the agent to lay out pages, groups, boards, and edges first, then populate files—one board at a time. Journey boards can carry acceptance checks and branch conditions. That makes the model useful for building a coherent screen sequence; it does not define a queryable business dataset or analytics metric. [Pinned Artboard system role](https://github.com/lobehub/lobehub/blob/ed829178f39eed9ea69b341985169c49c9613626/packages/builtin-tool-artboard/src/systemRole.ts#L1-L44)

## A board lifecycle, not a metric lifecycle

The manifest documents app-managed create/read/update and file-write operations. Structure updates are applied atomically and can reject a stale revision. File-only writes are serialized by Artboard ID and can update boards as their files land. The client reads the board and watches revision/file timestamps; it checks on focus and agent completion and polls every two seconds while the agent is active. [Pinned update and file-write contract](https://github.com/lobehub/lobehub/blob/ed829178f39eed9ea69b341985169c49c9613626/packages/builtin-tool-artboard/src/manifest.ts#L144-L201) · [Revision watcher](https://github.com/lobehub/lobehub/blob/ed829178f39eed9ea69b341985169c49c9613626/src/features/Artboard/data/useArtboardRevisionWatch.ts#L18-L46)

That watcher helps the canvas show files being written by an agent. It is not evidence of scheduled data refresh, a query against a warehouse, or a live binding between chart marks and changing source rows. Similarly, revision-aware writes do not by themselves establish retention duration, backups, rollback UI, or a user-facing chart version history.

## The iframe is the rendering boundary

`BoardFrame.tsx` renders board content in a lazy iframe with `sandbox="allow-scripts allow-popups allow-forms"`, a `no-referrer` policy, and no `allow-same-origin`. Its comment explains the same-origin choice: board pages are served from the app origin, and granting same-origin access could expose app cookies and storage. The manifest also says pages cannot fetch or open network connections, while allowing HTTPS images, fonts, stylesheets, and scripts. Treat that as a qualified source contract: it does not mean remote visual resources are blocked, and the cited code does not explain the enforcement mechanism for the connection restriction. [Pinned iframe](https://github.com/lobehub/lobehub/blob/ed829178f39eed9ea69b341985169c49c9613626/src/features/Artboard/Canvas/BoardFrame.tsx#L19-L30) · [Pinned resource wording](https://github.com/lobehub/lobehub/blob/ed829178f39eed9ea69b341985169c49c9613626/packages/builtin-tool-artboard/src/manifest.ts#L34-L64)

This is an iframe preview of authored board files. The cited Artboard paths do not establish a chart export/download format or a public Artboard publishing flow.

## Keep the separate React template separate

LobeHub’s pinned repository also contains a React artifact template whose default dependencies include Recharts. That proves a Recharts-capable template exists in that source tree. It does not show that Artboard pages use React, Recharts, or that template; the Artboard manifest describes its own HTML and image file contract. [Separate React template](https://github.com/lobehub/lobehub/blob/ed829178f39eed9ea69b341985169c49c9613626/packages/artifact-template/src/index.ts#L42-L60)

## What the evidence supports

| Question | Evidence-backed answer |
|---|---|
| Can it make a visual flow or product screen sequence? | The pinned tool instructions and board schema are designed for pages, boards, and journey edges. |
| Is an Artboard a persistent object? | App-managed read/write and revision-aware operations are in the inspected source. Retention duration is not established. |
| Does the revision watcher refresh chart data? | It refreshes Artboard state/file updates; no metric-query refresh contract is shown. |
| Is it a general analytics dashboard? | Not established by the inspected Artboard schema, instructions, and viewer. |
| Does Recharts power Artboard? | Not established; Recharts appears in a separate React artifact template. |

No general row, file-size, chart-point, board-count, memory, or throughput ceiling was found in these targeted sources. That is an evidence gap, not evidence of unlimited scale. This was source inspection only; no LobeHub checkout, browser execution, product account, or scale test was used.

## Evidence boundary

Claims above describe public source at the named commit. The code links do not establish the behavior of every LobeHub release or hosted deployment, and they do not expose private implementation details. A board may contain authored JavaScript or hard-coded values; that possibility is not a dataset ingestion or query contract.

**← Previous:** [LibreChat charting](08-librechat.md) · **Next →** [AnythingLLM charting](10-anythingllm.md)
