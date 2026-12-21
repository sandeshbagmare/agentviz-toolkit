# Alibaba Qwen: public chart and code-execution evidence

Research and source access date: **2026-11-26**. Scope: official Qwen/Alibaba documentation and the official QwenLM GitHub organization. This is a public-source review, not an authenticated Qwen Chat test or access to a private implementation.

## Findings by product surface

| Surface | What the evidence establishes | Boundary |
| --- | --- | --- |
| Hosted Qwen Chat | Qwen's January 25, 2026 Qwen3-Max-Thinking announcement says the model can select built-in Search, Memory, and Code Interpreter during conversations at `chat.qwen.ai`. It describes executing code for computational reasoning. | A product capability statement, not a package inventory, chart-renderer specification, or service-level capacity guarantee. [S1] |
| Open-source Qwen-Agent | The README describes a tool-using framework with Code Interpreter and says it serves as a backend for Qwen Chat. | The statement connects the projects; it does not establish that hosted Qwen Chat runs the exact public commit, Docker configuration, or dependencies below. [S2] |
| Alibaba Cloud Model Studio | Public docs describe model-level Code Interpreter, an Assistant API interpreter, and an official plugin. | Keep each API/plugin's restrictions attached to that surface; do not transfer them to Qwen Chat or to a locally deployed Qwen-Agent. [S7-S9] |

## Inspectable open-source chart path

Repository source was checked at commit **`31a4d36d123688581a9e9744427272b33ce940e0`**, whose GitHub API commit timestamp is **2026-03-04T08:13:57Z**. This pins the source evidence; it is not a hosted deployment version. [S10]

The `code_interpreter` tool accepts Python source in a `code` argument. Its inspected implementation requires Docker, launches an IPython kernel with inline Matplotlib, and connects through `jupyter_client.BlockingKernelClient`. Kernel state is reused for the same tool instance/process. Its execution loop collects text, errors, and `image/png` output; PNGs become files and Markdown image references. This is a demonstrable static-image delivery path, not evidence that every Qwen chart is an editable browser chart. [S3]

The kernel initializer imports **Matplotlib/pyplot, NumPy, pandas, Seaborn, and SymPy**, calls `sns.set_theme()`, and configures an Alibaba font. It disables Python `input()` and supplies an alarm-based timeout helper. [S4]

The corresponding Dockerfile starts from **`python:3.12.12-slim`** and installs requests, ipykernel, jupyter_client, Matplotlib, NumPy, pandas, Pillow, Seaborn, SymPy, and openpyxl. These are declared build dependencies, mostly without version pins; they are not a tested package manifest for Qwen Chat. [S5]

An official Qwen3 example combines MCP fetch/time services with `code_interpreter` in an `Assistant`. Its suggested task extracts GitHub repository information and asks for a bar chart of stars. That demonstrates intended orchestration of retrieval and chart generation, not measured chart correctness. [S6]

### Execution restrictions and cautions in that source

The interpreter's default call timeout is 30 seconds. The Docker command bind-mounts its work directory and publishes kernel ports; the inspected command does not set a network-off flag, memory limit, CPU limit, or read-only filesystem flag. Treat these as observations about this reference configuration, not a complete sandbox-security assessment. The word "sandbox" alone is not a guarantee of production isolation. [S3]

The README separately warns that its **Python Executor** for Qwen2.5-Math is unsandboxed and intended for local testing, not production. Do not conflate that executor with `code_interpreter`. [S2]

## Hosted Alibaba Cloud capabilities and restrictions

### Model-level Code Interpreter

The Model Studio model-level guide describes a Python sandbox with an iterative generate/execute/integrate loop. Responses API requests enable `{"type":"code_interpreter"}` and expose `code_interpreter_call` output; Chat Completions and DashScope use `enable_code_interpreter`. The documented Chat Completions/DashScope examples require thinking mode and streaming. Chat Completions does not return executed code; Responses or DashScope can expose it. The guide says Code Interpreter and Function Calling cannot be enabled together in one request, and multiple inferences may contribute to the reported token usage. Model/region eligibility is a changing allowlist: consult that guide when integrating. It does not establish the libraries or file pipeline used by Qwen Chat. [S7]

### Assistant API interpreter

The separate Assistant API guide describes Python generation, execution, error-driven retries, and retrieval of code/results through run steps. It explicitly names **Matplotlib** and examples of line, scatter, and heatmap output. Its FAQ says Python only; no external file reads/writes, external package installation, or external network; limited compute/time; and no direct data-file processing, recommending text input instead. No numeric RAM, execution-duration, or row-count limit is supplied there. The feature examples mention JSON/CSV/Excel transformations, so those examples must not be read as overriding the explicit file-processing FAQ. [S8]

### Official Python Code Interpreter plugin

The plugin catalog explicitly lists data analysis and visualization, **pandas, Matplotlib, Seaborn, SciPy, SymPy, Pillow, `jupyter_client`, and `ipykernel`** among available dependencies. It also says the plugin cannot access external networks or accept uploaded local files. This is a documented plugin inventory, not a universal inventory for Qwen products. [S9]

