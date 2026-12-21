# OpenAI: documented data analysis and chart production

Research date and source access date: **2026-11-26**.

This report covers public documentation for ChatGPT data analysis, API Code Interpreter, and an official engineering example. These are separate surfaces. A documented API capability is not evidence of ChatGPT's private backend. No authenticated product testing, private implementation inspection, or login bypass was performed.

## Primary sources

All links below were opened on 2026-11-26. Help and API pages are living documents; publication dates identify historical articles only.

| ID | Official source | Publication date / evidence location |
| --- | --- | --- |
| S1 | [Data analysis with ChatGPT](https://help.openai.com/en/articles/8437071-data-analysis-with-chatgpt) | Living help article; Analyzing data, Using charts, Constraints, FAQ. |
| S2 | [Improvements to data analysis in ChatGPT](https://openai.com/index/improvements-to-data-analysis-in-chatgpt/) | 2024-05-16; workflow, interactive tables, chart customization. |
| S3 | [File Uploads FAQ](https://help.openai.com/en/articles/8555545-file-uploads-faq) | Living help article; file-size and usage limits. |
| S4 | [Code Interpreter API guide](https://developers.openai.com/api/docs/guides/tools-code-interpreter) | Living API guide; Containers, Expiration, Work with files, Dealing with citations. |
| S5 | [Image Evals for Image Generation and Editing Use Cases](https://developers.openai.com/cookbook/examples/multimodal/image_evals) | 2026-01-29; official Cookbook engineering example; Case 4 response trace includes Matplotlib. |
| S6 | [ChatGPT plugins](https://openai.com/index/chatgpt-plugins/) | 2023-03-23; historical interpreter and safety descriptions; page explicitly marks the launch post outdated. |
| S7 | [Chat and file retention in ChatGPT](https://help.openai.com/en/articles/8983778-chat-and-file-retention-in-chatgpt) | Living help article; files saved to Library or Space, project files, workspace retention. |

## Documented ChatGPT behavior

The following are product statements, not a reconstructed implementation:

| Topic | Short supporting paraphrase | Evidence |
| --- | --- | --- |
| Python execution | Some analyses run generated Python in a stateful Jupyter notebook environment, using files available to that session. | [S1](https://help.openai.com/en/articles/8437071-data-analysis-with-chatgpt), Analyzing data. |
| pandas | pandas DataFrames can appear as interactive tables. This does not establish that every calculation uses pandas. | [S1](https://help.openai.com/en/articles/8437071-data-analysis-with-chatgpt), Analyzing data. |
| Charts | Interactive bar, line, pie, and scatter charts support hover values and a table view. Other types may be images; a view-switch button is conditional. | [S1](https://help.openai.com/en/articles/8437071-data-analysis-with-chatgpt), Using charts. |
| Network boundary | The data-analysis Python environment cannot perform external web requests or API calls. This statement concerns that environment. | [S1](https://help.openai.com/en/articles/8437071-data-analysis-with-chatgpt), Constraints. |
| Reliability | Users should review code, outputs, and assumptions. Successful upload does not ensure complete analysis; size, layout, images, and formula complexity can interfere. | [S1](https://help.openai.com/en/articles/8437071-data-analysis-with-chatgpt), Reviewing analysis details and FAQ. |

The May 2024 announcement describes a conversational workflow: attach data, let ChatGPT write and execute Python, inspect an expandable table, ask follow-ups about selected areas, customize chart colors, and download charts. It also explicitly describes static output for unsupported interactive chart types. This establishes a public product pattern at launch, not a current plan-availability matrix or proof of a particular JavaScript renderer. [S2](https://openai.com/index/improvements-to-data-analysis-in-chatgpt/)

### Upload and retention limits

As accessed, the upload FAQ states a 512 MB hard limit per file; spreadsheets and CSV files have an approximately 50 MB limit depending on row size. Text/documents have a two-million-token cap that does not apply to spreadsheets. It also documents per-user, organization, rate, plan, and project limits, with rates potentially reduced during peak demand. These are upload policies, not row-count, RAM, latency, or guaranteed computation-capacity specifications. [S3](https://help.openai.com/en/articles/8555545-file-uploads-faq)

Retention is distinct from compute-session lifetime. Current help states that uploaded or generated files may be saved separately in Library or Space; deleting the chat does not delete such saved copies. Workspace policies can apply. Do not infer persistent runtime state from saved-file availability, or immediate file deletion from a sandbox ending. [S7](https://help.openai.com/en/articles/8983778-chat-and-file-retention-in-chatgpt)

## Sandbox and artifacts: scope the evidence carefully

The March 2023 launch article described the original interpreter as sandboxed and firewalled, with ephemeral disk, session state, uploads/downloads, network controls, and resource limits. The article is explicitly marked outdated. It is historical evidence for the isolation-and-artifact pattern; its session wording is not a current timeout or infrastructure specification. [S6](https://openai.com/index/chatgpt-plugins/)

For **API Code Interpreter**, current documentation establishes:

- A sandboxed Python tool can execute iteratively, including retrying after code failures.
- An automatically managed or explicitly created container holds working files and state.
- Documented memory tiers are `1g` (default), `4g`, `16g`, and `64g`.
- A container expires after 20 minutes without use; its data and in-memory state are then unrecoverable. Download needed outputs while it remains active.
- Generated artifacts are referenced through `container_file_citation` annotations carrying `container_id`, `file_id`, and `filename`; the container file-content endpoint retrieves bytes.

These are API guarantees as documented on the access date. They are **not ChatGPT's RAM tiers, session timeout, or artifact-serving protocol**. [S4](https://developers.openai.com/api/docs/guides/tools-code-interpreter)

### What can be said about Matplotlib

An official January 2026 Cookbook engineering walkthrough publishes a Code Interpreter response trace that imports `matplotlib.pyplot`, constructs subplots, displays images with `imshow`, and calls `show`. This is concrete public evidence that Matplotlib was used in that demonstrated API workflow. The example is image evaluation, not proof of a universal chart-production pipeline. [S5](https://developers.openai.com/cookbook/examples/multimodal/image_evals)

The current ChatGPT data-analysis help page names Python, Jupyter, and pandas, but does not name Matplotlib. Its absence neither proves nor disproves private use. A claim that all ChatGPT plots use Matplotlib, or that interactive charts are converted from Matplotlib, is unsupported by the reviewed current help article. [S1](https://help.openai.com/en/articles/8437071-data-analysis-with-chatgpt)

## Replicable patterns for AgentViz

These are **design recommendations inferred from the public behavior**, not claims about OpenAI internals. They are mapped to this repository's [implementation contract](../CONTRACT.md).

| Public evidence | Reproducible local pattern | AgentViz boundary / implementation choice |
| --- | --- | --- |
| Table and chart inspection with conversational refinement ([S2](https://openai.com/index/improvements-to-data-analysis-in-chatgpt/)) | Expose schema and a small preview, then accept explicit chart/axis/grouping revisions. | Registered dataset IDs and validated `ChartRequest`; never execute model-supplied Python or SQL. |
| Reviewable analysis details ([S1](https://help.openai.com/en/articles/8437071-data-analysis-with-chatgpt)) | Make the computation understandable and inspectable. | Disclose source/filtered/plotted row counts, aggregation, sampling, truncation, and warnings. These exact disclosures are AgentViz requirements, not asserted ChatGPT features. |
| Interactive views plus downloadable results ([S2](https://openai.com/index/improvements-to-data-analysis-in-chatgpt/)) | Keep reusable chart artifacts alongside the interactive browser view. | Native Plotly figure plus self-contained HTML and JSON. Choosing Plotly is this project's decision. |
| Isolated execution and explicit artifact identifiers ([S4](https://developers.openai.com/api/docs/guides/tools-code-interpreter)) | Separate computation, artifact registration, and delivery. | Allowlisted DuckDB queries, bounded results, UUID artifacts, and registry-based serving; do not imitate private container URLs. |
| Upload constraints ([S3](https://help.openai.com/en/articles/8555545-file-uploads-faq)) | Treat accepted input size and feasible display size as different limits. | Scan/aggregate on disk; bound renderer/model/browser payloads; measure the contracted ten-million-row benchmark locally. OpenAI's upload policy is not a benchmark result. |

## Unknowns and claims to avoid

The reviewed sources do not establish ChatGPT's current frontend chart library, table virtualization framework, internal Python display helpers, Matplotlib-to-interactive conversion mechanism, automatic chart-selection rules, per-task CPU/RAM/time limits, or exact package versions. They also do not establish that every row of every accepted file is processed, that ChatGPT uses DuckDB or Plotly, or that it can efficiently render ten million points.

Do not present guessed private helper names, observed-looking internal paths, API container settings, or historic launch details as recovered ChatGPT internals. The useful reproducible outcome is an inspectable local data-to-chart workflow with explicit limits and artifacts; the implementation remains independently designed.

## Validation and limits of this research

All seven sources are public OpenAI publications and were opened during this research. Claims are scoped as current documentation, historical statements, a worked example, recommendations, or unknowns. Source statements above are short paraphrases; no large passages or example code were copied. Documentation was checked for scope and consistency, not verified through a paid API call or a logged-in ChatGPT session. No production code, dependencies, datasets, or repository configuration were changed.
