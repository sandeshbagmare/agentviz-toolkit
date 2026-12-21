# AgentViz SDLC and delivery evidence

Record date: **2026-11-26**. This document defines the contribution/release process and records only supported delivery events. A checklist, command, assigned role, or planned GitHub operation is not completion evidence. The root-maintained [delivery ledger](team/LEDGER.md) is the authoritative execution record; this document links the process, roster, and evidence requirements.

## Scope and authority

The accepted scope is the [implementation contract](CONTRACT.md), informed by the [design](superpowers/specs/2026-11-26-agentviz-design.md) and [implementation plan](superpowers/plans/2026-11-26-agentviz.md). AgentViz is an offline-first local toolkit with a Python API, CLI, local browser workbench, optional LangChain tools/LangGraph example, and a real deterministic ten-million-row CSV benchmark. Validated declarative chart requests, bounded rendered results, and honest source/filtered/plotted counts are release invariants.

The coordinated delivery assigns 60 worker slots with disjoint file ownership. Root integrates the result and is the sole Git/GitHub writer and dependency installer. Workers run targeted checks, write a report, and raise cross-owner defects to root. They do not change another owner's files, perform Git operations, install dependencies, or delegate further. The product and architecture reviews are design assessments; they do not establish runtime or publication success.

## Issue, branch, PR, review, and merge process

1. **Define an issue or delivery slice.** Record the problem, accepted scope, owner, interface/security impact, acceptance criteria, and evidence needed. Link any contract ruling. Use actual issue URLs when root creates them; do not invent issue numbers.
2. **Use a focused branch.** Root creates and records the branch and starting revision for a coherent delivery slice. Names such as `feat/local-workbench` or `fix/filter-values` are conventions only, not historical events. Keep raw data, environments, caches, credentials, and local artifacts out of changes.
3. **Implement with targeted evidence.** For behavior changes, record the failing test before the correction and the passing result afterward. Reconcile interfaces through root rather than silently diverging. Each worker report lists changed files, sources, exact commands/results, findings, and limitations.
4. **Integrate and open a PR.** Root reviews the combined tree, runs appropriate integration checks, commits the scoped work, and opens a PR linked to its issue/slice. The description states the problem, resulting behavior, review artifacts, exact checks, benchmark/browser evidence when relevant, and remaining limitations. Record the actual PR head SHA and URL.
5. **Review independently.** Assigned reviewers read the connected implementation and evidence, report concrete findings with file/line context, and distinguish blockers from suggestions. Root assigns fixes, records each disposition, and reruns affected checks. A review is tied to the reviewed revision; later material changes require renewed review of those changes.
6. **Merge and verify publication.** Root merges only after release blockers are resolved and the required evidence exists. Record actual checks/reviews, merge method, merge SHA, and timestamp/URL. Verify remote default-branch contents and published install/example commands against the merged revision. A local build or a pushed branch alone is not proof of a merged, usable public release.

### Review independence and GitHub approvals

Different worker roles can supply independent technical assessments even when root performs all GitHub operations. Those assessments are reports, not GitHub account approvals. A report marked complete does not imply that GitHub shows an `APPROVED` review, a required-check status, or branch protection.

Do not claim an author's own GitHub account approved its PR. If no separate eligible reviewer account is available, record that fact and the actual agent-review and merge evidence. Root may describe the authorized merge it actually performs; it must not invent a second identity, human sign-off, protected-branch enforcement, or passing hosted CI. Local command results and hosted check runs must be labeled separately.

## Definition of Done

The release is done only when all applicable gates below have evidence tied to the delivered revision. A failure or missing measurement remains open until fixed or explicitly reconciled with the contract and release claim; it is not silently counted as a pass.

