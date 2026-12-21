---
title: "LibreChat charting: artifacts, React, and Sandpack"
description: "How LibreChat's pinned artifact path parses model-authored HTML, React, and SVG, and what its previews and downloads mean."
layout: charting-article
permalink: /charting/librechat/
---

# LibreChat charting: artifacts, React, and Sandpack

**The chart is authored content inside a broader artifact workflow.**

Open-source project deep dive · Source checked 21 December 2026 · About 7 minutes

> A React chart can appear in LibreChat without a dedicated chart-data engine: the model can author a component, the client can parse the artifact block, and Sandpack can preview it.

## In a minute

- **Creation:** the pinned prompt instructs models to emit complete HTML, React, SVG, Markdown, or Mermaid artifacts.
- **Charting:** Recharts is an allowed React dependency in the prompt and preview setup; the cited route does not require every artifact to be a chart.
- **Rendering:** LibreChat parses completed artifact directives, selects a type-specific template, then mounts a Sandpack preview.
- **Editing and download:** generated artifact edits can be saved into conversation messages; tool-produced file previews and downloads follow a separate path.
- **Limits:** no general chart-row or point budget is published in the reviewed sources; preview byte thresholds are not chart capacity guarantees.

## The path from directive to preview

The examined LibreChat source is pinned to commit [`f445c04`](https://github.com/LibreChat-AI/LibreChat/tree/f445c04b73675af84b80c66b4fa9c62a919620a8). The prompt asks the model for an artifact directive containing an identifier, type, title, and complete body. For React, it asks for a default-exported component and permits a bounded set of package imports including Recharts. These are model instructions, not a guarantee that a response will contain a chart or valid code. [Pinned artifact prompt](https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/packages/api/src/prompts/artifacts/index.ts#L7-L40)

```text
:::artifact{identifier="revenue-chart" type="application/vnd.react" title="Revenue by month"}
complete content
:::
```

The client parser tracks the directive and waits until the artifact content is complete enough to register. It creates a typed artifact object from the body; it does not inspect chart semantics, verify data values, or turn rows into a chart specification. [Pinned parser and artifact object](https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/client/src/components/Artifacts/Artifact.tsx#L79-L188)

Then preview setup depends on the declared type. HTML uses Sandpack’s static template, React uses the `react-ts` template, and SVG is placed in `index.svg` and wrapped in an HTML shell for static preview. `ArtifactPreview` supplies files, dependencies, and options to Sandpack and mounts `SandpackPreview`. This is a code/content preview path. [Type templates and artifact files](https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/client/src/utils/artifacts.ts#L1-L139) · [Sandpack provider and preview](https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/client/src/components/Artifacts/ArtifactPreview.tsx#L14-L63)

## What “chart support” means here

The prompt and client setup make it possible for a model-authored React artifact to import Recharts, or for the model to author a chart directly in HTML/SVG. The application’s cited path receives content and previews it. It does not show a typed chart-data schema, dataset query, aggregation engine, sampling policy, or a chart-to-source lineage contract.

| Claim | Supported by these sources? |
|---|---|
| The prompt permits React artifacts and Recharts imports. | Yes, at the pinned revision. |
| Every model response produces a valid chart. | No. Prompt instructions do not guarantee model output. |
| LibreChat validates the chart’s statistical meaning. | Not shown in the inspected artifact path. |
| Recharts is a universal server-side chart renderer. | No. It is an allowed dependency in a client artifact preview route. |
| The artifact is automatically bound to a user’s source dataset. | Not established. |

Tool-produced attachments are another route. The client classifies files by extension, recognized basename, and MIME, and only some extracted text becomes HTML/React/Mermaid previews. This does not mean any code file is automatically treated as a chart artifact, and a CSV preview bucket does not establish an automatic chart. [Pinned attachment classifier](https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/client/src/utils/artifacts.ts#L1060-L1255)

## Preview is not the same thing as persistence or export

The artifact panel supports preview, edit, and download. A generated artifact edit can be saved back into the conversation message with revision checks; shared-conversation artifacts are read-only. That is message-backed artifact content, not a versioned chart dataset or reproducible analysis record. [Pinned edit flow](https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/client/src/components/Artifacts/ArtifactCodeEditor.tsx#L301-L405) · [Pinned API update handler](https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/packages/api/src/artifacts/edit.ts#L73-L120) · [Artifact tabs](https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/client/src/components/Artifacts/SandboxArtifactTabs.tsx#L58-L90)

Downloads vary by origin and edit state. An unedited file-backed artifact can download the original attachment; edited or preview-only content can download as a browser-created text file. A `.preview` filename can identify extracted/cached content rather than an original binary. Do not describe every download as a packaged interactive app or an export of the rendered chart. [Pinned file metadata](https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/client/src/utils/artifacts.ts#L1240-L1310) · [Download hook](https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/client/src/hooks/Artifacts/useArtifactDownload.ts#L77-L125)

Official LibreChat artifact guidance describes the panel’s preview/edit/download actions and version menu. Code Interpreter documentation states a default **2 MiB inline-preview cutoff**; larger outputs may remain download-only. Pinned source comments also describe text extraction truncation after **512 KB** for some file-backed previews. These are preview/extraction behaviors, not general upload limits, model context, chart row limits, or downloadable-file ceilings. [Artifacts guide](https://www.librechat.ai/docs/features/artifacts) · [Code Interpreter guide](https://www.librechat.ai/docs/features/code_interpreter)

## What can and cannot be inferred about the preview runtime

LibreChat configures Sandpack with artifact files, dependencies, and template-specific options. The pinned call site disables Sandpack’s “open in CodeSandbox” and refresh controls. The call site alone does not establish the effective iframe sandbox flags, browser origin, network reachability, CSP, or resource limits. Prompt requests for self-contained HTML and cdnjs scripts are guidance; the application’s preview setup also configures external resources such as Tailwind. Avoid describing this as an offline or fully blocked runtime based on the reviewed files. [Preview options](https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/client/src/components/Artifacts/ArtifactPreview.tsx#L28-L64) · [Artifact runtime config](https://github.com/LibreChat-AI/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/client/src/utils/artifacts.ts#L32-L88)

## Scale and evidence boundary

No reviewed source or product page sets a general maximum number of chart points, rows, series, or rendered marks. The 2 MiB inline preview cutoff and 512 KB text extraction behavior apply to their named preview routes; neither provides evidence about analysis completeness or browser capacity. Operator-configured Code Interpreter memory, CPU, network, and upload settings are separate from the chart artifact preview.

**Source inspected:** one pinned public revision’s prompt, parser, template selection, Sandpack preview, editor, attachment classification, and download path. **Documented:** current LibreChat artifact and Code Interpreter guides. **Not observed:** no hosted UI run, model generation, large-file test, or iframe-runtime inspection was performed. These sources do not establish private hosted behavior, chart correctness, or a universal chart export contract.

**← Previous:** [Open WebUI charting](07-open-webui.md) · **Next →** [LobeHub charting](09-lobehub.md)