## Other public agent interfaces

Qwen-Agent's tool guide supports named tools, configured tool dictionaries, and `BaseTool` instances through an agent's `function_list`; custom tools declare parameters and implement `call`. Agent tool results are converted to strings for model consumption. This is a suitable reference for exposing a small visualization tool returning artifact metadata. [S11]

The MCP guide demonstrates filesystem, memory, and SQLite services, starts configured services as subprocesses, and warns that MCP services may not be sandboxed. MCP makes tools available; it does not itself prove safe SQL, bounded result sizes, or chart rendering. [S12]

The separate **Qwen Code** product documents an experimental Artifact tool for self-contained interactive HTML, with no external CSS/JS references and a 16 MB single-page limit. That June 25, 2026 announcement describes local browser artifacts, not Qwen Chat's chart frontend. [S13]

## Unknowns and implications for AgentViz

- **Not established for hosted Qwen Chat by the reviewed sources:** exact Python/library versions, JavaScript chart renderer, whether a particular chart uses Python or generated web code, current upload/type limits, package-install policy, isolation topology, data retention, or per-session resources.
- **Not demonstrated:** an official 10-million-row chart benchmark, a general out-of-core aggregation engine, automatic sampling/aggregation disclosure, a maximum plotted-point contract, or universal file support. No inference from model context length to dataset-processing capacity is justified.
- **Design recommendation, not a Qwen implementation claim:** retain AgentViz's validated chart specification, allowlisted DuckDB queries, bounded Plotly results, and explicit counts/strategy. Qwen's public examples support tool orchestration and artifact feedback as useful patterns; they do not require executing arbitrary model-generated Python.

## Official sources

All accessed **2026-11-26**. GitHub source links are pinned where applicable. Living documentation can change. S1 was readable through the official page's indexed text; its direct JavaScript page yielded no readable body in the research browser.

- **S1:** [Qwen: Pushing Qwen3-Max-Thinking Beyond its Limits](https://qwen.ai/blog?id=qwen3-max-thinking), published 2026-01-25; Introduction and Adaptive Tool-Use Capabilities.
- **S2:** [Qwen-Agent README](https://github.com/QwenLM/Qwen-Agent/blob/31a4d36d123688581a9e9744427272b33ce940e0/README.md); introduction and September 18, 2024 Python Executor warning.
- **S3:** [Qwen-Agent `code_interpreter.py`](https://github.com/QwenLM/Qwen-Agent/blob/31a4d36d123688581a9e9744427272b33ce940e0/qwen_agent/tools/code_interpreter.py); tool schema, `call`, `_start_kernel`, `_execute_code`, `_serve_image`.
- **S4:** [Kernel initialization](https://github.com/QwenLM/Qwen-Agent/blob/31a4d36d123688581a9e9744427272b33ce940e0/qwen_agent/tools/resource/code_interpreter_init_kernel.py).
- **S5:** [Interpreter Dockerfile](https://github.com/QwenLM/Qwen-Agent/blob/31a4d36d123688581a9e9744427272b33ce940e0/qwen_agent/tools/resource/code_interpreter_image.dockerfile).
- **S6:** [Official `assistant_qwen3.py` example](https://github.com/QwenLM/Qwen-Agent/blob/31a4d36d123688581a9e9744427272b33ce940e0/examples/assistant_qwen3.py); tool list and chart suggestion.
- **S7:** [Alibaba Cloud: Code Interpreter in the Qwen API](https://help.aliyun.com/en/model-studio/qwen-code-interpreter); How to use, Scope, Notes.
- **S8:** [Alibaba Cloud: Assistant API Code Interpreter](https://help.aliyun.com/en/model-studio/code-interpreter); workflow, examples, FAQ.
- **S9:** [Alibaba Cloud: Official and third-party plugins](https://help.aliyun.com/en/model-studio/plugins); Python Code Interpreter dependency list and restrictions.
- **S10:** [GitHub commit](https://github.com/QwenLM/Qwen-Agent/commit/31a4d36d123688581a9e9744427272b33ce940e0) and [official repository commit API](https://api.github.com/repos/QwenLM/Qwen-Agent/commits/main); resolved during research.
- **S11:** [Qwen-Agent: Tool Introduction](https://qwenlm.github.io/Qwen-Agent/en/guide/core_moduls/tool/), page last updated 2026-03-04.
- **S12:** [Qwen-Agent: MCP](https://qwenlm.github.io/Qwen-Agent/en/guide/core_moduls/mcp/), page last updated 2026-03-04; configuration and security notes.
- **S13:** [Qwen Code weekly update: Artifact tool](https://qwenlm.github.io/qwen-code-docs/en/blog/updates/weekly-update-2026-06-25/), published 2026-06-25.

Validation: source and document inspection only. No Qwen service calls, interpreter execution, security penetration testing, benchmark, or dependency installation was performed.
