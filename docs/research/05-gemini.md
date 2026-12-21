# Gemini: data analysis, code execution, and chart output

Research date and source access date: **2026-11-26**. Scope: public Google documentation, help pages, and Google-maintained samples. No signed-in product session, paid API call, or private implementation was inspected.

**Evidence labels:** **Documented** means a supported paraphrase of a cited primary source; **Inference** is our interpretation; **Unknown** means the reviewed public sources do not establish the claim. These labels are not measurements of model reliability.

## Keep the product surfaces separate

### Consumer Gemini Apps

**Documented:** Google describes attaching spreadsheets and other files for answers and insights. In the Gemini **web app**, users can request a chart from attached spreadsheets, zoom into it, and edit details such as chart type and labels. The help page requires sign-in; it lists up to 10 attachments per prompt, subject to availability, and a 100 MB limit for supported non-video files. It also describes rolling analysis limits and warns that large inputs can cause missing details or connections. These are product limits, not guarantees that every row is processed correctly. [G1]

**Unknown:** That page does not name the consumer chart renderer, describe a chart-specification schema, identify an underlying plotting library, or establish export to interactive HTML, Plotly JSON, SVG, or a particular editable chart format. A zoom/edit UI alone does not identify its implementation. Do not describe Gemini Apps charts as necessarily implemented with Matplotlib, Plotly, or Google Charts. [G1]

### Gemini Developer API and AI Studio

**Documented:** The code-execution tool lets the model generate and execute Python, then use execution results iteratively. The current guide describes CSV/text input and Matplotlib graph output as inline response images. Inputs may be inline or use the Files API; outputs are inline. It documents a 30-second runtime, up to five code regenerations following errors, and an input-size boundary determined by the model context window. [G2]

**Documented:** A Google Developers article dated March 6, 2025 describes enabling code execution in AI Studio or the API and demonstrates iterative analysis and Matplotlib chart changes. This is a historical illustration of that developer capability, not proof of the consumer app's internal chart stack or today's model coverage. [G3]

### Vertex AI / Google Cloud

**Documented:** The requested Vertex AI documentation URL redirected, on the access date, to a Google Cloud page titled *Code execution* under **Gemini Enterprise Agent Platform**. It distinguishes backend code execution in an isolated environment from function calling, where the application runs its own requested functions. It describes Matplotlib graph output and file input as inline bytes, says file-URI I/O is unsupported for this tool, sets a 30-second timeout, and documents network isolation and ephemeral execution without cross-turn/session file persistence. [G4]

**Inference:** The guides describe different tool-input transports. Follow the selected backend's current instructions; neither statement establishes file-URI support across every Gemini surface. [G2, G4]

## Publicly documented libraries

**Documented, selected examples rather than an exhaustive inventory:** Firebase's code-execution reference provides separate backend library lists. The Developer API list includes `numpy`, `pandas`, `scipy`, `matplotlib`, `seaborn`, `scikit-learn`, and `openpyxl`. Its Cloud/Agent Platform list includes Altair, NumPy, Pandas, Matplotlib, Seaborn, and Statsmodels. Google says users cannot install their own libraries in these environments. For the Developer API it explicitly restricts supported graph rendering to **Matplotlib**. Consult the linked lists for the remainder; package availability and output support are distinct claims. [G5]

**Unknown:** The reviewed lists do not establish installed package versions, resource quotas such as RAM, or a contract for Plotly/Altair HTML artifact delivery. Altair's presence in a Cloud library list is not sufficient evidence that its interactive output is returned by the built-in code-execution tool. [G5]

## What the observable artifacts establish

**Documented:** The `generateContent` reference separates model text, `executableCode`, `codeExecutionResult`, and inline media bytes. Code execution results carry an outcome; successful execution can include stdout, while failure or timeout can include diagnostic or partial output. This is inspectable API structure, not access to hidden model reasoning. [G6]

**Documented:** The Google-maintained code-execution notebook iterates response parts, displays executable code and execution output, and displays `inline_data.data` as a PNG image. It gives a concrete example of client-side handling for graph image bytes. The notebook was inspected, not executed in this research. [G7]

**Documentation caveat:** Both guides restrict other artifacts such as media files while explicitly describing graph output. Conservatively, graph images are documented; arbitrary downloadable artifacts or interactive bundles are **not established**. Do not turn that wording into a blanket prohibition on images. [G2, G4]

**Inference:** An application can save returned graph bytes as a local image and separately retain execution text, but that local file is an application-created artifact. The bytes alone do not establish an editable chart model, point-level hover data, preserved source rows, or an offline interactive chart.

## Limits of this research and implications for AgentViz

- **Unknown:** The reviewed sources do not establish a 10-million-row performance guarantee, a universal row limit, whether a consumer chart samples or aggregates, or its full supported chart-type inventory. Upload bytes and context length are not equivalent to dataset row capacity.
- **Unknown:** No live-account or API experiment was run. Rendering quality, numerical accuracy, exact timing, quota enforcement, and current account-specific availability remain unmeasured.
- **Inference / design choice:** For AgentViz's local DuckDB/Plotly design, use a model's validated chart request as input to an application-owned tool. Keep aggregation, row bounds, chart rendering, and artifact persistence explicit and testable. This follows the repository contract; it is not a claim to reconstruct Gemini internals.
- **Inference / documentation wording:** A supportable comparison is: "Developer tools document Python execution and Matplotlib image output; Gemini Apps separately documents spreadsheet charts with zooming and editing." [G1, G2]

## Primary-source register

All links accessed **2026-11-26**. URLs below are exact; redirect destinations are recorded rather than silently relabeled.

| ID | Source and exact URL | Use / boundary |
| --- | --- | --- |
| G1 | [Gemini Apps Help: Attach & analyze files](https://support.google.com/gemini/answer/14903178?hl=en) | Consumer chart UI, attachments, and large-input caveats. |
| G2 | [Gemini API: Code execution](https://ai.google.dev/gemini-api/docs/code-execution) -> [observed destination](https://aistudio.google.com/docs/code-execution) | Developer execution, file/graph I/O, runtime/retries, artifact wording. |
| G3 | [Google Developers Blog: Gemini 2.0 Deep Dive: Code Execution](https://developers.googleblog.com/gemini-20-deep-dive-code-execution/) | Dated March 6, 2025; historical AI Studio/API examples. |
| G4 | [Requested Vertex AI code-execution guide](https://cloud.google.com/vertex-ai/generative-ai/docs/multimodal/code-execution) -> [observed Cloud destination](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/tools/code-execution) | Backend isolation, tool I/O, execution limits. The destination reported last updated November 24, 2026. |
| G5 | [Firebase AI Logic: Code execution](https://firebase.google.com/docs/ai-logic/code-execution) | Separate backend library lists and graph-rendering restriction. |
| G6 | [Gemini API: Generating content reference](https://ai.google.dev/api/generate-content) -> [observed destination](https://aistudio.google.com/api-reference/generate-content) | `Content`/`Part`, inline bytes, generated code, execution outcomes. This section concerns `generateContent`, not every API's response shape. |
| G7 | [Google Gemini cookbook: Code_Execution.ipynb](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Code_Execution.ipynb), [inspected raw notebook](https://raw.githubusercontent.com/google-gemini/cookbook/main/quickstarts/Code_Execution.ipynb) | Google-maintained public sample; mutable main-branch example, not a frozen reproducibility artifact. |

No third-party mirror, proxy, or unofficial blog is used as substantive evidence.
