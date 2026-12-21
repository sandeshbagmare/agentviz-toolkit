# Perplexity: file analysis, charts, and file creation

Access date: **2026-11-26**. Scope: official public product documentation and announcements; no authenticated product trial or private implementation access. The source register contains exact URLs.

## Documented public behavior

| Area | Supported conclusion | Evidence |
| --- | --- | --- |
| Current name | **Create files and apps** is the successor name for Labs. The changelog explicitly says "previously known as Labs" and describes access through the web input bar's plus menu. The page displays **February 5, 2026**, although its URL slug says February 6. | [S1] |
| File analysis | Uploaded files supply context for questions and follow-ups. The upload article covers text, code, PDFs, images, audio, and video; the current Pro article explicitly includes CSVs. This is not a promise to support every file type. | [S2], [S3] |
| Code and charts | The current Pro Search article says paid plans can run code to analyze data and create charts. This documents tool-assisted analysis, without identifying the general chart library or a public chart-specification interface. | [S4] |
| Creation workflow | Asset generation spans Search, Research, and Create files and apps. The documented workflow includes side-panel preview, follow-up edits, version history, download, and sharing. | [S5] |
| File exports | The asset overview lists documents as **PDF/DOCX**, spreadsheets as **XLSX**, presentations as **PPTX/HTML**, and apps as **HTML**. These are asset categories and formats; they do not establish that every generated chart is an editable spreadsheet chart or a standalone HTML chart. | [S5] |
| Current interactive output | The **October 5, 2026** changelog documents interactive visualizations directly in **Computer** threads and gives CSV-to-chart as an example. It specifically names **TradingView Lightweight Charts** for financial candlesticks, volume, and moving averages. That named library claim should remain limited to the documented financial use case. | [S7] |

## Historical Labs claims and their limits

The original Labs announcement describes research, code execution, chart/image creation, spreadsheets, dashboards, and simple interactive web apps. It says generated charts, images, CSVs, and code files appear in an **Assets** area for viewing and downloading. It also describes longer autonomous project work, often ten minutes or more. These establish the advertised launch experience, not a current latency guarantee, exhaustive export matrix, or proof of today's interface details. Use the current asset overview for current export formats and the current name. [S6], [S5]

## Public constraints relevant to file-to-chart work

- **Upload size and processing:** the current upload article checked **2026-12-21** states **25 MB per file on Free**, **50 MB on Pro/Max**, and a separate **up to 200 MB for paid-plan Computer attachments**. Short files can be analyzed completely, while long files have relevant portions extracted. A successful upload therefore does not establish exhaustive analysis of every record. Recheck the living plan limits before relying on them. [S2]
- **Upload quotas:** Free, Pro, and Max have rolling weekly allowances, with higher allowances on Max; the current article gives no universal numeric consumer allowance. Attached/pasted images and files attached from connected apps count. Enterprise limits differ. Do not repeat older "unlimited uploads" or fixed daily-count claims as current facts. [S2]
- **Media boundary:** audio/video support includes speech transcription, speaker labels, and text search; visual scenes in videos are not indexed or searchable in the documented upload feature. This is not an assertion about every separate Perplexity product. [S2]
- **Creation access:** the current plan table lists no file/app creation on Free, monthly limits for paid consumer plans, and separate enterprise allowances. A subscription entitlement is not a general API entitlement; API usage is billed separately. Recheck plan tables rather than promising unlimited creation. [S8]
- **Output review:** the asset overview restricts its citation claim to documents, says specific slide layouts/templates are not currently supported, and directs users to downloaded files and compatible software for full manual editing. Do not assume spreadsheet or chart values carry document-style citations. [S5]

The October 2026 Computer changelog now documents inline interactive visualizations, including a CSV-to-chart example, and names TradingView Lightweight Charts for the specific finance case of candlesticks, volume, and moving averages. This is not a general renderer disclosure. Search uploads, Computer attachments, Agent API inputs, sandbox output capture, and chart marks retain separate limits. [S7]

The cited pages do **not** publish a general tabular row ceiling, general chart-point budget, or successful processing of a 10-million-row dataset. This research did not benchmark Perplexity, test plan-specific uploads, or validate generated figures against source data.

## What remains unavailable from these sources

The cited public sources do not disclose a general internal renderer, parsing stack, aggregation engine, chart schema, chart point budget, sampling/downsampling rules, or a complete chart-format/export matrix. The Agent API publishes a sandbox contract, but this does not establish that Computer or other consumer surfaces use that same sandbox. They do not establish general use of Plotly, Matplotlib, DuckDB, Vega, or another particular library. The financial TradingView disclosure above is a specific exception, not evidence of the complete rendering stack. No reverse engineering or private runtime inspection was performed.

## Inference for AgentViz, not a Perplexity implementation claim

A useful public product pattern is: user intent plus files, analysis tools, a viewable result, iterative requests, and reusable exports. AgentViz can implement that experience with its own validated requests and offline artifacts. Its bounded queries, explicit aggregation/sampling disclosures, source/plotted row counts, DuckDB execution, and Plotly renderer are **AgentViz design decisions** from `docs/CONTRACT.md`; the sources above do not show that Perplexity uses those mechanisms. The current HTML app and inline-chart features support the value of interactive output, not compatibility with AgentViz's artifact schema.

## Source register

All sources below are official Perplexity pages accessed **2026-11-26**, except S7 and S9, which were checked **2026-12-21**. Last-modified dates refer to dates displayed by the help pages, not independent verification of every feature's deployment date.

- **[S1] Upgraded Deep Research, Model Council, and a simplified input bar.** Displayed date: February 5, 2026. https://www.perplexity.ai/changelog/what-we-shipped---february-6th-2026
- **[S2] File Uploads.** Last modified: October 27, 2026. https://www.perplexity.ai/help-center/en/articles/10354807-file-uploads
- **[S3] What is Perplexity Pro?** Last modified: November 19, 2026. https://www.perplexity.ai/help-center/en/articles/10352901-what-is-perplexity-pro
- **[S4] What is Pro Search?** Last modified: November 19, 2026. https://www.perplexity.ai/help-center/en/articles/10352903-what-is-pro-search
- **[S5] Creating assets with Perplexity: Overview.** Last modified: September 1, 2026. https://www.perplexity.ai/help-center/en/articles/12528830-creating-assets-with-perplexity-overview
- **[S6] Introducing Perplexity Labs.** Historical launch description; the official English-UK page was accessible when the nonlocalized URL failed in the research browser. https://www.perplexity.ai/en-GB/hub/blog/introducing-perplexity-labs
- **[S7] Automations, inline visualizations, and GPT-6.1 Sol.** Displayed date: October 5, 2026. Relevant section: "Inline visualizations: explore data and concepts directly in Computer." https://www.perplexity.ai/changelog/automations-inline-visualizations-and-gpt-6-1-sol
- **[S8] Which Perplexity Subscription Plan is right for you?** Last modified: November 19, 2026. https://www.perplexity.ai/help-center/en/articles/11187416-which-perplexity-subscription-plan-is-right-for-you
- **[S9] What is Computer?** Official Help Center page checked 2026-12-21; Computer product surface. https://www.perplexity.ai/help-center/en/articles/13837784-what-is-computer
