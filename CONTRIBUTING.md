# Contributing to AgentViz

AgentViz turns registered local tabular data into bounded, interactive charts through a validated request. Read the [README](README.md), [implementation contract](docs/CONTRACT.md), and [SDLC record](docs/sdlc.md) before changing a public interface or a security boundary. The contract defines the accepted v0.1 scope; raise an interface conflict before implementing a different interpretation.

## Propose a change

Open an issue describing the observable problem, a small reproduction or desired behavior, affected surfaces, and acceptance criteria. State whether the change affects supported formats, chart values, reduction, performance, privacy, optional dependencies, or public APIs. For a vulnerability, follow the security contribution guidance below and keep real data and secrets out of the report.

Keep changes focused. Use a short descriptive branch such as `fix/histogram-null-counts` or `docs/chart-limits`; these are naming examples, not a record of branches used by this project. Link the issue from the pull request. Document any scope or contract decision so reviewers can distinguish a deliberate change from a regression.

During the coordinated 60-worker delivery, the root coordinator alone creates issues, branches, commits, pull requests, pushes, and merges. Workers edit only their assigned paths, do not install dependencies or spawn further agents, and report findings to the coordinator. [AGENTS.md](AGENTS.md) defines those execution rules; the [role roster](docs/sdlc.md#60-worker-roster) records assignments.

## Set up a development checkout

Python 3.11 or newer is required. A contributor working in a separate checkout can create an environment and install the development and optional feature dependencies:

```powershell
py -3 -m venv .venv
.venv/Scripts/python.exe -m pip install -e ".[dev,web,agents,excel]"
```

On macOS/Linux, use `python3 -m venv .venv` and `.venv/bin/python` in place of the Windows interpreter path. The feature extras are `web`, `agents`, and `excel`; the base toolkit does not require them. No provider API key is required for the core toolkit or provider-free graph example. In the coordinated delivery, use the shared environment that root prepares instead of running installation commands independently.

## Make and check a change

For a behavior change, first add a regression test that fails for the intended reason, then implement the smallest correction and rerun the affected tests. Use real DuckDB/Plotly behavior for query, artifact, and integration coverage when practical. Preserve the public model names, aliases, and limits in the contract. Do not treat a mock-only test or a passing unrelated suite as proof of a boundary fix.

Run the relevant test file before handing off a change:

```powershell
.venv/Scripts/python.exe -m pytest tests/test_models.py -q
```

Replace that test path with the affected suite. Useful boundary suites include `tests/test_formats_qa.py`, `tests/test_sql_security_qa.py`, `tests/test_paths_qa.py`, `tests/test_web_security_qa.py`, and `tests/test_agent_integration_qa.py`. Optional-feature checks require their corresponding extras; record skips and missing dependencies explicitly.

The integrator runs the complete release checks from the repository root:

```powershell
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe -m ruff check src tests examples
.venv/Scripts/python.exe -m ruff format --check src tests examples
.venv/Scripts/python.exe -m mypy src/agentviz
.venv/Scripts/python.exe -m build
```

These commands describe required checks, not a claim that they passed in a particular checkout. Record the revision, command, exit status, result, and any skips or limitations in the PR or linked report. Avoid running the entire suite in every worker while the shared tree is changing; the integrator owns the full run. Documentation-only changes need a read-back and local-link/claim checks; they do not establish runtime correctness.

For changes to large-data behavior, retain a reproducible measurement using the [benchmark protocol](benchmarks/README.md). The release workload is:

```powershell
.venv/Scripts/python.exe -m agentviz.benchmark --rows 10000000 --output benchmarks/results.json
```

A small smoke run does not satisfy the ten-million-row gate. Do not commit the synthetic dataset, temporary spill data, environments, generated HTML bundles, or local smoke artifacts. Publish sanitized measurement records and reproduction instructions; label cache state, machine/dependency versions, measurement scope, and missing metrics. A configured DuckDB memory setting is not a measured process-memory ceiling.

## Prepare the pull request

Include the problem and resulting behavior, linked issue, focused scope, public-interface/security impact, and exact verification results. For a bug, include the failing reproduction and the passing regression result. Link changed documentation, research sources, relevant worker/reviewer reports, and benchmark evidence where applicable. State unresolved limitations and skipped checks plainly.

Independent reviewers inspect correctness, security boundaries, compatibility, chart disclosure, and the sufficiency of evidence. Address each blocking finding and rerun affected checks. The coordinator records the actual branch, issue, PR, head/merge revision, review dispositions, and remote verification in the [delivery ledger](docs/team/LEDGER.md). The [Definition of Done](docs/sdlc.md#definition-of-done) is the release checklist.

An independent agent report is a technical review artifact. It is not a GitHub `APPROVED` review or proof of a second human/GitHub account. Do not report an author's own account as an independent approving reviewer. If separate-account approval is unavailable, record that limitation and the actual review/merge method. Never fabricate checks, approvals, branch protection, merges, or publication events.

## Source and evidence policy

Use official documentation, API references, original papers, or public upstream source for technical and provider claims. Record the exact URL, date accessed, product/API surface, and version or commit when relevant. A consumer application, developer API, and open-source reference implementation are distinct evidence scopes.

Separate documented facts, observed local behavior, design choices/inferences, and unknowns. Public research does not establish access to proprietary implementations. Keep qualifications near the claim, label moving documentation versions, and do not turn upload limits or a model context window into an unmeasured row-capacity promise. Research citations support documented behavior; fresh execution evidence supports claims that this toolkit works. See the [research index](docs/research/README.md) and [SDLC evidence rules](docs/sdlc.md#evidence-and-recordkeeping).

## Security contributions

Keep the model boundary declarative: validated `ChartRequest` values enter allowlisted query construction. Do not expose arbitrary Python, SQL, file registration, shell execution, remote URLs, extension installation, or filesystem browsing as agent tools. Bind filter values and validate/quote identifiers against the actual schema.

Treat files, column names, titles, labels, model output, and tool metadata as untrusted data. Preserve root containment after path resolution, random internal upload/artifact names, registry-only artifact serving, bounded uploads/results, sanitized errors, escaped output, and local Host/Origin checks. Changes affecting these boundaries need adversarial tests. Never silently skip malformed records or remove aggregation/sampling/top-k and row-count disclosures to make an example look cleaner.

Use minimal synthetic fixtures for security reports and tests. Do not include credentials, `.env` files, personal datasets, tokens, private local paths, host/user names, or raw tracebacks containing sensitive context. Do not run probes against hosted providers or third-party systems as part of a contribution. The local workbench is a single-operator tool; contributions must not describe it as production multitenant hosting without a separately reviewed design and evidence.

If a private vulnerability-reporting route is not available, contact the maintainer to arrange one before publishing sensitive reproduction details. Public issues may describe a sanitized symptom and impact without exposing live secrets or exploitable private data.
