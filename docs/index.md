# AgentViz research and chart toolkit

AgentViz is a local-first toolkit for bounded interactive charts from tabular data. The model proposes a validated chart request; DuckDB reads and reduces the data; Plotly renders the bounded result as an interactive chart and standalone HTML. The current implementation contract is in [docs/CONTRACT.md](CONTRACT.md).

## Provider and app research

[Read the 11-page AI charting field guide](research/charting/index.md), with separate deep dives into ChatGPT, Claude, Gemini, Microsoft Copilot, Perplexity, Open WebUI, LibreChat, LobeHub, AnythingLLM, and Dify.

Start with [how AI chat products create charts and dashboard-like views](research/20-charting-apps.md). It compares ChatGPT, Claude, Gemini, Microsoft Copilot, and Perplexity, then traces chart and artifact rendering through five popular open-source repositories with commit-pinned source links.

[Browse the complete provider and rendering research](research/README.md), including OpenAI, Anthropic, Google, Microsoft, Perplexity, xAI, Mistral, and Qwen, plus Plotly, DuckDB, Vega-Lite, Datashader, reduction methods, formats, and security boundaries.

## Large-data method

The comparisons keep model calls, local data processing, and browser rendering as separate measurements. The [experiment plan](research/20-charting-apps.md#large-data-experiment-plan) defines fixed synthetic datasets at 1K through 10M rows, correctness checks, payload and memory measurements, and output-size limits. The local engine has a recorded [10M-row run](research/20-charting-apps.md#local-agentviz-result-2026-12-21). Provider API measurements are pending because no provider key was configured in this environment.

## Evidence limits

Each claim is labeled as documented behavior, inspected public source, a direct UI observation, or inference. A visible chart cannot reveal a private renderer. PNG, SVG, HTML, React, native spreadsheet charts, and BI dashboard tiles are different artifact types. The project does not claim a comparable 10M-row result across hosted providers.

## Local toolkit

The [main README](https://github.com/sandeshbagmare/agentviz-toolkit/blob/main/README.md) explains installation, local chart generation, the CLI, and integrations. The tool can run without a paid model API key; a provider is optional when an application chooses to use a hosted LLM.

## Contributing and source links

Research citations link to official documentation or exact, commit-pinned source files. Open-source project code is linked instead of copied into this repository. Review each upstream license before reusing code. The site is static and contains no sign-in, API key, or user data.