| Gate | Required evidence |
| --- | --- |
| Contract and interfaces | Public models/exports, aliases, limits, supported formats, routes, tools, and CLI agree with the accepted contract; decisions and remaining limitations are documented. |
| Correctness | Targeted tests and the full integrated suite pass; exact expected aggregates/counts, null/nonfinite/constant cases, malformed input, and row bounds are exercised using real dependencies. |
| Security and privacy | Relevant adversarial SQL, identifier/value, path/symlink, upload, origin/host, hostile-label, artifact, and tool-error checks pass; no secrets, private paths, raw datasets, or arbitrary execution surface are published. |
| Quality and packaging | Lint, format, type checks, source/wheel build, and install/import/CLI smoke checks are recorded. Base, web, agents, and optional Excel installation behavior is explicit; skips cannot stand in for an exercised required feature. |
| Agent integration | The three registry-bound tools and a compiled provider-free LangGraph example run with installed agent extras, concise payloads, and usable sanitized errors. A real-model recipe is separate from a no-key execution claim. |
| Large-data behavior | The actual 10,000,000-row deterministic CSV workload completes with source counts and every chart within `max_points`; sanitized results disclose environment, stage boundaries, bytes, reduction, cache state, resource methods, and unmeasured metrics. |
| Browser and charts | Actual output is visually checked for all seven explicit chart types and representative long/high-cardinality labels; workbench desktop/narrow views, interactions, offline assets, safe text handling, and visible reduction/count disclosures are reviewed. |
| Documentation and research | Install/run/examples/format limits match observed behavior; links resolve; claims have scoped primary-source citations and access dates; proprietary internals and universal capacity are not implied. |
| Independent review | Reviewer artifacts identify scope/revision, findings, dispositions, and limitations; material post-review changes receive follow-up review. Agent reports and GitHub approvals are reported distinctly. |
| Public delivery | Actual issue/branch/PR/check/review/merge links and SHAs are recorded, remote default-branch contents are verified, and documented commands are checked against the published revision. |

The [product acceptance review](team/01-ceo.md) expands these gates into observable user outcomes. The [architecture review](team/02-architecture.md) documents handoff boundaries. Neither document by itself closes the runtime gates.

## Testing commands and ownership

Run commands from the repository root using the prepared shared environment. These are required/reproduction commands, **not results from this documentation task**. Windows uses `.venv/Scripts/python.exe`; POSIX checkouts use `.venv/bin/python`. Installation instructions are in [CONTRIBUTING](../CONTRIBUTING.md#set-up-a-development-checkout).

| Check | Command | Evidence owner |
| --- | --- | --- |
| Targeted behavior | `.venv/Scripts/python.exe -m pytest tests/<affected_test>.py -q` (replace the path) | Module/QA owner |
| Full regression suite | `.venv/Scripts/python.exe -m pytest -q` | Root/integrator |
| Lint | `.venv/Scripts/python.exe -m ruff check src tests examples` | Root/integrator |
| Formatting | `.venv/Scripts/python.exe -m ruff format --check src tests examples` | Root/integrator |
| Type check | `.venv/Scripts/python.exe -m mypy src/agentviz` | Root/integrator |
| Source/wheel build | `.venv/Scripts/python.exe -m build` | Root/integrator |
| Required large-data run | `.venv/Scripts/python.exe -m agentviz.benchmark --rows 10000000 --output benchmarks/results.json` | Root/benchmark owner |

Small benchmark smoke runs and unit tests are useful early checks; they do not close the required 10M workload. Browser visual inspection and offline/network observation require their own record; pytest alone does not prove visual quality or browser performance. See the [benchmark protocol](../benchmarks/README.md) for what its timing and process-memory measurements include and omit.

During parallel work, do not install independently or run 60 redundant full suites. Workers use the real dependencies in the shared environment and record exact targeted results. Root performs a fresh integrated run after fixes settle, records dependency/Python versions and skips, and reruns affected checks after later changes. A worker report is attributed evidence, not an independent rerun by this documentation owner.

## Evidence and recordkeeping

Every reported check needs the date, owner, relevant revision or workspace state, exact command, exit/result, skips, and limitations. Preserve the initial failure and final result for regression work without implying intermediate failures remain current. Identify whether a result came from a worker, root's fresh run, hosted CI, or direct browser inspection. Record an unavailable tool/check as unavailable or pending, never as passed.

Each worker writes `docs/team/<number>-<role>.md` with its scope, files changed, sources, commands/results, findings, interface conflicts, and limitations. Review reports must say whether they assessed design, source, runtime behavior, visual output, or publication. Numbered roles do not establish separate GitHub identities. Root adds actual task/agent identifiers to the roster and delivery ledger; a pending identifier must remain visibly pending.

For public research, prefer official product docs/API references, original papers, and upstream source pinned to a version/commit where practical. Record the exact source URL, access date, product surface, and applicable version. Separate **documented fact**, **observed behavior**, **inference/design decision**, and **unknown**. A public reference implementation does not prove a hosted service runs it. Provider app behavior, API behavior, benchmark measurements, and toolkit source observations are distinct evidence. Follow the [research synthesis](research/README.md) to the individual source registers.

Publish only sanitized evidence: no keys/tokens, `.env` contents, personal datasets, usernames/hostnames, private local paths, or raw tracebacks with sensitive context. Generated dataset files and HTML bundles are not needed to reproduce the benchmark; retain the generator and sanitized JSON measurements instead. A row-count limit is not a byte/token/RSS guarantee. Record resource and security limitations rather than imply certification or universal performance.

## Recorded events and pending publication

The following entries describe evidence available to this documentation owner on **2026-11-26**. GitHub events remain pending until root supplies actual URLs and revisions. Requirements and planned commands above are not a delivery timeline.

| Event | Supported record | Status / qualification |
| --- | --- | --- |
| Design, contract, and plan recorded | [Contract](CONTRACT.md), [design](superpowers/specs/2026-11-26-agentviz-design.md), [plan](superpowers/plans/2026-11-26-agentviz.md) | Local documents read; plan checkboxes are not treated as completed operations. |
| Product and architecture assessment recorded | [Role 01](team/01-ceo.md), [role 02](team/02-architecture.md) | Independent design reviews; runtime/release gates remain separate. |
| Public-source research and synthesis recorded | [Research index](research/README.md), [role 20](team/20-synthesis.md) | Source-linked research; no proprietary implementation access claimed. |
| Targeted implementation/QA reports recorded | [Planner](team/24-planner.md), [LangChain](team/28-langchain.md), [format QA](team/33-format-qa.md) | Their commands/results are attributed to their owners; this documentation owner did not rerun them. Full integration is a separate gate. |
| GitHub issue(s) | Pending: root to record actual URL(s). | Not yet evidenced in this record. |
| Published branch(es) and commits | Pending: root to record actual names, start/head SHAs, and links. | Not yet evidenced in this record. |
| Pull request(s) and hosted checks | Pending: root to record actual PR/check URLs and head SHAs. | Not yet evidenced in this record; no hosted pass/approval claimed. |
| Independent release review dispositions | Pending: root to record final reviewer report links, scope/revisions, and fixes. | Earlier design or targeted reports do not close final release review. |
| Merge and remote verification | Pending: root to record merge URL/SHA/method and remote checks. | No merge or public-release completion claimed here. |

## 60-worker roster

The [contract](CONTRACT.md#ownership-and-coordination) defines slots **01–60**. Root is the coordinator outside these 60 worker slots. Slots 01–32 are named by their contract responsibilities; the contract groups 33–45 as QA, 46–52 as documentation/CI/examples, and 53–60 as independent reviewers. Slot 51 is the SDLC documentation assignment. Exact labels for the other grouped slots and all task/agent IDs await root's assignment record; the pending labels below are not invented completion claims.

| Slot | Role / assignment | Task/agent ID |
| --- | --- | --- |
| 01 | CEO / product | Pending: root record |
| 02 | Technical architect | Pending: root record |
| 03 | OpenAI research | Pending: root record |
| 04 | Anthropic research | Pending: root record |
| 05 | Google Gemini research | Pending: root record |
| 06 | Microsoft research | Pending: root record |
| 07 | Perplexity research | Pending: root record |
| 08 | xAI research | Pending: root record |
| 09 | Mistral research | Pending: root record |
| 10 | Qwen research | Pending: root record |
| 11 | Plotly research | Pending: root record |
| 12 | DuckDB research | Pending: root record |
| 13 | Datashader research | Pending: root record |
| 14 | Vega-Lite / Altair research | Pending: root record |
| 15 | Reduction research | Pending: root record |
| 16 | Security research | Pending: root record |
| 17 | LangChain / LangGraph research | Pending: root record |
| 18 | Tabular-format research | Pending: root record |
| 19 | Benchmark-methodology research | Pending: root record |
| 20 | Research synthesis | Pending: root record |
| 21 | Models implementation | Pending: root record |
| 22 | Data source implementation | Pending: root record |
| 23 | Profile implementation | Pending: root record |
| 24 | Planner implementation | Pending: root record |
| 25 | Query implementation | Pending: root record |
| 26 | Renderer implementation | Pending: root record |
| 27 | Engine implementation | Pending: root record |
| 28 | LangChain adapter implementation | Pending: root record |
| 29 | CLI implementation | Pending: root record |
| 30 | Local server implementation | Pending: root record |
| 31 | Browser UI implementation | Pending: root record |
| 32 | Benchmark implementation | Pending: root record |
| 33 | Format compatibility QA (report observed) | Pending: root record |
| 34 | SQL security QA (report observed) | Pending: root record |
| 35 | QA slot 35; exact assignment pending | Pending: root record |
| 36 | QA slot 36; exact assignment pending | Pending: root record |
| 37 | QA slot 37; exact assignment pending | Pending: root record |
| 38 | QA slot 38; exact assignment pending | Pending: root record |
| 39 | QA slot 39; exact assignment pending | Pending: root record |
| 40 | QA slot 40; exact assignment pending | Pending: root record |
| 41 | QA slot 41; exact assignment pending | Pending: root record |
| 42 | QA slot 42; exact assignment pending | Pending: root record |
| 43 | QA slot 43; exact assignment pending | Pending: root record |
| 44 | QA slot 44; exact assignment pending | Pending: root record |
| 45 | QA slot 45; exact assignment pending | Pending: root record |
| 46 | Documentation/CI/examples slot 46; exact assignment pending | Pending: root record |
| 47 | Documentation/CI/examples slot 47; exact assignment pending | Pending: root record |
| 48 | Documentation/CI/examples slot 48; exact assignment pending | Pending: root record |
| 49 | Documentation/CI/examples slot 49; exact assignment pending | Pending: root record |
| 50 | Documentation/CI/examples slot 50; exact assignment pending | Pending: root record |
| 51 | SDLC and contribution documentation | Pending: root record |
| 52 | Documentation/CI/examples slot 52; exact assignment pending | Pending: root record |
| 53 | Independent reviewer slot 53; exact assignment pending | Pending: root record |
| 54 | Independent reviewer slot 54; exact assignment pending | Pending: root record |
| 55 | Independent reviewer slot 55; exact assignment pending | Pending: root record |
| 56 | Independent reviewer slot 56; exact assignment pending | Pending: root record |
| 57 | Independent reviewer slot 57; exact assignment pending | Pending: root record |
| 58 | Independent reviewer slot 58; exact assignment pending | Pending: root record |
| 59 | Independent reviewer slot 59; exact assignment pending | Pending: root record |
| 60 | Independent reviewer slot 60; exact assignment pending | Pending: root record |

Assignment is distinct from delivery. The numbered report and root's ledger supply the scope/result; a roster entry does not assert that a task, review, approval, or release has completed.
